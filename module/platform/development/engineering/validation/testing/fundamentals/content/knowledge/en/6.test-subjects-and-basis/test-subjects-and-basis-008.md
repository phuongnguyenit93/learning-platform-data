# Defining What Is In Scope and Out of Scope for Testing

> **Test Subjects and Basis** — Lesson in module **VALIDATION_TESTING_FUNDAMENTALS**. Before writing test cases or picking tools, testers must define clearly which product is being tested, based on what information, at what depth, and within what limits. Clear scope focuses effort on critical risks, aligns stakeholders, and keeps result reporting honest.

## Learning Objectives

After this lesson, you can:

1. Explain **test scope** and distinguish it from product scope, test object, test basis, and test conditions.
2. Identify components, features, business flows, quality attributes, integration interfaces, environments, and data categories needing verification.
3. Indicate items that are in scope, out of scope, pending determination, or conditional.
4. Use requirements, user stories, acceptance criteria, designs, interface contracts, regulations, and risks as the **test basis**.
5. Build a scope table with rationale, priority, accountable owners, and residual risks.
6. Adjust scope when requirements, architecture, versions, or context change; avoid claiming coverage beyond available evidence.

## 1. Opening Scenario: What Does "Payments Were Tested" Mean?

An online store prepares to release a new payment feature. In a meeting, the project team agrees on one brief line: **"QA will test payments."**

Yet each person reads that sentence differently:

- Developers think it means testing the total-calculation function and payment-request builder.
- UI testers think it means checking the card-selection screen, confirm button, and success banner.
- Product leads think it means checking the entire ordering flow from cart to confirmation email.
- Operations wants to know what happens when the payment gateway slows down or stops responding.
- Security cares whether users can tamper with the payment amount in requests or view another customer's payment info.

Without clarifying scope, everyone can finish their own tasks while leaving critical risks uncovered. A suite might thoroughly check the payment screen yet never test whether orders get created twice if a user clicks repeatedly.

Therefore, the helpful question is not merely **"Are we testing payments?"**, but:

- Which object is under test?
- Which behaviors, quality attributes, and risks are in scope?
- Which basis defines right outcomes?
- Which components and conditions are excluded, and why?
- Which parts depend on environments, data, third parties, or pending decisions?
- How far do final results allow the team to conclude?

**Test scope** turns broad intent into work boundaries that can be planned, executed, tracked, and evaluated.

## 2. What Is Test Scope?

**Test scope** describes the part of a product or work product selected for testing, the aspects to evaluate, the testing depth, and associated limits. It defines **what will be tested, under what conditions, and how far**.

A scope can specify:

- Test objects and related components.
- Features, business flows, interfaces, and quality attributes to evaluate.
- Test levels and test types to apply.
- Platforms, browsers, devices, environments, configurations, and data.
- Prioritized risks, inspection depth, and evidence to collect.
- Exclusions, external dependencies, assumptions, and constraints.
- Responsibilities, schedules, entry criteria, and exit criteria.

Scope can live in a test plan, project-level test strategy, ticket, checklist, or document sized to the team. Regardless of format, stakeholders must understand **what was tested, what was not, and why**.

### 2.1. Distinguishing Commonly Confused Concepts

| Concept | Meaning | Online-store example |
| --- | --- | --- |
| **Product scope** | Capabilities, features, and outcomes the product aims to deliver. | Letting customers browse, place orders, and pay online. |
| **Test object** | System, component, or work product submitted for evaluation. | Payment service, web app, order-creation API, or requirements document. |
| **Test scope** | Selected portion of objects, behaviors, attributes, conditions, and depth to test. | Checking total accuracy, order states, timeout handling, and transaction authorization on the web release candidate. |
| **Test basis** | Information used to define conditions and expected results. | Payment requirements, API contracts, business rules, designs, security policies. |
| **Test condition** | Specific aspect or scenario needing checking, expandable into multiple test cases. | When the payment gateway times out, the order is never recorded as paid. |
| **Test case** | Specific set of conditions, data, steps, and expected results checking one scenario. | Send payment request, simulate timeout, verify transaction and order statuses. |

These concepts connect yet do not replace one another. A test object can be huge while test scope picks one slice. A test basis can contain hundreds of requirements without every requirement running in a single test cycle.

### 2.2. Test Scope Is Not a List of Test Cases

A list of test cases answers **"which concrete checks will we run?"** Scope answers a broader question: **"why choose those checks, what do they represent, and what do they leave behind?"**

For example, three test cases for valid card, declined card, and expired card belong to the scope of verifying card-response handling. Yet they do not automatically prove coverage of:

- Total-calculation rules.
- Duplicate-request handling.
- Access control and data protection.
- Integration with order creation.
- Behavior across other devices or browsers.
- Post-incident recoverability.

Conversely, a broad scope never translated into concrete conditions and test cases is not actionable for execution either.

## 3. Identifying the Test Object

The test object can be an entire product or a smaller piece. First state **what is being evaluated**, then define the boundary between tested parts and surrounding parts.

### 3.1. Common Test Object Types

| Object | Examples | Test questions |
| --- | --- | --- |
| **Requirements docs** | Business requirements, user stories, acceptance criteria | Are requirements clear, consistent, testable, and aligned with needs? |
| **Designs and models** | Architecture diagrams, data flows, UI designs | Does the design meet constraints and handle identified cases cleanly? |
| **Source code / units** | Fee-calculation functions, transaction handlers | Are logic and boundary conditions right? |
| **Components / services** | Payment API, order service | Does the component honor contracts and handle errors? |
| **Integrated systems** | Website, order service, payment gateway, email | Do cooperating components produce right outcomes? |
| **Configuration / data** | Access permissions, fee tables, migrated data | Is config right, and is data integral and controlled? |
| **Operational artifacts** | Deployment procedures, support guides, alerts | Can operators deploy, monitor, and handle incidents per requirements? |

Testing targets more than code. A conflicting requirement, bad configuration, or incomplete ops guide can equally cause quality failures.

### 3.2. Defining Component Boundaries

Suppose a payment flow has these steps:

1. Browser submits order confirmation.
2. Backend computes total and checks inventory.
3. Backend sends request to payment gateway.
4. Payment gateway returns transaction status.
5. Backend updates order status.
6. Notification service emails the customer.

If a test cycle covers only the backend and a simulated payment gateway, clarify:

- Are total calculation and request building tested?
- Is the payment gateway a sandbox, mock, or live system?
- Is order-status updating verified?
- Are emails checked for content, actual delivery, or only emission of the send command?
- Is the browser in scope, or are APIs called directly?
- How are steps outside the boundary simulated?

**Simulating a component does not mean testing the real component.** Mocks verify how the app reacts to expected replies, not whether real integration with the external provider actually works.

### 3.3. Work Products Also Need Boundaries

When reviewing a requirements document, scope might include:

- Requirements belonging to payment functionality.
- Transaction state-transition rules.
- Timeout and retry definitions.
- Roles authorized to view transactions.

If the document omits order hold duration while payment processes, flag it as a gap needing clarification. Never invent expected results for business rules unagreed by authorized stakeholders.

## 4. Identifying the Test Basis

The **test basis** is the information source testers use to identify conditions to check and evaluate expected results. Basis quality directly shapes test case quality.

### 4.1. Common Basis Sources

| Source | What it supplies | What to check before relying on it |
| --- | --- | --- |
| **Business requirements** | Goals, rules, business limits | Approved, current, and conflict-free? |
| **User stories / use cases** | Roles, goals, interaction flows | Covers exceptions and pre/postconditions? |
| **Acceptance criteria** | Conditions to accept a feature | Observable/measurable and agreed? |
| **Functional specifications** | Inputs, outputs, processing rules | Covers boundaries, invalid data, and errors? |
| **Design / architecture** | Components, interfaces, data flows, dependencies | Matches deployed version and requirements? |
| **API contracts** | Endpoints, schemas, response codes, auth, limits | Do integrating parties share the same version? |
| **Source code / config** | Current logic, branches, deployment settings | Describes current state; may not match desired behavior. |
| **Standards / regulations / contracts** | External obligations and criteria | Applicability scope, version, and interpretation authority clear? |
| **Risks & operational feedback** | Past incidents, anomalies, error-prone areas | Backed by evidence, impact, and repro context? |

Not every project has all sources. Small products rely mainly on user stories and acceptance criteria. Strictly regulated systems require tighter governance over standards and compliance requirements.

### 4.2. Evaluating the Basis Before Writing Test Cases

For each source, examine:

- **Authority:** who confirmed this requirement or rule?
- **Version:** which release does the basis govern?
- **Clarity:** can it be read in multiple ways?
- **Consistency:** does it contradict other sources?
- **Testability:** can outcomes be observed or measured?
- **Completeness:** are conditions, exceptions, states, and roles stated?
- **Traceability:** are there IDs or links to trace back to the source?

If two basis items conflict, never quietly pick the convenient one and proceed as if solved. Log the conflict, identify the accountable owner to clarify, and track the decision.

### 4.3. When the Basis Is Incomplete

For example, documentation says "retry payment on transient errors" without defining:

- Automatic retry or user-initiated?
- Maximum retry attempts?
- Wait interval between retries?
- How to avoid double charging if the first attempt succeeded yet the reply dropped?
- When is a transaction considered permanently failed?

Testers can surface questions, risks, and decision scenarios. Yet expected results for those rules require alignment with business/technical leads. **Never promote personal assumptions into approved requirements.**

## 5. Distinguishing In Scope and Out of Scope

An **in-scope** item is selected for testing within the defined cycle or goal. An **out-of-scope** item is excluded from that cycle, usually due to goal limits, access, schedule, environment, or risk-management choices.

Beyond those two buckets, real projects also have **pending/TBD** and **conditional** states. Separating them prevents misreading an undecided item as intentionally excluded.

### 5.1. Four Statuses to Use

| Status | Meaning | How to document |
| --- | --- | --- |
| **In scope** | Agreed to test in this cycle. | Record item, basis, test approach, and priority. |
| **Out of scope** | Decided to exclude from this cycle. | Record rationale, decision-maker, residual risk, and follow-up if needed. |
| **Pending / TBD** | Missing info or awaiting decision. | Record open question, owner, and decision deadline. |
| **Conditional** | Executed only if specific conditions hold. | Record trigger condition, dependency, fallback, and impact if unmet. |

Examples:

- Testing transaction-creation API in sandbox: **In scope**.
- Peak load testing at millions of concurrent transactions when this cycle targets functional testing: **Out of scope**, if backed by a separate performance-test decision and plan.
- Verifying refund rules before documents are approved: **Pending**.
- Testing real payment-gateway integration once the vendor supplies environment and credentials: **Conditional**.

Never dump everything unexecuted into "out of scope." An item blocked by missing environment readiness remains an open tracked item, not an exclusion decision.

### 5.2. Example Scope Table for the Payment Feature

Suppose the test cycle aims to evaluate online payment in the upcoming web release candidate. The table below is an **illustrative example** to tailor per real project.

| Item | Status | Rationale / notes |
| --- | --- | --- |
| Total, tax, and fee calculation per approved rules | In scope | Directly affects what customers pay. |
| Sending payment requests and handling success/decline | In scope | Core feature flow. |
| Timeouts, slow responses, and duplicate requests | In scope | Risk of inconsistent state or double charges. |
| Updating order and transaction statuses | In scope | Must ensure state consistency across components. |
| Authorization to view and act on transactions | In scope | Protects data and blocks unauthorized actions. |
| Payment confirmation emails | Conditional | Test when staging email integration is ready; if mocked, state limits explicitly. |
| Peak-load performance | Out of scope for functional cycle | Dedicated performance plan exists; risk is not closed. |
| End-of-day accounting reconciliation | Pending | Needs process owner to confirm rules and input data. |
| Native mobile apps | Out of scope | This cycle evaluates web only; mobile requires its own plan. |

A strong scope table can include columns for requirement ID, risk level, test level, environment, owner, and completion evidence.

### 5.3. Exclusions Require Rationale and Risk Acceptance

An item may remain untested because:

- Outside the current test cycle's objective.
- Covered in another cycle or by another team.
- Component outside control, lacking environment or data.
- Time, budget, or staffing constraints.
- Basis lacks clarity to determine expected results.
- Risk ranked lower than prioritized items in this cycle.

Still, **"not enough time" does not make the risk vanish**. Disclose untested parts, potential impact, mitigations, and who accepts the residual risk if releasing anyway.

## 6. Dimensions to Review When Scoping

Scope should never be just a feature checklist. Scan these dimensions to avoid blind spots.

### 6.1. By Features and Business Flows

Identify features, rules, states, and user journeys:

- Primary and secondary features.
- Happy paths, alternate flows, and exception paths.
- Business rules, boundary conditions, and calculations.
- Pre/post states and state transitions.
- Role-based permissions and allowed actions.
- Adjacent flows impacted when one feature changes.

Example: testing successful payment alone is insufficient without declines, pending states, timeouts, cancellations, and late callbacks.

### 6.2. By Quality Attributes

Depending on product type, consider:

| Quality attribute | Guiding question |
| --- | --- |
| **Functional suitability** | Does the system perform the required work accurately? |
| **Performance efficiency** | Are response times, throughput, and resource usage acceptable? |
| **Compatibility** | Does it interoperate cleanly with relevant browsers, OSes, services, and versions? |
| **Usability** | Can target users understand and complete tasks? |
| **Reliability** | Does the system behave stably and recover cleanly after failures? |
| **Security** | Does it protect confidentiality, integrity, authentication, and authorization? |
| **Maintainability** | Can changes be controlled, diagnosed, and retested? |
| **Portability / adaptability** | Can it operate across target platforms, configs, or environments? |
| **Safety** | Could failures harm people, property, or the environment? |

Not every project tests every attribute to the same depth. Ground depth in product goals, risks, applicable standards, and quality agreements.

### 6.3. By Test Levels

Scope should indicate which levels apply:

- **Component / unit:** small units, e.g., total-calculation function.
- **Integration:** component interactions, e.g., backend and payment gateway.
- **System:** complete system, e.g., user completing checkout.
- **Acceptance:** confirming acceptance criteria and fitness for purpose with stakeholders.

One feature may need testing across multiple levels. Unit tests verifying a fee function do not replace integration tests verifying the order service actually consumes that result properly.

### 6.4. By Platforms, Devices, and Environments

Specify chosen combinations, e.g.:

- Browsers and versions.
- Operating systems, devices, screen sizes.
- Stable network, slow network, offline drops.
- Development, test, staging, or sandbox environments.
- Regional settings, timezones, languages, currencies.
- Simulated services vs. real services.

Never write vaguely "test on multiple browsers" without naming browsers and versions. If tested on only one environment, reports must state that limit.

### 6.5. By Data and Roles

Identify needed data categories and identities:

- Valid, invalid, missing, boundary, and large data.
- Fresh data, legacy data, and migrated data.
- Customer, staff, admin, and unauthorized accounts.
- Relational data, duplicates, deleted, or expired records.
- Synthetic data, anonymized data, and authorized datasets.

Never use real personal or payment data when synthetic/safe data meets the goal. Where special data is required, define access controls, protection, and cleanup procedures.

### 6.6. By Integration Interfaces and Dependencies

List systems interacting with the test object:

- Internal APIs and vendor APIs.
- Payment gateways, email, SMS, identity providers.
- Databases, queues, caches.
- Devices or hardware.
- Operational, monitoring, and backup services.

For each dependency, specify what runs real, what uses mocks/stubs, which contract version governs, and who verifies anything outside the boundary.

## 7. From Test Basis to Test Conditions

A systematic flow moves from basis to conditions, then to test cases and evidence.

~~~mermaid
flowchart TD
    A["Test basis<br/>requirements, design, contracts, risks"] --> B["Identify object<br/>and boundary"]
    B --> C["Select scope<br/>in / out / pending / conditional"]
    C --> D["Extract test conditions"]
    D --> E["Design test cases<br/>data, steps, expected result"]
    E --> F["Prepare environment and data"]
    F --> G["Execute and capture evidence"]
    G --> H["Assess coverage<br/>and residual risk"]
    H --> I{"Basis or scope<br/>changed?"}
    I -- "Yes" --> A
    I -- "No" --> J["Report within defined limits"]
~~~

### 7.1. Example: From Requirement to Test Conditions

Suppose the approved basis states:

> When the payment gateway confirms a successful transaction, the system updates the transaction to "Paid" and the order to "Processing." A repeated confirmation request with the same transaction ID must not create another charge.

Extracted test conditions:

1. Successful transaction updates transaction status accurately.
2. Order status updates accurately after confirmation.
3. Resending the same transaction ID creates no duplicate charge.
4. Late success responses arriving after timeout are handled consistently.
5. One transaction ID cannot update a different order.

Each condition may require multiple test cases varying data, roles, event order, and environments. If requirements leave late-response handling unspecified, log an open question before locking expected results.

### 7.2. Do Not Confuse "Has a Test" with "Condition Covered"

A condition may have one test case that misses key variants. For example, testing duplicate payments with two sequential requests misses the real risk of two concurrent requests. Evaluate whether conditions, risks, and test techniques represent the behavior to verify.

A simple traceability table:

| Basis ID | Condition | Test cases | Execution status | Evidence |
| --- | --- | --- | --- | --- |
| PAY-REQ-01 | Successful payment updates status | PAY-TC-01 | Pass | Transaction log and order state |
| PAY-REQ-02 | No double charge on retry | PAY-TC-02, PAY-TC-03 | Not run | None yet |
| PAY-REQ-03 | Unauthorized user cannot view transaction | PAY-TC-04 | Fail | API response and auth log |

IDs and statuses here are illustrative. Real projects use official basis IDs and team tracking tools.

## 8. Risk-Based Scoping

When time and resources are finite, you cannot test everything to equal depth. Assess **likelihood**, **impact**, plus factors like detectability, uncertainty, or compliance mandates in context.

### 8.1. Prioritization Example

| Item | Impact if wrong | Priority direction |
| --- | --- | --- |
| Wrong amount charged | Financial loss and disputes | Very high |
| Recording transaction twice on retry | Double charging and broken reconciliation | Very high |
| Unauthorized user views transaction data | Security and privacy breach | Very high |
| Confirmation email delayed by minutes | UX degradation; impact varies by business | Medium or high per requirements |
| Minor secondary icon misalignment | Usually low impact | Lower, unless blocking tasks or accessibility |

These levels are examples, not rigid rankings. A UI issue can be critical if it tricks users into double-paying or blocks accessibility to core tasks.

### 8.2. Practical Prioritization Process

1. List features, flows, attributes, and dependencies involved.
2. Identify what can go wrong and consequences for users, the organization, or connected systems.
3. Estimate likelihood based on complexity, defect history, recent changes, and interaction count.
4. Weigh mandatory obligations, security/safety needs, and irreversible consequences.
5. Select testing depth and suitable techniques.
6. Record untestable parts and who accepts residual risk.

**Low priority does not mean unrecorded.** It only sets order and depth under current resource constraints.

### 8.3. Separating Priority from Scope Status

An item can be:

- **In scope, high priority:** must test in this cycle and prioritize early.
- **In scope, low priority:** remains in scope, can run later.
- **Out of scope, high risk:** excluded from this cycle, yet risk must be disclosed with formal acceptance or a dedicated plan.
- **Pending, high risk:** lacks decision/basis; escalate for early resolution.

Never quietly move a high-risk item out of scope merely because it is hard to execute.

## 9. Writing a Clear Test Scope Statement

A scope statement should be concrete enough to answer: **what was tested, against what basis, under what conditions, and with what remaining limits?**

### 9.1. Reference Template

~~~text
Test cycle name:
Objective:
Version / build:
Test object:
Test basis and versions:
In scope:
- Features / flows:
- Quality attributes:
- Test levels and types:
- Platforms / environments:
- Data / roles:
- Integration interfaces:

Out of scope:
- Items:
- Rationale:
- Decision-maker:
- Residual risk / follow-up plan:

Pending:
- Questions:
- Owner:
- Decision deadline:

Conditional:
- Trigger condition:
- Fallback plan:
- Impact if condition unmet:

Assumptions and constraints:
Dependencies:
Entry criteria:
Exit criteria:
Evidence to retain:
Accountable owner:
Update date / change history:
~~~

Not every project needs every field. Small changes fit concisely inside a ticket. Complex or high-risk systems warrant tighter scope governance and change logs.

### 9.2. Short Scope Statement Example

**Objective:** verify website card-payment functionality on the release-candidate build.

**In scope:** total calculation per approved requirements; sending requests to sandbox payment gateway; handling approved, declined, timeout, and duplicate requests; updating transaction/order state; transaction-view authorization; testing on two supported browsers per the agreed compatibility matrix.

**Out of scope for this cycle:** peak-load performance testing and native mobile apps. Both have dedicated plans; functional cycle results must not be cited as passing either.

**Conditional:** confirmation emails run full integration if the staging email service is ready; if mocked, reports confirm only that the app emits send requests per the simulated contract.

**Pending:** end-of-day reconciliation rules await process-owner approval; no assumed expected results are created for this area.

**Limits:** sandbox outcomes do not prove the production payment gateway behaves identically. Production integration must follow approved verification procedures before release.

This statement prevents readers from misinterpreting "payments were tested" as "every aspect of every payment channel was verified."

## 10. Managing Scope When the Project Changes

Scope is not a write-once artifact frozen regardless of change. Revisit it whenever basis, architecture, risks, or environments shift.

### 10.1. Events That Can Shift Scope

- New requirements or updated acceptance criteria.
- Bug fixes touching shared components.
- Added/removed APIs or vendors.
- Library, platform, browser, or database upgrades.
- Changes to permission models, data models, or security policies.
- New risks uncovered from reviews, tests, production incidents, or user feedback.
- Shifts in schedule, staffing, environments, or risk appetite.

### 10.2. Change Impact Analysis

When a requirement changes, trace:

1. **Which basis changed?** Record ID, version, details, and confirmer.
2. **Which objects are affected?** Direct and dependent components.
3. **Which conditions/test cases need adding, editing, or retiring?**
4. **Which risks rose or fell?** Is regression testing needed?
5. **Do environments and data need updating?**
6. **Do scope, schedule, and ownership change?**
7. **What evidence must be captured to prove the change was tested?**

Example: the payment gateway adds a "Verifying" status. The team cannot just add one test case for the new status; they must check how it affects order-hold timeouts, notification emails, retry actions, transaction reports, and refund rules.

### 10.3. Transparent Scope Change Management

Never quietly drop items from the plan because time is running out. Document:

- What changed and why.
- Impact on objectives and coverage.
- Resulting or remaining risks.
- Approver / risk acceptor.
- Mitigation plan and retest schedule.

This matters especially when reporting to release decision-makers.

## 11. Common Mistakes When Defining Scope

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Writing only "test payment feature" | Everyone imagines a different scope | Specify flows, states, integrations, and conditions. |
| Relying solely on source code | Tests current behavior yet misses desired behavior | Combine requirements, contracts, acceptance criteria, and risks. |
| Marking everything unrun this cycle as out of scope | Hides blocked or undecided items | Use Pending and Conditional distinctly. |
| Excluding without rationale | Risks vanish from reporting | Record rationale, decision-maker, and residual risk. |
| Writing "test on multiple devices" | Impossible to tell which platforms ran | List exact devices, OSes, browsers, and versions. |
| Using mocks yet claiming real integration passed | Conclusions outrun evidence | State simulated components and verification limits. |
| Tracking only test case counts | Misses critical flows or risks | Trace from basis, conditions, and risks to evidence. |
| Failing to update scope when requirements change | Old tests no longer represent the new build | Assess impact and update under control. |
| Confusing scope with priority | In-scope items get skipped silently | Track scope status and priority separately. |
| Guessing expected results when requirements are vague | Tests validate wrong assumptions | Log questions, get decisions, update test basis. |

## 12. Practice Exercise: Scoping a Promo Code Feature

### Context

An online store adds promo-code entry at checkout. Approved requirements:

- Only one promo code applies per order.
- Valid codes discount 10% off merchandise total, capped at 100,000 VND.
- Codes apply only to products in eligible categories.
- Expired or invalid codes cannot be applied.
- When an order is confirmed, the system saves the used code and discount amount.

Suppose the current test cycle targets **website promo-code functionality**; the test environment includes the order service but lacks accounting-system integration. Other rules such as post-cancellation refunds are omitted from the requirements above.

### Tasks

1. Identify the test objects and test basis.
2. List at least five in-scope items.
3. Propose two out-of-scope items with sound rationale for this cycle.
4. Give one pending item and one conditional item.
5. Derive at least five test conditions, including boundaries.
6. Point out one residual risk if the team tests only the code-entry UI.
7. State what evidence to retain for coverage reporting.

### Suggested Solution

**1. Objects and basis**

- Objects: code-entry UI, validation/discount logic, total-calculation API, persisted code and discount records, order-confirmation flow.
- Basis: the five approved business rules in the prompt; related API contracts and designs if available. If no API contract exists yet, record that detailed schema basis is missing rather than guessing schemas.

**2. In scope**

- Valid code and eligible-category product.
- Invalid code and expired code.
- Maximum one code per order.
- 10% calculation and 100,000 VND cap.
- Rejecting discount on ineligible-category products.
- Persisting code and discount amount upon order confirmation.
- Recomputing payment total and ensuring displayed amount matches persisted order.

**3. Out of scope with rationale**

- Period-end accounting reconciliation in this cycle because the integrated accounting environment is unavailable; log as residual risk/scope gap with a dedicated verification plan.
- Native mobile app testing when this cycle targets website only; do not extrapolate web results to mobile.

Exclusions are valid only if the scope owner approves and risks are recorded.

**4. Pending and Conditional**

- **Pending:** refund rules when an order using a promo code is cancelled; requirements do not specify restoring limits or code reuse.
- **Conditional:** checking order data synced to accounting once the integration environment is provisioned; if stubbed, results verify stub behavior only.

**5. Test conditions**

- Valid code, eligible category, exact 10% discount.
- When 10% exceeds 100,000 VND, discount caps at 100,000 VND.
- Valid code with ineligible-category item does not apply discount.
- Expired code rejected.
- Non-existent code rejected with total unchanged.
- Entering a second code after one is applied obeys the single-code rule.
- After order confirmation, code and discount amount are stored accurately.

For expiration timestamps, clarify calculation rules and timezones if unspecified. Never fabricate boundary expected results when the basis is incomplete.

**6. Risk if testing UI only**

UI may display the right discount while the backend accepts a different code or saves the wrong amount. Users can tamper with requests, submit duplicates, or bypass UI validation. Verify server-side logic, stored records, APIs, and permissions.

**7. Evidence**

- Requirement/basis IDs and versions.
- Linked conditions and test cases.
- Inputs, code revision, and environment config.
- Expected/actual outcomes and Pass/Fail/Blocked/Not run per team conventions.
- Sanitized logs, API responses, screenshots, or data records.
- Out-of-scope, pending, conditional items, and residual risks.

The exercise has no single scope list for every store. What matters is justifying choices with basis, risks, and cycle goals.

## 13. Knowledge Check

**Question 1.** How does test scope differ from a list of test cases?

**Answer:** Scope defines boundaries, objectives, what is/isn't tested, and execution conditions. Test cases are concrete checks designed within that scope.

**Question 2.** An API is tested with a mock payment gateway. Can we conclude real provider integration works?

**Answer:** No. Results confirm only app behavior against the mock as configured. Real integration requires testing in an appropriate environment and conditions.

**Question 3.** Should an item lacking a business decision be marked out of scope or pending?

**Answer:** Usually pending, because no exclusion decision was made. Record the question, owner, and clarification deadline.

**Question 4.** Can a low-priority in-scope item be skipped without recording it?

**Answer:** No. If unexecuted, update its status and rationale, noting coverage impact and residual risk.

**Question 5.** When requirements change, why revisit scope and test cases?

**Answer:** Changes can affect objects, conditions, data, integrations, and risks. Old tests may no longer represent the behavior needing verification.

**Question 6.** Why shouldn't the test basis come solely from current source code?

**Answer:** Source code shows how the system is currently implemented, not whether that behavior matches approved needs or rules. Cross-check against requirements, contracts, acceptance criteria, and other authoritative bases.

## 14. Summary

Defining scope is foundational to purposeful, defensible testing:

- **Test object** states which system, component, or work product is being evaluated.
- **Test basis** states which sources define conditions and expected results.
- **Test scope** defines what content, dimensions, depth, and conditions will be checked.
- Distinguish **in scope, out of scope, pending, and conditional** so unexecuted or undecided work is never hidden.
- Review features, quality attributes, levels, platforms, data, roles, and integrations to avoid overly narrow scope.
- Prioritize by risk; every exclusion needs rationale, an owner, and documented residual risk.
- When basis or product changes, evaluate impact and update scope, conditions, test cases, and evidence.

Claiming "tested" is meaningful only when readers know **what was tested, against what basis, under what conditions, and what remains unverified**. That foundation lets test case design, data/environment prep, test method selection, and risk-based coverage deliver trustworthy results.

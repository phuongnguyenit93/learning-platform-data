# Distinguishing Technical Verification and User Need Validation

In the `VALIDATION_TESTING_STRATEGY` testing strategy, two questions must be answered throughout development: **are we building the product right according to what was specified**, and **does the product actually solve the right user need**. The first question belongs to *verification*; the second question belongs to *validation*.

The two activities are closely related, often share evidence, and can run in parallel. Even so, they evaluate different aspects. A product can pass all tests against its specification and still not be useful in real-world work. Conversely, an idea may be praised by users while its implementation remains buggy, unstable, or fails technical requirements. A good testing strategy needs evidence for both questions.

## 1. Two Core Concepts

### Verification — Checking Whether the Product Matches Specifications

Verification evaluates work artifacts during development to determine whether they conform to agreed requirements, designs, interface contracts, standards, and rules.

Core question:

> Are we building the product right according to the defined requirements and design?

The object being verified is not just running software. Requirements documents, data models, architecture, UI designs, source code, deployment configurations, APIs, and test suites themselves can all be verified. For example:

- Reviewing documents to catch contradictory requirements, missing boundary conditions, or untestable statements.
- Checking whether an API design matches the published contract.
- Running unit tests to confirm a fee-calculation function handles specified cases accurately.
- Running integration tests to confirm two services exchange data according to schema and error rules.
- Using static analysis to detect type errors, dangerous paths, or code rule violations.
- Inspecting security configurations, access permissions, and deployment parameters against an approved baseline.

Verification can use static techniques like reviews, inspections, and static analysis, or dynamic techniques like running tests. Therefore, verification should not be equated solely with “testing by executing the program.”

### Validation — Confirming the Product Fits Needs and Intended Use

Validation evaluates the product or solution within its intended usage context to determine whether it solves the right problem for users and stakeholders.

Core question:

> Are we building the right product that users need, and can they use it effectively in real-world conditions?

Validation examines purpose, workflows, environment, users, and desired outcomes. For example:

- Talking with users to test assumptions about the problem to solve before locking requirements.
- Having users perform tasks on a prototype to learn whether the interaction flow is understandable.
- Conducting acceptance testing with scenarios close to actual work.
- Running a pilot or beta in a representative environment to observe issues arising during use.
- Measuring task completion rate, handling time, drop-off rate, support requests, or post-deployment business outcomes.

Validation is not merely asking users “do you like the product.” Usage goals must be defined upfront and appropriate evidence gathered—such as whether users complete tasks accurately, safely, and within an acceptable time.

## 2. Comparing Verification and Validation

| Aspect | Verification | Validation |
|---|---|---|
| Focus | Conformance to defined requirements, designs, and standards | Fitness for user needs, purpose, and usage context |
| Question | Is the product built right according to spec? | Do the spec and product solve the right problem? |
| Criteria | Technical requirements, rules, contracts, standards, documented acceptance criteria | User goals, real workflows, business outcomes, suitability, and usability |
| Typical participants | Engineers, testers, architects, reviewers, security or operations specialists | Representative users, customers, product owners, domain experts, operations, and stakeholders |
| Timing | From requirements and design formation through deployment | Can start from need discovery, through prototypes, trial builds, and post-release |
| Methods | Review, inspection, static analysis, unit/integration/system testing, contract checks | Interviews, task observation, prototype testing, UAT, pilot, beta, field trials, outcome measurement |
| Evidence | Review records, analysis reports, test results, logs, traceability coverage | Task results, contextual feedback, usage data, business metrics, stakeholder sign-off |
| On failure | Deviation from specified rules or design | Product does not meet real needs, assumptions, or actual usage conditions |

The rows in the table describe typical focuses, not absolute boundaries. For instance, an acceptance test can simultaneously verify criteria written in requirements (verification) and evaluate whether the workflow works in real tasks (validation). Classify by **the objective and the question the evidence answers**, not solely by test type name or who runs it.

## 3. Do Not Confuse with Other Concept Pairs

### Not Simply “Static” vs. “Dynamic”

Document reviews or static analysis often provide verification evidence, yet validation can also begin before software is complete. A prototype, workflow sketch, or interactive mockup can help users confirm early that the solution direction fits.

Conversely, executing the program does not automatically turn an activity into validation. A test running in a test environment that only compares computed outputs against a specification is still primarily verification.

### Not Just “Internal” vs. “External”

Engineers can participate in validation when they observe users and test workflow assumptions. Users or business experts can also participate in verification when reviewing acceptance criteria together. Participating roles can overlap; the evaluation purpose is what distinguishes them.

### Not Two Separate Sequential Phases

Verification and validation occur iteratively throughout the product lifecycle. A new requirement must be validated against real needs, then verified for clarity and feasibility. When an implementation exists, the team continues verifying behavior against requirements and validating the experience in usage scenarios. Validation feedback can alter requirements, triggering a new verification cycle.

## 4. End-to-End Example: Online Store Checkout Process

Suppose a team builds a checkout feature for an online store. Buyers need to place orders quickly, understand the amount to pay, and receive reliable order confirmation.

### Starting from Needs and Requirements

A buyer's need might be expressed as: “I want to know the total amount and estimated delivery date before confirming my purchase, so I can decide whether to place the order.” This is a usage need description. The team needs to consult buyers and operations to confirm which details must be displayed, when they must appear, and what exceptions may occur.

From clarified needs, the team can write specific requirements:

- Total amount must reflect item prices, discounts, shipping fees, and taxes according to applicable rules.
- The confirmation page must display the cost breakdown before the buyer submits the order.
- The system creates only one order for one confirmed payment request, even if the browser resends the request.
- If the payment gateway does not respond, the UI must display a clear status and allow the buyer to recheck without creating a duplicate order.

### Verification Evidence

The team designs checks to prove the implementation satisfies those requirements:

1. Unit tests for the total calculation formula: no discount, with discount, free shipping, zero tax, and rounding cases.
2. Boundary tests for quantities, maximum discount value, orders reaching the free-shipping threshold, and invalid values.
3. Integration tests to confirm price, inventory, shipping, and payment data are exchanged according to contract.
4. Repeatedly sending the same payment request to confirm the idempotency mechanism creates no duplicate orders.
5. Simulating payment gateway timeouts or errors to check states and messages against the spec.
6. Comparing displayed content against approved rules, including fee items and when they appear.

If an order has an incorrect total because the tax function used the wrong tax rate, that is a verification defect: the implementation failed to follow defined rules.

### Validation Evidence

The team invites representative buyers to execute scenarios close to real life:

1. Add multiple items to the cart and apply a promo code.
2. Select different shipping addresses to view fees and estimated delivery times.
3. Review the total amount, discount explanation, and decide whether to place the order.
4. Handle a situation where payment is slow or its completion status is unclear.

The team observes whether buyers find needed information, understand the total amount, complete the task, and know how to respond when a transaction hits an issue. Observation can be combined with metrics like checkout completion rate, final-step cart abandonment rate, support contact frequency, and rate of orders needing manual handling.

Suppose all calculations are accurate and every test passes, yet shipping fees only appear after the buyer enters payment details. Buyers are often surprised and abandon their carts. The product may pass verification under the current spec, but validation shows the experience fails the need for cost transparency. The team must revisit requirements and flow design, then add verification for the changes.

This example shows a validation result can reveal that initial requirements were wrong or incomplete. Fixing source code does not always solve the problem; sometimes the team's understanding of the need must be fixed.

## 5. Combining Both Activities in a Testing Strategy

A testing strategy should establish a chain of links from needs to requirements, from requirements to verification checks, and from usage goals to validation scenarios.

### Step 1: Understand the Problem and Usage Context

Identify who will use the product, what job they are trying to finish, what the usage environment looks like, what causes friction, and what outcome counts as success. Separate what users actually need from the solution the team is assuming.

### Step 2: Clarify Requirements and Success Criteria

Turn needs into requirements that can be discussed and checked. Each requirement should have scope, conditions, relevant data, expected behavior, and exceptions. Simultaneously define usage outcomes to achieve, such as task completion rate, accuracy, handling time, or accessibility.

### Step 3: Establish Bidirectional Traceability

For each key requirement, specify expected verification evidence. For each key usage goal, define validation scenarios and how to collect evidence. Bidirectional traceability helps expose untested requirements, tests unlinked to needs, or unevaluated business goals.

| Need / Goal | Verifiable Requirement | Verification Evidence | Validation Evidence |
|---|---|---|---|
| Buyers know total cost before ordering | Display price, discount, shipping fee, and tax before confirmation | Data and calculation rule tests; inspect display content and timing | Observe buyers finding and explaining total amount in ordering scenario |
| No duplicate orders on request retry | Same idempotency key creates only one order | Retry tests, inspect database records and transaction logs | Test flaky network scenario to confirm buyers understand status and can proceed |
| Buyers complete payment smoothly | Checkout flow supports published methods and handles errors per spec | Integration tests per method, timeouts, and error states | Measure completion rate, interaction time, and observe drop-off points |

### Step 4: Choose Methods by Risk

Not every feature needs the same depth of checking. Prioritize flows with high impact on users, data, safety, money, compliance, or operations. For technical risks, strengthen reviews, static analysis, automated testing, and integration testing. For need or experience risks, strengthen interviews, prototypes, task testing, and pilots.

For instance, a tax formula change requires thorough verification of correctness and boundary cases. A change to checkout step order needs early user validation, because the spec may be technically valid while making the workflow hard to complete.

### Step 5: Gather Evidence Early and Iteratively

Do not wait until the end of the project to ask users. Assumptions can be validated via interviews or prototypes before implementation; requirements and designs verified via reviews; code verified via tests; and runnable builds validated in representative environments. Once released, continue tracking usage data and feedback to detect emerging needs or unintended impacts.

### Step 6: Classify Findings and Address Root Causes Properly

When issues arise, identify what the evidence points to:

- If actual results differ from agreed requirements, investigate implementation, data, configuration, or environment defects—this is usually a verification issue.
- If the product follows requirements yet users still cannot complete their task, revisit assumptions, requirements, workflows, and context—this is usually a validation issue.
- If requirements are ambiguous or contradictory, clarify and reconfirm requirements before concluding whether the product is right or wrong.

One finding can belong to both categories. For example, users cannot complete a task because requirements omitted a valid address format; this reveals both a gap in requirements and unsuitable product behavior.

### Step 7: Make Release Decisions Based on Both Evidence Types

Release criteria must state which requirements must be verified, which usage scenarios must be validated, what residual risks exist, and who has authority to accept risks. A “100% test pass” report only indicates executed tests matched expected outcomes; it does not prove tests cover the right needs or that the product fits users.

## 6. Choosing the Right Evidence Type for Each Question

Several examples below help distinguish checking objectives:

| Scenario | Verification | Validation |
|---|---|---|
| Response speed | Measure and confirm API meets documented latency threshold under defined load | Observe whether latency disrupts user work under real-world conditions |
| Accessibility | Check compliance with selected accessibility criteria, semantic structure, and keyboard navigation | Have users with diverse accessibility needs perform tasks and record real barriers |
| Authorization | Test roles, permissions, and unauthorized access cases against permission matrix | Confirm staff can finish required work without being blocked by permission workflows |
| Business reports | Compare formulas, filters, and output data against metric definitions | Confirm reports help managers answer questions and make needed decisions |
| Mobile app | Test features across supported OS versions and devices | Trial while moving, on weak networks, and using one-handed operation to confirm fitness for usage context |

Technical metrics such as code coverage, number of passing tests, or defects found have value for verification, yet by themselves do not prove validation. Similarly, positive feedback from a few users does not replace verifying system accuracy, safety, and reliability.

## 7. Common Mistakes

**Testing only against written requirements.** If requirements are wrong, incomplete, or fail to reflect true needs, the team may verify that an unsuitable product was built very accurately. Confirm requirements with domain-knowledgeable people and representative users.

**Treating UAT as the sole evidence for validation.** UAT often occurs near handover and can be constrained by pre-written scripts. Early interviews, observations, prototypes, and pilots uncover faulty assumptions before change costs escalate.

**Treating passing tests as product readiness.** Tests only prove behavior within tested scope and conditions. Also review requirement coverage, data quality, untested risks, and usage outcomes.

**Only asking users if they are satisfied.** Answers can be skewed by expectations or test-session context. Combine verbal feedback with task observation, real errors, and outcome metrics.

**Leaving validation until project end.** When users discover an unsuitable workflow after the system is built, changes can be costly. Test key assumptions early with prototypes and concrete examples.

**Failing to distinguish implementation bugs from wrong requirements.** If the team only patches code while the problem lies in misunderstanding needs, similar issues will recur across features. When investigating, always ask both “did we match the spec?” and “does the spec match the need?”.

## 8. Project Application Checklist

Before starting implementation:

- [ ] Users, the jobs they need to accomplish, and usage context are identified.
- [ ] Key needs have been discussed and confirmed with relevant stakeholders.
- [ ] Requirements have clear scope, conditions, exceptions, and acceptance criteria.
- [ ] Usage goals have ways to observe or measure outcomes.

During development:

- [ ] Every key requirement has a verification method and expected evidence.
- [ ] Every key usage goal has suitable validation scenarios.
- [ ] Reviews and checks are performed early on requirements, designs, code, and configs.
- [ ] Representative users are involved when checking prototypes or business flows.
- [ ] Findings are categorized into implementation deviations, requirement gaps, or need-fit issues.

Before and after release:

- [ ] Evidence exists for mandatory verification criteria and critical validation scenarios.
- [ ] Untested risks and evidence limitations are documented.
- [ ] Authorized decision-makers have reviewed and accepted residual risks.
- [ ] A plan exists to monitor feedback, usage metrics, and operational issues post-release.

## 9. Self-Check of Understanding

**Scenario 1:** The spec requires the login screen to lock an account after five wrong attempts. Automated tests confirm the account locks right on the fifth attempt. This is verification because the team is checking behavior against a specified rule. If the team later observes legitimate users frequently locked out because keyboards autofill an old password and users do not know how to recover, that is validation evidence showing the recovery experience is unsuitable.

**Scenario 2:** Users request a “monthly revenue” report. The team implements the exact formula documented, yet managers actually need to distinguish recognized revenue from collected cash. Passing tests on the current formula provide verification evidence; business discussions showing the metric definition is wrong are a validation finding. The team must agree on metric meaning before fixing the report.

**Scenario 3:** An API meets a 200 ms threshold in a defined load test. This is verification for a performance requirement. If the app still feels sluggish because the UI waits on multiple sequential API calls before letting users interact, overall experience needs further evaluation; that is a validation question.

When encountering a new testing activity, ask yourself: **is this evidence proving the product conforms to defined rules, or proving the solution fits usage needs?** If the answer is unclear, clarify the objective and evaluation criteria before selecting methods.

## Conclusion

Verification controls product correctness against requirements and design. Validation controls whether the product solves the right problem in its usage context. Both activities complement each other: validation helps the team define the right thing to build; verification helps the team build that thing accurately and reliably. A complete testing strategy plans, collects evidence, and makes decisions based on both.

# Relationship Between User Needs, Technical Requirements, and Test Evidence

## Learning Objectives

After this lesson, learners can:

- Distinguish user needs, technical requirements, acceptance criteria, test cases, and test evidence.
- Explain how to connect an initial need to verifiable requirements and corresponding test results.
- Build a simple traceability matrix to spot untested requirements or ungrounded tests.
- Evaluate whether existing evidence is reliable enough to support an acceptance decision.

## 1. Why Connect These Three Elements?

A product can run exactly as the development team programmed it and still fail to solve the user's problem. Conversely, a seemingly useful feature cannot be put into use if the team cannot prove it meets committed technical and quality conditions.

Within the scope of **VALIDATION_TESTING_STRATEGY**, the testing strategy must establish a verifiable link among:

1. **User needs**: the problem, goal, or outcome the user needs to achieve. This is the reason the product or feature exists.
2. **Technical requirements**: the behaviors, rules, limits, or quality attributes the system must satisfy to address that need. This is what the development team needs to build.
3. **Test evidence**: data obtained when checking a system version under defined conditions, showing whether the requirement is satisfied. This is the basis for evaluating results.

If a link in this chain is missing, quality decisions become weak. Without needs as a basis, the team may test things that create no value. Without clear requirements, each person may interpret success criteria differently. Without evidence, concluding “tested and passed” is merely an assertion that is hard to verify.

### Distinguishing Validation and Verification

These two activities complement each other:

- **Verification** asks: *Does the system meet the specified requirements?* For example: when a user submits a form with a valid shipping address, does the API create an order according to the defined rules?
- **Validation** asks: *Does the built product truly satisfy the user's needs and usage context?* For example: does the checkout process help buyers complete their purchase clearly and fit how they actually work?

A good verification result does not automatically prove validation succeeded. A team can accurately implement a requirement that was poorly written or did not reflect the real need. Therefore, the testing strategy must preserve the traceability path from needs to usage outcomes while verifying the correctness of each technical requirement.

## 2. The Traceability Chain from Needs to Evidence

This relationship is often organized into a chain that can be traversed in both directions:

```mermaid
flowchart TD
    A[User needs] --> B[Expected outcomes and usage context]
    B --> C[Technical requirements]
    C --> D[Acceptance criteria]
    D --> E[Test cases and test data]
    E --> F[Execution on a specific version]
    F --> G[Evidence and results]
    G --> H[Acceptance or defect handling decision]
    H -->|Feedback, changes, or gaps| A
```

Going from left to right helps the team design purposeful tests: each test case must answer a specific question about a requirement, and each requirement must have a reason to exist rooted in a known need or constraint. Going backward from right to left helps reviewers answer: which decision does this evidence support, which requirement does it check, and whom does that requirement serve?

The components in the chain are not interchangeable:

| Component | Question to Answer | Example |
|---|---|---|
| Need | What does the user need to achieve and why? | Buyers need to place orders without re-entering cart information. |
| Technical requirement | What must the system do under what conditions? | When a valid order is submitted, the system creates an order linked to the current cart. |
| Acceptance criterion | What observable condition confirms the requirement is met? | Success response contains the order ID; cart transitions to the ordered state. |
| Test case | What conditions will we set up and what actions will we execute? | Submit an order request with an active cart and a valid address. |
| Evidence | What is recorded after the run? | Version ID, input data, API response, order record, and comparison results. |

## 3. Translating Needs into Verifiable Requirements

Needs are often expressed in user-oriented language: “fast checkout,” “easy to use,” “secure,” or “no data loss.” These statements are useful for describing intent but not specific enough to design tests. The team needs to clarify the user, context, expected outcome, and observable conditions.

For example, the need “buyers do not have to re-enter their cart when ordering” can be analyzed as follows:

- **User**: a buyer who has added products to their cart.
- **Context**: the buyer submits an order confirmation request and the system processes it successfully.
- **Expected outcome**: the order is created from the exact products and quantities confirmed; the buyer receives an order ID.
- **Constraints to clarify**: can the cart change while submitting the request, how are duplicate submissions handled, and what happens if payment fails.

From there, the team can write small, independent, verifiable requirements. For instance:

- `REQ-CHECKOUT-01`: Upon receiving an order request with a valid cart and valid shipping data, the system creates an order from the exact items and quantities in the cart at confirmation time.
- `REQ-CHECKOUT-02`: Each order request with the same idempotency identifier may record at most one order.
- `REQ-CHECKOUT-03`: When shipping data is invalid, the system rejects order creation and returns an identifiable error message.

These are illustrative requirements; an actual project needs agreement on business rules, requirement identifiers, and measurement thresholds with stakeholders.

A good requirement typically has these characteristics:

- **Unambiguous**: readers understand the same behavior or rule, without guessing words like “fast,” “good,” or “friendly.”
- **Atomic and scoped**: focuses on one primary behavior or attribute; important conditions and exceptions are explicitly stated.
- **Verifiable**: input data, conditions, expected outcomes, or measurement methods can be identified.
- **Traceable**: has an ID or link to related needs, design decisions, and acceptance criteria.
- **Consistent**: does not contradict other requirements, business rules, or system limits.

If a requirement cannot yet be turned into a test question with observable outcomes, the team should clarify the requirement before treating it as a completion criterion.

## 4. Turning Requirements into Criteria and Test Cases

Requirements describe what the system must do; acceptance criteria express the concrete conditions to determine the requirement is met. Test cases then describe how to set up conditions, actions to execute, and results to observe.

For `REQ-CHECKOUT-01`, an acceptance criterion can be written in Given–When–Then format:

```gherkin
Given the buyer has an active cart containing product A with quantity 2
And the buyer provides a valid shipping address
When the buyer confirms the order
Then the system creates an order
And the order contains product A with quantity 2
And the response contains the ID of the newly created order
```

This criterion clarifies preconditions, action, and result. The team can design multiple test cases to check different aspects:

| Test Type | Data or Scenario | Result to Check |
|---|---|---|
| Happy path | Valid cart, valid address | Order created with exact products and quantities. |
| Invalid data | Missing required address field | System rejects and returns error; no order created. |
| Boundary and state | Cart expires before confirmation | System handles according to agreed expiration rules. |
| Duplicate submission | Resend same request with same idempotency key | No duplicate order generated. |
| Integration | Order service interacts with payment service | Order state and payment outcome follow business rules. |

Do not test only the happy path. User needs can be severely impacted by bad data, repeated actions, intermediate states, dependency failures, or high load conditions. Test scope should reflect both risks and real-world usage patterns.

Non-functional requirements also need measurable criteria. For example, “the confirmation page must respond quickly” must be translated into time thresholds, load conditions, measurement environment, and agreed calculation methods. “Data must be secure” must be broken down into specific requirements such as access control, data protection, session handling, and appropriate security checks. Do not invent thresholds inside a test case if those thresholds have not been confirmed as requirements.

## 5. What Is Test Evidence?

Test evidence is reviewable information confirming that a testing activity took place and showing how the system responded under specific conditions. Evidence may include:

- Automated run results, test reports, and process exit codes.
- API requests and responses, events, logs, or relevant data records.
- Screenshots or videos recording UI behavior.
- Performance, load, latency, or resource usage measurements.
- Security analysis, accessibility, or compatibility check reports.
- Acceptance test records, representative user sign-offs, or business-scenario evaluation results.

A written test case is not evidence that the test was run. A run marked “Pass” is also insufficient for others to evaluate if they do not know which build it ran on, in which environment, with what data, and against which criteria.

For evidence to be usable, execution records should capture at minimum:

1. **Identifiers**: related requirement ID, criterion ID, and test case ID.
2. **Version**: commit, build, or application version tested.
3. **Run conditions**: environment, critical configurations, device, or browser if applicable.
4. **Data and actions**: input data, execution steps, and required initial state.
5. **Results**: expected result, actual result, and status of Pass, Fail, Blocked, or Inconclusive.
6. **Supporting artifacts**: logs, reports, screenshots, transaction IDs, or links to discovered defects.
7. **Timestamp and executor**: sufficient to establish context and support investigation when needed.

Detail level should be commensurate with risk. A simple unit test can be evidenced by a run report and CI logs; a critical payment or data-mutation flow often needs transaction IDs, state reconciliation, and logs from involved services. A standalone screenshot usually cannot prove server-side data state or end-to-end flow correctness.

### Interpreting Result Statuses

- **Pass**: actual result satisfies defined criteria under recorded run conditions.
- **Fail**: actual result does not satisfy criteria; save evidence and link to the corresponding defect or issue.
- **Blocked**: unable to execute or complete testing because dependencies, environment, data, or permissions are not ready.
- **Inconclusive**: checking took place, but collected data is insufficient to conclude, such as unstable results or invalid measurements.

Do not count Blocked or Inconclusive as Pass. If a test fails due to environment issues, record the root cause and plan a rerun under proper conditions; if the defect belongs to the product, track remediation and retest after fixing.

## 6. Traceability Matrix Helps Evaluate Coverage

A traceability matrix links needs, requirements, criteria, test cases, and evidence. A condensed example:

| Need | Requirement | Criterion | Test Case | Evidence to Retain |
|---|---|---|---|---|
| `NEED-07`: no need to re-enter cart | `REQ-CHECKOUT-01`: create order from valid cart | `AC-01`: order contains exact products and quantities | `TC-01`: place order with valid cart | API response, order ID, order record, reconciliation result |
| `NEED-07` | `REQ-CHECKOUT-02`: no duplicate orders on retry | `AC-02`: same idempotency key creates at most one order | `TC-02`: send the same request twice | Both responses, order ID, count of created records, processing logs |
| `NEED-07` | `REQ-CHECKOUT-03`: reject invalid shipping data | `AC-03`: return error and create no order | `TC-03`: omit required field | Error response and confirmation that no new order exists |

This matrix supports two checking directions:

- **Forward traceability**: from each need or requirement, find the corresponding criteria, test cases, and evidence. If links are missing, there may be untested requirements or unverified results.
- **Backward traceability**: from a test case or evidence, identify which requirement and need it demonstrates. If no reasonable link exists, the test may be redundant, duplicated, or lacking a clear purpose.

Coverage should not be measured solely by the number of test cases run. A requirement may have many test cases yet still miss high-risk conditions; a passing test also does not prove a requirement if criteria are wrong or evidence is not tied to the target release version. Requirement coverage, scenario coverage, execution results, and evidence quality must be considered together.

## 7. Using Risk to Decide Testing Depth and Evidence

Not every requirement needs the same level of testing. Teams should prioritize based on the impact if a defect occurs and the likelihood of that defect appearing. Flows affecting money, personal data, access control, data integrity, or core operations generally require deeper testing and more traceable evidence.

For example, with the ordering feature:

- Incorrect product quantity can cause financial loss or loss of trust, so input data, stored data, and displayed output must all be checked.
- Duplicate requests can create duplicate orders, so concurrent or repeated submissions and storage state must be verified.
- An incorrect UI message may be less severe than a wrong order record, yet still needs checking because it can cause users to retry actions or misunderstand status.

A strategy can combine multiple test levels:

| Test Level | Focus | Role in Traceability Chain |
|---|---|---|
| Unit | Individual rules or functions | Checks small technical conditions, giving fast feedback when logic is wrong. |
| Integration | Communication between components or services | Confirms data and state are passed accurately across integration boundaries. |
| System / End-to-end | System behavior across a complete flow | Checks multiple requirements working together in a context close to real use. |
| Acceptance | Business outcome from user or accepting party perspective | Confirms product meets agreed acceptance criteria and needs. |
| Operational monitoring | Post-deployment behavior | Tracks real-world assumptions, detecting issues outside test environment scope. |

These levels complement one another. Unit testing can prove a calculation rule, but is insufficient to prove the entire checkout process. End-to-end testing checks the overall flow, but does not necessarily pinpoint the failing component quickly. Post-deployment monitoring provides signals from the real environment, but does not replace pre-release testing.

## 8. End-to-End Example: Order Confirmation

Suppose a team receives the need: “I want to confirm my order without creating two orders if the network is slow and I click the button multiple times.” The team can proceed in the following sequence:

1. **Clarify the need**: the buyer needs to know the order was recorded and not suffer consequences from duplicate submissions.
2. **Specify requirements**: each confirmation has an idempotency key; retries with the same key within the defined processing window must return the same order result or corresponding status without creating a new order.
3. **Define criteria**: sending the same key twice records only one order; the response allows the buyer to identify the created order ID.
4. **Design test cases**: submit once; retry sequentially; submit concurrently; simulate connection loss after server records the order and then retry; test using a different key.
5. **Execute and store evidence**: record build, configuration, cart data, idempotency key, send timestamps, each response, order ID, and record count in the system.
6. **Evaluate**: if only one order exists and responses align with criteria, the result supports concluding the requirement is met within tested conditions. If two orders are created, save both traces and file a defect linked to the requirement.

This example shows one need can generate multiple requirements and test cases. Evidence must be sufficient to distinguish “the user clicked twice,” “the client sent two requests,” and “the system recorded two orders.” Saving only a final UI screenshot may prevent the team from determining what actually happened.

## 9. Common Pitfalls

- **Tests detached from needs**: the team has many passing results but cannot explain what user value they prove. Add links and review the purpose of each requirement.
- **Writing tests from ambiguous requirements**: test authors guess expected results. Agree on conditions, rules, and thresholds with the business owner before locking criteria.
- **Equating test cases with evidence**: a document describing how to test does not prove the test ran. Store execution results tied to a specific version.
- **Evidence lacking context**: logs or images without build, timestamp, data, or environment prevent others from reproducing. Add minimum identifying metadata.
- **Measuring only the count of passing tests**: high numbers can mask important untested requirements. Inspect the traceability matrix, risk scenarios, and inconclusive results.
- **Reusing old evidence for a new build**: results from a prior version do not automatically prove the current version. Reassess impact scope and rerun appropriate tests.
- **Ignoring user feedback**: a system can pass technical requirements while the workflow remains hard to use. Feed validation results and real feedback back into clarifying needs.

## 10. Process for Applying This in a Testing Cycle

Before starting, the team can follow this sequence:

1. **Confirm needs and scope**: who has the problem, in what context, what outcome is meaningful, and what is out of scope.
2. **Review requirements**: each requirement has an ID, conditions, expected outcome, and verification method; unclear points are raised for clarification.
3. **Define acceptance criteria**: criteria must be observable or measurable and agreed upon by responsible owners.
4. **Design risk-based tests**: include happy paths, invalid data, boundary values, states, integrations, and relevant non-functional attributes.
5. **Prepare environment and data**: specify version, configuration, data, permissions, and prerequisites so results are meaningful.
6. **Execute and store evidence**: record actual results, status, supporting traces, and links to requirements, test cases, or defects.
7. **Evaluate coverage and exceptions**: review requirements without tests, unrun tests, Blocked/Fail/Inconclusive results, and residual risks.
8. **Decide and feed back**: decide to accept, fix defects, retest, or accept risk per authority; update requirements when evidence or user feedback shows initial assumptions were wrong.

Before a release decision, reviewers must be able to trace a critical requirement to its criteria, test cases, execution run, and corresponding evidence. When defects are found, the traceability path must also help identify which needs are affected and which regression tests are needed after fixing.

## 11. Self-Check

Review these questions when creating or evaluating a testing strategy:

- Does every critical need have at least one concrete technical requirement realizing it?
- Does every requirement have clear and verifiable acceptance criteria?
- Does every criterion have suitable test cases, including necessary error or boundary conditions?
- Does every test result have evidence tied to the right version, environment, and data?
- Can you trace backward from evidence to the requirement and need it supports?
- Have high-risk requirements been tested deeply enough, and are residual risks documented?
- Has user feedback or operational data changed understanding of the initial need?

## Conclusion

User needs define why a feature must be built; technical requirements translate needs into what the system must satisfy; test evidence shows how the system responded under recorded conditions. A testing strategy is effective when all three elements are linked bidirectionally, traceable, and clear enough to support decisions. When that holds, the team not only knows whether a test passed or failed, but also understands what that result means for users and product quality.

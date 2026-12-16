# Roadmap from Requirements to a Purposeful Test Suite with Coverage Evidence

Test design is the process of transforming product information into executable and evaluable checks. Good output is more than a list of actions. Each test case needs to answer four questions: **which requirement or risk is being tested, which data and conditions are used, what the right result must be, and what evidence shows the check was performed?**

Within test design scope, the objective is to create a purposeful test suite: covering critical rules, targeting error-prone spots, avoiding duplicate tests, and preserving traceability from requirements to results. This article presents a roadmap applicable to manual, API, UI, and automated testing.

## 1. Starting from the Test Basis

Before writing test cases, identify the **test basis**: the information used to derive what needs to be tested. Depending on the project, this basis can include:

- Functional requirements, non-functional requirements, and acceptance criteria.
- Business rules, pricing tables, policies, API contracts, and data models.
- Business flows, state diagrams, UI designs, and related architecture.
- Standards, regulations, security requirements, or compatibility requirements.
- Past defects, user feedback, operational data, and recently changed areas.

Not all sources carry the same reliability. When two documents contradict each other, record which source takes precedence or ask the business owner to confirm. Test designers must not turn an assumption into a product rule on their own.

### Turning Requirements into Testable Conditions

A requirement useful for test design must clearly state actors, conditions, behaviors, and observable outcomes. Example:

> When a customer places their first valid order with merchandise value of 300,000 VND or more and an active discount code, the system applies a 10% discount before calculating shipping fees.

From this requirement, questions needing clarification can be identified:

- Is merchandise value calculated before or after deducting other promotions?
- Does the 300,000 VND threshold include exactly 300,000 VND?
- Is the discount code restricted by customer, product, or region?
- If the code is expired and the order misses the threshold, which message takes priority?
- By which rule is the discount result rounded?

Unanswered questions represent ambiguities in the test basis. Record them as items needing confirmation, along with the owner and test impact. If design must proceed before getting answers, flag assumptions clearly so they are not mistaken for approved behavior.

### Splitting Requirements into Test Conditions

One requirement can contain multiple rules. Split it into small enough independent conditions that can be designed and evaluated, such as:

| Condition ID | What Needs to Be Verified | Observable Outcome |
|---|---|---|
| CPN-01 | Discount code is active | Code is accepted or rejected |
| CPN-02 | Order meets minimum value | Threshold condition applied accurately |
| CPN-03 | Customer belongs to eligible group | Eligibility determined accurately |
| CPN-04 | Discount amount calculated accurately | Discount and total amounts are exact |
| CPN-05 | Result presented consistently | UI, API, and invoice reflect the same result |

A *test condition* describes what needs to be verified. It is not necessarily a complete test case yet. One condition may need multiple test cases to cover different data partitions, boundaries, or rule combinations.

## 2. Maintaining Traceability from Requirements to Evidence

*Traceability* is the ability to follow relationships among requirements, test conditions, test cases, test runs, and evidence. A basic traceability chain can be depicted as:

```text
Requirements / Business Rules
          ↓
Test Conditions and Risks
          ↓
Design Techniques and Coverage Criteria
          ↓
Test Case + Data + Expected Result
          ↓
Test Run + Evidence + Defect (if any)
```

Traceability needs to work in both directions. From a requirement, the team can see which test cases verify it. From a test case, the team can explain why it exists and what is impacted if the related rule changes.

A minimal traceability table can contain:

| Field | Purpose |
|---|---|
| Requirement ID | Identifier of the source requirement or rule |
| Condition ID | Identifier of the test condition |
| Risk ID | Risk the check helps detect |
| Test case ID | Unique identifier of the test case |
| Technique | Design technique used |
| Data / environment | Required data and environment |
| Run / result | Run instance, status, and execution time |
| Evidence | Logs, screenshots, API responses, data queries, or defect links |

You do not need a custom tool for every project. Spreadsheets, test management tools, issue trackers, or repository links all work if IDs are stable, maintainable, and traceable by others.

Traceability does not mean a one-to-one ratio of one test case per requirement. One requirement can link to multiple test cases; an integration test case can also verify multiple requirements. When one test case serves multiple requirements, specify which part of the result serves as evidence for each requirement to avoid overclaiming coverage.

## 3. Choosing Coverage Criteria Before Choosing Test Count

*Coverage* is meaningful only when stating **what is being measured**. Common criteria include:

- **Requirement coverage:** every testable requirement links to at least one appropriate test case.
- **Rule or decision coverage:** key branches and condition combinations in business rules have been tested.
- **Equivalence partition and boundary value coverage:** representative data for behavior groups and boundaries has been selected.
- **State and transition coverage:** states, valid transitions, and forbidden transitions have been examined.
- **Risk coverage:** high-impact risks have commensurate checks and evidence.

Do not use test case count as the sole proxy for quality. A hundred test cases exercising the same path can still miss a key billing rule. Conversely, a small test suite can hold high value if it accurately covers critical conditions, boundaries, and risks.

Pick coverage criteria according to requirement type. Pricing rules typically suit equivalence partitioning, boundary values, and decision tables. Lifecycle workflows suit state transition testing. Systems with severe failure impact need risk-based test selection as well.

## 4. Applying Test Design Techniques

The techniques below complement one another. No single technique guarantees full coverage of all behaviors.

### 4.1. Equivalence Partitioning

*Equivalence partitioning* divides an input domain into groups where values in the same group are expected to exhibit similar behavior. Pick one or a few representatives from each group rather than trying every value.

For example, the discount rule allows application only when merchandise value is at least 300,000 VND. For the order value condition alone, partitions can be defined as:

| Partition | Value Range | Characteristic | Representative Value |
|---|---:|---|---:|
| EP-01 | Less than 0 | Invalid data if system disallows negative amounts | -1 |
| EP-02 | From 0 to 299,999 | Valid data yet misses promotional threshold | 150,000 |
| EP-03 | 300,000 or more | Valid data and meets promotional threshold | 450,000 |

These are partitions for one input condition. Code status, customer type, and eligible products must be partitioned separately if they affect the outcome.

When defining partitions, check whether all values inside a partition truly follow the same rule. If one group mixes discounted products and excluded products, that group is not homogeneous and must be split by the product condition.

### 4.2. Boundary Value Analysis

Defects tend to cluster around boundaries because comparison operators can be wrong (`<` instead of `<=`), rounding can drift, or data can be truncated at thresholds. *Boundary value analysis* picks data immediately below, exactly at, and immediately above boundaries.

For the 300,000 VND threshold:

| Test Data | Purpose | Expected Result |
|---:|---|---|
| 299,999 | Immediately below threshold | Ineligible |
| 300,000 | Exactly at threshold | Eligible |
| 300,001 | Immediately above threshold | Eligible |

If the data domain has lower or upper limits, inspect those boundaries too. For example, item quantity might accept 1 to 99; values 0, 1, 2, 98, 99, and 100 help expose defects at both ends of the domain.

Two-value boundary testing picks one value on each side of a boundary; three-value boundary testing adds the value exactly on the boundary. Which level to choose depends on risk, comparison complexity, and testing time. For currency, timestamps, decimals, or rounding, identify the smallest meaningful unit so boundary data is exact.

### 4.3. Decision Tables

*Decision table testing* fits when outcomes depend on combinations of multiple conditions. Each column represents a rule; rows describe conditions and corresponding actions.

Suppose the illustrative policy sets a 10% discount code only when three conditions hold simultaneously: the code is active, the customer is placing their first order, and merchandise value is 300,000 VND or more. Otherwise, the system rejects the code. To make results testable, the illustrative policy also sets message priority: inactive code is reported first, followed by ineligible customer, and finally order below minimum value.

| Condition / Action | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Code is active? | Yes | Yes | Yes | Yes | No | No | No | No |
| First order? | Yes | Yes | No | No | Yes | Yes | No | No |
| Reaches 300,000 VND? | Yes | No | Yes | No | Yes | No | Yes | No |
| Apply 10% discount | Yes | No | No | No | No | No | No | No |
| Rejection reason | — | Below threshold | Not first order | Ineligible customer | Inactive code | Inactive code | Inactive code | Inactive code |

This table has eight combinations because there are three binary conditions. With more conditions, combinations grow exponentially. Tables can be collapsed using *don't care* markers when a condition does not affect the action in that rule. Collapse only when business logic allows; never drop combinations merely to shrink test counts.

From the table, create at least one test per rule to cover. Also verify message priority, because one input can violate multiple conditions simultaneously. If the product has not defined a priority order, that is a question to clarify before asserting expected outcomes.

### 4.4. State Transition Testing

*State transition testing* applies when behavior depends on current state and occurring events. A valid state may allow certain actions while rejecting others.

Example simple payment lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Pending: Create payment request
    Pending --> Paid: Gateway confirms success
    Pending --> Failed: Gateway reports failure
    Failed --> Pending: Customer retries
    Paid --> Refunded: Refund accepted
    Refunded --> [*]
    Paid --> Paid: Resend confirmation / duplicate request
```

The diagram is an illustrative model only. Behavior upon receiving duplicate messages must be explicitly specified, such as keeping `Paid` state unchanged without recording an extra charge. From the model, design checks for:

- Reachable states and data accompanying each state.
- Valid transitions, such as Pending to Paid.
- Invalid transitions, such as refunding while an order is still Pending.
- Event sequences, such as Pending → Failed → Pending → Paid.
- Repeated or out-of-order events, such as receiving payment confirmation twice.

A state transition test must specify the initial state, event, expected state, and expected side effects. For payments, side effects can include recorded transaction count, balances, dispatched notifications, and consistency between the order and the payment gateway.

### 4.5. Risk-Based Test Design

*Risk-based testing* prioritizes effort based on defect likelihood and defect consequences. A simple scale can be used:

\[
Risk = Likelihood \times Impact
\]

A scoring scale is merely a prioritization aid, not exact probability. The team must agree on criteria and interpretation before comparing risks.

| Risk | Likelihood | Impact | Testing Priority |
|---|---|---|---|
| Payment succeeds yet order stays unpaid | Medium | Very high | Very high |
| Retrying payment request causes double charge | Medium | Very high | Very high |
| Discount code applied at wrong threshold | High | Medium | High |
| Secondary UI label displays wrongly | Medium | Low | Lower |

High priority usually calls for more test angles: happy paths, error paths, retries, duplicate messages, abnormal data, and cross-system consistency. For low risk, representative checks or reliance on testing at another level may suffice.

Risk assessment should also consider blast radius, defect detectability, usage frequency, code freshness, integration complexity, and incident history. When major changes or severe new defects appear, priority order must be updated.

## 5. Writing Executable and Evaluable Test Cases

A good test case must be clear enough for someone else to prepare data, perform steps, and compare outcomes without guessing the author's intent. Depending on tools, fields can be organized differently, yet core content should include:

| Field | Content to Record |
|---|---|
| Test case ID / title | Unique ID and concise objective |
| Requirement / Condition / Risk ID | Link to test basis and risk |
| Technique / coverage | Relevant technique and coverage criterion |
| Priority | Execution priority |
| Preconditions | System state, account, configuration, and initial data |
| Test data | Specific input values, including units and formats |
| Steps | Repeatable ordered actions |
| Expected result | Observable outcome at each verification point |
| Postconditions | State or data expected after running |
| Environment / build | Version, environment, and relevant configuration |
| Actual result / status | Actual result and run status |
| Evidence / defect ID | Evidence and defect ID if applicable |

Example test case for the discount code threshold:

| Attribute | Value |
|---|---|
| ID | TC-CPN-BOUNDARY-002 |
| Objective | Verify an order exactly at threshold gets the discount code applied |
| Links | REQ-CPN-01, CPN-02, EP-03, Risk-CPN-01 |
| Technique | Boundary value, equivalence partitioning |
| Preconditions | Code `SAVE10` is active; customer is eligible for code; cart contains only eligible items |
| Data | Merchandise value = 300,000 VND; code = `SAVE10` |
| Step 1 | Open the logged-in customer's cart |
| Step 2 | Add items so total merchandise value equals exactly 300,000 VND |
| Step 3 | Enter code `SAVE10` and request application |
| Expected result | Code accepted; discount equals 30,000 VND if policy computes 10% across full merchandise value; total amount and order summary reflect the same result |
| Evidence | API response or screenshot of order summary, with order ID and build version |

The example assumes a 10% discount across full merchandise value with no maximum cap. If actual policy differs, update expected results per confirmed rules. This is why test cases must link to specific requirements instead of writing only "code applied successfully".

### Writing Observable Expected Results

Expected results should be concrete and verifiable. "System works properly" or "displays suitable info" is insufficient for evaluation. State:

- Expected value or state, e.g., `discountAmount = 30000`.
- Observation location, e.g., field in API response or total line on UI.
- Comparison rule, e.g., exact equality, within tolerance, or unchanged.
- Side effects to verify, e.g., only one payment transaction created.

If outcomes depend on time, timezone, locale, processing order, or external services, note those conditions explicitly. For non-deterministic or asynchronous outcomes, define wait windows, completion conditions, and evidence collection methods.

## 6. Building a Lean Suite with Coverage Evidence

After designing test cases, review the suite against each condition and coverage criterion. Example for the discount code policy:

| Test Case | Data / Situation | Coverage Target |
|---|---|---|
| TC-CPN-001 | Active code, eligible customer, 450,000 VND order | Success flow |
| TC-CPN-002 | 299,999 VND order | Immediately below threshold |
| TC-CPN-003 | 300,000 VND order | Exactly at threshold |
| TC-CPN-004 | 300,001 VND order | Immediately above threshold |
| TC-CPN-005 | Inactive code, other conditions pass | Code rejection rule |
| TC-CPN-006 | Ineligible customer group, other conditions pass | Customer rejection rule |
| TC-CPN-007 | Inactive code and order below threshold | Message precedence order |

This list illustrates a purposeful subset; a full decision table may require extra tests for remaining combinations. When deciding to omit a combination, record the exclusion criterion or risk rationale so reviewers understand coverage boundaries.

A coverage report should specify the denominator and data source. Example:

\[
Requirement\ coverage = \frac{Requirements\ with\ linked\ tests}{Total\ testable\ requirements} \times 100\%
\]

This metric indicates which requirements have linked tests; it does not prove tests ran successfully or checked deeply enough. Distinguish among:

- **Designed:** test case exists linking to condition or requirement.
- **Executed:** test case was run on a defined environment and build.
- **Passed:** actual result matches expected result.
- **Failed:** discrepancy needing analysis, typically leading to a defect report or investigation.
- **Blocked / unable to run:** missing environment, data, permissions, or required dependencies.

Accordingly, reports should present design coverage, execution coverage, and pass/fail results separately. For state transition testing, report tested states and transitions out of total states/transitions in the model. For risk-based testing, report high risks with tests and evidence alongside residual risks.

Evidence can be logs, request/response payloads, screenshots, screen recordings, database records, automation reports, or defect links. Evidence needs enough context for reproduction: test case ID, timestamp, build, environment, non-sensitive identifying data, and outcome. Never include passwords, tokens, or unnecessary personal data in screenshots or logs.

## 7. Review, Maintenance, and Change-Impact Assessment

Test design does not end once test cases are saved. When requirements, source code, configuration, or data change, the team must re-evaluate related links and assumptions.

An effective review pass checks:

1. **Correctness:** expected results accurately reflect confirmed rules.
2. **Completeness:** includes main flows, alternative flows, boundary data, errors, and critical state transitions.
3. **Independence:** tests have clear preconditions and no hidden dependency on the run order of other tests.
4. **Repeatability:** data, environment, and steps are clear enough to re-run.
5. **Observability:** pass/fail can be determined using concrete results.
6. **Traceability:** links exist to requirements, risks, and evidence.
7. **Efficiency:** eliminate duplicate tests when they add no new coverage criteria or risk coverage.

When requirements change, use traceability to find impacted test cases. If the promotion threshold moves from 300,000 to 350,000 VND, at minimum tests near the threshold, decision table rules, test data, and expected result docs need review. If payment states change, review both direct transitions and related event sequences.

Keeping change history for test cases and decision tables helps explain why a test was added, edited, or removed. When removing a test, record the reason and replacement coverage criterion to avoid silently losing an important check.

## 8. Common Design Mistakes

- **Testing only the happy path:** overlooking invalid data, rejection conditions, and integration errors.
- **Picking data arbitrarily:** having many values that do not clearly represent equivalence partitions or boundaries.
- **Missing condition combinations:** checking each condition individually while ignoring cases where multiple conditions are true or false together.
- **Checking states while skipping transitions:** knowing an order has `Paid` status without verifying how the system reached that status.
- **Vague expected results:** forcing test executors to interpret what counts as right.
- **Superficial traceability:** linking tests to requirements when the test content does not actually verify that requirement.
- **Equating design with execution:** having test cases does not mean tests ran or requirements passed.
- **Failing to update after changes:** tests continue reflecting old rules and give misleading coverage signals.

## 9. End-to-End Practical Workflow

For a new requirement or business change, follow this sequence:

1. Gather and confirm the test basis; clearly log ambiguities and assumptions.
2. Split requirements into observable test conditions.
3. Identify risks, impact severity, and appropriate coverage criteria.
4. Select techniques: equivalence partitioning, boundary values, decision tables, state transitions, or a combination thereof.
5. Create test cases with preconditions, data, execution steps, and specific expected results.
6. Link test cases to requirements, conditions, risks, and coverage criteria.
7. Review gaps, duplicates, independence, and reproducibility.
8. During execution, save results and evidence tied to build, environment, and run.
9. Update the suite upon changes or new defects while reassessing residual risks.

A purposeful test suite is one where the team can explain **why each check exists, what it covers, how right results are defined, and where the evidence lives**. When those links are clear, readiness assessment, defect investigation, and test maintenance rely on verifiable facts rather than gut feelings about test volume.

# What Is a Test Oracle and Sources for Determining Correct Results

## Objectives and Scope

A test case is only valuable when the team can determine whether the actual result meets the requirement. To do so, the tester needs a reliable basis to distinguish right from wrong. This basis is called a **test oracle**.

Within **VALIDATION_TESTING_TEST_DESIGN**, a test oracle helps translate requirements and business rules into verifiable expected results. An oracle can be a specification document, calculation rule, state model, golden dataset, independent reference program, domain expert, or a relation that must be preserved across multiple runs. Choosing the wrong oracle can cause a test case to report a failure even when the system is right, or report a pass even when the system is violating the requirement.

After this lesson, learners can:

- Explain what a test oracle is and distinguish an oracle from a test case, test data, and actual results.
- Identify the sources that can be used to determine correct results.
- Evaluate the reliability, independence, scope, and limitations of each source.
- Handle cases with ambiguous requirements, conflicting sources, or non-deterministic results.
- Design oracles for functional results, state, data, errors, and non-functional behavior.
- Use appropriate oracles for asynchronous, non-deterministic, or probabilistic output systems.
- Link oracles with requirements, test cases, and evidence to maintain traceability.

## 1. What Is a Test Oracle?

A test oracle is a basis used to determine whether an observed result or behavior matches expectations. An oracle answers the question: **Given the inputs, initial state, and conditions, what is considered the correct result?**

For example, a requirement states that a valid discount code grants a 10% discount on the merchandise subtotal, up to 150,000 VND. With a merchandise subtotal of 800,000 VND, the oracle calculates the discount amount as 80,000 VND and the total before other fees as 720,000 VND. When executing the test case, the tester compares the system result against the value determined from that rule.

An oracle does not have to be an automated program. It can be:

- An approved requirement or acceptance criterion.
- A decision table or state model.
- A confirmed business formula.
- A standard or regulation applicable to the product.
- A verified golden dataset.
- An independent reference program.
- An authorized expert confirming the result.
- A property or relation that must always hold, even when every exact output value is not known in advance.

An oracle can be applied manually, semi-automatically, or automatically. For example, a domain expert can confirm exception handling; an assertion in a test program can compare a returned value with an independently calculated result; a test suite can verify that sorting a list neither drops nor duplicates elements.

### 1.1. Distinguishing an Oracle from Other Components

| Component | Role | Example |
|---|---|---|
| Requirement | States what the system needs to satisfy. | An order must reach the 500,000 VND threshold before a code can be applied. |
| Test condition | States the aspect or behavior to verify. | Verify the code application condition at the minimum threshold. |
| Test case | States preconditions, inputs, execution steps, and expected results. | Create a 500,000 VND order, apply a valid code, and verify the discount amount. |
| Test data | Values used to execute the test case. | Total amount 500,000 VND, code DISCOUNT10. |
| Test oracle | Basis for determining which result is correct. | Approved rule: 10% discount when total amount is 500,000 VND or higher. |
| Expected result | Specific result derived from the oracle for the test case. | Discount amount of 50,000 VND. |
| Actual result | Result observed during execution. | API returns a discount amount of 45,000 VND. |
| Test evidence | Evidence supporting the conclusion. | Request, response, order record, and transaction log. |

An oracle is the source or method for determining correctness; an expected result is the specific result derived from the oracle. These two concepts should not be confused. One rule can produce expected results for many different test cases.

### 1.2. Why Do We Need an Oracle?

Merely running a program and observing that it does not crash does not allow the tester to conclude that the feature is correct. An API can return a success code while miscalculating an amount; a screen can display data while omitting a record; a workflow can complete while transitioning state against the rules.

An oracle helps:

- Establish well-grounded pass/fail criteria.
- Detect defects in values, state, data, and side effects.
- Avoid arbitrary expectations inferred by the test author.
- Verify behavior when there is no single unique output value.
- Explain why a result is considered right or wrong.
- Maintain consistency when multiple people design and execute tests together.

## 2. Challenges in Determining Correct Results

In many cases, the correct result is not obvious. Requirements may lack detail, the system may process asynchronously, or outputs may involve randomness. This is part of what is commonly called the **oracle problem**: it is possible to execute the program, yet difficult or costly to determine precisely which result must appear.

### 2.1. Under-Specified Requirements

Words such as "fast", "reasonable", "easy to use", "optimal", or "handle appropriately" do not produce a verifiable expected result without quantitative criteria or clear rules.

For example, the requirement "the search page responds fast" does not state:

- What is the maximum response time?
- Is it measured from the client side or server side?
- Under what load and in what environment is it measured?
- Are network time and rendering time included?
- Which percentile is used for evaluation?

Criteria must be clarified with the requirement owner before setting pass/fail thresholds. Testers should not pick a number themselves and treat it as the official standard.

### 2.2. Multiple Valid Results

A requirement may allow multiple results, for example a product list sorted by relevance without specifying the order among products with the same score. In that case, the oracle must check the specified conditions—such as that all matching products appear and relevance scores are non-increasing in order—rather than demanding a single unsubstantiated order.

### 2.3. Non-Deterministic Results

Features such as recommendations, recognition, fuzzy search, or machine learning models can produce outputs that vary by data, configuration, version, or randomness. The oracle may need to evaluate a set of properties, quality thresholds, or relations instead of comparing exact output strings.

### 2.4. Time-Dependent Behavior and External Systems

An operation may return an in-progress state before producing a final result. Payment gateways, event queues, and external services can also respond slowly or redeliver messages. The oracle needs to specify the immediate state, final result, deadline, and how duplicate events are handled.

### 2.5. Results That Look Right on the Surface but Are Wrong in the Data

A "success" message does not prove the transaction was recorded accurately. The oracle may need to check multiple layers: API response, stored state, monetary amounts, relationships between records, and emitted events.

## 3. Sources for Determining Correct Results

No single oracle source fits every type of testing. A source should be chosen based on behavior type, authority, degree of independence, and observability.

### 3.1. Approved Requirements and Acceptance Criteria

This is usually the primary source for functional testing. Sources may include:

- Functional and non-functional requirements.
- User stories with acceptance criteria.
- Business rules.
- Use case specifications.
- Decisions approved by the product owner or business owner.

For example, a requirement states that users may only cancel an order while it is pending payment. The oracle is this state rule; the expected result for a pending order is accepting cancellation, whereas a delivered order must be rejected according to policy.

Document version and approval status must be checked. Drafts, personal notes, or unconfirmed discussions should not be treated as the sole authoritative source.

### 3.2. Confirmed Business Rules and Formulas

Calculation rules often provide repeatable oracles:

- Formulas for calculating totals, taxes, fees, and discounts.
- Rounding rules.
- Limits and thresholds.
- Eligibility or ineligibility conditions.
- Allocation, scoring, or deadline calculation rules.

For example, if the approved rule is:

\[
discount = \min(subtotal \times 10\%, 150000)
\]

then with a merchandise subtotal of 2,000,000 VND, the expected discount is 150,000 VND. Additional clarification is needed on currency unit, promotion application order, handling of fractional amounts, and whether rounding occurs before or after applying the cap.

Formulas must come from an authoritative source. Test authors may compute results themselves, but must not invent business policy.

### 3.3. Interface Specifications and Technical Contracts

API specifications, schemas, protocols, event contracts, and communication documentation can specify:

- Data types, required fields, and optional fields.
- Response codes and error structures.
- Authentication and authorization conditions.
- Compatibility and versioning rules.
- Processing states, retry mechanisms, and idempotency.
- Message formats, signatures, and validation rules.

For example, an API contract specifies that when the `orderId` field is missing, the server returns a validation error with a specific error code and creates no transaction. The oracle needs to check the response code, error structure, and data impact.

A technical contract is only an oracle for what it actually specifies. A schema validating a numeric type does not by itself define tax calculation rules or promotion eligibility.

### 3.4. Behavioral and State Models

State models, activity diagrams, decision tables, or process models can determine results based on initial state, events, and conditions.

For example, for an order model:

| Current State | Event | Allowed Result |
|---|---|---|
| PENDING_PAYMENT | Valid successful payment | Transition to PAID. |
| PENDING_PAYMENT | Valid order cancellation | Transition to CANCELLED. |
| PAID | Normal order cancellation | Reject or transition to refund workflow per policy. |
| CANCELLED | Delayed old payment notification | Process according to confirmed late-event rule. |

A model has oracle value only when the states, events, and transitions have been confirmed. If a transition has not been described, do not choose a result on behalf of the business owner.

### 3.5. Domain Experts or Representative Users

Domain experts can determine the correct result in situations not fully covered by requirements, especially for specialized workflows or rare exceptions.

For expert input to serve as an oracle, it is necessary to:

- Identify the person with decision-making authority.
- Describe the concrete scenario and data.
- Record the answer, confirmation date, and scope of applicability.
- Convert the answer into a traceable rule or criterion.
- Clarify if different experts give conflicting opinions.

Feedback from an arbitrary user can be useful for usability testing, but does not necessarily carry authority to define financial or legal rules.

### 3.6. Golden Datasets and Reference Results

A golden dataset contains inputs paired with verified results. It can be used to verify:

- Data transformations.
- Parsing or format conversions.
- Pattern recognition.
- Specialized calculations.
- Report generation.
- Compatibility behavior across versions.

For example, an invoice dataset verified by accounting can be used to test a total calculation and report export tool.

The dataset's provenance, version, generation method, representativeness, and verifier must be managed. A golden dataset can contain defects or stop reflecting current rules if not maintained.

### 3.7. Reference Programs or Independent Calculations

A reference implementation or independent calculation can produce expected results to cross-check against the system under test.

For example, the main system computes order totals across multiple services; the team can write an independent calculation based on the approved formula to recompute totals from input components.

To avoid common-mode errors:

- Do not copy implementation logic directly from the system under test.
- Use independent requirement sources as the basis.
- Review and verify the reference program.
- Check boundary cases with hand calculations or another source.
- Version-control the reference code and data.

If the reference program and the main system share the same logic defect, comparison may fail to detect discrepancies. Oracle independence is a critical factor.

### 3.8. External Standards, Regulations, and Documentation

For products constrained by standards or regulations, official documents can serve as an oracle source. Examples: data formats, protocols, safety rules, accessibility, or retention requirements.

It is necessary to identify:

- The applicable standard version.
- Product scope and applicability conditions.
- Specific clauses used as criteria.
- The organization or role responsible for interpretation.
- The effective date of the regulation.

Do not rely on unofficial articles or an outdated standard version when a newer official source exists.

### 3.9. Properties, Invariants, and Relations to Preserve

In some cases, exact outputs cannot be known in advance, yet properties that must always hold can still be defined.

For example:

- After sorting, the list still contains the exact input elements, with no elements lost or duplicated.
- After encrypting and then decrypting with the same key and algorithm, the resulting data matches the original data per contract.
- The total amount allocated across parts does not exceed the source total.
- A repeated request sent with the same idempotency key produces no additional business side effects.
- A read operation does not mutate data.
- Order state always belongs to the valid set of states.

These properties form a property-based oracle or invariant. They can detect defects without listing every exact output upfront.

### 3.10. Transformation Relations Across Runs (Metamorphic Relations)

Metamorphic testing uses relations between inputs and outputs across multiple executions to evaluate correctness when exact expected results are hard to determine.

For example:

- If an unrelated product is added to the catalog search list, the result of a query filtering by an old product code must not change.
- If the quantity of an item increases while all other conditions remain unchanged, the pre-discount merchandise subtotal must not decrease.
- If an already sorted list is sorted again by the same criteria, the order does not change.
- If the same read request is run multiple times over unchanged data, results must be consistent per contract.
- If data is transformed through two inverse steps, the result must restore the original data within the supported format scope.

A metamorphic relation must be grounded in a valid rule. For instance, "increasing input always increases output" does not hold for all functions; a discount may hit a cap, a score may be bounded, or results may depend on other conditions. Applicability conditions must be clearly defined before using a relation as an oracle.

### 3.11. Statistical Oracles or Quality Thresholds

For features with probabilistic outputs, such as classification, recommendation, or recognition, a single result may not be suitable as a reference. The oracle may be based on:

- Verified labeled datasets.
- Precision, recall, or other appropriate metric thresholds.
- Confusion matrices and the cost of each error type.
- Output distributions over a sufficiently large sample set.
- Bounds on stability across runs.
- Rules for handling uncertain cases.

For example, a classification model need not return the exact same absolute probability score across every version, but may be required to meet approved quality thresholds on a validation dataset. Sampling method, sample size, metric formulas, and acceptance thresholds must be defined before execution.

## 4. Selecting the Appropriate Oracle

An oracle should be chosen based on the question to verify and an authoritative source. Not every source capable of producing a result is trustworthy enough to serve as a reference.

### 4.1. Oracle Evaluation Criteria

| Criterion | Evaluation Question |
|---|---|
| Authority | Is the source approved by the responsible person or organization? |
| Relevance | Does the source apply to the exact feature, version, role, and environment under test? |
| Independence | Does the oracle risk reusing the same logic or the same defect as the system under test? |
| Accuracy | Has the source been verified against documents, data, or independent calculations? |
| Currency | Is the source the right version and still in effect? |
| Reproducibility | Can someone else apply it again and reach the same conclusion? |
| Observability | Can the data needed for comparison be collected? |
| Cost | Is the cost of creating, maintaining, and using the oracle proportional to the risk? |
| Scope | Does the oracle determine the entire result or only a subset of properties? |

An oracle can be highly accurate yet apply only to a single version or data domain. Its scope must be explicitly documented to avoid using it outside its conditions.

### 4.2. Combining Multiple Sources

A critical test case may require multiple oracles simultaneously. For example, an order payment test may use:

- Business requirements to determine when payment is allowed.
- API contracts to determine response codes and data structures.
- An independent formula to verify monetary amounts.
- A state model to verify order state.
- An invariant to verify that no duplicate transaction is recorded.

These sources complement one another. An API returning the right response code can still update state incorrectly; a right monetary amount can still be attached to the wrong order.

### 4.3. When Sources Conflict

If documentation, models, and expert opinions disagree, do not pick the most convenient source and proceed as if things were clear.

Proceed as follows:

1. Record the conflicting sources and contents.
2. Check versions, effective dates, and applicability scopes.
3. Identify the owner with authority to decide.
4. State the impact of each interpretation on behavior and test cases.
5. Request a written decision or confirmation.
6. Update the authoritative source, models, and test cases once concluded.

While waiting, the test case may remain in a blocked or pending clarification state. Do not mark pass/fail based on an unconfirmed expected result.

## 5. Constructing Expected Results from an Oracle

A systematic process helps make expected results clear, repeatable, and traceable.

### Step 1: Identify the Behavior to Verify

State the target object, operation, preconditions, and test objective clearly. For example: verify that the system calculates the discount when applying a code to an eligible order.

### Step 2: Select the Oracle Source

Identify which requirement, rule, model, or authoritative source applies. Record the document ID, version, clause, or confirming person.

### Step 3: Define Inputs and Applicability Conditions

Record concrete data, initial state, configuration, timing, and dependent conditions. An oracle is only valid when its applicability conditions are satisfied.

### Step 4: Derive the Expected Result

Calculate or look up the result from the oracle source. If multiple valid results exist, state the allowed result set or properties that must be satisfied. If the result depends on time, specify the measurement start point and deadline.

### Step 5: Define Observation Mechanisms

Clarify where the result will be inspected:

- API response or user interface.
- Stored data.
- Object state.
- Emitted or received events.
- Logs, metrics, or audit trails.
- Results from dependent systems.
- Final state after asynchronous processing.

Do not use logs as a substitute for the source of truth if logs only reflect an intermediate step. Choose an observation point that is authoritative for the property being checked.

### Step 6: Define Comparison Methods

Specify the appropriate comparison method:

- Exact equality for values requiring absolute precision.
- Structural comparison for JSON, XML, or fielded data.
- Set comparison when order does not matter.
- Ordered comparison when the contract specifies ordering.
- Allowed tolerance when requirements or numerical properties permit.
- Thresholds or statistical metrics for probabilistic outputs.
- Invariant or relation checks for outputs without a single reference value.

Do not invent tolerances just to make a test pass. Allowed error margins must be grounded in requirements, standards, or precision analysis.

### Step 7: Define Failure Behavior

Record expected results when:

- Input is invalid.
- Preconditions are not met.
- A dependent service does not respond.
- A timeout occurs.
- Events are duplicated or arrive out of order.
- A transaction fails mid-way.
- The result cannot be determined.

Failure outcomes also need an oracle. For example, do not merely write "API returns an error"; specify the error type, error code, whether data is modified, and retryability.

### Step 8: Attach Traceability and Evidence

Each expected result must link to a requirement ID, rule ID, model element, or authoritative source. During execution, store actual results and sufficient evidence for others to reproduce the conclusion.

## 6. Practical Example: Oracle for Discount Codes

Suppose the policy approved by the business owner states:

- The code must be active and unexpired.
- The account has not used the code yet.
- Merchandise subtotal before shipping fee is at least 500,000 VND.
- No other code is currently applied.
- Discount is 10% of the merchandise subtotal, up to 150,000 VND.
- All monetary calculations use VND and rounding rules specified separately in the financial document.

The rules above are hypothetical data for the example. In a real project, use actual requirement IDs and current policies.

### 6.1. Oracle Sources

| Item to Verify | Oracle Source |
|---|---|
| Is the code allowed to be applied? | Approved business rules and decision table. |
| What is the discount amount? | Confirmed discount calculation formula. |
| What is the total after discount? | Rules for calculating total and related fees. |
| Code state after use? | State model or single-use rule. |
| API response when code is invalid? | API contract and error specification. |
| Is the code recorded as used twice? | Single-use invariant and transaction data. |

### 6.2. Calculating Expected Results

With a merchandise subtotal of 800,000 VND:

\[
discount = \min(800000 \times 0.10,\;150000) = 80000
\]

Assuming no shipping fees or taxes in the example, the post-discount total is:

\[
total = 800000 - 80000 = 720000
\]

With a merchandise subtotal of 2,000,000 VND:

\[
discount = \min(2000000 \times 0.10,\;150000) = 150000
\]

The post-discount total is 1,850,000 VND before other charges. These two calculations test both below-cap and capped cases.

### 6.3. Test Cases and Oracles

| Test Case ID | Input / Scenario | Expected Result from Oracle |
|---|---|---|
| TC-CPN-001 | Valid code, unused by account, merchandise subtotal 800,000 VND, no other code. | Code applied; discount 80,000 VND; pre-fee and pre-tax total 720,000 VND. |
| TC-CPN-002 | Valid conditions, merchandise subtotal 2,000,000 VND. | Discount capped at 150,000 VND; pre-fee and pre-tax total 1,850,000 VND. |
| TC-CPN-003 | Merchandise subtotal 499,999 VND. | Rejected for not reaching minimum threshold; order data does not record code as used. |
| TC-CPN-004 | Merchandise subtotal exactly 500,000 VND. | Eligible at threshold; formula discount is 50,000 VND if all remaining conditions pass. |
| TC-CPN-005 | Expired code. | Rejected with specified error code or message; code usage not recorded. |
| TC-CPN-006 | Account already used the code once. | Rejected per single-use rule; no second usage created. |
| TC-CPN-007 | Resend code application request with the same idempotency key. | Creates no duplicate code usage or discount effect per idempotency contract. |

### 6.4. Points to Clarify Before Automation

The example above still requires concrete details to become a complete oracle:

- Is the 500,000 VND threshold calculated before or after subtracting other promotions?
- Does the merchandise subtotal include non-promotional products?
- To what unit is the discount rounded?
- If multiple conditions fail simultaneously, which error message takes priority?
- Is the code marked as used at order creation time or after payment?
- If payment fails or the order is cancelled, is the code restored?

These questions directly affect expected results. Business decisions are needed before using them as pass/fail criteria.

## 7. Oracles for Different Types of Results

### 7.1. Numerical Values and Arithmetic Calculations

Use approved formulas, independent calculations, or golden datasets. It is necessary to specify:

- Unit of measurement and precision.
- Numeric type and overflow risk.
- Rounding rules.
- Order of operations.
- Boundary values and special values.
- Allowed tolerance, if any.

For currency, handling of fractional amounts should be clearly specified per policy. Exact equality on floating-point numbers may be inappropriate for floating-point arithmetic; however, do not switch to approximate comparison if the business requires exact monetary amounts down to the smallest currency unit.

### 7.2. Data Structure and Content

Use schemas, contracts, or golden datasets to check:

- Required and optional fields.
- Data types.
- Relational constraints.
- Enum values.
- Data that must not appear.
- Integrity and uniqueness.

When comparing JSON or similar structures, identify which fields matter and which are allowed to vary, such as timestamps or auto-generated identifiers. Do not exclude important fields just to make comparison pass easily.

### 7.3. State and Workflow

Use state models or decision tables. Verify initial state, events, guard conditions, next state, and rejected transitions.

For example, a cancelled order must not transition directly to delivered unless an approved transition rule exists. The oracle needs to check both the new state and accompanying data impacts.

### 7.4. Non-Functional Behavior

Oracles for performance, security, usability, or accessibility are usually standards, thresholds, or criteria sets.

For example:

- Performance: response time at a specified percentile under a defined load.
- Security: unauthorized users cannot read or modify other users' data.
- Accessibility: interface meets corresponding criteria of the chosen standard.
- Reliability: system recovers within time limits and loses no confirmed data.

Environment, data, load, measurement tools, and calculation methods must be recorded. A threshold without clear measurement conditions yields hard-to-reproduce results.

### 7.5. Asynchronous Outputs

For asynchronous processing, the oracle needs to specify multiple milestones:

1. Request acknowledgement response.
2. Allowed intermediate states.
3. Completion event or condition.
4. Completion deadline.
5. Behavior on timeout or missing events.
6. Outcome when messages are redelivered.

Do not check the final state immediately after the acknowledgement response if the contract allows background processing. Nor should you wait indefinitely; test timeouts must be based on confirmed deadlines.

### 7.6. Random or Probabilistic Outputs

For non-fixed outputs, the oracle can use:

- Labeled datasets and evaluation metrics.
- Accepted value distributions or ranges.
- Consistency across multiple runs.
- Metamorphic relations.
- Bounds on error rates or uncertain outcome rates.

Determine seed, configuration, model version, and run conditions when possible. If outputs validly vary with the seed, exact output strings should not be compared across two runs with different seeds.

## 8. Handling Incomplete or Unreliable Oracles

Full expected results cannot always be determined. In such cases, express the degree of certainty rather than hiding gaps.

### 8.1. Classifying Oracle Status

| Status | Meaning | Action |
|---|---|---|
| Confirmed | Authoritative source, sufficiently detailed, and right version. | Use as oracle for pass/fail. |
| Grounded but limited | Oracle determines part of the result or applies only within a specific scope. | State clearly the verified properties and undetermined parts. |
| Pending confirmation | Source is ambiguous or parties disagree. | Create clarification questions; do not conclude pass/fail on disputed points. |
| No direct oracle | Exact output unknown, but properties or relations can be checked. | Use invariants, metamorphic relations, or statistical oracles if grounded. |
| Unreliable / expired | Faulty, outdated, unclear provenance, or wrong version. | Suspend use, verify, or replace source. |

### 8.2. Do Not Invent Expected Results for Ambiguous Requirements

If a requirement says "the system should choose the best option" without defining "best", the team cannot pick an option as the standard themselves. Ask an authorized person about goals, criteria, and tie-breaking rules.

While waiting, clear properties can still be checked, such as no data loss, protected access permissions, or processing time within confirmed thresholds. Checks with clear oracles must be separated from points awaiting decisions.

### 8.3. Do Not Use the System's Own Output as the Sole Reference

An unsafe practice is running the version under test, saving its output as expected results, and rerunning to compare. If the initial output was wrong, the bug gets stamped as the standard.

This approach is only suitable when there is an independent approval and verification mechanism for the reference output, such as a golden master verified by an expert. Distinguish saving output for regression comparison from proving that the output is correct.

### 8.4. Using Partial Oracles

If the full result is not yet known, confirmed properties can still be verified. For example, a recommendation system may not have an exact result list, yet you can verify:

- Does not return products removed from the catalog.
- Does not display products the user lacks permission to view.
- Results have valid structure.
- No duplicate elements if the contract requires uniqueness.

State clearly that the oracle only verifies those properties, without concluding that overall recommendation quality passes.

## 9. Managing Oracles and Traceability

Oracles should be managed as part of test assets. When rules change, related expected results and test cases must also be reviewed.

### 9.1. Information to Record

| Field | Content |
|---|---|
| Oracle ID | Unique identifier, e.g., ORA-CPN-01. |
| Description | Property or result that the oracle determines. |
| Source | Requirement ID, rule ID, document, standard, data, or expert. |
| Version | Version and effective date of the source. |
| Scope | Applicable feature, data, state, and environment. |
| Method | Lookup, calculation, comparison, property check, or statistics. |
| Applicability conditions | Preconditions, configuration, units, time, or seed. |
| Comparison method | Exact equality, structural, set, threshold, tolerance, or relation. |
| Owner | Role responsible for confirming and maintaining the oracle. |
| Status | Confirmed, pending confirmation, expired, or superseded. |
| Related test cases | List of test cases using the oracle. |

### 9.2. Traceability Matrix

Example:

| Requirement / Rule | Oracle | Expected Result / Property | Test Case |
|---|---|---|---|
| REQ-CPN-01: Order reaches threshold to apply code | ORA-CPN-01: threshold rule | Reject below threshold; eligible at threshold if other conditions pass | TC-CPN-003, TC-CPN-004 |
| REQ-CPN-02: 10% discount, max 150,000 VND | ORA-CPN-02: approved formula | Discount value per formula and cap | TC-CPN-001, TC-CPN-002 |
| REQ-CPN-03: Single-use code | ORA-CPN-03: single-use rule and invariant | No second usage recorded | TC-CPN-006, TC-CPN-007 |
| API-CPN-01: Invalid input | ORA-API-01: API error contract | Response code, error structure, and data unchanged against contract | TC-CPN-005 |

This matrix helps identify:

- Which requirements lack an oracle.
- Which oracles are no longer used by any test case.
- Which test cases rely on expired sources.
- Which expected results are affected by changing a rule.
- Which properties are only partially verified.

### 9.3. Change Management

When a requirement, formula, or standard changes:

1. Record the new source and version.
2. Compare the changes against the current oracle.
3. Identify affected test cases and expected results.
4. Update reference data and calculations.
5. Review the independence of any reference program.
6. Rerun affected tests and store evidence.
7. Mark the old oracle as expired or superseded.

Do not overwrite reference source history if traceability of previous product version results is needed.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Inferring expected results from ambiguous descriptions. | Tests may enforce unapproved behavior. | Clarify requirements or mark the oracle as pending confirmation. |
| Using the system's own output as the sole reference. | Current defects can become expected results. | Verify reference results using an independent, approved source. |
| Using wrong document versions. | Tests evaluate against expired rules. | Record version, effective date, and applicability scope. |
| Checking only response codes. | Misses wrong data or side effects. | Verify state, records, events, and necessary invariants. |
| Exact comparison on random outputs. | Flaky tests even though the system may work properly. | Use appropriate statistical, property, or relational oracles. |
| Inventing tolerances arbitrarily. | May mask real discrepancies. | Derive allowed margins from authoritative requirements or standards. |
| Using unmaintained golden datasets. | Reference results may be stale, biased, or wrong. | Manage provenance, version, and data verifier. |
| Ignoring asynchronous states. | Wrong conclusions from checking too early or waiting forever. | Define intermediate states, deadlines, and final results. |
| Omitting oracle sources. | Cannot explain why expected results are right. | Attach Oracle ID, source, version, and owner. |
| Treating partial oracles as full verification. | Overestimating coverage. | Explicitly state verified properties and unverified parts. |

## 11. Pre-Execution Review Checklist

Before using an expected result to conclude pass/fail, confirm:

- [ ] The oracle has a clear source and owner.
- [ ] The source is on the active version and within scope.
- [ ] Expected results are derived from the oracle, not guesswork.
- [ ] Inputs, initial state, and applicability conditions are recorded concretely.
- [ ] Result observation points and authoritative data sources are identified.
- [ ] Comparison method fits the result type and precision rules.
- [ ] Tolerances or thresholds are grounded and confirmed.
- [ ] Side effects, state, and data are checked where needed.
- [ ] For asynchronous processing, milestones and completion deadlines are defined.
- [ ] For non-deterministic outputs, appropriate properties or statistical oracles are chosen.
- [ ] Any conflicts or unclear points are logged without guessing.
- [ ] Oracles and test cases have traceability links.
- [ ] Evidence is sufficient for others to reproduce and verify the conclusion.

## Conclusion

A test oracle is the basis for determining whether a result or behavior is correct. Oracle sources can be approved requirements, business rules, technical contracts, behavioral models, experts, golden datasets, reference programs, standards, invariants, or metamorphic relations. Each source has its own scope and limitations; authority, independence, accuracy, currency, and reproducibility must be evaluated before use.

When expected results are derived from an oracle with clear provenance, concrete applicability conditions, and appropriate comparison methods, test conclusions become trustworthy and traceable. If an oracle is incomplete or sources conflict, clarify and record the status rather than turning an assumption into a pass/fail criterion.

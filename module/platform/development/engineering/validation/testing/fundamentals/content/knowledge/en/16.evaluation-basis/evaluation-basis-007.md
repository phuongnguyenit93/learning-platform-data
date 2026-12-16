# Distinguishing Not Knowing the Correct Result from a Defective Product

## Learning Objectives

After this lesson, learners can:

1. Explain what a **test oracle** is and why a test case needs a basis to determine the right result.
2. Distinguish situations where the expected result is not yet known from situations with evidence that the product behaves incorrectly.
3. Evaluate the reliability, independence, and applicability scope of an evaluation source.
4. Handle ambiguous requirements, missing reference data, or systems without a single deterministic output.
5. Use invariants, metamorphic relations, independent comparisons, and expert evaluation when a simple exact answer cannot be determined.
6. Record PASS, FAIL, INCONCLUSIVE, or BLOCKED accurately and clearly report what is known, unknown, and supported by current evidence.

## 1. Is a Result Different from Prediction Always a Bug?

Suppose an app calculates shipping fees. A tester enters a distance of 10 km, and the system displays 25,000 VND. The tester thinks the fee should be 20,000 VND and marks the test FAIL.

Yet what basis shows that 20,000 VND is right?

- Does the requirement specify a fee formula?
- Is there a pricing table approved by the product owner?
- Does the fee depend on zone, weight, time of day, or service tier?
- Is the tester referencing an outdated fee table?

Without a trustworthy basis, a gap between a predicted number and the actual output is not enough to prove the product has a bug. The tester may have misunderstood policy, requirements may lack details, or the software may genuinely calculate wrong. Clarify before concluding.

Conversely, if an approved rule specifies "10 km costs 20,000 VND" and the system returns 25,000 VND under identical applicability conditions, there is solid footing to identify a discrepancy.

These are two distinct situations:

- **Not knowing the right result:** no sufficiently reliable source exists yet to determine expected output for the scenario under review.
- **Product exhibiting wrong behavior:** a reliable expectation exists, actual output has been observed, and the two disagree.

In testing, knowing how to craft inputs and run steps is not enough. Testers must also know what basis justifies calling an outcome right or wrong.

## 2. What Is a Test Oracle?

A **test oracle** is a source, method, or mechanism for determining whether an actual result matches the expected result. An oracle can be an approved document, independent calculation, reference model, golden dataset, invariant rule, cross-run relation, or expert judgment.

An oracle answers the question: **Given these inputs, states, and conditions, which outcome is acceptable?**

Examples:

- For addition, the oracle can be independent arithmetic: 2 + 3 must equal 5.
- For discount rules, the oracle can be the approved pricing policy.
- For an API, the oracle can be a contract defining status codes and payload structures.
- For an ordering flow, the oracle can include order status, inventory, and a no-duplicate-order rule.
- For a recommender system, the oracle can be quality metrics over a dataset and agreed thresholds rather than one fixed output per user.

### 2.1. How Does an Oracle Differ from an Expected Result?

An **expected result** is the anticipated outcome written in a test case. A **test oracle** is the basis or method used to establish that expected result.

Example:

| Component | Content |
| --- | --- |
| Basis | Policy granting 10% discount when cart reaches at least 200,000 VND. |
| Oracle | Apply independent formula per approved policy. |
| Input | Cart with pre-discount subtotal of 200,000 VND. |
| Expected result | Discount amount is 20,000 VND. |
| Actual result | System displays discount amount of 18,000 VND. |
| Conclusion | FAIL if preconditions and calculation method are verified. |

Writing an expected result in a test case does not automatically make it a trustworthy oracle. If the author guesses a number, copies output from the app itself, or uses outdated docs, the test may compare meticulously yet draw the wrong conclusion.

### 2.2. An Oracle Can Be a Source or a Method

An oracle does not have to be a person or a single file. It can be:

- **Authoritative source:** approved requirements, business rules, contracts, or decisions.
- **Independent calculation:** recomputing outcomes by a method separate from the product implementation.
- **Reference model:** a simpler, validated model predicting behavior.
- **Golden data:** confirmed pairs of inputs and outcomes.
- **Invariants:** conditions that must always hold even when full concrete outputs are unknown.
- **Metamorphic relations:** relationships across outputs of multiple runs with related inputs.
- **Differential testing:** cross-checking multiple independent implementations or trusted versions.
- **Expert/user evaluation:** structured assessment with clear criteria and context for outcomes hard to pin to one exact value.

A single test case can combine complementary oracles. For example, merchandise totals may be calculated independently while payment state is verified against API contracts and transaction rules.

## 3. Distinguishing Missing Oracles from Defects and Failures

Use precise terminology so reports never confuse missing knowledge with defective behavior.

| Term | Meaning | Example |
| --- | --- | --- |
| **Oracle gap** | No sufficiently reliable source or method exists yet to determine the expected outcome. | Requirement says "reasonable shipping fee" without defining formula or thresholds. |
| **Failure** | Observed behavior fails to satisfy a defined expectation. | Fee is specified as 20,000 VND yet system returns 25,000 VND. |
| **Defect** | Flaw in requirements, design, code, data, or config capable of causing a failure. | Code formula uses the wrong threshold relative to policy. |
| **Error** | Human mistake or wrong decision that can introduce a defect. | Developer mistypes threshold 250,000 instead of 200,000. |

Not every defect causes a failure on every run. A bug may surface only under specific data, states, or environments. Conversely, a failure can stem from configuration, environment, or test data rather than source code. Investigate root cause before asserting where the defect lies.

### 3.1. Not Knowing the Expected Result Does Not Mean PASS

Without an oracle, the team also cannot conclude the product works. Appropriate statuses are **INCONCLUSIVE** (insufficient basis to conclude) or **BLOCKED** (unable to execute/verify due to missing essential prerequisites), per team convention.

For example, a requirement states the system must "optimize delivery routes." One run returns Route A of 12 km. The tester lacks optimization criteria, reference maps, traffic constraints, or cost formulas. You cannot mark PASS merely because the app returned a route; nor can you mark FAIL simply because the tester guesses Route B is shorter.

The right action is identifying the requirement owner, optimization criteria, map data, and comparison conditions. While awaiting clarification, record observed behavior and the oracle gap.

### 3.2. Having an Oracle Does Not Mean Every Anomaly Is a Product Defect

Even with a clear expected result, verify:

- Were input data values correct?
- Were preconditions satisfied?
- Were the right version, configuration, and environment used?
- Did timing or external state alter the outcome?
- Was the measurement accurate and reliable?

If a case ran with bad data, its result does not represent target behavior. If the environment went down, the case may be BLOCKED. Only when software produces wrong results under valid conditions do you have evidence of a failure.

## 4. Common Oracle Sources

### 4.1. Approved Requirements and Rules

Usually the primary source for business behavior:

- User stories and acceptance criteria.
- Business rules with IDs, owners, and versions.
- API or protocol contracts.
- Pricing, permission, limit, and workflow policies.
- Standards or regulations applicable to the product.

When using them, check version, scope, and authority. An old email thread or unapproved mockup can spark good questions, yet is rarely decisive.

### 4.2. Independent Calculations or Models

For determinable formulas, testers can calculate outcomes using spreadsheets, reference formulas, or an independent implementation.

For example, an illustrative policy states:

- Subtotals from 200,000 VND upward get 10% off.
- Maximum discount is 50,000 VND.
- Shipping fee is calculated post-discount and excluded from percentage calculation.

A cart with subtotal 300,000 VND:

1. Proportional discount: 300,000 × 10% = 30,000 VND.
2. Discount cap: min(30,000, 50,000) = 30,000 VND.
3. Post-discount merchandise total: 270,000 VND.
4. If shipping fee is 20,000 VND, total payable is 290,000 VND.

Independent calculation avoids calling the function under test to generate expected results. Still, reference formulas can be wrong; verify they match policy and remain sufficiently independent.

### 4.3. Golden Data and Reference Results

Golden data is a dataset with outcomes confirmed by experts or trusted sources. Example:

| Input | Expected Result | Confirmation Source |
| --- | --- | --- |
| Cart 100,000 VND, no promo code | No discount | Pricing policy v3 |
| Cart 200,000 VND, valid code SAVE10 | 20,000 VND discount | Product owner approved |
| Cart 300,000 VND, valid code SAVE10 | 30,000 VND discount | Confirmed reconciliation sheet |

Golden data excels for regression and checking stable outcomes. Keep datasets version-controlled. When policy changes, re-evaluate expected results rather than bulk-updating values merely to turn tests green.

### 4.4. Contracts and State Models

API contracts specify status codes, required fields, data types, and error codes. State models specify allowed state transitions.

For example, an order in PENDING_PAYMENT transitions to PAID upon verified payment success. If a CANCELLED order transitions to PAID without an authorizing rule, a state invariant is violated even without a field-by-field response expectation.

### 4.5. Expert and User Evaluation

Some results lack a single numeric answer, such as:

- Is a notification message easy to understand?
- Is a search result helpful?
- Are recommendations relevant to user needs?
- Does a workflow support real-world tasks?

Here, the oracle may be an evaluation rubric, expert panel, or user cohort. Document who evaluates, against what criteria, how many evaluators participated, and how disagreements are resolved.

Never rely on unstructured claims like "expert says it's fine." Define criteria and evidence so others see how conclusions were reached.

## 5. Evaluating the Quality of an Oracle

Not every source carries equal reliability. Before relying on an oracle, evaluate:

| Criterion | Question to Check |
| --- | --- |
| **Authority** | Is the source approved by an accountable person or body? |
| **Clarity** | Are conditions, units, timing, scope, and exceptions defined? |
| **Independence** | Is the oracle independent of the implementation under test? |
| **Completeness** | Does the oracle cover scenarios, states, and branches needing evaluation? |
| **Consistency** | Do other sources contradict each other? |
| **Currency** | Does the source reflect the active version and policy? |
| **Repeatability** | Can others apply the oracle under identical data and conditions? |
| **Observability** | Can necessary evidence be collected for comparison? |

### 5.1. Weak Oracles Dependent on the Implementation

Suppose the app's total function returns 290,000 VND. A test calls that exact function to compute the expected result and compares it against actual output. Both always match because both run the same logic. If the function has a defect, the oracle repeats it.

This is a **non-independent oracle**. Ways to fix it:

- Compute expected results from approved formulas.
- Use independently verified golden data.
- Compare against a reference model implemented differently.
- Check invariants and data relationships.

### 5.2. Outdated or Conflicting Oracles

If Document A sets the discount threshold at 200,000 VND and Document B says 250,000 VND without clarity on which is newer, do not pick a figure by intuition. Log the conflict, identify the owner and authoritative source, and update the test basis.

A test using an outdated oracle can raise false FAILs or miss real bugs. Tie expected results to explicit sources and versions.

### 5.3. Overly Strict or Overly Loose Oracles

- **Overly strict:** requiring a transaction ID to equal one hardcoded string even though unique IDs are generated per run. The test FAILS despite correct behavior.
- **Overly loose:** checking only that the response is valid JSON when consumers require specific status and transaction ID fields. The test PASSES despite contract violations.

An oracle should enforce required commitments, permit legitimate variation, and still catch meaningful violations.

## 6. Handling Ambiguous Requirements or Missing Basis

When the right outcome is unknown, first describe the gap precisely. Avoid vague notes like "expected result unclear."

### 6.1. Classifying Gaps

- **Missing rule:** requirements omit which conditions allow or reject.
- **Missing value:** formula exists yet lacks threshold, unit, or cap.
- **Missing timing:** unclear when a state or deadline takes effect.
- **Missing data source:** unknown which dataset is authoritative.
- **Conflict:** two documents or owners specify differing expectations.
- **No unique output:** multiple outputs are valid, or output depends on non-deterministic factors.
- **Unobservable:** behavior requires verification yet the system lacks reliable observation points.

### 6.2. How to Clarify

1. Record inputs, preconditions, actual results, and environment used.
2. Pinpoint exactly what information is missing or conflicting.
3. Provide concrete examples showing how differing interpretations yield different outcomes.
4. Ask the person authorized to decide the rule or data source.
5. Record the decision, confirmer, version, and effective date.
6. Update expected results, test cases, and impacted tests.

Example requirement "reasonable distance-based shipping fee":

| Interpretation | Input 10 km | Expected Result |
| --- | --- | --- |
| 2,000 VND/km | 10 km | 20,000 VND |
| 2,500 VND/km | 10 km | 25,000 VND |
| Flat zone rate | 10 km | Could be 18,000 VND |

All three numbers could be reasonable under different policies. A tester lacks authority to pick a policy. The product owner must approve the formula or fee schedule.

### 6.3. When to Record INCONCLUSIVE vs. BLOCKED

| Status | Use When | Example |
| --- | --- | --- |
| **INCONCLUSIVE** | Executed or partially observed, yet lacking sufficient basis to judge right/wrong. | System returns 25,000 VND fee, yet requirement lacks a formula. |
| **BLOCKED** | Unable to execute or collect essential evidence due to missing inputs, environment, or dependencies. | Cannot access authoritative data source needed to verify transaction. |
| **FAIL** | Reliable expected result exists and verified actual differs from expectation. | Policy sets 20,000 VND, system returns 25,000 VND under identical conditions. |
| **PASS** | Required conditions were executed and actual satisfies the oracle. | Fee is 20,000 VND, data and conditions match approved policy. |

Status names vary across tools. What matters is team-wide consistency and never converting missing basis into PASS or FAIL.

## 7. When No Exact Answer Exists: Using Properties and Relations

Many systems lack a single expected value for every input. You can still verify required properties or cross-run relationships.

### 7.1. Invariants

An invariant is a condition that must always hold within valid state bounds. Examples:

- Total amount is non-negative.
- Inventory quantity is non-negative.
- One request ID creates at most one order.
- Reserved stock never exceeds sellable stock.
- Allocated amounts must sum to the source total per rules.

Suppose the exact shipping fee for a route is unknown, yet rules state fees are never negative. If the system returns -5,000 VND, you can mark FAIL via the invariant even without knowing the exact right fee.

Invariants do not replace expected results when exact values matter. They offer a partial oracle: able to prove a result wrong without yet having enough basis to prove one exact result right.

### 7.2. Metamorphic Testing

**Metamorphic testing** checks relationships between outputs of multiple runs when inputs vary in a known way. Useful when computing exact expected outputs per input is hard.

Example with a merchandise subtotal function without discounts, taxes, or fees:

- Doubling an item's quantity from 2 to 4 at fixed unit price must double its line total.
- Reordering cart lines without changing contents leaves the total unchanged.
- Adding a zero-priced item with no surcharges leaves the total unchanged.

These relations hold only when accompanying assumptions hold. If volume discounts apply, doubling quantity does not double total. Document applicability conditions and exceptions.

Example:

~~~python
def test_cart_total_is_independent_of_line_order():
    cart_a = [
        {"sku": "A", "unit_price": 10000, "quantity": 2},
        {"sku": "B", "unit_price": 5000, "quantity": 1},
    ]
    cart_b = list(reversed(cart_a))

    assert calculate_total(cart_a) == calculate_total(cart_b)
~~~

This is illustrative code. The relation checked is order independence of total; knowing the exact total is unnecessary if the goal is solely verifying order invariance.

### 7.3. Property-Based Testing

**Property-based testing** generates many inputs across a strategy or domain and checks general properties. Examples:

- For any valid quantity, line total is non-negative.
- For any cart without fees or discounts, permuting lines preserves total.
- For any processed request ID, retries create no extra orders.
- For any valid inventory state, remaining stock after successful reservation is non-negative.

This technique finds inputs test authors never thought of. Still, properties must stem from grounded rules. A wrong or overly broad property creates false conclusions.

When a tool finds a violating input, save the seed and shrunk input for reproduction.

## 8. Differential Testing and Reference Models

### 8.1. Differential Testing

**Differential testing** feeds identical inputs into two or more implementations expected to behave equivalently and compares outputs. Examples:

- Comparing a new version against a confirmed previous version.
- Comparing two independent calculation libraries.
- Comparing results on two platforms sharing one spec.

If results diverge, the team has an investigation signal. Yet a difference does not automatically prove the new implementation is wrong: the old version may have had a defect, or policy changed.

Before using differential testing, verify:

- Should the implementations truly behave equivalently?
- Are inputs transformed identically?
- Are version, config, locale, and timing differences controlled?
- Which source holds authority if outputs disagree?

### 8.2. Reference Models

A reference model is an independent, usually simpler expression of rules under test. For example, a complex fee service can be cross-checked against a reference spreadsheet confirmed by the business owner.

Reference models help when:

- Formulas can be stated clearly.
- They can be built independently from the system under test.
- Scope and assumptions are documented.
- Confirmed datasets exist to verify the model itself.

If the reference model reuses product code or flawed algorithms, both sides can fail together. Assess independence rather than assuming separate files guarantee it.

## 9. Oracles for Random or Probabilistic Systems

Some systems do not return identical outputs across runs:

- Recommender systems may rank differently based on data and context.
- Machine learning models generate text or predictions with variance.
- Distributed systems may complete tasks in varying order.
- Search may return multiple valid results with close relevance scores.

Here, expected results may be an **acceptance region**, a set of properties, or a statistical threshold rather than a single string or number.

### 9.1. Define Evaluation Criteria Before Running

For product search:

- Results must include only active sellable products.
- An exact SKU match must appear near the top results.
- 95th-percentile response time must fall below the agreed threshold under defined load and environment.
- Tied relevance items may vary in order within permitted bounds.

These criteria form a verifiable oracle without freezing the exact full list and ordering.

### 9.2. Evaluating Machine Learning Models

For a classification model, use:

- Labeled evaluation datasets with clear provenance.
- Metrics such as precision, recall, F1, or per-class error rates.
- Acceptance thresholds approved relative to goals and risk.
- Subgroup error checks and critical slice validation.
- Expert assessment on samples where labels are partially subjective.

Do not file a single prediction as a defect solely because it differs from an uncertain label. Examine label quality, confidence, thresholds, and impact. High-risk domains demand stricter oracles, data, and sign-offs.

### 9.3. Nondeterminism in Distributed Systems

In distributed systems, two events may arrive out of order. Instead of demanding strict ordering when design makes no such promise, verify:

- System eventually converges to a valid state.
- No duplicate business effects occur.
- All valid events are processed within defined deadlines.
- No intermediate state violates invariants beyond permitted limits.

Oracles must reflect actual contracts. Do not treat order differences as bugs when order is unpromised; conversely, enforce strict ordering if the contract requires it.

## 10. Complete Example: Evaluating Shipping Fees

### 10.1. Initial Requirement

Documentation only states:

> Shipping fee is calculated based on distance and service type.

The tester chooses:

- Distance: 10 km.
- Service type: standard.
- Actual result: 25,000 VND.

The tester lacks a fee table or formula. This is an **oracle gap**, not sufficient evidence to file a defect.

### 10.2. Clarifying the Evaluation Basis

The product owner confirms an illustrative rule:

- Standard service has a base fee of 5,000 VND.
- Each full km adds 2,000 VND.
- Distance is rounded up to the next whole km.
- Surcharge zones add 3,000 VND for designated exception areas.
- Total fee is non-negative.

For 10 km in a standard zone:

Fee = 5,000 + (10 × 2,000) = 25,000 VND.

Actual result 25,000 VND matches the oracle; the test PASSES if address zone, service, and policy version match.

### 10.3. Choosing Boundary Data

| Data | Expected Result |
| --- | --- |
| 0 km | Clarify whether same-location delivery is allowed; do not guess. |
| 1 km, standard zone | 7,000 VND |
| 1.1 km, standard zone | 9,000 VND due to rounding up to 2 km |
| 10 km, standard zone | 25,000 VND |
| 10 km, surcharge zone | 28,000 VND |
| Non-existent service | Reject per contract, do not fall back to default fee |

Zero km remains an open question if undefined by rules. Other values derive cleanly from confirmed policy.

### 10.4. Conclusions by Scenario

| Scenario | Result | Rationale |
| --- | --- | --- |
| 10 km, standard zone, system returns 25,000 VND | PASS | Matches approved formula. |
| 10 km, standard zone, system returns 28,000 VND | FAIL | Actual differs from expected; provided address is non-surcharge and data is valid. |
| 0 km, system returns 5,000 VND | INCONCLUSIVE | No rule defined yet for 0 km distance. |
| Reference fee table fails to load during test | BLOCKED or INCONCLUSIVE per impact | Unable to verify essential oracle; record what ran and what didn't. |

This example shows the same actual result can be judged differently depending on the oracle. What matters is never labeling a bug before verifying basis and conditions.

## 11. Workflow for Evaluating a Test Result

~~~mermaid
flowchart TD
    A["Record input, precondition, and actual result"] --> B{"Is there an oracle applicable to the scenario?"}
    B -->|"No"| C["Log oracle gap, ask authoritative source"]
    C --> D["INCONCLUSIVE or BLOCKED"]
    B -->|"Yes"| E["Verify version, scope, and conditions"]
    E --> F{"Are data and environment valid?"}
    F -->|"No"| G["Fix setup or record BLOCKED"]
    F -->|"Yes"| H["Compare actual against oracle"]
    H --> I{"Any expectation/invariant violated?"}
    I -->|"No"| J["PASS within tested scope"]
    I -->|"Yes"| K["FAIL, save evidence and investigate defect"]
~~~

### 11.1. Verification Sequence

1. **Identify what needs proving:** which rule, state, performance, or experience is tested?
2. **Locate the oracle:** which authoritative source or independent method decides correctness?
3. **Check scope:** does the oracle cover this version, role, data, and timing?
4. **Verify preconditions:** are data, config, permissions, and environment valid?
5. **Execute and observe:** record actual result, timestamp, request ID, and evidence.
6. **Compare:** check actual against expected or defined properties.
7. **Classify:** PASS, FAIL, INCONCLUSIVE, or BLOCKED per evidence.
8. **Follow up:** if FAIL, log defect; if missing oracle, assign question to owner; if BLOCKED, resolve entry conditions.

### 11.2. State Conclusion Scope Clearly

A PASS result means tested conditions met the oracle within the scope of that test and run. It does not prove every input, environment, or scenario is defect-free.

Similarly, a FAIL proves a discrepancy under observed conditions, yet does not automatically pinpoint root cause or defect location. Preserve evidence and investigate further.

## 12. Template for Recording Oracles and Results

Use this template in test cases or execution reports:

| Field | Information to Record |
| --- | --- |
| Test case ID / Run ID | Case identifier and run identifier. |
| Objective | Claim or rule to verify. |
| Test basis | Requirement, rule, contract, or reference document. |
| Oracle | Formula, model, dataset, or human evaluator. |
| Oracle version | Document version, effective date, or commit. |
| Preconditions | Initial state and applicability conditions. |
| Input | Values, formats, units, and identifiers. |
| Actual result | Observed output, not interpretation replacing evidence. |
| Evidence | Screenshots, logs, API payloads, traces, data, or independent math. |
| Conclusion | PASS, FAIL, INCONCLUSIVE, or BLOCKED. |
| Gaps/risks | Unverified aspects or remaining assumptions. |
| Decision owner | Approver of rule or risk acceptance when needed. |

### 12.1. Short Recording Example

**TC-SHIP-03 — 10 km shipping fee, standard service**

- Test basis: shipping fee policy v2, approved by product owner.
- Oracle: independent formula 5,000 + 2,000 × rounded-up km.
- Input: distance 10 km, standard zone, standard service.
- Expected: 25,000 VND.
- Actual: 28,000 VND.
- Conditions: verified address is outside surcharge zone; build and config correct.
- Evidence: request ID, response, test address record, and reference calculation.
- Conclusion: FAIL; investigate surcharge application or calculation formula.

If address zone has not been verified, hold conclusion because surcharge might be legitimate. Disclose unverified conditions rather than hiding them.

## 13. Common Mistakes When Using Oracles

| Practice | Risk | Improvement |
| --- | --- | --- |
| Guessing expected results | Creates false defects or misses real bugs. | Cite authoritative source or log oracle gap. |
| Using actual results as expected | Test repeats product's own bugs. | Use independent calculation or source. |
| Using outdated documents | Compares against expired policy. | Attach version and effective date to test basis. |
| Checking schema only | Misses business meaning and cross-field rules. | Check semantics, invariants, and state rules. |
| Requiring a single output from random systems | False FAILs from valid variation. | Use acceptance regions, rubrics, or statistical thresholds. |
| Treating missing oracle as PASS | Overstates quality. | Use INCONCLUSIVE/BLOCKED and state gaps. |
| Assuming every anomaly is a product defect | Conflates environment, data, or setup bugs. | Verify conditions, versions, and observation sources. |
| Using reference models sharing product logic | Both sides can fail together. | Assess independence and verify model separately. |
| Updating golden data just to turn tests green | Can legitimize regressions. | Update only after approved requirement changes. |
| Omitting conclusion scope | Readers assume broader PASS/FAIL than tested. | State inputs, environment, oracle, and limits. |

## 14. Checklist Before Concluding PASS or FAIL

### Oracle and Test Basis

- [ ] Source or method exists to determine expected results.
- [ ] Source is authoritative and at the right version.
- [ ] Conditions, units, timing, and exceptions are defined.
- [ ] Oracle is sufficiently independent from the implementation under test.
- [ ] If no single output exists, suitable properties or acceptance regions are defined.

### Data and Environment

- [ ] Inputs match required format, units, and values.
- [ ] Preconditions are verified.
- [ ] Version, configuration, and dependencies match scope.
- [ ] Timing and states affecting outputs are recorded.

### Evidence and Conclusion

- [ ] Actual results are recorded specifically.
- [ ] Observation points are sufficiently reliable.
- [ ] Observations are distinguished from inferences.
- [ ] Conclusions cover only tested scope.
- [ ] If basis is missing, INCONCLUSIVE/BLOCKED and clarification owner are logged.
- [ ] If FAIL, evidence comparing against oracle and reproduction details exist.

## 15. Practice Exercises

### Exercise 1 — Oracle Gap or Failure?

Requirement states "reasonable distance-based shipping fee." Tester enters 10 km and system returns 25,000 VND. Tester thinks it should be 20,000 VND. Classify and state next steps.

**Self-check hint:** This is an oracle gap because no approved formula or fee schedule exists. Record actual result and conditions, ask the policy owner to define the oracle. Insufficient basis to conclude FAIL.

### Exercise 2 — Assessing Independence

A test calls `calculateTotal` to get expected, then calls the same function via API and compares the two. Can this test detect bugs in the total calculation? Why?

**Self-check hint:** Unreliable because expected and actual may execute the same implementation and share the same defect. Compute expected using an independent approved formula or verified golden data, then compare with the API.

### Exercise 3 — Using Invariants Without Knowing Exact Values

Requirements do not specify exact shipping fees for a route, yet state fees cannot be negative. The system returns -1,000 VND. What can be concluded?

**Self-check hint:** You can conclude FAIL against the non-negative fee invariant if inputs, data, and conditions are valid. You cannot yet determine the exact right fee; an additional oracle is needed for the exact value.

### Exercise 4 — Metamorphic Relations

A shopping cart has no discounts, taxes, or extra fees. Propose two metamorphic relations to verify total calculation without prewriting expected values per cart.

**Self-check hint:** Reordering line items leaves total unchanged; doubling one line's quantity at fixed unit price increases total by that line's original value. State the assumption of no quantity-based discounts.

### Exercise 5 — Selecting Result Status

A test ran and returned an output differing from the tester's prediction. Later it emerged the policy doc used by the tester had expired; access to the new doc is not yet granted. How should it be concluded?

**Self-check hint:** INCONCLUSIVE if actual was observed without an active-version oracle; BLOCKED if missing the document halts further evaluation. Never record FAIL against outdated docs. Obtain the current source and re-run/re-evaluate.

## Key Takeaways to Apply

Before calling any result right or wrong, ask **"What basis do I rely on to know?"**. Expected results must come from an oracle that is authoritative, clear, properly versioned, and appropriately independent from the software under test. When basis is lacking, it is a gap needing clarification; when basis exists and actual violates it, it is a failure to log and investigate.

When a single exact outcome cannot be known, verify invariants, metamorphic relations, reference models, or structured evaluation criteria. Documenting what is known, what remains unknown, supporting evidence, and conclusion scope prevents both false alarms and missed defects.

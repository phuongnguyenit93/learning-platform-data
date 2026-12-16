# Independent Oracles, Cross-Checking Multiple Implementations, and Confidence Limits

A test case can only reach a reliable conclusion when the team knows which result is right and has a basis to determine it. This basis is called a **test oracle**. An oracle can be a confirmed rule, an independent calculation, a reference model, a standard, an approved result set, or a relation that results must always satisfy.

Difficulty arises when expected results are hard to compute upfront, or when the implementation itself can bias how the team creates reference results. If tests reuse the same calculation function, algorithm, or assumptions as the program under test, both can share a defect and still yield identical results. Cross-checking multiple implementations helps surface disagreements, yet does not automatically prove which side is right. Confidence depends on the independence of sources, algorithms, data, and evaluation methods.

This lesson presents how to build well-grounded oracles, cross-check multiple outputs, use metamorphic relations when no concrete answer key exists, and recognize limits that make a test conclusion insufficiently reliable.

After this lesson, learners can:

- Explain the role of an oracle in determining expected results.
- Distinguish an independent oracle from calling back into the implementation logic to self-verify.
- Use reference calculations, independent models, standards, and multiple implementations to cross-check results.
- Apply differential testing and metamorphic testing when no direct answer key exists.
- Assess correlated failures, numerical precision, non-determinism, and oracle confidence limits.
- Record oracle sources, assumptions, tolerances, evidence, and conclusion confidence levels.

## 1. Test Oracles and Expected Results

A test oracle is the mechanism or authoritative basis used to determine whether an actual result is right or wrong. An oracle can return a value directly, or specify a set of conditions the result must satisfy.

For example, for an order total calculation feature, the oracle may be a confirmed business formula. For a parser, the oracle may be a format standard. For a content recommendation feature, the oracle may be quality criteria evaluated by experts instead of a single output string.

Expected results are what the test case requires observing. The oracle is the basis enabling the team to determine those results. The two concepts are closely linked yet distinct: a test case records expected results, while the oracle explains why those results are considered correct.

### 1.1. What Questions Does an Oracle Answer?

A good oracle must clarify:

- Which inputs and initial state are being considered?
- Which rule or source governs behavior?
- Which outputs need to be compared?
- Which data states and side effects must be verified?
- Are multiple different results acceptable?
- If error margins or randomness exist, what are the acceptance bounds?

For example, "invoice calculated properly" is too vague as an expected result. A useful oracle must state how merchandise subtotal is calculated, discount eligibility conditions, fee calculation order, rounding rules, and currency units. When those rules are not yet confirmed, the team must clarify before reporting a defect.

### 1.2. Common Oracle Sources

| Oracle Source | Example | Points to Note |
|---|---|---|
| Requirements and acceptance criteria | Fee calculation rules, account lockout conditions | Need to verify version and authorized confirmer |
| Standards or contracts | Date/time formats, protocols, API contracts | Must use the exact applicable version and configuration |
| Reference calculation or model | Recomputing invoice total via independent formula | Must verify assumptions and order of operations |
| Reference implementation | An independent parser or library | May have its own bugs; must know provenance and trust level |
| Approved results | Golden output files, reviewed snapshots | May preserve old bugs or become stale |
| Invariants and metamorphic relations | Total quantity stays constant when reordering line items | Often verify only part of correctness |
| Expert or human evaluation | Content quality, comprehensibility | Requires criteria, evaluators, and disagreement resolution rules |
| Statistical distributions or thresholds | Error rates, forecast error, stability | Requires grounded sample size, assumptions, and thresholds |

No single source suits every problem. Choose an oracle based on the nature of the result and the risk of misjudgment.

## 2. Why Must Oracles Be Independent?

An independent oracle is an evaluation basis that does not rely entirely on the same logic or assumptions as the component under test. Independence reduces the risk of a defect repeating in both the system and the method used to determine expected results.

Suppose a discount feature uses `calculateDiscount()` to compute the payable amount. If a test calls that same function to compute the expected result and then compares it with the feature's output, the test only proves the same function returns the same value. If a threshold condition inside the function is wrong, actual and expected can both be identically wrong.

An independent oracle can recompute from confirmed rules using a simple spreadsheet, a separately written formula, or a business-approved golden dataset. The goal is to establish another evaluation path independent enough to have a chance of catching discrepancies.

### 2.1. Dimensions of Independence

Independence is not a binary yes/no property. Multiple dimensions must be considered:

| Dimension | Ways to Increase Independence | Risk When Shared |
|---|---|---|
| Rule source | Use confirmed, independently reviewed requirements or standards | Both code and oracle misunderstand the requirement |
| Algorithm | Use a different calculation method or model | Shared logic defect or shared wrong comparison sign |
| Implementation code | Use separate implementation reviewed by another person or team | Verbatim bug copied from main code |
| Libraries and platform | Limit shared dependencies in high-risk parts | Shared library bug or shared rounding rule |
| Data | Use independently created or verified reference data | Same bad dataset makes results look matching |
| Execution environment | Cross-check in a suitable, controlled environment | Same misconfiguration masks issues |
| Evaluation | Have independent reviewer or review process | Code author confirms own output using identical assumptions |

Two separate engineering teams or two completely isolated systems are not always necessary. For small calculations, an independent formula and a few hand-checked cases may suffice. For financial, medical, or safety systems, higher independence and provenance evidence for the oracle are needed.

### 2.2. Example: Computing an Invoice via Reference Calculation

Suppose the confirmed illustrative rules state:

1. Merchandise subtotal is the sum of quantity times unit price across each line.
2. If merchandise subtotal reaches 1,000,000 VND or more, apply a 10% discount on merchandise subtotal.
3. Shipping fee is 30,000 VND and is excluded from the discount calculation base.
4. Payable amount equals post-discount merchandise subtotal plus shipping fee.
5. No other taxes or fees apply in this example.

Test data contains two lines:

| Product | Quantity | Unit Price | Line Total |
|---|---:|---:|---:|
| A | 2 | 300,000 VND | 600,000 VND |
| B | 1 | 450,000 VND | 450,000 VND |
| **Merchandise Subtotal** | | | **1,050,000 VND** |

Independent calculation per rules:

- Discount = 1,050,000 × 10% = 105,000 VND.
- Merchandise subtotal after discount = 1,050,000 − 105,000 = 945,000 VND.
- Payable amount = 945,000 + 30,000 = **975,000 VND**.

The test can compare the system result against 975,000 VND while also checking intermediate components. If the system returns 972,000 VND, step-by-step comparison helps pinpoint whether the discrepancy occurred in subtotal, discount, or shipping fee.

The crucial point is that the reference calculation must be built from confirmed rules. If the oracle author assumes shipping is included in the discount base, the oracle is code-independent yet still business-incorrect.

### 2.3. Evaluator Independence

Independent evaluators can spot overlooked assumptions, especially when results involve business semantics or qualitative content. Evaluators should be given clear criteria and proper evidence, not merely a result the implementer deems correct.

For subjective outputs, multiple evaluators can be used, recording agreement levels and disagreement-resolution rules. If evaluators disagree, that is a signal to revisit criteria or add guidance; do not force all evaluations into one single number when the basis is unclear.

## 3. Cross-Checking Multiple Implementations

Cross-checking multiple implementations runs the same input through two or more implementations, models, or tools and compares results. This is commonly called differential testing. It is useful when generating expected results per input is hard, yet multiple independent implementations or comparable references exist.

For example, the same JSON document passes through two different parsers; the same expression is evaluated by two arithmetic libraries; the same query runs on two database engine versions. If outputs differ, the team has a case to investigate.

### 3.1. Cross-Checking Process

1. Select inputs and define the domain all implementations are expected to support identically.
2. Identify versions, configurations, and dependencies of each implementation.
3. Run the exact same data, initial conditions, and environment rules.
4. Normalize differences that are semantically insignificant per contract, if any.
5. Compare outputs, states, errors, and side effects.
6. Investigate every disagreement against authoritative standards or rule sources.
7. Save inputs causing disagreement and verified conclusions as regression tests.

Do not automatically treat a result as right merely because multiple implementations produce it. Cross-checking surfaces disagreements; authoritative oracles or independent analysis determine the right result.

### 3.2. Normalizing Before Comparison

Two outputs may differ in representation yet be equivalent in meaning. For example, property order in a JSON object may not matter if the contract does not specify ordering. Conversely, element order in an array may carry meaning and must not be arbitrarily normalized.

Before comparing, determine:

- Which fields must be identical.
- Which fields may differ while still remaining equivalent per contract.
- Whether time zones, number formats, property order, or whitespace require normalization.
- Which differences must be preserved because they affect behavior.

Overly broad normalization can hide bugs. For instance, stripping all timestamp fields before comparison hides wrong deadlines; sorting every array before comparison hides ordering bugs when order matters.

### 3.3. Example: Cross-Checking Two Data Processors

Suppose a CSV import system has two independent processors. The same file goes through both processors. The team compares:

- Accepted and rejected row counts.
- Parsed values of each field.
- Handling of delimiters, double quotes, and blank lines.
- Error locations and messages for malformed data.
- Record order if the contract requires preserving initial order.

If one processor accepts a row with an unclosed double quote while the other rejects it, that is a disagreement to check against the CSV standard and product contract. You cannot tell which processor is right solely from the count of agreeing implementations.

## 4. Limitations of Cross-Checking Multiple Implementations

### 4.1. Correlated Failures

Two implementations can share the same defect due to sharing wrong requirements, algorithms, libraries, data, or interpretations. Matching results then create a false sense of confidence.

For example, two tax calculation services use the same monetary library and both apply wrong rounding rules. They return identical results, yet both violate applicable regulations. Getting two identical results does not suffice to conclude correctness.

To reduce correlated failures:

- Confirm rules from authoritative sources independent of code.
- Use a different algorithm or calculation in the reference oracle.
- Check shared versions and libraries.
- Create independent test data, especially boundary cases and historically error-prone cases.
- Have implementations and conclusions reviewed by another person or team when risk is high.

### 4.2. Majority Voting Is Not Absolute Proof

If three implementations yield two identical results and one different result, majority can help prioritize which case to investigate first. Yet majority output is valid only when failure independence among implementations holds sufficiently and all implementations are expected to obey the same specification.

If all three copied the same faulty specification, the majority is still wrong. If two implementations share a buggy library, they are not two independent votes. If one implementation is certified to a standard while two others have unclear provenance, vote counts do not reflect trust levels.

Therefore, use voting as a signal to triage disagreements, not as a substitute for checking standards, requirements, or authoritative oracles.

### 4.3. Implementations Without Identical Contracts

Two versions may differ intentionally: one supports a new format, one uses a different configuration, or one runs in a compatibility mode. Before comparing, verify matching specification versions, input domains, and options. If contracts differ, a disagreement is not necessarily a defect.

### 4.4. Matching Results Do Not Prove All Cases Are Correct

Cross-checking only tests the inputs actually executed. Two implementations can agree on the current dataset while failing identically on an untested class. Differential testing results should be complemented with equivalence partitioning, boundary value analysis, property-based testing, and risk-focused scenarios.

## 5. When There Is No Direct Answer Key: Metamorphic Testing

For some features, knowing exact outputs upfront for every input is hard. For example, optimization algorithms, machine learning models, search, recommendations, or image processing can produce multiple valid outcomes. In such cases, you can check relations between results before and after transforming inputs. This approach is called metamorphic testing.

A metamorphic relation describes what must remain invariant or change predictably when the input is transformed. This relation does not necessarily provide the exact output for a single run; it provides a condition to check consistency across multiple runs.

### 5.1. Examples of Metamorphic Relations

| Feature | Input Transformation | Expected Relation |
|---|---|---|
| List sorting | Permute input order | Sorted result has the same elements and same key order; if stable, relative order of equal-key items is preserved per rules |
| Cart total calculation | Permute line item order | Total remains unchanged if no order-dependent rule applies |
| Case-insensitive search | Change query letter casing per normalization rules | Result set remains unchanged |
| Pagination | Increase page size while keeping filter and sort order | Merging pages matches full result set, with no duplicates or missing records |
| Encrypt then decrypt | Pass valid data through two inverse transforms | Restored output equals original data within supported format limits |
| Add a zero-quantity line | Add line not altering merchandise subtotal if rules allow qty 0 and no per-line fee | Total stays unchanged; line structure may still be saved per rules |

Every relation must be confirmed from specifications. For instance, order total may depend on order if policy applies discounts sequentially or picks one priority code. Do not apply a metamorphic relation solely because it sounds plausible.

### 5.2. Example: Testing a Sorting Function

Suppose the system sorts a transaction list in ascending chronological order. For an initial input, the system returns a list. Create a second input by reversing the order of the initial transactions. If both inputs contain the same element set and sort keys do not change, the outputs must have identical key ordering.

Verifiable conditions:

- Output element count equals input element count.
- Every input element appears exactly once in the output.
- Timestamp keys are non-decreasing from each element to the next.
- Two inputs differing only in initial order yield identical key order.
- If the contract requires stable sorting, elements with equal timestamps retain their initial relative order.

These relations can catch dropped elements, duplicated elements, wrong sort direction, or unintended dependence on input order. However, they do not prove the system uses the right time zone or timestamp field; specific oracles are still needed for those rules.

### 5.3. Metamorphic Relations Do Not Replace Oracles

A relation can hold across many cases yet still miss a constant defect. For example, a sum function consistently returns 1,000 VND less than reality. Permuting line items still yields the exact same wrong result, so the "sum invariant under permutation" relation still passes.

Therefore, combine metamorphic relations with independently computed golden results, invariants, boundary values, and differential testing. Metamorphic relations expand the number of testable inputs; they do not completely replace authoritative answers or rules.

## 6. Oracles for Non-Deterministic or Approximate Results

Not every system returns the same output for the same input. Systems may involve randomness, time-varying data, parallel execution, or probabilistic models. In those cases, the oracle must describe appropriate acceptance criteria instead of mechanically comparing exact strings.

### 6.1. Numerical Error and Tolerances

Floating-point arithmetic can introduce representation error. If the expected result is an approximate number, specify absolute tolerance, relative tolerance, or both per domain requirements.

- Absolute tolerance checks that deviation does not exceed a fixed amount.
- Relative tolerance checks deviation proportionally against the reference value.
- For values near 0, absolute tolerance is usually important because relative ratios can become unstable.

Do not pick a tolerance merely to flip a test to pass. Tolerances must be grounded in committed precision, standards, business requirements, or error analysis. For currency, clear representation and rounding rules by currency unit are typically required rather than arbitrary tolerances.

### 6.2. Random or Non-Deterministic Outputs

If outputs can differ across runs, specify which parts may vary and which must always hold. Checks may include:

- Mandatory constraints such as format, value domain, and non-violation of policy.
- Output distributions over multiple runs, if the specification defines a distribution or statistical threshold.
- Stability of key properties, even if detailed content differs.
- Reproducibility when fixing seed or data, if supported by the system.
- Consistency across versions or configurations under identical conditions.

For random outputs, a single run cannot establish rates or distributions. Determine run count, sample size, confidence level, and thresholds before execution. Without confirmed statistical criteria, only report observations and limits—do not claim the desired probability was met.

### 6.3. Time-Dependent and External-Data-Dependent Results

Results can vary with time, exchange rates, market data, configurations, time zones, or external services. For fair comparison:

- Fix the timestamp or use a mock clock when possible.
- Record data versions and configurations.
- Use mocked data or approved snapshots in repeatable regression tests.
- Clearly specify which fields may vary and which must remain stable.
- Do not use live external data as a fixed oracle unless provenance and timestamp are saved.

## 7. Oracles for Qualitative Outputs and Machine Learning Systems

For text content, images, recommendations, or probabilistic classification, a single answer key may not exist. Oracles can be evaluation rubrics, reference labels, constraint sets, or multi-expert reviews.

For example, a support-ticket classification system can be evaluated using:

- Reference labels assigned by specialists following agreed guidelines.
- Confusion matrix, precision, recall, and metrics aligned with the cost of each error type.
- Minimum thresholds across critical segments, rather than relying only on overall average accuracy.
- Mandatory constraint checks such as not exposing personal data in explanations.
- Stability evaluation when rephrasing text without changing meaning.

For generated text outputs, a rubric can assess factuality, relevance, completeness, format compliance, and safety. Include benchmark examples, scoring criteria, and procedures for handling evaluator disagreement. An aggregate score should not mask a critical failure on a mandatory criterion.

Human evaluation also has limits: evaluators may be biased, inconsistent, or under-informed. Risk can be reduced via clear guidelines, multiple independent evaluators, blinding output sources where appropriate, and checking inter-rater agreement. Do not treat a single individual's judgment as absolute truth.

## 8. Confidence Limits and Common Oracle Pitfalls

### 8.1. Oracle Shares the Same Bug as the System

If expected results are calculated using the same function or library as actual results, tests may miss shared bugs. Create an independent calculation or use a confirmed source.

### 8.2. Unclear or Outdated Specifications

An oracle can be implemented accurately yet rely on the wrong requirement version. Always record source, version, confirmation date, and assumptions. When policy changes, update the oracle and related tests.

### 8.3. Golden Master Recording Faulty Behavior

A golden master is a saved set of outputs used for comparison in subsequent runs. It helps detect unexpected changes, yet if the initial output contained bugs, the golden master preserves those bugs. Before accepting output as a reference, verify it against requirements or independent review.

### 8.4. Overly Strict or Overly Loose Comparison

Character-by-character comparison can trigger false failures on meaningless formatting differences. Excessive normalization can mask critical discrepancies. Define equivalence rules clearly before writing comparators.

### 8.5. Arbitrary Tolerances

Overly wide tolerances miss bugs; overly narrow tolerances cause false failures from normal numerical error. Base tolerances on committed precision and error analysis, documenting application rules and units.

### 8.6. Unrepresentative Data Samples

Two implementations may match on ordinary data yet both fail on boundary values, missing data, or extreme inputs. Complement cross-checking with equivalence partitioning, boundary values, abnormal data, and high-risk scenarios.

### 8.7. Disagreement Without an Arbitration Method

When two outputs differ, do not arbitrarily pick one. Record inputs, versions, configurations, and outputs; then compare against standards, rules, or an authorized owner. If arbitration is not yet possible, report an inconclusive status and conclusion limits.

## 9. Process for Building and Using Oracles

The following process can be applied to a test group:

1. **Define what needs concluding:** output, state, invariant, distribution, or qualitative quality.
2. **Choose an authoritative source:** appropriate requirement, standard, contract, model, or expert.
3. **Evaluate independence:** check whether the oracle shares algorithms, code, data, libraries, or assumptions with the system.
4. **Define comparison rules:** exact equality, semantic equivalence, within tolerance, or by distribution.
5. **Select data:** include representative classes, boundary values, abnormal data, and risky cases.
6. **Execute and collect evidence:** save inputs, outputs, state, versions, configurations, and timestamps.
7. **Analyze disagreements:** inspect the oracle, environment, and each implementation; do not assume majority is right.
8. **Assess limitations:** log untested cases, unconfirmed assumptions, and confidence levels.
9. **Save regression tests:** turn arbitrated cases into repeatable tests and version-control the oracle.

### 9.1. Documenting Oracle Provenance

For each important oracle, document:

- ID and purpose description.
- Rule source, version, and confirming person or team.
- Formula, model, reference implementation, or rubric used.
- Components shared with the system under test.
- Normalization rules, tolerances, and comparison conditions.
- Reference data, creation time, and update process.
- Known limitations and unconfirmed assumptions.

This information helps others understand why a result is deemed correct and re-evaluate it when context changes.

## 10. Example Combining Independent Oracle and Differential Testing

Consider a shipping fee calculation feature. Confirmed rules: base fee 20,000 VND; each kilogram over 2 kg adds 5,000 VND; total weight is rounded up to whole kilograms before computing excess; the example assumes no free-shipping rules or other charges.

For a weight of 3.2 kg:

1. Round up to 4 kg.
2. Excess over 2 kg is 2 kg.
3. Shipping fee = 20,000 + 2 × 5,000 = **30,000 VND**.

The team can compare three sources:

| Source | How Result Is Produced | Purpose |
|---|---|---|
| System under test | Call fee calculation API | Actual result |
| Reference oracle | Manual calculation or independent formula from confirmed rules | Correctness evaluation |
| Second implementation | An independent fee calculator used in test tooling | Detect disagreements across many inputs |

Also select weights 1.99 kg, 2 kg, 2.01 kg, 2.99 kg, 3 kg, and 3.01 kg to test the 2 kg threshold and rounding boundaries. If the main system and the second implementation both return 25,000 VND for 3.2 kg due to rounding down, while the reference oracle returns 30,000 VND, the team must investigate whether both implementations share a wrong rounding defect. If all three disagree, record the disagreement and reconcile against the source rules before concluding.

This example shows that three sources improve discrepancy detection, yet the reference source still requires confirmation. If the "round up" rule has not been approved by the business, it cannot yet serve as the basis for conclusions.

## 11. Common Misconceptions

**"Two implementations produce the same result, so the result is right."** They can suffer correlated failures. Check rule sources, algorithms, libraries, and shared data.

**"With three implementations, the majority is always right."** Voting only helps when independence and shared-specification assumptions hold. Majority does not replace an authoritative oracle.

**"Golden master is the right standard."** A golden master records existing output. Output must be verified before being accepted as the reference.

**"Metamorphic testing gives the exact answer key."** It checks relations across multiple runs. A consistently wrong result can still satisfy the relation.

**"All outputs must be identical."** Some formatting or random differences are permitted by contract. Define semantic equivalence and appropriate tolerances.

**"Smaller tolerance is always better."** Tolerances must reflect committed precision. Too small causes false failures; too wide misses defects.

**"An independent oracle means building a second full system."** In many cases, an independently verified formula, standard, or calculation suffices. Independence should match risk.

## 12. Knowledge Self-Check

1. Why might a test that calls back into the system's own calculation function to produce expected results miss a defect?
2. Two CSV processors yield different results. Can you conclude which processor is right solely because one result appears more often?
3. A sorting function produces the same result when input order is reversed. What does this relation verify and what does it miss?
4. When comparing two JSON outputs, why is it necessary to define which fields may be normalized?
5. Why must a golden master be verified before being used as an oracle?
6. For probabilistic outputs, what information must be defined before using statistical thresholds to conclude?

**Answer hints:**

1. Actual and expected can share the same buggy logic and return the same wrong result; an independent calculation or rule source is needed.
2. No. Reconcile against authoritative standards or contracts; majority can share correlated failures.
3. It checks independence from input order with respect to the sort key, but does not prove the sort key or sort direction is right.
4. Overly broad normalization can mask meaningful bugs; overly strict comparison can report false failures on inconsequential differences.
5. Because a golden master can preserve wrong behavior or old bugs; it must be verified against requirements or independent review.
6. Thresholds, sample size, number of runs, data conditions, confidence level, and grounded statistical assumptions are required.

## 13. Key Takeaways When Building Oracles

- An oracle is the basis determining the right result; expected results are what the test case must observe.
- Prioritize authoritative rule sources and calculations independent of the logic under test.
- Cross-check multiple implementations to surface disagreements, then arbitrate using standards or grounded sources.
- Watch for correlated failures before trusting matching outputs or majority voting.
- Use metamorphic relations when no direct answer key exists, while recognizing that relations do not prove absolute correctness.
- Specify tolerances, randomness, timing, and equivalence rules before comparing.
- Document provenance, version, assumptions, evidence, and confidence limits of the oracle.

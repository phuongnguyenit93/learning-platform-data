# Designing Relations Between Original and Transformed Inputs

In many systems, knowing the exact right output for a complex input is very difficult. A calculation with many rules, a forecasting model, or a processing flow depending on multiple services may lack a simple oracle to determine every single output value. Even so, we often know **the relationship that outputs must preserve** when inputs are transformed in a controlled way.

Metamorphic testing exploits that very relationship. Testers choose a source input, generate one or more new inputs via a defined transformation, run the same system, and verify the relationship between the results. Instead of needing to know the entire exact output, the test verifies a property such as invariance, monotonicity, additivity, symmetry, or idempotency.

Within **VALIDATION_TESTING_TEST_DESIGN**, a test still requires inputs, applicability conditions, expected results, and traceability to requirements. Therefore, metamorphic relations must be designed as explainable and reproducible test rules—not post-hoc guesses made after observing outputs. This article guides how to design relations between original and transformed inputs, define applicability domains, select output projections for comparison, and turn relations into test cases.

## 1. Three Components of a Metamorphic Relation

A basic metamorphic test has three components:

1. **Source input:** initial data belonging to the domain supported by the system.
2. **Input transformation:** rule for creating a new input from the source input, such as reordering elements, increasing a value, or repeating the same request.
3. **Metamorphic relation:** condition that the source output and transformed output must satisfy.

Let the system under test be `f`, the source input be `x`, and the transformation be `T`; we have two executions:

\[
y = f(x), \qquad y' = f(T(x))
\]

The metamorphic relation is written generally as:

\[
R(y, y') = R(f(x), f(T(x)))
\]

In simple cases, the relation may require both outputs to be equal. However, many relations require the output to scale by a factor, preserve a property, or follow a specific ordering. Therefore, never assume every transformation must produce the same result.

### 1.1. Distinguishing the Transformation from the Expected Relation

The transformation describes how the input changes. The expected relation describes what must hold between the outputs. Both parts must be recorded separately.

Example with a cart subtotal calculation feature:

- Source input: cart containing two line items.
- Transformation: swap the order of the two line items.
- Expected relation: cart total does not change if pricing policy is order-independent.

The transformation is "swap order"; the relation is "totals are equal". Writing only "test swapping list" without stating which output property stays invariant leaves the test without a clear oracle.

### 1.2. Relations Do Not Have to Be Equality

Some examples:

| Input Transformation | Expected Relation Between Outputs |
|---|---|
| Swap line-item order | Total amount unchanged if order has no semantic meaning |
| Increase quantity from `q` to `2q` | Pre-discount line amount doubles if unit price and rate table stay constant |
| Increase weight in a monotonic fee table | Fee does not decrease if other conditions stay unchanged |
| Repeat request with the same idempotency key | Only one business transaction occurs and no duplicate side effects are produced |
| Normalize non-semantic whitespace in a query | Search results are equivalent per normalization policy |

Relations must originate from requirements, contracts, or verified invariants. Do not infer on your own that two inputs "look similar" so the system must return identical results.

## 2. Selecting Suitable Source Inputs

The source input is the baseline for creating transformed inputs and comparing results. If the source input is invalid, unstable, or contains state of unclear origin, the tested relation may become meaningless.

A good source input should:

- Belong to the supported data domain and structure.
- Have clear preconditions, including actor, permissions, and current state.
- Be small enough to understand easily while still triggering the target feature.
- Contain no unrelated factors that alter results.
- Be reproducible via recorded fixtures or prepared data.
- Have observable outputs and predetermined data portions for comparison.

### 2.1. Avoid Source Inputs in Transition Zones Unless Controlled

Values right at boundaries, states near deadlines, or transactions being processed asynchronously can be useful, yet they easily make metamorphic relations hard to interpret. If a transformation pushes an input across a business boundary, the output may legitimately change per policy and no longer satisfy the expected invariant relation.

For example, if a cart receives a discount when the subtotal reaches 500,000 VND, doubling quantity could push the cart from below the threshold to above it. In that case, the final payable amount does not necessarily double because the promotion activates. If you want to test a linear relation, select inputs so both source and transformed inputs stay within the same pricing tier, or compare only the pre-discount subtotal.

### 2.2. Record Initial State and History

For stateful systems, the input is not just the request. It also includes data state, transaction history, clock, configuration, and dependent service state.

When running the two branches of a metamorphic test, use two independent yet equivalent fixtures or reset both to the same baseline. If the first run modifies inventory or counters, the second run must not use state that was unexpectedly mutated.

## 3. Designing Input Transformations

A transformation should be specific enough to generate new inputs repeatably. Each transformation must state:

- Which part of the input is modified.
- Which parts must remain unchanged.
- Conditions ensuring the transformed input remains valid.
- Boundaries or limits that must not be crossed.
- Which part of the output will be compared.

### 3.1. Permutation

Permutation changes the order of elements in a set or list while keeping the exact elements and their values.

Example: changing the order of line items in an order. If the summation rule does not depend on line order, totals before and after permutation must be equal. You can compare total price, tax, and total quantity; if the system preserves display order, do not require the entire response to match verbatim.

Applicability conditions:

- Order carries no business meaning.
- No priority rules, position-based promotions, or "first-line" processing exist.
- Line items have stable identifiers for reconciliation.

### 3.2. Scaling Up or Down

A scaling transformation adjusts a numeric value by a factor, such as increasing quantity from `q` to `kq`. The output relation may be linear or monotonic depending on the rules.

For example, pre-tax line amount equals unit price multiplied by quantity. If unit price is fixed with no price tiers, doubling quantity must double the pre-tax line amount.

Applicability conditions:

- Transformed quantity stays within valid limits.
- Does not exceed inventory or quotas that alter behavior.
- Does not trigger tiered discounts or flat fees.
- Compares the exact linear quantity, not a total already affected by non-linear policies.

### 3.3. Monotonic Increase or Decrease

A transformation increases or decreases an ordered factor, such as weight, distance, or usage level. The relation may simply require the output not to decrease or not to increase.

For example, if a shipping fee schedule specifies fees do not decrease as distance grows within the same zone and method, you can pick two distances `d1 < d2` and verify `fee(d1) <= fee(d2)`. If the fee schedule splits zones or imposes fee caps, constrain the test within the same zone and account for cap conditions.

### 3.4. Element Addition or Removal

A transformation adds or removes an element in a list. The output relation may state that the sum increases by the new element's contribution, item count shifts by one, or an unrelated attribute stays preserved.

For example, adding a line item with a known value to a cart. Without flat fees, order-level promotions, or quantity limits, the pre-tax subtotal must increase by the exact amount of the new line.

### 3.5. Representation Normalization

A transformation alters representation while preserving meaning per contract, such as leading/trailing whitespace, letter casing, or equivalent Unicode forms.

For example, if a search API specifies keywords are normalized by trimming leading/trailing spaces, queries `"laptop"` and `" laptop "` must yield the same result set after normalization. Do not apply this relation if whitespace is meaningful or search policy has not specified trimming.

### 3.6. Request Repetition

A transformation repeats the same request or resends a request with the same idempotency key. The relation usually applies to operations designed as idempotent: final business state and side effect counts must not be duplicated.

For example, sending two payment creation requests with the same idempotency key must create at most one payment transaction. Verify both the returned response, stored transaction count, and external service call count per contract.

## 4. Defining Output Relations

The output relation is the most critical part of the test. Specify which data must match, which data is allowed to differ, and how comparison works.

### 4.1. Invariance Relation

A property remains unchanged after transformation:

\[
g(f(x)) = g(f(T(x)))
\]

Where `g` selects the observable output projection. For instance, after permuting line items, total price stays the same even though returned list ordering may differ.

### 4.2. Linear or Proportional Relation

The output scales by a known factor:

\[
g(f(T_k(x))) = k \cdot g(f(x))
\]

Use only when the rule is truly linear within the target domain. Flat fees, rounding, tiered taxes, and discounts can break this relation.

### 4.3. Monotonic Relation

If an input increases under an ordering, the output must not decrease or must not increase:

\[
x_1 \leq x_2 \Rightarrow g(f(x_1)) \leq g(f(x_2))
\]

This relation does not require knowing exact output values. Clearly specify the domain, compared metric, and exceptions such as caps, floors, or pricing zones.

### 4.4. Additive Relation

The output of combined data relates to individual partial results. For example, cart pre-tax subtotal equals the sum of individual line pre-tax subtotals when no order-level adjustments apply.

Do not assume `f(A + B) = f(A) + f(B)` by default. This relation can fail when flat fees, order-total discounts, limits, threshold taxes, or order-level rounding exist. Specify the exact output fields and rule application order.

### 4.5. Idempotent Relation

Repeating an operation with the same idempotency identifier does not multiply business effects:

```text
state_after(first_request) = state_after(replay_same_request_with_same_key)
```

This is a relation over state and side effects, not merely responses. Two responses may differ in metadata like timestamps or an "already processed" flag while only one transaction is created.

### 4.6. Equivalence After Normalization

If two inputs are specified as equivalent after normalization `N`, then:

\[
N(x) = N(T(x)) \Rightarrow g(f(x)) = g(f(T(x)))
\]

Explicitly define the normalization function and compared output projection. Do not strip meaningful differences such as leading zeros in identifiers or internal whitespace in strings if the contract requires preserving them.

## 5. Conditions and Limits of Metamorphic Relations

A relation typically holds only within a specific domain. Without documenting applicability conditions, tests may report false failures or miss real defects.

For each relation, specify:

- **Domain:** the set of inputs where the relation is expected to hold.
- **Preconditions:** required state, actor, configuration, and history.
- **Transformation validity:** whether the transformed input remains valid.
- **Exclusions:** conditions where the relation does not apply, such as tiered promotions or inventory caps.
- **Output projection:** output fields or attributes being compared.
- **Tolerance:** allowable error margin if numeric outputs involve rounding or approximation.
- **Side effects:** data or actions beyond the main output that must be checked.

### 5.1. Do Not Let a Transformation Cross an Unintended Business Boundary

Suppose shipping fees increase with distance within the same zone. If the transformation moves distance from an inner-city zone to a suburban zone, the fee schedule may switch formulas. Global monotonicity may no longer hold. There are two options:

1. Constrain both source and transformed inputs within the same zone to test intra-zone rules.
2. Design a separate relation for zone transitions based on inter-zone policy.

Do not keep the old relation and apply it outside its verified domain.

### 5.2. Handling Floating-Point Numbers and Rounding

For numeric outputs, strict equality may be inappropriate due to representation error or rounding rules. Choose the comparison approach:

- Compare integers in smallest currency units, such as VND or cents, if specified by the system.
- Compare with absolute or relative tolerance if algorithms use floating-point approximations.
- Compare after applying the exact business rounding rule.
- Never use arbitrarily large tolerances that obscure meaningful discrepancies.

For currency, define storage unit, precision, and rounding point clearly. If requirements specify per-line rounding before summing, do not replace that with summing exact floats and rounding only once at the end.

## 6. Example: Designing Relations for Cart Calculation

Suppose a system calculates line amounts as unit price times quantity, then computes tax per policy. Within this example's scope, there are no tiered discounts, flat fees, or inventory limits.

### 6.1. Line-Item Permutation Relation

**Source input:**

```json
{
  "items": [
    { "sku": "A", "unitPrice": 10000, "quantity": 2 },
    { "sku": "B", "unitPrice": 15000, "quantity": 1 }
  ]
}
```

**Transformation:** swap the order of the two elements in `items`.

**Expected relation:** pre-tax subtotal and total quantities by SKU remain unchanged. If the API returns the list in input order, response ordering may change; do not compare the entire JSON via string equality.

| Test ID | Input | Checked Relation |
|---|---|---|
| MR-CART-01A | A then B | Save subtotal and quantities by SKU as source output |
| MR-CART-01B | B then A | Subtotal and quantities by SKU must match 01A |

### 6.2. Quantity Scaling Relation

**Source input:** SKU A with unit price 10,000 VND, quantity 2.

**Transformation:** increase quantity to 4, keeping unit price and other conditions fixed.

**Expected relation:** pre-tax line amount doubles. Do not require final payable total to double if rounded taxes or order-level promotions fall outside the assumption scope.

### 6.3. Conditional Additive Relation

If pre-tax subtotal is defined as the sum of line amounts with no order-level adjustments, you can compare:

\[
subtotal(cart) = \sum_{i=1}^{n} lineSubtotal(item_i)
\]

A transformation adding a new line item of amount `v` must increase `subtotal` by exactly `v`. If the system has flat fees or order-level discounts, apply this relation strictly to the `subtotal` field prior to those adjustments.

## 7. Example Relations for Search and Text Processing

Suppose a search contract specifies that queries have leading/trailing whitespace trimmed and search is case-insensitive.

| Component | Content |
|---|---|
| Source input | `query = "Laptop"` |
| Transformation T1 | `query = " laptop "` |
| Transformation T2 | `query = "LAPTOP"` |
| Preconditions | Same user, filters, index data, and snapshot timestamp |
| Relation | Normalized result ID sets are identical |
| Evidence | ID lists, total hit count, and applied filters |

If the system supports phrase search, Vietnamese diacritics, or accent sensitivity, those transformations require separate rules. Do not generalize that every change in case, accents, or whitespace must preserve results.

## 8. Example Idempotent Relation for Business Operations

Suppose a payment creation API supports `Idempotency-Key`. The source input is a valid request with key `PAY-REQ-1001`. The transformation resends the exact same request with the same key within the contract-defined window and conditions.

Relations to check:

- Only one business transaction is created.
- The same request does not issue another charge command to the payment provider.
- Final order status matches the status after the first processing.
- Subsequent responses may indicate the result was already processed, yet must point to the exact same transaction result per contract.

Tests must use an independent fixture and check transaction count, transaction reference, integration call count, and order status. Sending the same payload with a different idempotency key is a different scenario; do not apply the "only one transaction" relation if the contract allows each key to create a separate request.

## 9. Structuring a Metamorphic Test Case

A test case can follow this template:

| Field | Information to Record |
|---|---|
| Test ID | Unique identifier, e.g. `MR-CART-01` |
| Requirement ID | Basis requirement or invariant |
| Source input | Complete initial input or fixture ID |
| Transformation ID | Transformation name and version |
| Transformation rule | Rule generating the transformed input |
| Preconditions/domain | Domain, state, actor, configuration, and limits |
| Transformed input | Data after transformation |
| Output projection | Fields or properties extracted from both outputs |
| Metamorphic relation | Relation that must hold between both outputs |
| Tolerance | Comparison rule for numeric or approximate outputs |
| Side-effect checks | Additional effects to verify |
| Evidence | Requests, responses, fixtures, logs, correlation IDs, and comparison report |
| Conclusion | Pass, fail, or inconclusive; state rationale |

### 9.1. Data-Structure Representation Template

```yaml
test_id: MR-CART-01
requirement_id: REQ-CART-012
source:
  fixture_id: CART_TWO_LINES
transformation:
  id: TRANSFORM_ITEM_ORDER
  rule: Reverse the order of items; preserve every item field
preconditions:
  - Item order does not affect pricing policy
  - Same catalog and tax configuration
outputs:
  projection:
    - subtotal
    - quantities_by_sku
relation:
  type: invariant
  assertion: source.subtotal == transformed.subtotal AND source.quantities_by_sku == transformed.quantities_by_sku
evidence:
  - source_response
  - transformed_response
  - comparison_report
```

This example illustrates how to describe it. In actual tests, comparison expressions must use the test framework's syntax and properly handle data types, ordering, rounding, and output formats.

## 10. Designing Multiple Transformations from One Source Input

One source input can yield multiple variants. Each variant should be uniquely identified so that when a relation fails, the team knows which transformation exposed the bug.

Example with a search query:

| Transformation ID | Change | Expected Relation | Condition |
|---|---|---|---|
| T-TRIM | Add leading/trailing spaces | Result set unchanged | API specifies trimming |
| T-CASE | Change uppercase/lowercase | Result set unchanged | Search is case-insensitive |
| T-REPEAT | Repeat final character | No default invariant relation | Exploratory response check only, do not assert identical results |
| T-FILTER | Add defined filter | Filtered results are subset of source results | Filter only excludes items |

Not every change requires an invariant relation. For T-REPEAT, you might simply verify valid handling without crashes and contract-compliant responses. Do not force a metamorphic relation when the specification does not support it.

### 10.1. Relations Across Multiple Transformations

If two transformations are independent and the applicability domain allows, each can be tested individually or combined. For instance, trimming whitespace and changing case can be applied in either order. If the normalization policy specifies these two operations commute, results after `T_case(T_trim(x))` and `T_trim(T_case(x))` must be equivalent after normalization.

However, do not assume every transformation commutes or composes cleanly. One normalization might discard information needed by the next. Document ordering and composition as separate rules when those are requirements to verify.

## 11. Controlling State, Randomness, and Asynchronous Execution

Metamorphic testing usually requires at least two runs for comparison. If environment or state mutates between runs, output differences may not stem from the transformation.

### 11.1. Using Equivalent Fixtures

For stateful systems, create two data copies from the same baseline. Run the source input on fixture A and the transformed input on fixture B. Do not run sequentially on the same entity if the first execution alters state affecting the second, unless that state change itself is part of the relation under test.

### 11.2. Pinning Sources of Variance

- Freeze the clock or use simulated time.
- Pin the seed if the system uses randomness.
- Use identical configuration versions, feature flags, and reference data.
- Stub or sandbox external services if deterministic comparison is required.
- Wait for completion via observable state or events with a finite timeout.
- Log build, environment, requests, responses, and correlation identifiers.

### 11.3. When Outputs Are Stochastic

Some recommendation, ranking, or approximation systems produce non-deterministic outputs. Do not demand identical results across two runs if the contract does not guarantee determinism. Design relations over statistical properties or specified bounds, such as keeping error rates below a threshold over N runs or keeping outputs within an allowed range.

When using statistical relations, record iteration counts, seeds, confidence levels, or acceptance criteria per the chosen method. A single run is insufficient to conclude a probability distribution has shifted.

## 12. Analyzing Metamorphic Relation Failures

When a relation is not satisfied, do not immediately conclude the product has a defect. First determine the cause:

1. Did the transformation keep the input inside the valid domain?
2. Were the relation's preconditions met on both runs?
3. Did any hidden factor change, such as data, time, cache, or external services?
4. Was the compared output projection aligned with the relation?
5. Did rounding errors, ordering, or unrelated metadata cause the comparison to fail?
6. Is the relation actually required or approved?

If the relation is confirmed and conditions hold, save the input pair, both outputs, fixtures, configuration, and evidence. Then shrink the input or transformation to find the minimal case still breaking the relation.

### 12.1. Classifying Outcomes

| Outcome | Meaning | Action |
|---|---|---|
| Pass | Relation holds during the run | Save evidence and baseline |
| Fail | Relation is confirmed but outputs violate it | File defect and create regression test |
| Invalid transformation | Transformed input violates schema or domain | Fix transformation or move to a dedicated negative test |
| Preconditions not met | State or applicability conditions are wrong | Fix fixture or mark run invalid |
| Inconclusive | Noise, randomness, or insufficient evidence | Repeat under control or design a better-suited relation |
| Specification gap | No basis to determine expected relation | Clarify requirement before concluding |

## 13. Combining Metamorphic Relations with Other Test Design Techniques

Metamorphic testing complements other techniques:

- **Equivalence partitioning:** choose a representative source input from a partition, then transform it to check policy-based equivalence.
- **Boundary value analysis:** pick inputs near boundaries and test relations strictly within the domain where the rule remains valid.
- **Decision tables:** determine which conditions must stay fixed and which may vary to test a relation.
- **State transition testing:** create two equivalent histories or alter one event to verify state relations.
- **Risk-based testing:** prioritize relations involving money, permissions, critical data, uniqueness, and integrations.
- **Property-based testing:** generate many source inputs and apply defined transformations; shrink and save every violation.

For instance, for the rule "each idempotency key creates only one transaction", property-based testing can generate numerous valid requests and apply the repeat-with-same-key transformation. Checks must inspect transaction counts and side effects, not just responses.

## 14. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Not separating transformation and expected relation | Unclear what the test proves | Record transformation and relation in separate fields |
| Assuming two inputs must yield identical outputs | False failures when rules allow output variation | Specify the exact relation: invariant, proportional, monotonic, or idempotent |
| Omitting applicability domain | Transformation crosses thresholds or other policies | Document domain, preconditions, and exclusions |
| Comparing the entire response | Unrelated metadata or ordering fails tests | Select output projection and normalize before comparing |
| Using unstable source inputs | Differences do not come from transformation | Pin fixtures, clock, seed, and configuration |
| Running both branches on mutated state | First run skews second run's results | Use independent fixtures or reset baseline |
| Ignoring rounding and numerical error | Arithmetic relations falsely fail or mask bugs | Define units, tolerance, and rounding rules |
| Applying linear relations out of domain | Misses flat fees, tiered discounts, or limits | Restrict domain or design a separate relation |
| Treating every failure as a defect | Fails to separate product, fixture, and spec issues | Classify invalid transformations, precondition failures, and spec gaps |
| Not turning findings into regression tests | Bugs can reappear | Save input pairs, relations, evidence, and test ID |

## 15. Design Workflow and Checklist

1. **Select a rule or requirement:** identify the property to verify and its approval source.
2. **Choose a source input:** ensure it is valid, representative, and reproducible.
3. **Define the domain:** record preconditions, state, limits, and exclusions.
4. **Choose the transformation:** specify modified fields, new values, and preserved parts.
5. **Define the output relation:** choose compared attributes and appropriate relation type.
6. **Specify projection and tolerance:** ignore unrelated metadata and apply proper arithmetic rules.
7. **Prepare two runs:** use equivalent fixtures with identical build, configuration, and environment.
8. **Execute and compare:** record outputs, side effects, and correlation evidence.
9. **Analyze deviations:** distinguish defects, invalid transformations, missing preconditions, and spec gaps.
10. **Trace and maintain:** link the test to requirements, transformation ID, relation ID, and preserve regression cases.

Before finalizing the design, verify:

- Is the source input valid and representative?
- Is the transformation reproducible and within the supported domain?
- Are unrelated conditions held constant?
- Is the output relation sourced from verified requirements or invariants?
- Is the exact output projection for comparison defined?
- Are rounding, precision errors, and unrelated metadata handled properly?
- Do both runs share equivalent state and configuration?
- Are side effects and persisted data checked where needed?
- Can failures be classified and shrunk?
- Does the test have an ID, evidence, and full traceability links?

## 16. Conclusion

Designing relations between original and transformed inputs requires clearly specifying three elements: source input, transformation, and metamorphic relation. The transformation produces a new input within the supported domain; the relation describes how outputs must stay invariant or change according to verified rules.

Choose stable source inputs, state domains and preconditions explicitly, define output projections to compare, and control state across runs. Relations can be invariant, linear, monotonic, additive, idempotent, or equivalent after normalization—each with its own limits. When a relation fails, analyze conditions, shrink the case, and turn verified findings into reproducible regression tests traceable to requirements.

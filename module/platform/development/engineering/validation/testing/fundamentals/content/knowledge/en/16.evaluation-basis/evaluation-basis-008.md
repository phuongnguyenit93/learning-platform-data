# Avoiding Copying the Algorithm Under Test to Generate Expected Results

> **Learning Objectives:** After this lesson, learners can (1) explain the role of test oracles and expected results in evaluating a test case; (2) recognize risks when tests reuse the product's own function, algorithm, library, or formula to compute expected results; (3) explain common-mode failure when code and tests share the same bug; (4) select independent expected sources from specifications, business rules, golden data, approved examples, invariants, or metamorphic relations; (5) design simple reference models independent of the implementation; (6) apply known-answer, differential, property-based, and metamorphic testing when exact outputs are hard to determine; (7) properly handle numeric tolerances, randomness, and state; and (8) review tests to ensure expected results are grounded, explainable, and traceable.

This lesson belongs to the **Evaluation Basis** chapter of module **VALIDATION_TESTING_FUNDAMENTALS**. The module establishes software testing fundamentals from distinguishing *error – defect – failure*, *verification – validation*, test levels, and test types through test case design, data/environment preparation, choosing manual or automated testing, defect logging, and risk-based coverage evaluation. This lesson focuses on a crucial principle of test design: **expected results must rest on a basis independent from how the implementation under test computes them**.

## 1. Why Must Expected Results Be Independent?

A test case typically contains inputs, preconditions, actions, and expected results. During execution, the test compares actual results with expected results to decide pass or fail. If expected results are computed using the very algorithm under test, the comparison can become meaningless.

For example, a product has a discount function. The test author calls that same function a second time to generate expected:

~~~ts
const actual = calculateDiscount(order);
const expected = calculateDiscount(order);

expect(actual).toEqual(expected);
~~~

The test is almost certain to pass if two calls behave alike, even when the calculation is wrong. It only verifies that one call matches another call, not whether results follow business rules.

A subtler variation copies the exact formula into a test helper:

~~~ts
function expectedDiscount(subtotal: number, rate: number) {
  return Math.round(subtotal * rate);
}

const actual = calculateDiscount(subtotal, rate);
expect(actual).toBe(expectedDiscount(subtotal, rate));
~~~

If both implementation and helper share the same flawed formula, the test still passes. Two snippets sit in different files yet lack logical independence.

**Expected results must be derived from a basis distinct from the algorithm under test.** That basis can be approved requirements, business rules, decision tables, golden data, independently calculated examples, invariants, or a reference implementation using a different approach.

### 1.1. What Is a Test Oracle?

A **test oracle** is a source or mechanism that determines the correct result for a check. An oracle can supply:
- concrete output values;
- system states to reach;
- permitted or forbidden side effects;
- invariant conditions that must always hold;
- relationships between inputs and outputs;
- ways to judge outcomes when no single exact value exists.

The expected result is the specific outcome used by the test for comparison; the test oracle is the basis or mechanism determining that outcome.

Example:
- Oracle: coupon policy approved by the PO.
- Expected: an order right at the 500,000 VND threshold qualifies and receives a 50,000 VND discount per illustrative rule.
- Test: create an order with that data, call the API, and verify response, total, coupon status, and usage history.

A good oracle must fit the objective, be reliable, explainable, and avoid depending on the suspect code path.

### 1.2. Common-Mode Failure Risk

**Common-mode failure** occurs when two components expected to cross-check each other fail from the same underlying cause or wrong assumption. In testing, implementation and test oracle can share:
- the same formula;
- the same helper function;
- the same library;
- the same wrong constant;
- the same unverified data table;
- the same date/time parsing logic;
- the same misunderstood rounding rule.

When that happens, tests lose independence and shared defects stay hidden.

~~~mermaid
flowchart TD
  A["Misunderstood business rule"] --> B["Implementation uses flawed formula"]
  A --> C["Test helper copies identical formula"]
  B --> D["Wrong actual output"]
  C --> E["Equally wrong expected output"]
  D --> F{"Compare actual with expected"}
  E --> F
  F --> G["Test may PASS despite wrong behavior"]
~~~

For example, the specification says "customers who already used it once cannot reuse it," yet both code and tests interpret eligibility as usage count less than or equal to the limit. Passing tests do not prove policy is met; they only prove both components share one assumption.

### 1.3. What Needs to Be Independent?

Not every line of test code has to differ from the implementation. What matters is that **the basis deciding right from wrong** is not mechanically copied from the logic under test.

Consider independence for:
- rule and expected sources;
- data calculation or transformation logic;
- libraries used to compute results;
- reference data;
- conditions and thresholds;
- verified states and side effects.

Test frameworks, assertion libraries, or HTTP clients can be shared with the system when appropriate. Risk lies in sharing the exact result-producing logic the test aims to verify.

## 2. Ways Expected Creation Easily Loses Independence

### 2.1. Re-Calling the Function Under Test

This is the most direct case: actual and expected come from the same function or method. The test lacks an external source of truth.

**Avoid:**

~~~ts
const expected = pricingService.calculateTotal(cart);
const actual = await checkoutApi.getTotal(cart);

expect(actual.total).toBe(expected);
~~~

If the API and pricingService share the same buggy algorithm, comparing them detects no defect.

A better approach draws expected results from business-verified examples or an independent result table:

~~~ts
const expected = {
  subtotal: 500000,
  discount: 50000,
  total: 450000
};

const actual = await checkoutApi.getTotal(cart);

expect(actual).toEqual(expected);
~~~

Numbers in examples must derive from approved rules, never copied from current product output and assumed right.

### 2.2. Copying the Algorithm Verbatim into a Test Helper

Moving code into another file creates no independence if logic remains identical. For example:
- product uses binary search;
- test helper also copies binary search with identical boundary conditions;
- both skip the final element due to the same off-by-one bug.

Or:
- product computes tax using a conditional chain;
- test helper copies the same branches in the same order;
- both omit a tax bracket.

A reference model can be written in code, yet should use a simpler, distinct approach grounded in independent rules. Later sections show how.

### 2.3. Sharing a Library or Wrapper Containing the Same Defect

If the product uses Library A to parse timestamps and the test also uses Library A to compute expected values, tests can miss bugs in how Library A handles time zones or daylight saving time.

Example:
- Implementation parses date strings with Library X.
- Test computes expected with Library X under the same locale/time zone.
- Both interpret a timestamp in the wrong time zone.

When testing libraries or integrations, cross-check against independent reference data, known-answer vectors, approved rules, or a separate tool with distinct provenance.

### 2.4. Taking Current Output as Expected Without Verification

Snapshots or golden masters can be useful, yet if a team merely runs the current implementation, saves outputs, and calls them expected, existing defects get frozen into the standard.

Example:
1. Run fee calculation function.
2. Save result to snapshot file.
3. Future runs compare output against snapshot.
4. Tests pass because implementation keeps producing the same flawed result.

Golden data is trustworthy only when its source is verified: business approval, authoritative reference data, independent calculation, or audited records.

### 2.5. Sharing Wrong Constants or Configs on Both Sides

If product and test both read the same constant holding an incorrect value, tests fail to catch the problem.

Example:
- requirement limits attempts to 10;
- constant in code is accidentally set to 100;
- test reads expected limit from that same constant;
- test confirms 100 attempts are valid.

Expected values should come from the test basis or approved fixtures. If a test verifies the configuration itself, expected must stay independent of the config under test.

## 3. Where to Find Independent Expected Sources?

No single source fits every problem. Select oracles based on requirement type and risk.

### 3.1. Approved Specifications and Business Rules

Usually the primary source for business behavior:
- functional requirements;
- acceptance criteria;
- decision tables;
- API contracts;
- pricing/fee policies;
- permission rules;
- state transitions;
- deadline and data rules.

Verify version, authority, and applicability conditions. Vague wording does not become an oracle merely by sitting in an official document.

For example, policy states "500,000 VND and above." Expected results at boundaries follow what "and above" means: 499,999 is rejected; 500,000 and 500,001 qualify if other conditions hold.

### 3.2. Business-Confirmed Examples

Some rules are hard to capture completely in prose. Ask business experts to supply input/output examples:
- pre- and post-discount values;
- cancellation fees by timing;
- transaction states after callbacks;
- per-role permissions;
- handling of missing data.

Examples must have a source, confirmer, and scope. Avoid random examples generated by the implementation itself.

### 3.3. Decision Tables and Reference Data

Decision tables enumerate confirmed conditions and outcomes. They shine when multiple rules combine.

Coupon example:
- coupon unexpired?
- customer has remaining uses?
- order meets threshold?
- product eligible for code?
- outcome accepted or rejected?

A small approved expected table can be more independent and easier to review than a lengthy helper copying product logic.

### 3.4. Known-Answer Test Vectors

**Known-answer tests** use input/output sets defined by a trusted reference source. Well-suited for:
- cryptographic algorithms;
- hashes;
- checksums;
- encodings;
- parsers;
- standard conversions;
- numeric algorithms with canonical datasets.

For example, when testing a SHA-256 implementation, use test vectors published in authoritative standards or technical specs with fixed inputs and expected digests. Never generate expected values by calling the crypto library under test.

When using test vectors, verify:
- exact algorithm and version;
- input encoding;
- output format;
- padding/parameters;
- mode and configuration;
- reference source.

A wrongly formatted test vector can fail a test even when the implementation is right.

### 3.5. Verified Historical Data

Historical data can serve as an oracle if:
- provenance is reliable;
- outcomes were confirmed;
- context and rules remain unchanged;
- data is properly cleaned or anonymized;
- conditions are reproducible.

Do not treat all production data as right expected results. Real data may contain defects, exceptions, manual overrides, or legacy rules.

### 3.6. Invariants and Mathematical Laws

When exact outputs are unknown for all inputs, define conditions that must always hold:
- allocated sums equal initial total;
- balances are non-negative;
- filtered element count never exceeds unfiltered count;
- terminal states never revert to initial states when prohibited by contract;
- encode followed by decode restores original data;
- sorting neither drops nor duplicates elements.

Invariants must derive from specifications and domain rules. Never assume a plausible-looking law that business rules do not require.

## 4. Designing an Independent Reference Model

A **reference model** is a reference model used to determine or verify implementation outputs. It can be a simplified version of the rules, built independently and used solely in tests.

Reference models help when:
- production implementations are heavily optimized and complex;
- many execution paths exist;
- expected values cannot be prewritten for every combination;
- many inputs require comparison;
- reducing shared-bug risk matters.

### 4.1. Principles for Building a Reference Model

1. Start from specifications or business rules, not by reading and copying production code.
2. Choose a simple, easily reviewable representation.
3. Where feasible, use an approach different from the implementation.
4. Avoid sharing helpers containing the logic under test.
5. Review the reference model like code requiring verification.
6. Validate the model against known-answer examples and boundary cases.
7. Limit input size and scope if the model is slow.
8. Document that the model does not replace business sign-off.

### 4.2. Example: Verifying Subtotal and Discount

Suppose approved policy states:
- eligible orders start at 500,000 VND;
- 10% discount;
- discount amount is rounded down to whole VND;
- no other fees or caps in this example.

The implementation may be complex due to coupons, excluded items, taxes, and fees. The test model can use a small, independently calculated expected table:

| Eligible Subtotal | Expected Discount | Expected After Discount |
|---:|---:|---:|
| 499,999 | 0 | 499,999 |
| 500,000 | 50,000 | 450,000 |
| 500,005 | 50,000 | 450,005 |
| 500,010 | 50,001 | 450,009 |
| 600,000 | 60,000 | 540,000 |

Values derive from stated rules. If the system uses another rounding rule, adjust the table to real policy before use.

### 4.3. Example of a Reference Model Using a Distinct Approach

Suppose the implementation aggregates charges via an optimized pipeline, while tests must verify allocating a fee across invoice lines.

For small inputs, the reference model can iterate line by line, compute per stated rules, and check the final sum. Production may use vectorization or batch processing. Structurally distinct approaches reduce common-mode structural errors, though the model itself still needs verification via approved examples.

A reference model is not automatically independent just because it lives in tests. Copying the same algorithm, condition order, and rounding keeps common-mode risk alive.

## 5. Using Fixed Expected Values for Canonical Cases

For many features, a carefully chosen set of examples forms a simple, clear oracle.

### 5.1. Boundary Values

Example requirement limiting password attempts to 5:
- 4 wrong tries: account not locked yet;
- 5th wrong try: state per approved policy;
- 6th try: behavior per contract, e.g., further attempts rejected;
- after lockout window: reopens per rule.

Expected results must be written explicitly for each boundary point. Do not pull the limit from the config under test if verifying that config is the objective.

### 5.2. Example Classification Table

If the system classifies orders by value:
- under 100,000: small;
- 100,000 to under 500,000: medium;
- 500,000 and above: large.

Fixed expected table:

| Value | Expected Tier |
|---:|---|
| 99,999 | Small |
| 100,000 | Medium |
| 499,999 | Medium |
| 500,000 | Large |
| 500,001 | Large |

Tests catch boundary comparison bugs when expected tables derive from policy rather than the classifier function.

### 5.3. When Fixed Expected Values Are Insufficient

A small table cannot cover the full input space. For algorithms with many combinations or big data, combine:
- representative test cases;
- partitions and boundaries;
- reference models;
- properties/invariants;
- metamorphic relations;
- differential testing;
- risk-based exploratory testing.

Fixed expected values are crystal clear yet finite. They form one piece of an oracle strategy, not the sole solution.

## 6. Property-Based Testing: Verifying Properties Instead of Listing Every Output

**Property-based testing** generates many inputs over a chosen domain and checks properties that must hold for all valid inputs. Properties must derive from specs independently of the implementation.

Example with a sorting function:
- output has the same element count as input;
- every input element appears the same number of times in output;
- output is in non-decreasing order;
- calling sort on an already sorted output leaves it unchanged.

These properties do not require precomputing exact sorted arrays for random inputs, yet must still be checked properly.

### 6.1. Property Example for Addition

If a sum function accepts an integer list:
- sum of an empty list is 0 by convention;
- appending element x shifts sum by exactly x;
- permuting element order preserves sum.

Do not express the property by calling the sum function itself to generate expected. Express properties via independent math rules or reference examples.

### 6.2. Properties Must Match the Domain

A mathematical property can fail in implementation due to types or domain rules:
- floating-point addition may not associate strictly;
- integer subtraction may overflow;
- monetary totals have rounding rules;
- string sort order may depend on locale;
- null values may fall outside the valid domain.

Define input domain and tolerance explicitly. Never apply generic properties while ignoring product rules.

### 6.3. Data Generation and Bug Reproduction

Property-based tests should:
- constrain input domains per spec;
- generate both boundary and typical values;
- log failing seeds or inputs;
- shrink inputs to find minimal reproducible cases;
- save regression cases after defects surface;
- avoid generators producing only "clean" or unrepresentative inputs.

Unreproducible random tests are hard to investigate. Logging seeds and inputs turns failures into stable test cases.

## 7. Metamorphic Testing: Checking Relations Across Multiple Runs

When exact output for a single input is hard to know, check a relation that must hold across multiple input/output pairs. This is **metamorphic testing**.

A metamorphic relation includes:
- initial input;
- input transformation;
- expected relation between initial output and transformed output.

### 7.1. Example: Sorting

For sort:
- inputs A and B are two permutations of the same element multiset;
- sorted outputs must match if sort order is deterministic;
- sorting a sorted output again leaves it unchanged.

There is no need to call sort to create expected. Relations derive from specs stating sort orders elements deterministically while preserving them.

### 7.2. Example: Search

For keyword search:
- adding a non-matching record must not increase matching result counts;
- reordering source records should not alter the result set if API does not guarantee source ordering;
- adding a matching record must grow results per defined pagination rules.

Understand search semantics, ranking, pagination, and eventual consistency. Do not apply naive relations if scoring or result caps exist.

### 7.3. Example: Encoding and Decoding

For encode/decode:
- decode(encode(x)) must recover x across the supported data domain;
- encoding identical inputs may need to match or may legitimately differ if random nonces/salts are used by design;
- tampered payloads must be detected if format mandates integrity checks.

Do not require identical ciphertexts when algorithms are randomized by design. Metamorphic relations must match security properties and contracts.

### 7.4. Example: Pagination

If a list has stable ordering:
- concatenating non-overlapping pages must reconstruct the full list;
- no elements skipped or duplicated across pages;
- changing page size loses no records within the same snapshot.

If data mutates between calls and API lacks snapshot cursors, adjust the relation. Tests must not assume an immutable snapshot unpromised by the system.

### 7.5. Limits of Metamorphic Testing

A wrong relation causes false failures; an overly weak relation misses defects. Always:
- confirm relations from specifications;
- check applicability domains;
- examine exceptions;
- pair with known-answer tests;
- avoid using metamorphic tests as sole evidence for high-risk behavior.

## 8. Differential Testing: Comparing Independent Implementations

**Differential testing** compares outcomes from two or more implementations expected to be equivalent.

Examples:
- new implementation and reference implementation;
- two independent libraries implementing one standard;
- two engines processing the same dataset;
- prior and new versions when contract is unchanged.

### 8.1. When Useful?

- parsers or serializers;
- numeric algorithms;
- query engines;
- format converters;
- standards-compliant libraries;
- migrations or runtime upgrades;
- optimized implementations versus slow, simple reference models.

### 8.2. Conditions for Valid Comparison

- Both implementations are sufficiently independent in logic and failure modes.
- Both conform to a defined specification.
- Inputs and configurations are equivalent.
- Semantics are compared properly, not byte-for-byte when formats allow variation.
- Discrepancies are investigated instead of assuming one side right automatically.

If both implementations call the same library or helper, they can share bugs. If one is a legacy version, it may carry preexisting defects. Differential testing needs supplemental oracles when it is unclear which side is right.

### 8.3. Example: Comparing Parsers

A new parser is compared against a reference parser on identical documents:
- parsed data structures;
- syntax errors;
- error locations;
- Unicode handling;
- null/number values;
- element order if mandated by standard.

If the two parsers diverge, check the standard and known-answer cases before blaming the new parser. Never treat legacy output as absolute truth if legacy was unverified.

## 9. Choosing Oracles by Problem Type

| Problem | Suitable Oracle | Watch Out For |
|---|---|---|
| Business rules | Specs, acceptance criteria, decision tables | Authoritative source and version |
| Money/fee math | Approved examples, expected tables, independent reference models | Precision, rounding, currency |
| Standard algorithms | Known-answer vectors from trusted standards | Version, encoding, parameters |
| Sorting/filtering | Fixed expected, invariants, metamorphic relations | Duplicates, stable order, pagination |
| Dates/times/calendars | Confirmed examples, timezone/locale test vectors | DST, leap years, clock, time zones |
| Migration | Verified data snapshots, invariants, reconciliation | Legacy data, mappings, counts and relations |
| Distributed systems | State invariants, contracts, event histories | Ordering, retries, duplicates, eventual consistency |
| Machine learning/scoring | Curated labeled datasets, metrics and tolerances | Drift, bias, sampling, thresholds |
| Random outputs | Seeds, distributions, statistical properties | Avoid exact output checks when contract allows randomness |
| UI | Acceptance criteria, accessibility rules, usability tasks | Visual snapshots do not replace user experience |

No single oracle fits every system. One test can combine sources: expected values for outputs, invariants for state, and audit records for side effects.

## 10. Handling Floating Point, Money, and Tolerances

Numeric calculations can differ due to representation, precision, and rounding. Tests must follow domain rules rather than copying implementation math.

### 10.1. Avoid Exact Equality When Domain Permits Tolerance

For floating-point math, results may be close to expected without exact equality due to binary representation. Use:
- absolute tolerance;
- relative tolerance;
- ULP-based comparison in specialized cases;
- defined value intervals.

Tolerances must stem from requirements and acceptable precision, not chosen arbitrarily to force passes.

### 10.2. Currency Needs Clear Rules

For money:
- define storage units (minor units or decimal);
- define precision;
- define rounding mode;
- define application order of discounts, taxes, fees;
- define remainder allocation;
- define currency and per-currency rules.

If the product uses a decimal library, tests should not compute expected using the product's own money helper. Use approved examples and check sums per policy.

### 10.3. Checking Cumulative Error

A single operation may stay within tolerance while a chain accumulates large drift. Tests should cover:
- large line counts;
- very small and very large values;
- repeated additions/subtractions;
- equal splits and remainders;
- currency conversion if applicable;
- per-step rounding versus final rounding.

Expected values must follow confirmed rounding policy.

## 11. Oracles for Time, State, and Asynchronous Systems

### 11.1. Dates, Times, and Time Zones

Do not generate expected values with the date/time library under test when verifying that library is the goal.

Use:
- confirmed test vectors;
- fixed UTC timestamps;
- explicit time zones;
- leap-day examples;
- day-boundary transitions;
- daylight saving time where supported;
- clock abstractions to freeze instants.

For instance, if policy expires a coupon at 00:00 UTC on July 1, expected must specify exact instant and time zone. Never rely on the test runner's default time zone.

### 11.2. States and Side Effects

For async workflows, expected is not just the immediate response. Verify:
- valid state transitions;
- accurate event emission;
- no duplicate events;
- eventual consistency within allowed windows;
- retries cause no duplicate side effects;
- terminal states never regress against contract.

A good oracle combines state invariants, event history, and deadlines. Never reuse the product's own state machine implementation to compute expected states when testing that state machine.

### 11.3. Non-Immediate Outcomes

For background jobs or queues:
- define waiting states;
- define completion criteria;
- set test timeouts based on SLA/test environment;
- check retries and dead-letter handling;
- capture correlation IDs;
- distinguish valid slowness from dropped work.

Expected may be "within 30 seconds, job reaches completed or actionable error state" instead of requiring an exact timestamp.

## 12. Designing Test Cases with Independent Oracles

A good test case explains where its expected result comes from.

### 12.1. Fields to Record

- **Test ID/title:** identifier and behavior description.
- **Objective:** what to verify.
- **Test basis:** requirement, policy, contract, or invariant.
- **Oracle source:** origin of expected outcome.
- **Precondition:** initial state.
- **Input/data:** data used.
- **Action:** operation performed.
- **Expected output:** returned result.
- **Expected state:** target state to reach.
- **Expected side effect:** permitted/forbidden events, logs, records, or effects.
- **Tolerance/condition:** thresholds or time constraints if any.
- **Evidence:** how outcome is proven.
- **Independence note:** how expected avoids relying on implementation under test.

### 12.2. Discount Test Case Example

| Field | Content |
|---|---|
| ID | PRICE-BOUNDARY-02 |
| Objective | Verify order at exact threshold applies coupon |
| Test basis | Coupon policy approved by PO |
| Oracle source | Decision table and business-confirmed expected example |
| Precondition | Coupon unexpired, customer has uses left, no excluded items |
| Input | Eligible subtotal: 500,000 VND; discount rate: 10% |
| Action | Send calculate/apply coupon request |
| Expected output | Accept coupon; discount = 50,000 VND |
| Expected state | Total = 450,000 VND; usage count increments once per contract |
| Expected side effect | No payment transaction created; coupon-applied event emitted per contract |
| Evidence | API response, order readback, coupon usage, and event trace |
| Independence note | Expected comes from approved policy and calculations, not product pricing helper |

### 12.3. Checking Multiple Result Dimensions

A test can pass on output yet fail on state. For example, an API returns the right total while incrementing usage count twice. Depending on risk, expected should include:
- response;
- persisted state;
- side effects;
- audit trails;
- consistency across components.

## 13. Reviewing Test Oracle Independence

During code or test reviews, ask:

1. Which source produces the expected result?
2. Is that source approved or verified?
3. Does it call the function or helper under test to compute expected?
4. Does it share a library containing the logic needing verification?
5. Does it copy identical conditions, branch orders, or constants?
6. If the implementation has a plausible defect, could this test still pass?
7. Are boundary cases or known-answer examples present to verify the oracle?
8. When outputs are non-deterministic, are invariants/metamorphic relations grounded?
9. Does the test check critical states and side effects?
10. When expected changes, is it clear which requirement/owner approves it?

### 13.1. Red Flags Requiring Review

- Expected computed by the same service or package.
- Test only asserts actual equals a helper copying product code.
- Snapshots auto-generated from current output without review.
- Test pulls thresholds from the exact config under test.
- Test uses the same parser/timezone library to craft both inputs and expected.
- Reference model copied from implementation and renamed.
- Property merely restates code conditions instead of expressing an independent rule.
- No link to expected source or confirmer.

### 13.2. Documenting Exceptions

Sometimes a fully independent oracle is cost-prohibitive. Document:
- shared logic portion;
- rationale for acceptance;
- common-mode risk;
- compensating evidence such as known-answer cases, manual review, or other tests;
- approver;
- review trigger/date.

The goal is transparency about evidence limits, never pretending tests hold independence they lack.

## 14. Running Example: Testing a Fee Allocation Algorithm

### 14.1. Requirement

An order has a 10,000 VND service fee allocated across line items proportionally to line value. Rules:
- each line's share follows line value divided by total merchandise value;
- each line's result rounds down to whole VND;
- remainder is distributed 1 VND at a time in descending order of fractional parts; ties favor earlier line appearance;
- total allocated fee must equal exactly 10,000 VND.

### 14.2. Anti-Pattern: Copying the Algorithm into Expected

Suppose implementation has `allocateFee`. A test calls it to get expected, or copies proportion math, floor, and remainder distribution into a test helper. If code mishandles equal fractional ties, the helper shares the bug.

Tests pass despite wrong allocation order.

### 14.3. Independent Oracle

With a small manually calculated and reviewed example:

| Line | Line Value | Share | Unrounded Fee | Expected Fee |
|---|---:|---:|---:|---:|
| A | 5,000 | 50% | 5,000 | 5,000 |
| B | 3,000 | 30% | 3,000 | 3,000 |
| C | 2,000 | 20% | 2,000 | 2,000 |
| **Total** | **10,000** | **100%** | **10,000** | **10,000** |

This tests the zero-remainder case. The team needs an example with a remainder to check tie-breaking:

| Line | Line Value | Ideal Fee | After Floor |
|---|---:|---:|---:|
| A | 1 | 3.333... | 3 |
| B | 1 | 3.333... | 3 |
| C | 1 | 3.333... | 3 |
| **Total** | **3** | **10** | **9** |

With a 10 VND fee and three equal-value lines:
- each line ideally gets 3.333... VND;
- floored lines yield 3, 3, 3;
- 1 VND remains;
- all three fractions tie, so Line A gets the extra 1 VND by appearance order;
- expected: A=4, B=3, C=3.

This expected table derives from approved rules without calling product `allocateFee`.

### 14.4. Additional Properties

Beyond specific expected values, check:
- total allocated fee always equals 10,000 VND;
- no line receives a negative fee;
- reordering lines changes tie-break allocation only when remainders tie per rule;
- increasing one line's value while holding other conditions constant does not reduce its share;
- zero total merchandise value follows a clear contract rule.

Properties must be confirmed by business. For example, "share does not decrease" holds only while total and other conditions stay as assumed.

## 15. Practice Exercise: Testing a Shipping Fee Function

### Context

Approved specification:
- orders under 200,000 VND incur a 25,000 VND shipping fee;
- orders of 200,000 VND or more ship free;
- remote area customers incur a 10,000 VND surcharge;
- orders cancelled before carrier handoff incur zero fee;
- all fees are stored in whole VND.

Implementation:

~~~ts
function shippingFee(subtotal, remoteArea, cancelled) {
  if (cancelled) return 0;

  let fee = subtotal > 200000 ? 0 : 25000;

  if (remoteArea) {
    fee += 10000;
  }

  return fee;
}
~~~

An existing test is written as:

~~~ts
const expected = shippingFee(
  subtotal,
  remoteArea,
  cancelled
);

expect(actual).toBe(expected);
~~~

### 15.1. Tasks

1. Explain why the current test lacks an independent oracle.
2. Identify the likely defect by comparing code against spec.
3. Build an expected table covering boundaries and key combinations.
4. Propose a reference model or independent expected dataset.
5. List additional invariants/properties worth checking.
6. Point out the risk if a test helper copies `shippingFee` logic verbatim.
7. Rewrite the test case including Oracle source and Evidence fields.

### 15.2. Suggested Analysis

**Issue in current test:** expected is computed by the exact function under test. If the threshold condition is wrong, both actual and expected match wrongly and the test passes.

**Defect detectable:** spec grants free shipping from 200,000 VND upward, yet implementation uses strict greater-than. An order of exactly 200,000 VND gets charged the base fee.

**Illustrative expected table:**

| Subtotal | Remote Area | Cancelled Before Handoff | Expected |
|---:|---|---|---:|
| 199,999 | No | No | 25,000 |
| 200,000 | No | No | 0 |
| 200,001 | No | No | 0 |
| 199,999 | Yes | No | 35,000 |
| 200,000 | Yes | No | 10,000 |
| 200,001 | Yes | No | 10,000 |
| 199,999 | Yes | Yes | 0 |
| 200,000 | No | Yes | 0 |

Values must be cross-checked against fee policy and cancellation timing rules. If remote surcharge has exceptions upon cancellation, clarify spec before locking expected values.

**Additional properties:**
- When cancelled before handoff, fee under these rules equals 0.
- Holding area and cancellation status constant, increasing subtotal past the threshold never raises base fee.
- Remote area fee differs by exactly 10,000 VND from standard area when both remain fee-eligible.
- Result is always a non-negative integer.
- API and order record must stay consistent on fee.

**Reference model:** use an independent expected table or simple decision representation reviewed against spec. Never copy `shippingFee` and rename it.

**Sample test case:**

~~~text
ID: SHIP-FEE-BOUNDARY-01
Objective: Verify free base shipping right at threshold
Test basis: Approved shipping policy
Oracle source: Independently calculated and reviewed expected table
Precondition: Valid order, not cancelled, standard area
Input: Subtotal = 200,000 VND
Action: Request system fee calculation
Expected output: Shipping fee = 0 VND
Expected state: Order stores shipping fee = 0
Evidence: API response and order readback
Independence: Expected derived from policy and example table without calling shippingFee
~~~

## 16. Common Mistakes and Fixes

| Mistake | Why Unreliable | Fix |
|---|---|---|
| Calling function to generate expected | Actual and expected share one source | Use spec, known-answer cases, or invariants |
| Copying formula into test helper | Same logic bug repeats in two places | Use independent approach, review model |
| Sharing dependency under test | Shares dependency defect | Use test vectors or separate reference source |
| Saving snapshots from current output | Can freeze existing defects | Review snapshots with authoritative oracle |
| Reading threshold from config under test | Wrong config gets accepted by test | Derive expected from independent requirement/policy |
| Comparing response only | May miss state/side effects | Verify output, persisted state, and events |
| Property repeating code conditions | Property may fail identically | Derive properties from spec/domain |
| Differential check with two wrappers over one engine | Lacks real independence | Verify distinct provenance and implementations |
| Unreviewed manual expected values | Humans also miscalculate | Peer review, example tables, and clear sources |
| Overly wide tolerances | Masks real defects | Derive tolerance from requirements and precision |
| Outdated golden data | Compares against stale rules | Version control and re-confirm datasets |
| Omitting oracle source | Hard to assess test validity | Add expected source and owner fields |

## 17. Checklist for Assessing Expected Result Independence

- [ ] Test has a clear test basis or oracle source?
- [ ] Expected derives from specs, rules, reference data, or independent invariants?
- [ ] Does not re-call the function/algorithm under test to compute expected?
- [ ] Does not copy the algorithm verbatim into a test helper?
- [ ] Does not use the same dependency under test to generate expected when that dependency is the test target?
- [ ] Constants and thresholds are independently confirmed?
- [ ] Expected table covers boundaries and representative cases?
- [ ] Reference model uses a distinct approach and is reviewed?
- [ ] Properties/metamorphic relations are grounded in the domain?
- [ ] Differential implementations are genuinely independent where required?
- [ ] Golden data/snapshots have approved sources and versions?
- [ ] Tolerances, time zones, precision, and randomness are specified?
- [ ] Expected covers key states and side effects?
- [ ] Evidence exists to reproduce and explain outcomes?
- [ ] Common-mode limits or non-independent parts are explicitly documented?

---

**Key Takeaways:** A test only carries value when backed by a reliable basis stating what the right result is. If expected is produced by the very algorithm under test, or by a helper copying identical logic, implementation and test can fail together while passing. Start from approved specs and rules; apply known-answer examples, reference data, independent reference models, invariants, properties, metamorphic testing, or differential testing as suited to the problem. Review expected sources, precision, applicability domain, and side effects. **Oracle independence is part of test case quality**, requiring documentation and maintenance just like test code.

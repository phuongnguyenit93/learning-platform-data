# Verifying Results Against Specifications and the Test Oracle Problem

When testing a program, we usually feed in an input, observe an output, and ask: **"Is this result correct?"** The question seems simple, yet the answer is only meaningful when we know what the program **is required to do** and have a way to determine the **expected result**.

For example, a shipping-fee calculator returns `30_000` VND for a 499,000 VND order. Is that value right or wrong? If the specification grants free shipping for orders from 500,000 VND, this result looks right. However, if the order is 500,000 VND and the program still returns `30_000`, we have found a boundary discrepancy. If the specification merely states "large orders get free shipping," we **do not yet have enough information** to know which result is right.

In software testing, the ability to render such a verdict is called a **test oracle**. This lesson explains how to turn specifications into verifiable criteria, compare actual results with expected results, and address the **oracle problem**: how to test when the exact right answer is hard or impossible to know in advance.

This is a foundational computer science skill because it connects **logic and predicates**, **algorithms**, **data representation**, **interface contracts**, **databases**, and **system behavior** with development, testing, and debugging.

## 1. What does "correct" mean in software testing?

### 1.1. Correct relative to a defined standard

In testing, the **expected result** is the behavior or output anticipated under a standard; the **actual result** is what the system actually produces. Testing compares the two and draws a conclusion according to predefined criteria.

| Component | Meaning | Example |
| --- | --- | --- |
| Input | Data and conditions supplied to the system | Order subtotal 500,000 VND |
| Precondition | State required before execution | Unpaid order, valid data |
| Specification | Rules the system must follow | Orders from 500,000 VND get free delivery |
| Expected result | Output or state matching the specification | Shipping fee = 0 VND |
| Actual result | Observed output, error, state, or side effects | Shipping fee = 30,000 VND |
| Comparison criterion (oracle/check) | Rule deciding whether they match | Both fee values must be equal |

If the expectation is 0 but actual is 30,000, the comparison detects **non-conformance with the specification in use**.

However, a passing test **does not prove the software is right for all inputs**. It only provides evidence that the system meets the tested conditions. Untested cases can harbor bugs; a wrong specification or wrong oracle can make test results misleading.

### 1.2. Three layers of correctness to distinguish

- **Conformance:** behavior matches published contracts, rules, and acceptance criteria.
- **Fitness for purpose:** the software genuinely solves user needs. Requirements may be misstated, incomplete, or fail to reflect real scenarios.
- **Operational correctness:** beyond output values, the system satisfies timing constraints, data consistency, access control, resilience, and other non-functional requirements.

A feature can pass every test written against current requirements yet still cause business errors if the requirements are incomplete. Therefore, test quality depends on **specification quality** as well.

## 2. What is a specification and where does it come from?

A **software specification** describes the behavior a system must exhibit under defined conditions. A specification need not be a lengthy document; it can take many forms.

| Form | Example | Note |
| --- | --- | --- |
| Natural-language requirement | "Orders from 500,000 VND get free shipping" | Can be vague or lack boundary cases |
| Decision table | Order tiers → fee levels | Easy to check completeness of condition combinations |
| API contract | HTTP status, JSON schema, error rules | Must describe semantics, not only types |
| Preconditions/postconditions | Valid input → non-negative output | Useful for formal reasoning |
| Invariants | Account balance non-negative within rules | Often needs checking across multiple states |
| Business rules | Disallow refunds exceeding paid amount | Needs defined states and exceptions |
| Acceptance criteria | Given–When–Then for a flow | Connects directly to user goals |
| External standards | Protocol, format, regulatory standards | Must specify version and scope |

**Existing source code is not automatically the right specification.** Writing tests whose expectations copy how current code computes risks copying bugs into the tests, turning them into false "answers."

### 2.1. Clarifying ambiguities before choosing answers

The specification "Free delivery for orders from 500,000 VND" still needs answers to:

1. Is subtotal calculated **before or after discounts**?
2. Is an order of exactly **500,000 VND** free?
3. For multi-item orders, which total is used?
4. Does the shipping fee depend on delivery zone or shipping method?
5. How are negative totals, non-integers, or missing data handled?
6. Is the currency VND or another currency?
7. Does the rule apply when adding to cart or at checkout confirmation?

If answers are missing, do not "guess what sounds reasonable" and treat guesses as approved requirements. Record ambiguities and align with the business owner.

### 2.2. Turning natural language into a testable specification

To illustrate, **suppose** the team agrees on the following rule:

> For product subtotal after discounts and before shipping, expressed as integer Vietnamese dong: if subtotal is strictly less than 500,000 VND, shipping fee is 30,000 VND; if subtotal is 500,000 VND or more, shipping fee is 0 VND. A subtotal that is not a safe integer or is negative is invalid input and must be rejected.

We can express the fee function mathematically:

\[
\operatorname{fee}(s)=
\begin{cases}
\text{input error}, & s\notin\mathbb{Z},\;s<0,\text{ or }s\text{ outside safe integer range},\\
30{,}000, & 0\leq s<500{,}000,\\
0, & 500{,}000\leq s\leq \mathrm{MAX\_SAFE\_INTEGER}.
\end{cases}
\]

The formula clearly defines three input groups and boundary points. It provides a basis for constructing test cases.

## 3. Workflow for comparing expected and actual results

A test typically follows four familiar actions: **Arrange → Act → Assert**, sometimes followed by Cleanup.

1. **Arrange:** set up data, state, time, and required dependencies.
2. **Act:** invoke the function, API, or user action.
3. **Assert:** compare values, errors, states, and side effects against the specification.
4. **Cleanup:** release resources or restore test state when needed.

```mermaid
flowchart TD
    SPEC["Specification / contract"] --> ORACLE["Determine expected result or property"]
    INPUT["Input data and preconditions"] --> RUN["Execute system"]
    RUN --> ACTUAL["Observe actual result"]
    ORACLE --> CMP{"Compare against criteria"}
    ACTUAL --> CMP
    CMP -->|"Matches"| PASS["PASS within tested scope"]
    CMP -->|"Mismatches"| FAIL["FAIL: investigate deviation"]
    CMP -->|"Inconclusive"| UNK["INCONCLUSIVE: more evidence needed"]
```

The **inconclusive** status is important in systems where execution is interrupted, environments are unstable, results are probabilistic, or expectations remain ambiguous. Never automatically turn "could not observe result" into "pass."

### 3.1. Example with TypeScript and Vitest

Sample implementation following the agreed specification:

```ts
// shipping.ts
export function shippingFeeVnd(subtotalVnd: number): number {
  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    throw new RangeError("Invalid subtotal");
  }

  return subtotalVnd >= 500_000 ? 0 : 30_000;
}
```

Verification test using an expectation table independent of the implementation code:

```ts
// shipping.test.ts
import { describe, expect, it } from "vitest";
import { shippingFeeVnd } from "./shipping";

describe("shippingFeeVnd", () => {
  it.each([
    { subtotal: 0, expected: 30_000 },
    { subtotal: 1, expected: 30_000 },
    { subtotal: 499_999, expected: 30_000 },
    { subtotal: 500_000, expected: 0 },
    { subtotal: 500_001, expected: 0 },
    { subtotal: 1_000_000, expected: 0 }
  ])("fee for $subtotal is $expected", ({ subtotal, expected }) => {
    // Arrange: subtotal value, expected from specification
    // Act: run function
    const actual = shippingFeeVnd(subtotal);

    // Assert: actual result must equal expected result
    expect(actual).toBe(expected);
  });

  it.each([-1, 1.5, Number.NaN, Number.POSITIVE_INFINITY])(
    "rejects invalid subtotal: %s",
    (subtotal) => {
      expect(() => shippingFeeVnd(subtotal)).toThrow(RangeError);
    }
  );
});
```

Key takeaway: the `expected` values are written from **business rules**, not computed by copying the conditional expression inside `shippingFeeVnd`. Thus, a bug such as replacing `>=` with `>` is caught at the exact 500,000 VND input.

### 3.2. A test that turns "green" yet proves nothing

The following example is flawed:

```ts
const actual = shippingFeeVnd(500_000);
const expected = shippingFeeVnd(500_000);
expect(actual).toBe(expected);
```

Both sides call the same function with the same data; if the function is consistently wrong, the test still passes. This is an example of a **non-independent oracle**.

Similarly, do not write:

```ts
const actual = shippingFeeVnd(500_000);
expect(actual === 0 || actual === 30_000).toBe(true);
```

If the specification requires 0, a check accepting both 0 and 30,000 is too weak and misses the bug we care about.

## 4. Techniques for creating test data from specifications

Test data should be deliberately chosen to exercise rules, not just a few random values.

### 4.1. Equivalence partitioning

Divide the input domain into groups expected to exhibit the same type of behavior:

| Class | Condition | Expected result |
| --- | --- | --- |
| Invalid: negative | `s < 0` | Rejected |
| Invalid: wrong numeric form | `NaN`, infinity, decimals, unsafe integers | Rejected |
| Valid: below threshold | `0 ≤ s < 500_000` | Fee 30,000 |
| Valid: at/above threshold | `s ≥ 500_000` within safe range | Fee 0 |

Testing one or more representatives from each class covers distinct behaviors. Still, never assume all inputs in the same class necessarily behave identically: it is a **test-design hypothesis** grounded in the specification and code.

### 4.2. Boundary value analysis

If a condition uses the 500,000 threshold, prioritize:

- `499_999`: immediately below threshold.
- `500_000`: right at threshold.
- `500_001`: immediately above threshold.

These points readily expose `>` vs. `>=`, off-by-one, or rounding bugs. Also inspect valid domain edges such as 0, negatives, `Number.MAX_SAFE_INTEGER`, and out-of-range values.

### 4.3. Decision tables for multiple conditions

If the company adds free shipping for VIP members, the check now depends on at least two factors. An illustrative decision table:

| Valid subtotal | VIP | Expected fee |
| --- | --- | --- |
| Below 500,000 | No | 30,000 |
| Below 500,000 | Yes | 0 |
| From 500,000 | No | 0 |
| From 500,000 | Yes | 0 |

Tables uncover missing combinations. Only build the table after the VIP rule is confirmed, because the initial specification **did not mention** VIPs.

### 4.4. State-transition testing

For stateful objects, a single input/output pair is often insufficient. For example, an order follows:

```text
DRAFT --submit--> SUBMITTED --pay--> PAID --ship--> SHIPPED
                    |
                    +--cancel--> CANCELLED
```

Identify valid transitions, invalid transitions, and accompanying side effects. If the specification states "a shipped order cannot be cancelled," the test oracle must inspect **post-operation state**, error codes, and persisted data rather than only UI message text.

## 5. Test oracle: which source decides the right result?

A **test oracle** is the mechanism providing expectations or judgments used to classify test outcomes. An oracle can be an answer-computing function, rule set, reference system, lookup table, or human expert.

| Oracle type | Example | Advantages | Risks or limitations |
| --- | --- | --- | --- |
| **Exact answer** | `2 + 3 = 5`; fee equals 0 | Easy to automate | Requires an exact specification |
| **Rules/invariants** | Non-negative total; non-decreasing sorted output | No need to know full output | Property may be too weak |
| **Reference system** | Comparing new parser to standard parser | Covers many scenarios | Reference implementation may also have bugs |
| **Previous version (regression)** | Approved JSON snapshot | Catches unexpected changes | Risks preserving old buggy behavior |
| **Human evaluation** | Translation quality or UI clarity | Accounts for context | Costly and subjective |
| **Statistical/threshold** | Error rate below acceptable limit | Suits variable outcomes | Needs representative samples and clear criteria |
| **Metamorphic relations** | Scaling inputs preserves output relation | Usable when exact answer is hard | Tests only one relation, not full correctness |

The better an oracle aligns with the **risks to detect**, the more reliable the test conclusion. No single oracle works best for every problem and input type.

### 5.1. Oracles can be wrong or contradictory

Suppose documentation states "free from 500,000" while an example table shows `500,000 → 30,000`. Two sources conflict. Do not resolve it by arbitrarily picking whichever is easier to test. Clarify with the decision-maker and record the confirmed rule.

Even an automated oracle is **software code**, which can contain bugs from wrong units, wrong rounding, misread specs, or computing over mutated data.

### 5.2. Oracle strength

An oracle checking only `actual !== undefined` is weaker than one verifying exact outputs and state. However, stronger oracles cost more to build and can become coupled to implementation details.

For example, with an order-creation API:

- Checking only HTTP 200: very weak.
- Checking status 201 and valid order ID: better.
- Checking total amount, inventory, persisted status, business events, and no duplicate transactions: more appropriate for a critical flow.

**Verify promised behavior**, avoiding coupling tests to unnecessary internal details like helper call order or local variable names.

## 6. The oracle problem: when the exact answer is not known beforehand

In many problems, computing the expected answer can be **as hard as or harder than** running the program under test:

- An optimization algorithm finding near-optimal routes among many points.
- A machine learning model answering a natural-language question.
- A recommender system ranking thousands of products.
- Software simulating weather or complex physical phenomena.
- A distributed system processing concurrent incoming requests.
- Image, audio, or noisy measurement processing algorithms.

In these cases, sometimes **no simple expected value exists** to plug into `expect(actual).toBe(expected)`. This is the **test oracle problem**.

That **does not mean the software is untestable**. We can verify aspects of behavior through properties, cross-run relationships, reference systems, expert-labeled datasets, or contract-based checks.

### 6.1. Checking properties instead of precomputing the full answer

Suppose we need to test `sortNumbers` on inputs with millions of elements. We may not want to hand-write a giant expected array.

An ascending sorted output must satisfy at least:

1. Output length equals input length.
2. Each element appears the **exact same number of times** in input and output.
3. Adjacent elements are in non-decreasing order.

For finite integer domains, these properties **suffice to characterize** a valid non-decreasing sort; with custom comparators or special values like `NaN`, ordering relations and comparison semantics must be redefined.

```ts
function isNonDecreasing(xs: readonly number[]): boolean {
  return xs.every((value, index) =>
    index === 0 || xs[index - 1] <= value
  );
}

function counts(xs: readonly number[]): Map<number, number> {
  const result = new Map<number, number>();
  for (const x of xs) {
    result.set(x, (result.get(x) ?? 0) + 1);
  }
  return result;
}

function sameMultiset(
  a: readonly number[],
  b: readonly number[]
): boolean {
  const ca = counts(a);
  const cb = counts(b);
  return ca.size === cb.size &&
    [...ca].every(([value, count]) => cb.get(value) === count);
}

function checkSortResult(
  input: readonly number[],
  output: readonly number[]
): void {
  if (
    input.length !== output.length ||
    !isNonDecreasing(output) ||
    !sameMultiset(input, output)
  ) {
    throw new Error("Sort result violates specification");
  }
}
```

This example applies to numeric arrays free of `NaN`; for simplicity, use safe integers. When multiple records share keys, **stability** (whether relative order of equal-key records must be preserved) must also be checked if required by the specification.

### 6.2. Property-based testing

Instead of running only a few hand-written examples, **property-based testing** generates many inputs, checks the same property, and usually tries to shrink failing inputs.

Pseudocode example with a data-generation library:

```ts
// Pseudocode: illustrative API names, not tied to a specific library.
for (const input of generateIntegerArrays()) {
  const output = sortNumbers(input);
  checkSortResult(input, output);
}
```

A real property-based library also provides domain-constrained generation, seeds for reproducibility, and shrinking to minimize failing cases. **Generating many inputs does not replace an oracle**; if the checked property is wrong or too weak, thousands of runs can still miss defects.

### 6.3. Metamorphic testing: comparing executions against each other

**Metamorphic testing** checks relationships between outputs when inputs are transformed according to a known rule. We might not know the exact answer for any single input, yet we know how outputs must relate.

For instance, converting Celsius to Fahrenheit using `F(C) = 9C/5 + 32`. Increasing input temperature by 10°C must increase Fahrenheit output by 18°F:

\[
F(C+10)-F(C)=18.
\]

Test code:

```ts
import { expect, it } from "vitest";
import { celsiusToFahrenheit } from "./temperature";

it("increasing by 10°C increases by 18°F", () => {
  const values = [-40, -10, 0, 20, 100];

  for (const c of values) {
    const delta =
      celsiusToFahrenheit(c + 10) -
      celsiusToFahrenheit(c);
    expect(delta).toBeCloseTo(18, 10);
  }
});
```

This relation catches certain defects, yet **is insufficient** to prove the formula completely right. For instance, `F(C) = 1.8C + 31` satisfies the +10°C → +18°F relation while being off by one degree everywhere. Hence, pair it with an independent **anchor point** such as `F(0) = 32`.

Another metamorphic relation for sorting: permuting input order must not change the output **multiset**, and sorting a second time must yield the same result if the output is already ordered.

### 6.4. Differential testing: comparing implementations

When two or more independent implementations of the same contract exist, we can feed them the same input and compare normalized outputs.

For example, a custom JSON parser is compared against a trusted library on valid JSON strings. If the two parsers disagree, that is a **signal to investigate**.

Be cautious:

- Libraries may follow different standard versions or compatibility modes.
- Both implementations may share the same bug.
- The reference implementation is not automatically absolute truth.
- Differences in object formatting, key order, or rounding are not necessarily bugs if allowed by the contract.

Comparisons should rely on required **semantics** rather than always comparing raw output byte strings.

### 6.5. Humans and probabilistic systems

For image classification, chatbots, or recommenders, a "correct" outcome may depend on human labels, expert judgment, safety standards, and statistical metrics.

Applicable practices include:

- Reviewed, labeled evaluation datasets.
- Multiple independent raters when outputs are subjective.
- Metrics like precision, recall, or error rates segmented by scenario group.
- Hard-rule violation checks (e.g., output must never leak sensitive data).
- Testing on representative scenarios and post-deployment monitoring.

Do not use a single aggregate score to conclude every response is right. In particular, a model may score high on average while failing severely on rare or high-impact scenarios.

## 7. Comparing the right types of results: what does equality mean?

A check like `actual === expected` may work for simple integers, yet be insufficient or wrong for other data.

### 7.1. Integers, floats, and measurement units

- For **counts**, **integer-represented money**, or status codes, exact equality is usually required.
- For **floating-point numbers**, arithmetic can introduce rounding errors.
- For **decimal currencies**, use integer minor units or a decimal library matching financial rules; never set a loose tolerance that hides currency rounding bugs.

JavaScript example:

```ts
const actual = 0.1 + 0.2;

// Can fail due to binary floating-point representation:
console.assert(actual === 0.3);

// More reasonable for ordinary floating-point math:
console.assert(Math.abs(actual - 0.3) < 1e-12);
```

Practical float comparisons often combine **absolute and relative tolerances** depending on magnitude:

\[
|a-e|\leq \max(\epsilon_\text{abs},\epsilon_\text{rel}\cdot |e|).
\]

Tolerances must be chosen from algorithmic error bounds, measurement units, and business precision—not arbitrarily picked "to turn tests green." Near zero, absolute tolerance is usually needed.

### 7.2. Does a list need exact order?

Suppose a search API returns items:

```json
[
  { "id": 11, "name": "A" },
  { "id": 22, "name": "B" }
]
```

If the specification requires sorting by descending score, order is part of the contract. If it only states returning the **set of matching IDs**, positional array comparison can produce false failures. Normalize and compare as sets or multisets per requirements, while distinguishing whether duplicates are allowed.

### 7.3. JSON, data structures, and schemas

Many comparisons need to:

- Verify all required fields and data types.
- Check value-range constraints, e.g. `totalVnd >= 0`.
- Verify exact values on business-meaningful fields.
- Ignore volatile fields if **permitted by contract**, such as `requestId`.
- Distinguish missing fields, `null` values, and empty strings if the API treats them differently.

Do not strip too many fields before comparing, as doing so can mask bugs that should be caught.

### 7.4. Time, randomness, and nondeterminism

For current timestamps or random IDs, avoid asserting unpredictable fixed values. Instead:

- **Inject a fake clock** into the unit under test to control time.
- Verify format, length, and uniqueness within required scope for IDs.
- Check an allowed time window instead of an exact absolute timestamp.
- Fix a random seed when reproducibility is needed in randomized tests.

However, **using a fixed seed does not automatically prove a random generator is cryptographically secure**. That is a separate concern requiring suitable standards and evaluation methods.

## 8. When results include state and side effects

Many operations do more than return a value. For example, a money transfer might return `success: true` yet record the wrong balance or deduct money twice. Here, the outcome to verify is **overall behavior**:

\[
\text{Observed outcome}=(\text{response},\ \text{post-state},\ \text{side effects},\ \text{errors},\ \text{timing}).
\]

### 8.1. Money transfer example

Suppose a contract requires for a successful transfer of amount `m` from account A to B:

- `balanceA_after = balanceA_before - m`.
- `balanceB_after = balanceB_before + m`.
- Sum of balances A and B is unchanged if there are no fees or other transactions.
- No duplicate transaction record is created for requests sharing the same idempotency key per contract.

Tests can read data back from the store afterward rather than checking only the response. State on failure must also be specified: is the transaction atomically rolled back, and is an appropriate error returned?

### 8.2. Asynchronous systems and eventual consistency

In distributed systems, side effects may appear after a delay:

```text
HTTP receives request → message queue → worker processes → database updated
```

Immediately asserting "record must exist" can fail even when the system works correctly under **eventual consistency**. Conversely, waiting indefinitely is also wrong.

Determine:

- Which conditions must hold **immediately upon API response**?
- Which conditions are allowed to hold **within a bounded time**?
- What time window and completion rate are acceptable targets?
- What outcome must repeated operations or duplicate messages produce?

For example, with "order is marked processed within at most 5 seconds," tests can poll at short intervals until the condition holds or time expires. The 5-second bound must come from agreed requirements, not be invented and treated as a system bug.

## 9. Handling ambiguous or unstable test results

### 9.1. Distinguishing software bugs, test bugs, and oracle limits

Suppose a test fails once and passes on rerun. Possible causes:

- A real concurrency conflict or race condition in the program.
- Test data shared across executions.
- Unstable network or external dependencies.
- Wait timeout shorter than promised by the contract.
- Faulty oracle, wrong ordering comparison, or wrong timing expectation.
- Background jobs mutating state unexpectedly.

A **flaky test** produces inconsistent outcomes under conditions treated as equivalent. Do not automatically discard flaky tests; identify sources of nondeterminism and design for reproducibility.

### 9.2. Investigation workflow when expected differs from actual

1. **Record evidence:** inputs, preconditions, code version, configuration, seed, clock, logs, and actual outcome.
2. **Verify the oracle:** which rule yields the expectation; is the rule clear and still current?
3. **Reproduce with a minimal case:** shrink the data or action sequence causing the mismatch.
4. **Check boundaries:** integer/float math, timezones, ordering, initial state, concurrency.
5. **Localize in code:** trace backward from observation to processing logic using breakpoints or structured logs where appropriate.
6. **Fix the actual cause:** fix logic or clarify specs; if the oracle was wrong, fix the test and record why.
7. **Strengthen regression protection:** add a test covering the newly uncovered scenario.

Do not change `expected` to match `actual` merely to make a test pass. Changing the expected answer is only valid after verifying that **the old specification or test oracle was wrong**.

### 9.3. Three verdicts to distinguish

| Verdict | When to use | Next action |
| --- | --- | --- |
| **Pass** | Observations satisfy defined criteria | Record verified scope |
| **Fail** | Clear mismatch against a valid spec/oracle | Investigate defect, add reproduction data |
| **Inconclusive/Blocked** | Cannot run, conflicting spec, missing evidence | Fix environment or clarify requirements, then retest |

Frameworks may only support pass/fail/skip statuses; development teams should still preserve actual reasons in reports rather than treating skipped tests as confirmed passes.

## 10. How to build reliable oracles

A workflow applicable across many projects:

**Step 1 — Identify the check's goal.** Are we verifying a formula, API contract, data invariant, security policy, or performance target?

**Step 2 — Locate authoritative specifications.** Read business rules, system contracts, or applicable standards; record version scope.

**Step 3 — Enumerate conditions and exceptions.** Identify valid inputs, invalid inputs, boundaries, states, and environmental conditions.

**Step 4 — Choose the right oracle type.** Use exact expected values when computable; use properties/invariants, metamorphic relations, or independent references when full answers are unavailable.

**Step 5 — Design semantic comparisons.** Floats need justified tolerances; sets and multisets must be compared appropriately; async data needs time bounds.

**Step 6 — Separate expectation calculation from code under test when possible.** Approved data tables, independent formulas, and manual examples prevent shared mistakes between code and tests.

**Step 7 — Check whether tests could "pass by accident."** Imagine a concrete bug (flip `>=` to `>`, drop a record, return stale data) and ask if the current oracle would catch it.

**Step 8 — Store reproducible evidence.** Attach commits, environment versions, inputs, and failure reasons to aid debugging.

### 10.1. Testing the tests with mutation testing

**Mutation testing** deliberately injects small faulty changes into code—e.g., changing `>=` to `>`, `+` to `-`, or deleting a condition. If the test suite still passes on the mutated version, tests may lack cases or have weak oracles.

In the shipping-fee example:

```diff
- return subtotalVnd >= 500_000 ? 0 : 30_000;
+ return subtotalVnd > 500_000 ? 0 : 30_000;
```

The test at `500_000` must catch this difference. Mutation testing does not replace requirement analysis: a surviving mutant may be behaviorally equivalent on the valid domain, or the suite may not yet cover that path.

### 10.2. Traceability: linking requirements to tests

For larger systems, a traceability table shows which requirement is checked by which test:

| Requirement ID | Specification | Test case |
| --- | --- | --- |
| SHIP-01 | Subtotal under 500,000 → fee 30,000 | `subtotal=499_999` |
| SHIP-02 | Subtotal from 500,000 → fee 0 | `subtotal=500_000` |
| SHIP-03 | Negative or invalid format → error | `subtotal=-1`, `NaN` |
| SHIP-04 | Money uses safe integers | `subtotal=1.5`, oversized values |

Requirement IDs in the table are illustrative examples, not a real product's requirement list. When requirements change, the table helps locate tests needing review.

## 11. Common pitfalls

| Pitfall | Why it is dangerous | Mitigation |
| --- | --- | --- |
| Copying the tested algorithm to compute expected values | Oracle can share the exact same bug | Use example tables, independent formulas, business rules |
| Treating current output as the right answer | Institutionalizes buggy behavior | Verify against specs and acceptance criteria |
| Checking only "throws no error" | Misses wrong values, state, and side effects | Assert key behaviors |
| Omitting boundary checks | Easily misses comparison operator and rounding bugs | Apply boundary value analysis |
| Comparing floats with exact equality everywhere | False failures from representation error | Use problem-justified tolerances |
| Ignoring order or duplicates against contract | Wrong results get accepted | Match list/set/multiset comparison to spec |
| Locking expected outcomes under vague specs | Tests "pass" based on personal assumptions | Clarify requirements, record decisions |
| Accepting unreviewed snapshots | Locks buggy behavior as regression baseline | Review snapshot diffs semantically |
| Hardcoding uncontrolled clocks or random IDs | Unstable tests | Inject clocks, fix seeds, check properties |
| Assuming async systems update instantaneously | False failures or flaky tests | Poll within contract-defined time limits |
| Checking only response, ignoring persisted data | Misses wrong side effects | Assert state, events, and records as needed |

## 12. Applied exercises

### Exercise 1 — Writing an expected table from specifications

Specification: "Customers get a 10% discount on item subtotal if the subtotal is at least 1,000,000 VND; discount is rounded down to the nearest dong; negative subtotals are rejected."

Create an expected-results table for subtotals `999_999`, `1_000_000`, `1_000_001`, `0`, and `-1`. State clearly whether expected values represent the **discount amount** or **amount payable**.

*Hint:* If checking the **discount amount**, corresponding outputs are 0, 100,000, 100,000, 0, and input error. For 1,000,001, the discount is 100,000 VND after rounding down.

### Exercise 2 — Identifying a weak oracle

Inspect this test:

```ts
const actual = normalizeEmail("TEST@EXAMPLE.COM");
expect(actual.length).toBeGreaterThan(0);
```

What could still be wrong even when the test passes? Propose a stronger check **after confirming email normalization rules**.

*Hint:* Checking length does not show whether the address was normalized properly. Never assume the local part before `@` must always be lowercased: applicable rules must be confirmed against product and protocol standards.

### Exercise 3 — A problem where answers are hard to know

A system finds paths on a graph with non-negative edge weights. On very large graphs, precomputing shortest paths for every vertex pair is difficult. Propose at least three ways to verify outputs.

*Hint:* Verify the path uses valid edges and starts/ends at the right vertices; verify total weight calculation; test on small graphs with known answers; compare against an independent reference algorithm; verify the relation when scaling all positive weights uniformly by a positive factor. A valid path is not automatically the shortest one.

### Exercise 4 — Detecting conflicting oracles

Requirements state "orders from 500,000 VND get free shipping," while a sample test table lists `subtotal=500_000, expected=30_000`. As a tester, how do you handle this before updating the test?

*Hint:* Document the conflict, consult the requirement owner, align on the rule, and update the relevant doc/test with a clear rationale. Do not arbitrarily pick one out of convenience.

### Exercise 5 — Evaluating an asynchronous API

The specification states: "After creating an order successfully, confirmed status must appear within at most 3 seconds." The API returns HTTP 202 immediately and a worker updates the database in the background. Why can an assertion running immediately after HTTP 202 be inappropriate? Design a better check.

*Hint:* Poll status up to a 3-second deadline, verify the right order ID, and distinguish timeout, data errors, and failed requests. The 3-second bound comes directly from the exercise's specification.

## 13. Self-check questions

1. How does a test oracle differ from the function being tested?
2. Why does a passing test not prove a program is right for all inputs?
3. When a specification omits a rule for a boundary case, what must happen before writing expected values?
4. How do equivalence partitioning and boundary value analysis assist test creation?
5. When exact answers are unavailable, how can invariants, metamorphic testing, and differential testing help?
6. Why can a true property still be too weak to catch defects?
7. When testing an async API, what needs to be distinguished between immediate outcomes and outcomes requiring waiting?
8. When expected differs from actual, why check both the specification and oracle before modifying code?

## 14. Summary

**Testing is comparing actual behavior against a grounded expectation.** The value of test results depends simultaneously on three factors: sufficiently clear specifications, observations reflecting the behavior under test, and an oracle capable of distinguishing right from wrong under chosen criteria.

For simple problems, the oracle may be an exact expected value. For complex problems, nondeterministic outcomes, or uncomputable pre-answers, combine properties, invariants, cross-run relations, reference systems, and expert evaluation. No oracle replaces understanding **the software's actual contracts and risks**.

When practicing testing and debugging, always ask: **"Where does the right answer come from, under which conditions, and what discrepancies might the current check miss?"** That question turns an automated comparison into meaningful evidence of program quality.

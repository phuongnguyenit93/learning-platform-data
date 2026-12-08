# Quality of Test Data and Expected Outcomes

A test can pass, and even increase code coverage, without proving that the program handles requirements correctly. For example, a promotion calculation test using only ordinary orders can miss threshold bugs, while an assertion taking **the expected result from the very method under test** can repeat the method's own defect.

In the **CODE_QUALITY_FUNDAMENTALS** module, the goal is to understand the properties that make source code reliable, understandable, and easy to change. In the **Test Evidence** chapter, two questions belong side by side:

1. **Is the test data high enough quality to expose critical defects?**
2. **Do expected outcomes have an independent, clear, and sufficiently precise basis to detect deviations?**

A trustworthy test needs both **intentional inputs** and a **test oracle (basis for determining right/wrong)**. Running many iterations with poor data or weak assertions can create a false sense of security.

## 1. Test data and expected outcomes play different roles

A test case can be described as a triad:

> **Context and inputs → action → observable outcome**

For example, “a loyal customer buys items worth 200,000 VND” is only **input data**. We still need “the discount must be 20,000 VND” and “no unintended state was modified” to decide whether the program is right or wrong.

| Component | Question to answer | Example |
| --- | --- | --- |
| **Input data** | What is passed into the system? | Order subtotal 200,000 VND, loyal customer. |
| **Pre-run state** | What condition is the system in? | Voucher valid, order unpaid, account authorized. |
| **Action** | What operation is actually executed? | Calling the discount calculator or order creation API. |
| **Expected outcome** | Which value, error, or state change is right? | Returns 20,000 VND discount. |
| **Observed evidence** | What shows expectations were met? | Assertions, post-transaction data, event counts, API responses. |

If the data does not set up a situation capable of exposing defects, the test case can be **insensitive to bugs**. If expectations are merely “does not throw an exception”, the test case can miss a seriously wrong return value.

### Test data quality does not equal record count

A thousand random numbers all above a threshold can be worth less than three numbers **just below, equal to, and just above the threshold**. Evaluate data by **risk, behavior partitions, and fault-detection power**, rather than simply counting rows.

## 2. Qualities of good test data

| Quality | Practical meaning | Signs of poor data |
| --- | --- | --- |
| **Requirement-relevant** | Each case tests an identified rule or risk. | Arbitrary values chosen without knowing why they matter. |
| **Representative of behavior classes** | Covers normal, boundary, invalid, and key combinations. | Every case sits safely deep inside the valid domain. |
| **Capable of distinguishing right/wrong** | When a condition or formula is wrong, at least one case fails. | Inputs fail to trigger the faulty branch. |
| **Reproducible** | Same data and controlled context yield consistent results. | Relies on wall-clock time, shared data, or unseeded randomness. |
| **Independent and isolated** | Test cases do not depend on execution order or leftover data. | Only passes when run after another test that seeded a record. |
| **Understandable and traceable** | Easy to explain why values were picked and what the right result is. | Huge auto-generated data without recording failing cases. |
| **Safe and environment-appropriate** | Does not leak real data or cause out-of-scope side effects. | Copying personal production data into a test repository. |

**Representativeness always has limits.** A small dataset cannot be claimed to cover every real-world scenario. Select data based on input domains, specifications, past defects, and the consequences if code fails.

## 3. Running example: discount calculation per fixed rules

Suppose a system has a discount calculation function using **integer VND**. Exercise specification:

1. Merchandise subtotal (**subtotalVnd**) is an integer in the range **0 to 2,000,000,000**, inclusive. Outside this range, reject with **IllegalArgumentException**.
2. If subtotalVnd is **less than 200,000**, discount is 0.
3. From **200,000** upward, regular customers get **5%**, and loyal customers (**loyalCustomer = true**) get **10%**.
4. The discount amount is **rounded down to integer VND**, then capped at a maximum of **50,000 VND**.
5. The function only computes and returns a value; it **does not persist data or call external systems**.

This specification is the **source of expectations**. It must be agreed upon before looking at outputs from code. If any rule is ambiguous (such as rounding mode), clarify it before writing assertions.

### Independent expectation calculation

For a valid subtotal:

- If below 200,000: discount is **0**.
- If 200,000 or more: take **5% or 10%**, round down to integer VND, then take the smaller of that result and **50,000**.
- If out of range: must throw **IllegalArgumentException**.

Example: with subtotalVnd = **200,015** and loyal customer, 10% is **20,001.5** VND. Rounding down gives **20,001 VND**.

Another example: 10% of **500,010** is 50,001 VND; applying the 50,000 cap makes the expectation **50,000 VND**. If the capping step were omitted, the function would return 50,001 and the test would catch the defect.

Hand-computing from requirements and documenting transformations creates a **specification-level independent oracle**. Never treat the program under test's own output as its own standard.

## 4. Choosing data via equivalence classes and boundary values

**Equivalence partitioning** groups inputs expected to trigger similar behavior. **Boundary value analysis** focuses on transition points between partitions.

For the specification above, notable regions include:

| Partition | Representative value | Reason to check |
| --- | --- | --- |
| Negative subtotal | -1 | Rejected; no discount calculated for invalid data. |
| Zero subtotal | 0 | Smallest valid value. |
| Below eligibility threshold | 199,999 | No discount even for loyal customers. |
| At eligibility threshold | 200,000 | Must begin applying 5% or 10%. |
| Just above threshold | 200,001 | Catches comparison operators and boundary errors. |
| Non-integer percentage result | 200,015 | Catches wrong rounding or premature truncation. |
| Before 10% cap | 499,999 | 49,999 VND discount after rounding down. |
| At 10% cap | 500,000 | Exact 50,000 VND discount. |
| Above 10% cap | 500,010 | Must not exceed 50,000 VND. |
| At 5% cap | 1,000,000 | Regular customer hits 50,000 VND cap. |
| Maximum valid subtotal | 2,000,000,000 | Large value that must still calculate safely. |
| Above maximum | 2,000,000,001 | Rejected rather than miscalculated or overflowed. |

You do not need to test every integer across such a wide range. The goal is picking values **representative of distinct behaviors**, prioritizing places where a wrong comparison operator or rounding rule produces a different answer.

### Test case table with expected outcomes

| ID | subtotalVnd | loyalCustomer | Expectation | Rule under test |
| --- | ---: | :---: | ---: | --- |
| D01 | 0 | false | 0 | Valid lower bound. |
| D02 | 199,999 | true | 0 | Threshold not reached. |
| D03 | 200,000 | false | 10,000 | At threshold, 5% rate. |
| D04 | 200,000 | true | 20,000 | At threshold, 10% rate. |
| D05 | 200,001 | false | 10,000 | Just above threshold, rounded down. |
| D06 | 200,015 | true | 20,001 | Fractional remainder at 10%. |
| D07 | 499,999 | true | 49,999 | Below 10% cap. |
| D08 | 500,000 | true | 50,000 | At 10% cap. |
| D09 | 500,010 | true | 50,000 | Above cap, must clamp. |
| D10 | 999,999 | false | 49,999 | Below 5% cap. |
| D11 | 1,000,000 | false | 50,000 | At 5% cap. |
| D12 | 2,000,000,000 | true | 50,000 | Valid upper limit. |
| D13 | -1 | true | IllegalArgumentException | Negative subtotal. |
| D14 | 2,000,000,001 | false | IllegalArgumentException | Exceeds upper limit. |

Values in the table are **expected results derived from the specification**, not outputs copied from an existing function. For error cases, the expectation is an **exception type**, not a numeric value.

Such a table lets reviewers ask: “If the condition changed from **>= 200,000** to **> 200,000**, which cases would fail?” The answer is at least **D03 and D04**.

## 5. Illustrative Java code and running vs. being correct

A Java 17 implementation for the specification above:

~~~java
public final class DiscountCalculator {
    private static final long MIN_SUBTOTAL = 0L;
    private static final long MAX_SUBTOTAL = 2_000_000_000L;
    private static final long ELIGIBLE_THRESHOLD = 200_000L;
    private static final long DISCOUNT_CAP = 50_000L;

    private DiscountCalculator() {
    }

    public static long calculate(long subtotalVnd, boolean loyalCustomer) {
        if (subtotalVnd < MIN_SUBTOTAL || subtotalVnd > MAX_SUBTOTAL) {
            throw new IllegalArgumentException("Subtotal is out of range");
        }

        if (subtotalVnd < ELIGIBLE_THRESHOLD) {
            return 0L;
        }

        int percent = loyalCustomer ? 10 : 5;
        long rawDiscount = subtotalVnd * percent / 100L;
        return Math.min(rawDiscount, DISCOUNT_CAP);
    }
}
~~~

Because the subtotal is capped at 2,000,000,000 and the percentage at 10, multiplication in **long** stays safely within `long` bounds. Integer division by **100** rounds down accurately for non-negative numbers in the specification.

If input limits are removed or data types change, **overflow** risks must be re-evaluated. For real monetary applications, smallest currency units, rounding rules, and numeric types must align with the business contract.

This code is concise, yet inspecting the implementation alone does not prove the rules are right. Evidence comes from **an independent specification, discriminating data, and concrete assertions**.

## 6. Write assertions from expectations, not from the code under test

A weak test:

~~~java
// WRONG: using the same method to compute both actual and expected.
long actual = DiscountCalculator.calculate(200_015L, true);
long expected = DiscountCalculator.calculate(200_015L, true);
assertEquals(expected, actual);
~~~

If the implementation rounds incorrectly, both actual and expected are wrong in the exact same way. The test passes anyway.

A valuable test:

~~~java
long actual = DiscountCalculator.calculate(200_015L, true);

// Expected 20,001 was calculated independently from the 10% rule,
// rounded down to integer VND.
assertEquals(20_001L, actual);
~~~

Evidence becomes clearer when test cases tie directly to **a published rule**. Hard-coding expected numbers does not automatically create quality: you must know where those numbers came from and whether business stakeholders reviewed them.

**Avoid:**

- Writing tests that only assert a function throws no exception when business rules require concrete values.
- Copying the implementation's formula into the test and calling it an independent oracle.
- Changing expected numbers to match actual outputs just to turn tests green without verifying the specification.
- Using the same misconfiguration or faulty dataset for both a reference system and the system under test.

## 7. Turning the expectation table into JUnit 5 tests

Parameterized test example. This requires **JUnit Jupiter** and **junit-jupiter-params** in the project's test environment.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

class DiscountCalculatorTest {
    @ParameterizedTest(
            name = "subtotal={0}, loyal={1}, expected={2}")
    @CsvSource({
            "0, false, 0",
            "199999, true, 0",
            "200000, false, 10000",
            "200000, true, 20000",
            "200001, false, 10000",
            "200015, true, 20001",
            "499999, true, 49999",
            "500000, true, 50000",
            "500010, true, 50000",
            "999999, false, 49999",
            "1000000, false, 50000",
            "2000000000, true, 50000"
    })
    void matchesBusinessExamples(
            long subtotal, boolean loyal, long expected) {
        assertEquals(expected,
                DiscountCalculator.calculate(subtotal, loyal));
    }

    @ParameterizedTest
    @ValueSource(longs = {-1L, 2_000_000_001L})
    void rejectsOutOfRangeSubtotal(long subtotal) {
        assertThrows(IllegalArgumentException.class,
                () -> DiscountCalculator.calculate(subtotal, true));
    }

    @Test
    void loyaltyNeverReducesDiscountForSameValidAmount() {
        long subtotal = 300_000L;

        assertTrue(
                DiscountCalculator.calculate(subtotal, true)
                >= DiscountCalculator.calculate(subtotal, false));
    }
}
~~~

Parameterized testing keeps **test data and expectations** in one place while reducing Arrange–Act–Assert duplication. Data rows are also easy to cross-check against business tables during review.

Still, **table row count does not guarantee reliability**. If every expected value in the table was miscalculated due to misunderstanding the spec, passing tests only show the code and table share the same misunderstanding.

Alongside unit tests for pure functions, real APIs also need tests for **input parsing, authorization, persistence, side effects, and error responses**.

## 8. Expected outcomes go beyond return values

When operations have side effects, correct outcomes also include **state** and **what must not happen**.

For example, a refund command: returning HTTP 200 is not enough to prove the refund succeeded properly. Verify:

| Aspect | Expectation to state |
| --- | --- |
| **Value or response** | Returns transaction ID and status per contract. |
| **Persisted state** | Total refunded amount does not exceed refundable amount. |
| **Side effects** | Payment command sent the right number of times under duplicate-prevention rules. |
| **Rejection cases** | Unpaid orders are rejected; no fake valid refund record created. |
| **Timeout cases** | Does not assume the transaction never happened; supports lookup or reconciliation. |
| **Unrelated data** | Other orders' statuses and other account balances remain untouched. |

A test asserting only **assertNotNull(response)** can miss corrupted writes. Conversely, asserting “no side effects occurred” may be the single most important check for invalid inputs.

High-level testing pattern example:

~~~java
// Integration test idea (dependencies are hypothetical):
// 1. Arrange an unpaid order.
// 2. Call refundService.refund(orderId).
// 3. Assert BusinessRejectedException is thrown.
// 4. Assert paymentGateway was never called.
// 5. Assert no refund record was created.
~~~

This is a **description of testing intent**, not a standalone runnable program. In real projects, methods and call-monitoring mechanisms depend on the specific architecture.

## 9. State data and event ordering are also test data

For pure functions, test data consists mostly of parameters. For systems with databases or multiple services, **pre-execution context** also determines outcomes.

Suppose testing an order state transition from PENDING to PAID:

- Order is PENDING → eligible for payment.
- Order is already PAID → repeated call must not create a new payment transaction.
- Order is CANCELLED → reject.
- Two concurrent payment requests → must guard against duplicate processing.
- Payment service accepts request but response is lost → outcome may be uncertain.

In these scenarios, varying only an **orderId** parameter is not enough. Datasets must describe **initial state**, prior requests, permissions, timing, and dependency outcomes.

### Test fixture quality

A **fixture** is the dataset and context prepared before a test case. A good fixture should:

1. Create enough data for the tested behavior to occur.
2. Avoid creating unrelated objects that obscure deciding conditions.
3. Make clear which state drives outcome differences.
4. Never share mutable state that makes one test depend on another.
5. Have appropriate cleanup or rollback mechanisms when writing to a test DB.

A test that only passes when **a user with a specific hardcoded ID already exists in a developer's local database** is weak evidence: it is not reproducible on CI or other machines.

## 10. Negative data, unusual data, and defensive behavior

Good test data includes cases the system **must reject or handle safely**, not only valid inputs.

| Data type | Example | What to verify |
| --- | --- | --- |
| **Missing or null** | Absent product code, null body. | Validation response or published behavior. |
| **Empty or whitespace** | Empty string, multiple spaces. | Accepted or normalized per contract? |
| **Arithmetic bounds** | -1, 0, max value, and max+1. | Stays within range without overflow. |
| **Unicode** | Accented characters, emoji, combining sequences. | Proper length handling, normalization, and display. |
| **Dates and time zones** | Month ends, leap days, day boundaries. | No improper reliance on machine local time or timezone. |
| **Large or nested arrays** | Lists at and above limits. | Rejected or processed within allowed resources. |
| **Invalid cross-field values** | End date before start date. | Cross-field violations caught. |
| **Invalid state** | Refunding an unpaid order. | Persists nothing and reports proper error type. |
| **Dependency failure** | Timeout, lost connection, invalid response. | Does not become wrong business state or unsafe retry. |

There is no universal list of “bad inputs” for every API. Choose based on **contracts**, **code paths**, and **consequences of mishandling**. For instance, complex Unicode strings matter much more in username handling than in a function summing two integers.

## 11. Creating expected outcomes when exact answers are hard to compute

Not every output is easy to compute by hand. For large algorithms or multi-step integrations, different types of **test oracles** can be used:

| Oracle type | How it is used | Limits to remember |
| --- | --- | --- |
| **Specification & business examples** | Outcomes accepted by product owners, domain experts, or contract docs. | Specs may omit boundaries or be misunderstood. |
| **Independent calculation** | Using another reasoning method or tool to find the answer. | Avoid copying formulas and bugs from code under test. |
| **Reference implementation** | Comparing against a previously verified system in a suitable scope. | The reference system might also contain bugs or legacy rules. |
| **Golden file / snapshot** | Saving reviewed outputs to catch unexpected changes. | Easy to accidentally “re-approve” bugs without inspecting diffs. |
| **Invariants** | Asserting conditions that must always hold, e.g., discount never exceeds cap. | Necessary, though they may not pinpoint the exact value. |
| **Metamorphic relations** | Checking relations across multiple runs, e.g., higher subtotal never lowers discount under the same policy. | Many broken implementations can still satisfy the relation. |
| **External system results** | Reconciling data or events against a trusted source. | Depends on timing, data freshness, and source integrity. |

Example with DiscountCalculator:

- **Concrete expectation:** 200,015 VND, loyal customer → **20,001 VND**.
- **Invariant:** Output is always within **0 to 50,000 VND** for valid inputs.
- **Metamorphic relation:** For the same customer tier and valid inputs, increasing subtotal never reduces the discount under this policy.

All three complement each other. An implementation that always returns **0** satisfies **0 ≤ discount ≤ 50,000** and monotonicity with subtotal, yet is wrong on every eligible order. Therefore, **never replace concrete expected outcomes with overly weak properties**.

## 12. Random data and property-based testing

Automated data generation expands coverage into cases authors might not think of. However, generating many values from a range does not guarantee hitting decision points.

For example, generating subtotals uniformly between 1 million and 2 million means nearly every case hits the discount cap, making it unlikely to catch bugs at the 200,000 threshold or rounding errors.

A balanced combination:

1. **Fixed examples with clear expectations** at the 200,000 threshold, 500,000/1,000,000 caps, and adjacent boundary values.
2. **Generated data** across identified partitions, covering both valid and invalid ranges.
3. **Meaningful properties** derived from rules, not merely asserting non-null results.
4. **Recording seeds or shrunk failing cases** so bugs stay reproducible.
5. **Appropriate bounds and distributions** so generated data does not cluster only in low-value regions.

Example of a finite-scope property check:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class DiscountPropertiesTest {
    @Test
    void discountIsBoundedAndLoyaltyDoesNotReduceIt() {
        long[] samples = {
                0L, 199_999L, 200_000L, 200_015L,
                499_999L, 500_000L, 999_999L,
                1_000_000L, 2_000_000_000L
        };

        for (long subtotal : samples) {
            long standard = DiscountCalculator.calculate(subtotal, false);
            long loyal = DiscountCalculator.calculate(subtotal, true);

            assertTrue(standard >= 0L && standard <= 50_000L);
            assertTrue(loyal >= 0L && loyal <= 50_000L);
            assertTrue(loyal >= standard);
        }
    }
}
~~~

This snippet is a **property check over a fixed sample set**, not a full property-based testing framework capable of generation and shrinking. It supplements the concrete assertions in Section 7 rather than replacing them.

## 13. Avoiding test data that causes unstable results

Good data must be **reproducible**. Common causes of tests flipping between green and red:

- Calling **LocalDateTime.now()** or the OS clock across steps while expecting fixed timestamps.
- Using **UUIDs/randomness** without logging seeds or the actual failing inputs.
- Relying on **database record ordering** when the query does not specify sorting.
- Relying on **shared test data** that other pipelines can mutate.
- Using **real external APIs** with fluctuating network, quotas, or data as unit-test oracles.
- Pinning dates without pinning **time zones, locales, or conversion rules**.

For time-dependent logic, inject a **Clock** or pass an explicit timestamp so tests verify before/after deadlines deterministically. For random data, use reproducible seeds. For DBs, each test should manage its own fixture and state.

Not every integration test can eliminate all variability. When real environments are required, distinguish **environment failures** from **wrong business outcomes**, and retain logs and diagnostic info for reproduction.

## 14. Realistic yet safe data

Using data representative of production behavior is vital—especially for lengths, characters, value distributions, rare states, and multi-table relationships. Still, real user data must not be copied indiscriminately into tests.

Appropriate approaches:

- Generate **synthetic data** matching required shapes and distributions.
- Maintain **referential constraints**: orders must reference properly created users and products.
- Anonymize under approved procedures if original data is unavoidable, and evaluate re-identification risk.
- Separate accounts, tokens, phone numbers, and notification addresses from real environments.
- When fake data simulates operational errors, clearly document the **simulated condition** and prevent tests from triggering external side effects.

Data that looks “real” yet has broken foreign keys, lacks historical states, or misses boundary distributions is still low-quality test data.

## 15. Good test evidence must explain failures

When a test fails, logs need enough context to investigate:

| Information | Example |
| --- | --- |
| **Case name and rule** | D06 – 10%, rounded down to integer VND. |
| **Key inputs** | subtotalVnd = 200,015, loyalCustomer = true. |
| **Expected outcome** | 20,001 VND, from specification. |
| **Actual outcome** | 20,000 VND. |
| **Execution conditions** | Code version, seed, config, or mocked timestamp when relevant. |
| **Observed side effects** | DB write or no write, event emission, dependency calls. |

From a **20,001 vs. 20,000** mismatch, an investigator can suspect premature truncation in multiplication/division. Even so, do not conclude the root cause from a single assertion alone: inspect code, data, and execution conditions to confirm.

A vaguely named test like **testCalculate()** failing with “expected true but was false” provides far less context than a test tied to a rule.

### Mutation testing as a test quality probe

You can assess a suite's sensitivity by **deliberately introducing small defects in the implementation**: changing >= to >, 10% to 5%, removing the cap, or changing rounding.

Strong data and oracles should catch many meaningful defects:

| Hypothetical defect | Cases expected to catch it |
| --- | --- |
| Using subtotalVnd > 200,000 instead of >= | D03, D04. |
| Loyal customer only gets 5% | D04, D06, D07. |
| Wrong percentage rounding | D06, D07, D10. |
| Removing 50,000 cap | D09, D12. |
| Accepting negative subtotal | D13. |

These rows are **theoretical analysis**, not results of an actual mutation test run. In practice, an undetected mutant may indicate test insensitivity or an equivalent mutant within the valid domain; analyze before concluding.

## 16. Risk-driven workflow for designing test data and expectations

Use this workflow for a specific business change:

1. **Use the specification as baseline.** Document valid inputs, calculation rules, rounding, exceptions, and side effects.
2. **Map behavior partitions.** Distinguish normal, at-threshold, near-threshold, out-of-range, state, and dependency conditions.
3. **Select data with rationale.** Each case should tie to a rule or defect you intend to detect.
4. **Compute expected outcomes independently.** Use confirmed examples, hand math, verified references, or appropriate invariants.
5. **Write sufficiently strong assertions.** Check values, error types, state, and relevant side effects.
6. **Ensure reproducibility.** Pin time, seeds, fixtures, configuration, and state as needed.
7. **Check quality via hypothetical changes.** Ask which case fails for each common defect, and which cases are missing.
8. **Update evidence when contracts change.** Never blindly change expected to match actual; verify the reason for change and compatibility.

**Effort must be proportional to risk.** A label formatting function may need a few typical examples and boundary cases. Payment, authorization, or data-recovery features require state data, failure paths, and stricter test evidence.

## 17. Self-practice scenarios

### Exercise 1 — Plenty of data but missing expectations

A team generates 10,000 random orders, calls DiscountCalculator, and only asserts that the result is non-negative.

**Question:** Which defects could this test suite miss?

**Hint:** Returning 0 for all orders is non-negative yet wrong for every eligible discount. Concrete expectations at decision points plus limit, rate, and rounding checks are needed.

### Exercise 2 — Finding bugs at branch transitions

The suite currently tests subtotals **250,000**, **300,000**, and **400,000** for regular customers.

**Question:** What minimum values should be added to verify the 200,000 threshold condition?

**Hint:** Try **199,999**, **200,000**, **200,001**; since there are two customer tiers, also consider **loyalCustomer = true/false** at the decision point.

### Exercise 3 — Oracle coupled to implementation

A test computes expected by calling the very function under test and comparing it with a second call's result.

**Question:** Why does this test verify almost nothing about correctness?

**Hint:** Both values can be wrong in the exact same way. Expected must be determined from rules or an independent source.

### Exercise 4 — Order-dependent tests

One test creates an order with a fixed ID; the next test assumes that order already exists in the database. Running the whole suite passes; running the second test alone fails.

**Question:** What needs to be fixed?

**Hint:** Each test should prepare its own fixture or use explicit setup, isolate state, and clean up so outcomes do not depend on test order.

### Exercise 5 — Right return value but wrong side effect

A refund API returns SUCCESS as expected, yet sends the refund command twice.

**Question:** Which assertion is missing?

**Hint:** Verify provider call counts, transaction IDs, persisted state, and duplicate-handling mechanisms. Comparing responses alone does not prove correctness.

---

**Key takeaway:** Test evidence quality depends on both **test data capable of triggering deviations** and **expected outcomes derived independently and clearly enough to recognize deviations**. Choose data by partitions and boundaries, check state and side effects, keep tests reproducible, and verify expectations against business requirements rather than against the code under test.

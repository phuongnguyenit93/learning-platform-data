# Using Table-Driven or Property-Based Testing for Appropriate Calculation Rules

A pricing calculation rule often has many edge cases: no discount, full discount, intermediate discount rates, rounding to the smallest unit of currency, and very large amounts. Writing one test for a single normal example is not enough to prove the rule is right. Yet writing hundreds of manual examples is hard to read and easy to overlook cases in.

In Clean Architecture, pure calculation rules belong in the domain (value objects, entities, or domain services) and should be tested without HTTP, databases, or brokers. **Table-driven testing** fits when important examples and expected outcomes are known upfront. **Property-based testing** fits when you can state invariants that must hold across a broad input space and let the tool generate inputs to search for counterexamples.

This lesson belongs to the **Domain Testing** chapter of the Clean Architecture module, focusing on picking the right approach for calculation rules. The running example applies a percentage discount to a monetary amount stored as integer minor units to avoid floating-point error.

After this lesson, you will be able to:

- Choose table-driven tests for concrete business examples and property-based tests for general invariants.
- Build tests for monetary calculations with explicit rounding rules.
- Express properties such as bounded results, monotonicity, and identity.
- Use generators, seeds, and shrinking to discover and reproduce counterexamples.
- Keep domain tests independent of frameworks and infrastructure per the Dependency Rule.
- Avoid duplicate tests, weak properties, or assertions on implementation details.

## 1. Choosing the Approach Based on Rule Shape

| Approach | Question It Answers | Example | Strengths |
| --- | --- | --- | --- |
| **Table-driven** | For this specific input, what must the exact output be? | 10,000 VND with 10% discount equals 9,000 VND. | Easy to read, easy to review, expresses concrete business examples and key boundaries. |
| **Property-based** | For all valid inputs in the domain, what must always hold true? | Discounted price is non-negative and never exceeds the original price. | Explores combinations and edge cases the test author may not anticipate. |
| **Example-based + property-based** | Are there both specific results and general invariants? | Table tests rounding; properties test bounds and monotonicity. | Combines readability with broad coverage. |

Not every rule has useful properties. If outcomes depend on tax tables, holiday calendars, or externally mandated policies, a set of examples verified by a domain expert may be a more reliable oracle than a derived property. Conversely, calculations with clear mathematical invariants are an ideal fit for property-based testing.

## 2. Placing Calculation Rules in the Domain

We establish these conventions:

- Monetary amounts are stored as integer minor units; e.g., VND uses đồng, USD uses cents.
- Discount rates are stored in basis points: 1 basis point (bp) = 0.01%; 1,000 bp = 10%; 10,000 bp = 100%.
- Only non-negative subtotals and rates from 0 to 10,000 bp are accepted.
- Discount amounts are rounded **half-up** to the nearest minor unit.
- Discounted price equals subtotal minus discount amount; it is never negative.

The rounding rule must be an agreed business decision. If the system chooses truncation, banker's rounding, or per-line-item rounding instead of order-total rounding, both the implementation and expected cases must change to match that policy.

### 2.1. Value Objects and Pure Domain Function

~~~ts
// domain/money.ts
export class Money {
  // Illustrative allowlist; production reads the list from the domain currency policy.
  private static readonly supportedCurrencies = new Set([
    "VND",
    "USD",
    "JPY",
  ]);

  private constructor(
    readonly minorUnits: bigint,
    readonly currency: string,
  ) {
    Object.freeze(this);
  }

  static create(
    minorUnits: bigint,
    currency: string,
  ): Money {
    if (typeof minorUnits !== "bigint" || minorUnits < 0n) {
      throw new Error("MONEY_CANNOT_BE_NEGATIVE");
    }
    if (!Money.supportedCurrencies.has(currency)) {
      throw new Error("INVALID_CURRENCY");
    }
    return new Money(minorUnits, currency);
  }
}

// domain/discount-rate.ts
export class DiscountRate {
  private constructor(readonly basisPoints: number) {
    Object.freeze(this);
  }

  static create(basisPoints: number): DiscountRate {
    if (!Number.isSafeInteger(basisPoints) ||
        basisPoints < 0 ||
        basisPoints > 10_000) {
      throw new Error("INVALID_DISCOUNT_RATE");
    }
    return new DiscountRate(basisPoints);
  }
}

// domain/pricing.ts
import { Money } from "./money";
import { DiscountRate } from "./discount-rate";

export function applyDiscount(
  subtotal: Money,
  rate: DiscountRate,
): Money {
  const discountMinor = (
    subtotal.minorUnits * BigInt(rate.basisPoints) + 5_000n
  ) / 10_000n;

  return Money.create(
    subtotal.minorUnits - discountMinor,
    subtotal.currency,
  );
}
~~~

This is a pure calculation: the same input always yields the same output, with no reads from clocks, config, databases, or external services. `BigInt` preserves large integer precision; never convert monetary amounts to `number` or `float`.

Private constructors ensure callers create `Money` and `DiscountRate` via factories. The example throws exceptions on invariant-violating inputs for brevity; a project may use `Result`/typed errors if that is the domain convention. Tests verify both valid ranges and rejected inputs.

## 3. Table-Driven Tests: Examples and Boundaries with Deterministic Outcomes

Table-driven tests group structurally identical cases as data. Each entry specifies inputs, expected output, and optionally a reason so reviewers understand the policy.

~~~ts
// domain/pricing.table.test.ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { Money } from "./money";
import { DiscountRate } from "./discount-rate";
import { applyDiscount } from "./pricing";

const cases = [
  {
    name: "no discount",
    subtotal: 10_000n,
    rate: 0,
    expected: 10_000n,
  },
  {
    name: "10 percent discount",
    subtotal: 10_000n,
    rate: 1_000,
    expected: 9_000n,
  },
  {
    name: "full discount",
    subtotal: 10_000n,
    rate: 10_000,
    expected: 0n,
  },
  {
    name: "half-up rounding: 1 minor unit at 50 percent discount",
    subtotal: 1n,
    rate: 5_000,
    expected: 0n,
  },
  {
    name: "half-up rounding: 3 minor units at 50 percent discount",
    subtotal: 3n,
    rate: 5_000,
    expected: 1n,
  },
  {
    name: "large subtotal preserves exact integer precision",
    subtotal: 9_000_000_000_000_001n,
    rate: 1_000,
    expected: 8_100_000_000_000_001n,
  },
] as const;

for (const item of cases) {
  test(item.name, () => {
    const result = applyDiscount(
      Money.create(item.subtotal, "VND"),
      DiscountRate.create(item.rate),
    );

    assert.equal(result.minorUnits, item.expected);
    assert.equal(result.currency, "VND");
  });
}

test("rejects out-of-range discount rates", () => {
  assert.throws(() => DiscountRate.create(-1));
  assert.throws(() => DiscountRate.create(10_001));
  assert.throws(() => DiscountRate.create(12.5));
});

test("rejects negative money and invalid currencies", () => {
  assert.throws(() => Money.create(-1n, "VND"));
  assert.throws(() => Money.create(100 as unknown as bigint, "VND"));
  assert.throws(() => Money.create(100n, "VN"));
});
~~~

These cases are chosen deliberately:

- **0% and 100%** are the two endpoints of the rate range.
- **10%** is an easy-to-verify business example.
- **1 and 3 minor units at 50%** distinguish fractional tie handling and confirm half-up rounding.
- **Large amounts** catch bugs where an implementation accidentally converts `BigInt` to floating point.
- **Invalid inputs** verify that factories protect value object invariants.

Note: under half-up rounding, 1 minor unit at 50% gives a 0.5 discount, which rounds up to 1; hence the discounted price is 0. For 3 minor units, a 1.5 discount rounds up to 2; the discounted price is 1. These two examples lock down the tie-breaking policy.

## 4. Property-Based Tests: Verifying What Always Holds

One example confirms that 10,000 discounted by 10% equals 9,000. It does not prove other amounts, other rates, or other rounding points behave correctly. Property-based testing states general invariants and generates many inputs across the valid domain.

For `applyDiscount`, we can state:

1. **Bounded result:** \(0 \leq discounted \leq subtotal\).
2. **Currency preservation:** the result currency matches the input currency.
3. **Identity:** a rate of 0 bp preserves the subtotal.
4. **Full discount:** 10,000 bp brings the result to 0.
5. **Monotonicity:** for the same subtotal, a higher discount rate never increases the discounted price.
6. **Determinism:** the same subtotal and rate always yield the same result.

### 4.1. Generating Inputs with fast-check

~~~ts
// domain/pricing.property.test.ts
import { test } from "node:test";
import assert from "node:assert/strict";
import fc from "fast-check";
import { Money } from "./money";
import { DiscountRate } from "./discount-rate";
import { applyDiscount } from "./pricing";

const subtotalArb = fc.bigInt({
  min: 0n,
  max: 10n ** 24n,
});
const rateArb = fc.integer({
  min: 0,
  max: 10_000,
});
const currencyArb = fc.constantFrom("VND", "USD", "JPY");

test("discounted price always stays within [0, subtotal]", () => {
  fc.assert(
    fc.property(subtotalArb, rateArb, (subtotal, rate) => {
      const result = applyDiscount(
        Money.create(subtotal, "VND"),
        DiscountRate.create(rate),
      );

      assert.ok(result.minorUnits >= 0n);
      assert.ok(result.minorUnits <= subtotal);
      assert.equal(result.currency, "VND");
    }),
    { numRuns: 1_000 },
  );
});

test("0 bp preserves subtotal", () => {
  fc.assert(
    fc.property(subtotalArb, (subtotal) => {
      const result = applyDiscount(
        Money.create(subtotal, "USD"),
        DiscountRate.create(0),
      );
      assert.equal(result.minorUnits, subtotal);
    }),
  );
});

test("10000 bp reduces discounted price to zero", () => {
  fc.assert(
    fc.property(subtotalArb, (subtotal) => {
      const result = applyDiscount(
        Money.create(subtotal, "USD"),
        DiscountRate.create(10_000),
      );
      assert.equal(result.minorUnits, 0n);
    }),
  );
});

test("preserves currency for every supported currency", () => {
  fc.assert(
    fc.property(subtotalArb, rateArb, currencyArb, (subtotal, rate, currency) => {
      const result = applyDiscount(
        Money.create(subtotal, currency),
        DiscountRate.create(rate),
      );
      assert.equal(result.currency, currency);
    }),
  );
});

test("same input always produces same output", () => {
  fc.assert(
    fc.property(subtotalArb, rateArb, currencyArb, (subtotal, rate, currency) => {
      const input = Money.create(subtotal, currency);
      const discount = DiscountRate.create(rate);
      const first = applyDiscount(input, discount);
      const second = applyDiscount(input, discount);

      assert.equal(first.minorUnits, second.minorUnits);
      assert.equal(first.currency, second.currency);
    }),
  );
});

test("increasing discount rate never increases discounted price", () => {
  fc.assert(
    fc.property(
      subtotalArb,
      rateArb,
      rateArb,
      (subtotal, firstRate, secondRate) => {
        const lower = Math.min(firstRate, secondRate);
        const higher = Math.max(firstRate, secondRate);
        const lowerPrice = applyDiscount(
          Money.create(subtotal, "VND"),
          DiscountRate.create(lower),
        ).minorUnits;
        const higherPrice = applyDiscount(
          Money.create(subtotal, "VND"),
          DiscountRate.create(higher),
        ).minorUnits;

        assert.ok(higherPrice <= lowerPrice);
      },
    ),
    { numRuns: 2_000 },
  );
});
~~~

`fast-check` generates inputs, runs each property repeatedly, and shrinks inputs when a counterexample is found. For instance, if a bug only happens at small subtotals and exactly 5,000 bp, shrinking can reduce the failure to a tiny, reproducible pair that is easy to understand.

`numRuns` is the number of samples executed per test run, not a mathematical proof over all inputs. Choose generator ranges intentionally: include 0, near-boundary values, large amounts, and rates that cause rounding ties. Table-driven tests must still retain examples approved by domain experts.

### 4.2. Testing Monotonicity Across Pairs of Rates

The monotonicity property above compares any two generated rates after ordering them. It checks the relationship between two computations without relying on a specific expected amount. If the implementation rounds inconsistently or flips the rate direction, the test has a strong chance of finding a counterexample.

### 4.3. Do Not Write Properties That Merely Repeat the Implementation

A weak property:

~~~ts
fc.assert(
  fc.property(subtotalArb, rateArb, (subtotal, rate) => {
    const result = applyDiscount(
      Money.create(subtotal, "VND"),
      DiscountRate.create(rate),
    );
    assert.equal(typeof result.minorUnits, "bigint");
  }),
);
~~~

This property only checks the return type, not the discount rule. Good properties express what business stakeholders expect: bounded outputs, 0% as identity, 100% as zero, and higher rates never yielding higher prices.

## 5. Adding Rounding and Error-Bound Properties

When policy specifies half-up rounding, you can verify that the rounded discount stays within half a minor unit of the ideal value. Avoid using floating point as an oracle; express the formula using scaled integers:

~~~ts
test("half-up discount deviates by at most half a minor unit", () => {
  fc.assert(
    fc.property(subtotalArb, rateArb, (subtotal, rate) => {
      const result = applyDiscount(
        Money.create(subtotal, "VND"),
        DiscountRate.create(rate),
      );
      const actualDiscount = subtotal - result.minorUnits;
      const scaledIdeal = subtotal * BigInt(rate);

      // discount = round-half-up(subtotal * rate / 10000)
      // Equivalent integer condition:
      // 2 * |actual * 10000 - scaledIdeal| <= 10000.
      const error = (
        actualDiscount * 10_000n - scaledIdeal
      );
      assert.ok(error >= -5_000n && error <= 5_000n);
    }),
  );
});
~~~

This property expresses rounding error in scaled integer units. If policy changes to another rounding mode, both the property and table cases must be updated together. Do not leave a rounding test tied to an outdated assumption after business rules change.

## 6. Organizing Tests to Preserve the Dependency Rule

Domain tests only need to import domain types/functions and the test framework. They do not need:

- Starting an HTTP server or broker.
- Connecting to a real database to test a pure calculation.
- Mocking a repository when the domain function does not call a repository.
- Reading environment variables or the system clock.
- Creating JWTs, requests, ORM entities, or framework contexts.

Example layout:

~~~text
src/
  domain/
    money.ts
    discount-rate.ts
    pricing.ts
  application/
    checkout/
      calculate-order-total.ts
  adapters/
    http/
    persistence/
test/
  domain/
    pricing.table.test.ts
    pricing.property.test.ts
~~~

Tests import inward from `domain/**`. If a domain test has to boot Express, PostgreSQL, or a message broker just to verify a formula, that is a signal the domain has an inward-violating dependency or the calculation has not been extracted into a pure policy.

Application tests can verify that a use case invokes the domain function at the right time and handles output ports properly; persistence integration tests verify mappings and transactions. Each layer answers a different question.

## 7. Controlling Generators, Seeds, and Failure Reproducibility

Property-based tests can fail on randomized inputs. To turn a failure into a permanent regression test:

1. Preserve the test runner output: seed, path/iteration, and counterexample.
2. Re-run with the seed/path provided by the library to reproduce the failure.
3. Extract the counterexample into a named table-driven test case describing the bug.
4. Fix the implementation and re-run both example-based and property-based tests.
5. Never alter a fixed seed just to make the test "green" without explaining the failure.

You can use a fixed seed in CI for reproducible runs, provided you still run enough iterations and cover diverse input domains. Some teams run larger iteration counts in nightly pipelines while keeping pull request tests fast.

Do not use generators that produce only "nice" inputs such as small positive numbers, tidy 10% rates, or simple ASCII strings if the rule can encounter large numbers, zero boundaries, odd fractions, Unicode, or unusual inputs. Generators must reflect the valid input domain and risk areas.

## 8. Common Mistakes

| Mistake | Why It Is Ineffective | How to Improve |
| --- | --- | --- |
| Having only one happy-path test. | Misses boundaries and rounding. | Add table cases for 0, max, ties, and large amounts. |
| Using `number` for money. | Floating point can corrupt results. | Use integer minor units or domain-appropriate decimal arithmetic. |
| Properties testing implementation details. | Tests can pass even when policy is wrong. | State invariants from a business perspective. |
| Generators skipping boundaries. | Many samples still miss error-prone regions. | Generate 0, max, near-boundary values, and tie-inducing inputs. |
| Overly broad properties with weak oracles. | Complex tests that fail to catch real bugs. | Choose a few strong, meaningful properties. |
| Contradictions between tables and properties. | Unclear which policy is the source of truth. | Define rounding/overflow policy first, then align tests. |
| Discarding failing seeds. | Bugs are hard to reproduce and may regress. | Record the seed/counterexample and add a regression case. |
| Over-mocking in domain tests. | Obscures real behavior and harms readability. | Test pure functions and value objects directly. |
| Replacing all examples with property tests. | Hard to explain specific rules to reviewers. | Keep table cases for key business decisions. |

## 9. Review Checklist

- [ ] Calculation rules live in the appropriate domain/value object/domain service.
- [ ] Valid input domain and invalid cases are clearly defined.
- [ ] Currency units, precision, and rounding mode are documented as policy.
- [ ] Floating point is not used for money when the domain requires decimal exactness.
- [ ] Table-driven cases cover the happy path, boundaries, and key business outcomes.
- [ ] Property-based tests express general invariants without repeating the implementation.
- [ ] Generators cover valid domains, near-boundary values, and large numbers.
- [ ] Properties exist for bounds, identity, monotonicity, or other relevant invariants.
- [ ] Seeds and counterexamples can be saved and reproduced.
- [ ] Significant counterexamples are promoted to named regression examples.
- [ ] Domain tests do not require a database, broker, HTTP, or framework.
- [ ] Application and persistence are tested separately at their respective boundaries.
- [ ] CI runs tests reliably in reasonable time; extended run counts can live in a separate pipeline.

## Conclusion

Table-driven testing answers **"for this example, what must the result be?"**; property-based testing answers **"what always holds across the entire valid input domain?"**. For discount rules, table tests pin down 0%, 100%, rounding, and large amounts; property tests verify bounds, identity, currency preservation, and monotonicity across generated inputs.

Keeping pure calculations in the domain allows both test styles to run quickly without infrastructure dependencies. When a property discovers a counterexample, save the seed and promote important cases into named regression tests. Combining clear business examples with general invariants protects calculation policies during refactoring or adapter changes.

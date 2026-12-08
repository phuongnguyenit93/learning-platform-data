# Rounding test vectors: designing test data for rounding rules

## 1. What must a test vector prove?

In the **Rounding Rules** chapter, a *rounding test vector* is a data case that explicitly specifies inputs, rounding policy, expected outputs, and permitted business side effects.

A good vector does not merely say "`1.005` must yield `1.01`." It also specifies:

- Whether the value is a unit price, tax, fee, payment amount, or refund entitlement.
- Which currency and smallest unit apply.
- Which mode and at which step rounding runs.
- Whether the result triggers monetary bookings or display only.
- What must remain unchanged when a request lacks authorization, repeats, or runs concurrently.

In business logic security, users can exploit rounding differences by splitting lines, splitting payments, submitting multiple refund requests, or choosing execution paths with favorable rules. Each individual calculation may look valid while the overall flow creates money, under-collects fees, or refunds beyond original entitlements.

This article uses a hypothetical currency **U**, with a standard accounting quantum of **0.01 U**. Several vectors use a **0.05 U** quantum to catch confusing decimal digit counts with permitted monetary steps. Tax rates, fees, and discounts are illustrative policies and do not represent legal requirements or market data.

In prose, commas or periods might appear in localized numbers; in this guide, decimals in prose, JSON, and Java strings consistently use periods (e.g., `"1.005"`) to avoid confusion with thousands separators.

## 2. Lock down the contract before writing expected results

### 2.1. There is no single answer across all policies

Two systems can both use `HALF_UP` yet still produce different tax totals:

~~~text
Three taxable bases: 0.05 U, 0.05 U, 0.05 U.
Illustrative tax rate: 10%.

Round per line:
  0.01 + 0.01 + 0.01 = 0.03 U.

Round on total:
  round(0.15 × 10%) = 0.02 U.
~~~

The vector must specify which approach is under test. Never share a single expected outcome across two distinct policies.

A minimal contract must define:

| Component | Must be explicit |
|---|---|
| Numeric domain | Are negative values valid at the utility layer vs. business commands? |
| Units | Are values in major units or integer minor units? |
| Quantum | `0.01`, `0.05`, or another increment |
| Mode | `HALF_UP`, `HALF_EVEN`, `DOWN`, `FLOOR`, or specific mode |
| Rounding point | Per item unit, per line, per group, or per order |
| Order | Sequence in which discounts, fees, taxes, and FX conversions execute |
| Allocation | How a finalized total is split across target objects |
| Versioning | Which policy applies to new vs. historical transactions |
| Errors | When to reject, require re-quoting, or return prior results |
| Side effects | How balances, ledgers, refund entitlements, and limits change |

Never let test fixtures default to a different mode than production defaults. Anything omitted from the vector is easily decided implicitly by a library, serializer, or database.

### 2.2. Distinguishing test layers

| Layer | Target | Bugs caught |
|---|---|---|
| Arithmetic | Round-to-quantum function | Half-unit boundary errors, sign errors, mode mix-ups |
| Pricing pipeline | Price, discount, fee, tax | Premature rounding, wrong order, wrong scope |
| Allocation | Splitting a finalized total | Lost remainders, exceeding total, unstable tie-breaking |
| Business workflow | Charge, refund, reversal | Reusing entitlements or recalculating original data wrongly |
| Transaction | Multiple coupled updates | Partial monetary writes, lost updates, race conditions |
| Integration | JSON, DB columns, gateways | Precision loss, truncation, overflow |
| Object authorization | Actor, tenant, transaction | Correct math yet unauthorized collection or refund |

A test suite consisting only of `setScale` calls does not prove the security of a payment endpoint.

## 3. Structure of a maintainable test vector

Example data for an arithmetic-layer case:

~~~json
{
  "id": "ROUND_HALF_UP_POSITIVE_TIE",
  "vectorVersion": "1",
  "operation": "ROUND_TO_QUANTUM",
  "policyVersion": "U_ROUNDING_V1",
  "input": {
    "amount": "1.005",
    "currency": "U",
    "quantum": "0.01",
    "roundingMode": "HALF_UP"
  },
  "expected": {
    "outcome": "ACCEPT",
    "amount": "1.01"
  },
  "reason": "Value lies exactly halfway between two steps and rounds away from zero."
}
~~~

Business vectors must add initial state and post-processing state:

~~~json
{
  "id": "PARTIAL_REFUND_SECOND_UNIT",
  "vectorVersion": "1",
  "operation": "REFUND_EQUAL_UNIT",
  "policyVersion": "U_CUMULATIVE_REFUND_V1",
  "initial": {
    "currency": "U",
    "refundableTotal": "0.05",
    "originalQuantity": 3,
    "acceptedReturnedQuantity": 1,
    "refundedAmount": "0.02",
    "reservedRefundAmount": "0.00"
  },
  "command": {
    "returnQuantity": 1,
    "idempotencyKey": "refund-second-unit"
  },
  "expected": {
    "outcome": "ACCEPT",
    "refundDelta": "0.01",
    "acceptedReturnedQuantity": 2,
    "refundedAmount": "0.03",
    "newCommittedRefundOperations": 1
  }
}
~~~

The second example assumes the refund succeeds with no non-refundable fees. When going through external systems, vectors must distinguish completed refunds from entitlement reserved for unresolved commands.

Amounts are stored as decimal strings so fixtures are not parsed through binary floating-point before reaching test code. If integer minor units are used, pick a representation whose full range is preserved by the fixture loader; never assume all JSON integers remain exact in every runtime.

A vector should also carry its rationale or the rule it guards. When policy changes, maintainers will know whether to update expectations intentionally or preserve the vector as historical compatibility evidence.

## 4. Arithmetic vector group: boundaries, signs, and quantum

### 4.1. Below, at, and above half a unit

With quantum `0.01`, the values below must be constructed from exact decimal strings.

| ID | Input | Mode | Expected |
|---|---:|---|---:|
| P01 | `1.0049` | `HALF_UP` | `1.00` |
| P02 | `1.005` | `HALF_UP` | `1.01` |
| P03 | `1.0051` | `HALF_UP` | `1.01` |
| N01 | `-1.0049` | `HALF_UP` | `-1.00` |
| N02 | `-1.005` | `HALF_UP` | `-1.01` |
| N03 | `-1.0051` | `HALF_UP` | `-1.01` |

`HALF_UP` chooses the nearest step; at exact ties, it rounds away from zero. It does not mean always rounding toward positive infinity.

Every critical boundary should have a "just below, exact, just above" triplet. Testing only exact half-units can miss `>` vs. `>=` comparison bugs or truncation before step selection.

### 4.2. Detecting mode mix-ups

| ID | Input | Mode | Expected, quantum `0.01` |
|---|---:|---|---:|
| M01 | `1.005` | `HALF_EVEN` | `1.00` |
| M02 | `1.015` | `HALF_EVEN` | `1.02` |
| M03 | `1.025` | `HALF_EVEN` | `1.02` |
| M04 | `-1.015` | `HALF_EVEN` | `-1.02` |
| M05 | `1.005` | `HALF_DOWN` | `1.00` |
| M06 | `-1.005` | `HALF_DOWN` | `-1.00` |
| M07 | `0.0001` | `UP` | `0.01` |
| M08 | `-0.0001` | `UP` | `-0.01` |
| M09 | `1.009` | `DOWN` | `1.00` |
| M10 | `-1.009` | `DOWN` | `-1.00` |
| M11 | `1.001` | `CEILING` | `1.01` |
| M12 | `-1.001` | `CEILING` | `-1.00` |
| M13 | `1.001` | `FLOOR` | `1.00` |
| M14 | `-1.001` | `FLOOR` | `-1.01` |

Negative cases are especially important because `FLOOR` differs from `DOWN` and `CEILING` differs from `UP`.

Accepting negative numbers at the arithmetic layer does not mean charge commands may accept negative amounts. API-layer vectors must verify command constraints separately.

### 4.3. Quanta that are not powers of ten

If code only calls `setScale(2)`, several values below will fail because scale two does not guarantee multiples of `0.05`.

| ID | Input | Quantum | Mode | Expected |
|---|---:|---:|---|---:|
| Q01 | `1.02` | `0.05` | `HALF_UP` | `1.00` |
| Q02 | `1.025` | `0.05` | `HALF_UP` | `1.05` |
| Q03 | `1.025` | `0.05` | `HALF_EVEN` | `1.00` |
| Q04 | `1.075` | `0.05` | `HALF_EVEN` | `1.10` |
| Q05 | `-1.025` | `0.05` | `HALF_UP` | `-1.05` |

With `HALF_EVEN`, parity applies to the integer quantum count. In Q03, the two neighbors correspond to 20 and 21 quanta, so 20 is chosen. In Q04, the neighbors are 21 and 22 quanta, so 22 is chosen.

Add vectors rejecting zero, negative, or out-of-domain quanta. Never let an invalid quantum cause a division failure that falls back to "keep original price."

### 4.4. Verifying no implicit rounding occurs

If the contract requires inputs already aligned to quantum `0.01`:

~~~text
Input 1.2300: numerically valid, requires dropping no non-zero value.
Input 1.231: requires rounding, must be rejected.
~~~

At the `BigDecimal` layer with `UNNECESSARY`, the second case corresponds to `ArithmeticException`. At the business layer, map it to a defined error code or exception type. Do not force every layer to expose the exact same technical exception.

Also include zero, exact single-quantum values, and large integers. If the product normalizes zero to `"0.00"`, test that representation separately; negative zero in input data should never accidentally create a distinct monetary meaning.


## 5. Java: running the same vector set through the rounding API

### 5.1. Expected values must be independent data

The example below uses a JUnit parameterized test. `MoneyRounding.roundToQuantum` represents the application's actual rounding API; substitute an adapter to the code under test when applying this. This article does not supply the production implementation.

Expected values are hardcoded directly in the vectors rather than calling the function under test to generate expected values.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RoundingVectorsTest {
    record RoundCase(
            String id,
            String input,
            String quantum,
            RoundingMode mode,
            String expected) {

        @Override
        public String toString() {
            return id;
        }
    }

    static Stream<RoundCase> roundingCases() {
        return Stream.of(
                new RoundCase("below-positive-tie",
                        "1.0049", "0.01", RoundingMode.HALF_UP, "1.00"),
                new RoundCase("positive-tie",
                        "1.005", "0.01", RoundingMode.HALF_UP, "1.01"),
                new RoundCase("negative-tie",
                        "-1.005", "0.01", RoundingMode.HALF_UP, "-1.01"),
                new RoundCase("half-even-even-neighbor",
                        "1.005", "0.01", RoundingMode.HALF_EVEN, "1.00"),
                new RoundCase("half-even-next-even-neighbor",
                        "1.015", "0.01", RoundingMode.HALF_EVEN, "1.02"),
                new RoundCase("ceiling-negative",
                        "-1.001", "0.01", RoundingMode.CEILING, "-1.00"),
                new RoundCase("floor-negative",
                        "-1.001", "0.01", RoundingMode.FLOOR, "-1.01"),
                new RoundCase("down-negative",
                        "-1.009", "0.01", RoundingMode.DOWN, "-1.00"),
                new RoundCase("cash-quantum-half-up",
                        "1.025", "0.05", RoundingMode.HALF_UP, "1.05"),
                new RoundCase("cash-quantum-half-even",
                        "1.025", "0.05", RoundingMode.HALF_EVEN, "1.00"),
                new RoundCase("already-exact",
                        "1.2300", "0.01", RoundingMode.UNNECESSARY, "1.23")
        );
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("roundingCases")
    void roundsAccordingToVector(RoundCase vector) {
        BigDecimal actual = MoneyRounding.roundToQuantum(
                new BigDecimal(vector.input()),
                new BigDecimal(vector.quantum()),
                vector.mode());

        BigDecimal expected = new BigDecimal(vector.expected());

        assertEquals(
                0,
                expected.compareTo(actual),
                vector.id());
    }
}
~~~

This snippet illustrates test structure, not a standalone runnable test suite without a product API and project configuration.

### 5.2. Value comparison vs. representation comparison

`BigDecimal("1.0")` and `BigDecimal("1.00")` have equal numerical values yet different scales. Using `compareTo` in value-verifying vector groups avoids coupling formatting rules to numerical arithmetic.

If an API specifies returning the string `"1.00"`, test the serializer or adapter separately. In that case, scale or canonical formatting is part of the contract and must be asserted explicitly.

Never edit an expected value from `"1.00"` to `"1.0"` merely to make a formatting test pass if the external contract requires two digits. Conversely, do not report a monetary failure simply because an internal helper returned the same numerical value with a different scale when scale is not part of that helper's contract.

### 5.3. Errors must be tested at the right layer

Add cases:

~~~text
ROUND_TO_QUANTUM("1.231", "0.01", UNNECESSARY)
  → rounding-required error per arithmetic API contract.

ROUND_TO_QUANTUM("1.00", "0.00", HALF_UP)
  → invalid quantum error.

CHARGE(amount="-1.00")
  → reject charge command, even though arithmetic layer handles negatives.

CHARGE(rawAmount="0.004", quantum="0.01", HALF_UP)
  → rounded value is 0;
    if charge contract requires official amount > 0, must reject.
~~~

A product with legitimate free transactions needs a different rule in the last case. Never apply a blanket "always fail on zero" expectation to every command, such as complimentary item lines or zero-money adjustments.

## 6. Vector group for rounding points and pricing pipelines

### 6.1. Pick data that distinguishes calculation methods

If all test values are whole minor units and rates yield exact integers, tests will not detect moving rounding from the final total into each line.

Discriminating vectors should place values near half-quanta or produce multiple remainders:

| ID | Data and policy | Primary expected |
|---|---|---|
| PIPE01 | Unit price `1.005`, quantity 3, round after multiplication, `HALF_UP` | Line total `3.02` |
| PIPE02 | Three `0.05` bases, 10% tax, round group total | Tax `0.02` |
| PIPE03 | Same bases, but policy calculates tax per line | Tax `0.03` |
| PIPE04 | Gross `0.15`, 10% order discount, 10% tax post-discount | Discount `0.02`, net `0.13`, tax `0.01`, payable `0.14` |
| PIPE05 | Value `1.0049` rounded directly to `0.01` | `1.00` |
| PIPE06 | Exact sum of `0.10` and `0.20`, then normalize | `0.30` |

PIPE05 must catch the buggy calculation:

~~~text
roundTo3(1.0049) = 1.005
roundTo2(1.005)  = 1.01

Whereas:
roundTo2(1.0049) = 1.00
~~~

That is double rounding across two subdivisions. Checking `R(R(x)) = R(x)` with the same quantum alone will not catch this case.

### 6.2. Vectors must name the rounding points

For PIPE04, the expected snapshot can be:

~~~json
{
  "id": "ORDER_DISCOUNT_THEN_GROUP_TAX",
  "policyVersion": "U_ORDER_V1",
  "input": {
    "lines": [
      {"lineId": "A", "unitPrice": "0.05", "quantity": 1},
      {"lineId": "B", "unitPrice": "0.05", "quantity": 1},
      {"lineId": "C", "unitPrice": "0.05", "quantity": 1}
    ],
    "discountRate": "0.10",
    "taxRate": "0.10"
  },
  "roundingPoints": {
    "gross": "AFTER_SUM_OF_RAW_LINES",
    "discount": "ORDER_TOTAL",
    "tax": "GROUP_TOTAL_AFTER_DISCOUNT"
  },
  "expected": {
    "gross": "0.15",
    "discount": "0.02",
    "net": "0.13",
    "tax": "0.01",
    "payable": "0.14"
  }
}
~~~

The `roundingPoints` field is test metadata, not permission for clients to dictate calculation behavior in the live API. The test adapter must select the corresponding server policy.

Do not assert only `payable`. Two wrong components can offset each other and yield the right final total. Assert gross, discount, net, tax, fees, and allocations relevant to refunds or reconciliation.

### 6.3. Testing splitting, merging, and economic scope

Suppose a promotion applies to the entire order:

~~~text
Variant A: one line of quantity 3.
Variant B: three equivalent lines, each of quantity 1.
~~~

If both represent the same server-authoritative pricing group, promotional outcomes must not change merely because the client altered JSON grouping.

However, three lines with different taxes, sellers, or promo rules should not necessarily be merged. Fixtures must record grouping attributes rather than implicitly assuming matching product codes suffice.

An illustrative fee vector:

~~~text
1% fee on a 0.50 U order:
  round(0.005) = 0.01 U.

Client splits payment into two 0.25 U requests.
If fee remains scoped to the order:
  total order fee must still be 0.01 U,
  not two independent 0.0025 calculations rounded to 0.
~~~

If the product genuinely defines fees per payment, outcomes may differ. Vector suites must protect the chosen policy rather than inventing a split/merge invariant absent from the product.

## 7. Remainder allocation vector group

### 7.1. Finalized totals must not change when split

In this section, total `A` and outputs are expressed as **integer quantum units**. Quantum is `0.01 U`, so `A = 2` means `0.02 U`.

Assume the largest remainder method: assign proportional integer floors, then assign remaining units one by one to largest remainders. On ties, use stable line IDs ordered A, B, C.

| ID | Total A | Weights A, B, C | Expected for A, B, C |
|---|---:|---|---|
| AL01 | 2 | `1, 1, 1` | `1, 1, 0` |
| AL02 | 5 | `1, 1, 1` | `2, 2, 1` |
| AL03 | 1 | `4, 4, 5` | `0, 0, 1` |
| AL04 | 3 | `0, 5, 0` | `0, 3, 0` |
| AL05 | 0 | `1, 1, 1` | `0, 0, 0` |

With a positive total and zero total weight, the expected outcome must be an error per allocation policy—never divide by zero or silently park funds on an arbitrary line.

Vectors with negative weights must be rejected in this non-negative allocation model. Reversals or negative allocations require a separate contract; never feed them into the algorithm using floor as with positives.

### 7.2. Verify the allocation map, not just the sum

For AL01, assert:

~~~text
allocation["A"] = 1
allocation["B"] = 1
allocation["C"] = 0
sum(allocation) = 2
~~~

Asserting only that the sum equals two allows an implementation that dumps everything onto an ineligible line to pass.

Create an input-permutation variant `C, B, A` preserving IDs and economic attributes. Results keyed by ID must remain `A=1, B=1, C=0`. This catches implementations using request array position for tie-breaking.

If clients can invent arbitrary IDs or line boundaries, algorithmic stability alone is insufficient. Business-layer vectors are needed to prove callers cannot fabricate extra lines merely to gain priority remainders outside policy.

### 7.3. Proving remainders with exact integers

For total `A` and integer weights `w_i`, with `W = sum(w_i)`:

~~~text
base_i = floor(A × w_i / W)
remainder_i = (A × w_i) mod W
leftover = A - sum(base_i)
~~~

This is an independent way to reason out expected values. You do not need to truncate `1/3` to a finite decimal and compare approximate remainders.

Tests should include large weights to catch overflows in `A × w_i` if an implementation uses fixed-width integers. Data bounds must be defined upfront; do not force a bounded API to accept arbitrarily huge integers.

When per-line caps or distinct eligible groups apply, add vectors matching the product's exact capped algorithm. Verify sum, caps, and eligible recipient set simultaneously. Never accept post-allocation truncation of capped amounts if it drops remainders.


## 8. Refund, reversal, and cumulative entitlement vector group

### 8.1. One base fixture for multiple refund sequences

Suppose three identical units have a total refundable amount of `0.05 U`, with no non-refundable fees. Policy uses cumulative entitlement:

~~~text
E(k) = round(0.05 × k / 3), under HALF_UP and quantum 0.01.
refundDelta = E(k_new) - E(k_old).
~~~

Fixed expectations:

| Total returned units k | E(k) |
|---|---:|
| 0 | `0.00` |
| 1 | `0.02` |
| 2 | `0.03` |
| 3 | `0.05` |

Sequences to verify:

| ID | Returned quantity sequence | Per-step refund amounts | Final total |
|---|---|---|---:|
| RF01 | `1, 1, 1` | `0.02, 0.01, 0.02` | `0.05` |
| RF02 | `2, 1` | `0.03, 0.02` | `0.05` |
| RF03 | `1, 2` | `0.02, 0.03` | `0.05` |
| RF04 | `3` | `0.05` | `0.05` |

Each sequence can yield different per-request amounts. What must hold is the cumulative entitlement at the same accepted quantity and the final total, not equal amounts on every request.

The buggy calculation `round(0.05 / 3)` per request gives `0.02` three times, totaling `0.06`. RF01 must catch this bug.

Fixtures must also record original transaction state and requester permissions. An unauthorized user must not receive `0.01` merely because it is a valid step difference in a refund sequence.

### 8.2. Distinguish refunded from reserved entitlement

Add state fields:

~~~text
refundableTotal
refundedCommitted
refundReserved
acceptedReturnedQuantity
returnUnits or consumed entitlement references
~~~

An externally unresolved refund command may already hold entitlement. Vectors must ensure new requests cannot reuse that portion.

For instance, the entire `0.05` entitlement is reserved by an unresolved command. A new request asking for another refund cannot expect `0.05` again merely because `refundedCommitted` is still zero.

Also test retrying the same command. Retries may return an in-progress status rather than creating a new entitlement reservation.

### 8.3. Do not mutate historical data under new configuration

Create a transaction under `U_REFUND_V1`, then update pricing configuration or rounding mode for new transactions. Refunding the old transaction must use the historical entitlement or policy committed by the product.

Vectors should explicitly record:

~~~text
originalPricingSnapshotId
originalPolicyVersion
currentPolicyVersion
expectedRefundableComponents
expectedRefundAmount
~~~

Never generate expected values from current configuration and treat historical differences as bugs to patch.

### 8.4. Reversal cases must use booked amounts

Under `CEILING`, raw `0.005` is finalized to `0.01`. When reversing the full booked amount, the offsetting amount must reflect `-0.01` in this example's delta convention.

A buggy implementation might compute:

~~~text
CEILING(-0.005) = 0.00
~~~

Reversal vectors must expect the booked figure rather than re-rounded negative raw values. Exact debit, credit, and offsetting account rules still depend on the ledger model.

## 9. Authorization, idempotency, and transaction vector group

### 9.1. Right math alone is insufficient to authorize money movement

Use a simple payment fixture based on PIPE04:

~~~text
Tenant T1.
Buyer A has available balance 1.00 U.
Quote Q1 has payable 0.14 U, seller receivable 0.13 U, tax 0.01 U.
No successful charge exists yet for this payment intent.
No external fees or subsidies.
~~~

An authorized charge produces same-currency deltas:

~~~text
Buyer account: -0.14 U.
Seller receivable: +0.13 U.
Tax obligation: +0.01 U.
~~~

Total delta sums to zero in this illustrative model. Do not hardcode ledger row counts if an implementation structures journals differently; verify meaningful deltas and business relationships.

| ID | Variation from fixture | Expected authorization and money result |
|---|---|---|
| SEC01 | Authorized actor confirms Q1 | One charge; buyer left with `0.86`; components receive exact shares |
| SEC02 | Another actor lacking permission on Q1 | Rejected; zero monetary changes |
| SEC03 | Actor supplies another tenant's quote or account | Rejected with no out-of-scope data leak |
| SEC04 | Client sends payable `0.13` instead of `0.14` | Never bills client total; handles confirmation mismatch per contract |
| SEC05 | Client alters rounding mode or quantum | Server policy unchanged |
| SEC06 | Quantity edited after snapshot approval | Old approval cannot execute against altered content outside policy |
| SEC07 | Actor has read-only invoice permission | Cannot charge, adjust, or refund |

For rejected requests, rejection audits may be written. Expecting "no changes" targets money, entitlements, and relevant business records, rather than forbidding operational logs.

### 9.2. Idempotency vectors must verify durable state

An illustrative key scope is:

~~~text
tenantId + actorId + operationType + idempotencyKey
~~~

This is a design choice, not a universal scope for all systems. Fixtures must match the product's actual scope.

| ID | Operation sequence | Expected |
|---|---|---|
| ID01 | Submit same command and same key twice | One monetary effect; results reference the same transaction |
| ID02 | Same key with changed snapshot or impactful content | Conflict; no new effect |
| ID03 | Same key string with different actor or tenant | Cannot read or hijack out-of-scope results |
| ID04 | Client timeout after commit, then retry | Returns committed transaction; no recalculation or double charge |
| ID05 | Retry after active policy changed | Does not alter amount of already-committed command |
| ID06 | Rotate key to re-collect full amount on a single-charge intent | Business constraint blocks second charge |

ID06 does not apply verbatim to products permitting multiple valid captures. When partial payments exist, define sub-identities and caps for those portions.

Never assert merely that two HTTP responses look alike. Two responses can match while each request still wrote a separate journal set. Check committed business command counts, final balances, and ledger deltas.

### 9.3. Concurrency vectors must specify the rendezvous point

A concurrency vector needs an interleaving schedule or barrier:

~~~text
Two transactions both become ready to process.
Force them to meet before the protected update boundary.
Release both to proceed.
Await completion of both.
Re-read durable state.
~~~

Typical cases:

| ID | Two concurrent operations | Expected |
|---|---|---|
| CC01 | Same charge command, same key | One monetary effect |
| CC02 | Different keys, same single-charge intent | No second charge |
| CC03 | Refund the same item unit, different keys | Same unit's entitlement is not consumed twice |
| CC04 | Refund two distinct units from RF fixture, one unit per request | Both may succeed; cumulative refunded after two units is `0.03` |
| CC05 | One refund command and one related state-change command | Respects defined serialization order; never acts on stale state outside consistency boundary |

In CC04, do not expect only one request to succeed. Two distinct refund entitlements can both be valid. What needs protection is proper serialization of cumulative updates; shares may be `0.02` and `0.01` depending on acceptance order.

If both transactions read `k = 0` and both refund `0.02`, the `0.04` total has not exceeded the `0.05` cap yet has already exceeded `E(2) = 0.03`. That is why total-cap checks do not replace cumulative-entitlement serialization.

Running two sequential requests will not verify these cases. Using random sleeps likewise fails to produce reliable proof at the exact contention point.

### 9.4. Mid-flight failure vectors

Inject controlled faults in test environments at points such as:

~~~text
After balance update, before ledger write.
After consuming refund entitlement, before saving command result.
Before commit.
After commit, before returning response.
~~~

Pre-commit failures must leave zero partial monetary effects. Post-commit failures must allow retries to retrieve prior results.

With external systems, local transactions do not span HTTP calls. Expected outcomes must include unknown state, reserved entitlements, and reconciliation flows rather than assuming every exception can roll back funds already transferred externally.

## 10. Representation, limit, and malformed-input vector group

### 10.1. Unit conversions must never round again

If an amount is finalized to `0.01 U`, converting to integer minor units must be an exact conversion.

| ID | Adapter input, scale two | Expected |
|---|---|---|
| IO01 | `"1.23"` | `123` minor units |
| IO02 | `"1.2300"` | `123`, if contract permits trailing zeros |
| IO03 | `"1.231"` | Rejected due to fractional remainder; never truncated to `123` |
| IO04 | `"92233720368547758.07"` | `9223372036854775807` if adapter supports full `long` range |
| IO05 | `"92233720368547758.08"` | `long` overflow error |
| IO06 | `"92233720368547758.075"` rounded `HALF_UP` to scale two | Value becomes `92233720368547758.08`, then overflows on `long` conversion |

IO04 tests the adapter's technical range, not a claim that the product allows transacting such huge amounts. Business commands may reject much earlier based on limits.

In Java, `movePointRight(2).longValueExact()` on suitable amounts detects fractional remainders and overflows. `longValue()` does not share that contract. The number two here belongs to the illustrative model, not all currencies.

### 10.2. Parsers and serializers also need vectors

If the monetary schema specifies canonical period-delimited decimal strings without exponential notation, inputs like these must be rejected per schema:

~~~text
"1,23"
"1e3"
"NaN"
"Infinity"
empty string
null value
strings exceeding allowed digit count or scale
~~~

Another API might support different notations. What matters is tying expected outcomes to the published schema rather than relying on whatever an arbitrary parser accepts.

Values with excessive digits or huge exponents must be blocked before triggering out-of-bounds computation. You do not need an unbounded resource-exhausting input to test this; place vectors just below, at, and just above the chosen bound.

Test the full data round-trip:

~~~text
Exact fixture string
  → DTO
  → internal money value
  → database column
  → re-read
  → gateway payload or response
~~~

A passing arithmetic unit test will not catch a serializer quietly converting to `double` or a database column altering scale. Re-verify values at each of those boundaries.

If the contract mandates `"1.00"` output, assert the string. If the contract only requires numeric value, avoid imposing presentation formatting rules onto internal data.


## 11. Building independent oracles and conditional properties

### 11.1. Avoid self-confirming tests

An *oracle* is the authority that determines which outcome is right. If both `expected` and `actual` invoke the same production logic, tests can pass even when that logic is wrong.

Example lacking independent verification:

~~~java
BigDecimal expected = pricingService.calculate(input);
BigDecimal actual = pricingService.calculate(input);

assertEquals(expected, actual);
~~~

Similarly, reusing the same buggy rounding helper in both production code and expected-value generators masks bugs.

A sound approach to deriving expected values:

1. Start from the business contract and policy version.
2. Choose small numbers verifiable with exact decimals or fractions.
3. Hardcode fixed expected values with brief explanations of how they were derived.
4. For allocations, verify using integer quotients and remainders.
5. For refund sequences, verify both cumulative entitlement milestones and final totals.
6. When using a reference calculator, ensure it does not merely reuse the code under test.

Relationships among components look like this:

~~~mermaid
flowchart TD
    P[Contract and policy version] --> O[Independent expected calculation]
    P --> I[Production implementation]
    O --> V[Vector with fixed expected]
    V --> A[Compare outputs and state]
    I --> A
    A --> S[Verify balances, ledger, entitlements, and execution counts]
~~~

When `actual` differs from `expected`, distinguish implementation bugs from approved policy changes. Never automatically regenerate all expected values from the application's current output.

### 11.2. Property tests supplementing fixed vectors

Useful arithmetic properties within supported value domains and quanta:

~~~text
R_q(x) is a multiple of q.
R_q(R_q(x)) = R_q(x), under the same q and same mode.
If x is already a multiple of q, then R_q(x) = x.
For nearest rounding modes: |R_q(x) - x| <= q / 2.
~~~

With `UNNECESSARY`, values not exactly representable under `q` must be rejected; do not apply numeric output properties to inputs outside the accepted domain.

Business properties:

~~~text
Sum of allocated parts = finalized total.
Ineligible lines receive zero money for that component.
Every monetary booking traces to a snapshot and policy version.
Total refunded after k units equals the defined cumulative entitlement.
Refunding all eligible parts reaches the exact final refundable entitlement.
Retrying the same command produces no additional monetary effects.
Unauthorized requests neither alter money nor consume entitlements.
~~~

The `q/2` error bound is a property of a single nearest-rounding step, not a reconciliation tolerance for transaction expected values. If expected is `0.14`, never accept `0.15` under a "within one minor unit is fine" rule.

### 11.3. Properties that must NOT be assumed

The following statements do not hold in general:

~~~text
R(a + b) = R(a) + R(b).
R(-x) = -R(x) for every mode.
Splitting one operation into multiple operations always preserves money.
Rounding across multiple scales always equals direct rounding.
~~~

`CEILING` and `FLOOR` are counterexamples to sign symmetry. Per-payment fees are one reason splitting/merging outcomes can legitimately differ under policy.

A wrong property can force a correct implementation to become buggy just to pass tests. Every property must state its mode, economic scope, and applicability conditions.

### 11.4. Do vectors catch the intended bugs?

Assess dataset quality by considering deliberate faulty mutations in test implementations:

| Faulty mutation | Vector or group that must catch it |
|---|---|
| Change `HALF_UP` to `HALF_EVEN` | P02 and M01 with differing expecteds |
| Change `FLOOR` to `DOWN` | M10, M14 on negative numbers |
| Use `setScale(2)` instead of quantum `0.05` | Q01–Q05 |
| Round unit price before multiplying | PIPE01 |
| Switch group-total tax to per-line tax | PIPE02 |
| Round through scale three before scale two | PIPE05 |
| Drop allocation remainders | AL01, AL02 |
| Break ties by request order | Input-permuted variant of AL01 |
| Refund independently per request | RF01 and CC04 |
| Check only HTTP status on retry | ID01, ID04 with durable state assertions |
| Drop tenant scope or quote permissions | SEC02, SEC03 |
| Truncate via inexact conversion | IO03, IO05 |

This table helps select discriminating test cases. Large test counts do not substitute for targeted fault detection.

## 12. Organizing vector suites for the rule lifecycle

A vector suite can be grouped into:

~~~text
rounding-core
pricing-pipeline
allocation
refund-and-reversal
authorization-and-idempotency
concurrency-and-rollback
serialization-and-storage
historical-policy
~~~

Group names aid management and do not mandate a specific directory layout. Give each vector a stable ID to link bugs or policy decisions to concrete cases.

When adding a fixed bug to the regression suite:

- Distill it into a synthetic fixture containing no real customer data.
- Preserve bug-triggering traits such as half-quanta, multiple requests, or remainders.
- Record expected monetary outcomes and post-processing state.
- Identify which policy version the vector guards.
- Retain historical cases if older transactions must still be refunded or reconciled under legacy rules.

When policy changes, add expecteds for the new version and decide explicitly how pending transactions behave. Never alter historical data to make it appear as though created under the new policy.

A starter suite should include at least below/at/above half-quantum cases for both signs, two tie points where `HALF_EVEN` diverges, a `0.05` quantum, a pricing pipeline with remainders, an allocation with tie-breaking, a cumulative refund sequence, a post-commit retry, and a true concurrency scenario.

To explain any test outcome, state **which inputs, which policy, which expected amounts, and which state proves no unauthorized side effects occurred**. Only when those elements live in the vectors can a test suite catch rounding logic abuse in both arithmetic and full payment flows.

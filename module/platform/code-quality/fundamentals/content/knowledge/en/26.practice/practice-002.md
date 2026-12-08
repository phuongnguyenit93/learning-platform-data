# Turning Ambiguous Requirements into Contracts and Test Cases

A requirement such as **"VIP customers receive a 10% discount on eligible orders"** sounds clear at first. Yet before writing code, the development team still needs answers: is "order" calculated before or after shipping fees? Does "eligible" start at the threshold or strictly above it? Does the discount apply to tax? If the amount has fractional currency units, how is it rounded? Who confirms the customer is a VIP? Does it stack with coupons?

If everyone interprets it their own way, the implementation may compile and tests may pass, while different components in the system produce conflicting results. When a defect appears, the team struggles to tell whether it is a coding bug or a requirement that was never agreed upon.

In the **Practice** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, this lesson walks through a process for turning ambiguous prose into a **verifiable contract**, then deriving **test cases** and implementing them in Java. The goal is to practice asking clarifying questions, recording decisions, defining test oracles, and writing meaningful tests so source code becomes **reliable, understandable, and changeable**.

> Do not start by guessing what a requirement statement means. Split unclear wording into questions, confirm decisions, and only then write conditions and tests.

## 1. Practice Exercise: An Underspecified Requirement

Suppose the product team submits this requirement:

> VIP customers receive a 10% discount on eligible orders. Do not apply the discount to invalid orders. The system must calculate the final amount accurately and must not overcharge the customer when a request is retried.

This is an **initial input**, not a contract ready for implementation. The wording contains several terms that need clarification:

- **VIP:** who determines this status and at what point in time?
- **10%:** calculated on what base amount?
- **Eligible:** is there a minimum threshold, maximum cap, or excluded item categories?
- **Invalid orders:** invalid at which step, returning which error, and should any data be created?
- **Final amount:** does it include tax, shipping, surcharges, and coupons?
- **Retried request:** retry due to timeout, double-click, or resending the same request ID?

Skipping these points forces the code to embed unapproved assumptions.

### 1.1. Why Natural Language Is Not Yet a Contract

Natural language works well to convey intent, but certain phrases can carry multiple meanings:

| Phrase | Possible Different Interpretations |
| --- | --- |
| **From 200,000 VND** | >= 200,000 or > 200,000? |
| **Order** | Merchandise subtotal, post-discount subtotal, or total payable? |
| **VIP customer** | Current status, status at order creation, or status at payment? |
| **10% off** | Round down, round to nearest, or keep fractions? |
| **Do not apply** | Return 0 discount, reject the order, or throw an error? |
| **Retried request** | Create a new order, return the previous result, or re-trigger side effects? |
| **Accurately** | According to which formula, which unit, and what tolerance? |

A requirement becomes clear only when the implementer and the stakeholder understand **inputs, conditions, outputs, errors, state, and boundaries** in the exact same way.

## 2. First Step: Separate Knowns from Unknowns

Read the requirement once and classify each statement:

1. **Confirmed facts:** explicitly stated content that can be quoted.
2. **Missing information:** aspects the requirement does not mention.
3. **Ambiguous information:** phrasing with multiple interpretations.
4. **Temporary assumptions:** working assumptions the team uses to continue analysis, not yet approved.
5. **Confirmed decisions:** interpretations agreed upon by an authorized stakeholder.

Do not turn an assumption into a fact by baking it straight into variable names or comments.

### 2.1. Building a Clarification Table

For the VIP discount requirement, an initial table might look like this:

| Topic | Question to Clarify | Why It Matters |
| --- | --- | --- |
| Subject | From what source is VIP status determined? | Prevents clients from sending `vip=true` themselves |
| Timing | Is VIP status snapshotted when creating a quote or at payment? | Avoids results changing mid-flow for the same order |
| Base amount | Is 10% calculated on merchandise subtotal, post-coupon subtotal, or total payable? | Prevents different modules from using different bases |
| Threshold | Does "eligible" have a minimum threshold? Is the boundary inclusive? | Defines the comparison condition |
| Scope | Are tax, shipping fees, and surcharges discounted? | Defines the discountable amount |
| Coupons | Can coupons stack? If so, in what order? | Discount ordering can change the final result |
| Rounding | How are fractional VND amounts handled? | Prevents discrepancies across services |
| Bad input | How are negative amounts, nulls, or missing fields handled? | Prevents nonsensical results |
| Lifecycle | How do cancelled or expired orders handle discounts? | Prevents stale state or incorrect charges |
| Retry | Does resending the same request create another order or re-apply side effects? | Protects idempotency |

### 2.2. Ordering Questions by Impact

Not every question needs an immediate answer. Prioritize questions that can change:

- The amount the customer pays.
- Eligibility for the discount.
- Order state or side effects.
- Compatibility with existing clients and data.
- How the system handles retries or error recovery.

Details like UI display labels can be confirmed separately if they do not affect the pricing contract.

### 2.3. Writing Questions So Stakeholders Can Decide

A good question states the options and their consequences:

> Does the minimum threshold apply to the pre-discount merchandise subtotal (excluding shipping and tax), or to the post-discount total? If we use the post-discount total, a coupon could push a qualifying order back below the threshold.

A question like "How is the threshold calculated?" is too broad. The respondent may not realize the consequences of each choice.

Avoid sending a long list of technical questions disconnected from product behavior. Phrase them as concrete scenarios and ask the responsible owner to confirm.

## 3. From Questions to Traceable Decisions

For this exercise, assume the product and business teams confirmed the following decisions. This is a **hypothetical learning contract**, not a real store's policy.

### 3.1. Decision Log

| ID | Confirmed Decision | Rationale |
| --- | --- | --- |
| D1 | VIP is determined from membership data provided by a trusted server source | Prevents clients from elevating their own privileges |
| D2 | VIP status is snapshotted at quote creation time | A quote produces stable results |
| D3 | Minimum threshold is **200,000 VND**, calculated on pre-discount merchandise subtotal | Excludes shipping and tax from the threshold |
| D4 | Threshold is inclusive: `subtotal >= 200,000` | "At least" includes the boundary |
| D5 | 10% discount on merchandise subtotal if VIP and threshold met | Discount scope is clearly bounded |
| D6 | No discount on shipping fees or tax | Those two amounts are calculated separately |
| D7 | Coupons do not stack with the VIP discount in this version | Avoids undefined application order |
| D8 | Money is integer VND; fractions after calculation are rounded down to whole VND | Consistent rule across all modules |
| D9 | Negative subtotal is invalid input; subtotal of 0 is accepted with zero discount | Clear input rule |
| D10 | If trusted membership status cannot be retrieved, do not default to VIP or non-VIP; return an error for handling | Prevents granting wrong discounts due to infrastructure failure |
| D11 | Discount calculation is a pure function; it does not create orders or capture payment | Separates policy from orchestration |
| D12 | When an order is created, the quote and VIP status used are saved with the order; retries with the same idempotency key do not create duplicate orders or side effects | Results are traceable and retries are safe |

### 3.2. Distinguishing Business Decisions from Technical Decisions

| Type | Example | Who Must Confirm? |
| --- | --- | --- |
| Business | Does the 200,000 VND threshold include the boundary? | Product owner / policy owner |
| Business | Can coupons stack? | Promotion program owner |
| Data | When is VIP status snapshotted? | Business and data architecture |
| Technical | Use `long` to represent whole VND | Development team, per currency contract |
| Technical | Which exception to throw for negative subtotal? | API design and project conventions |
| Operational | If membership service times out, fail or use latest snapshot? | Product, platform, and operations |

Technical choices must not silently alter product policy. For example, choosing `>=` versus `>` is not a developer preference if it changes customer benefits.

### 3.3. Recording Confirmation Source and Version

In a real project, each decision should link to:

- Requirement ID, ticket, or approved specification.
- Approving person or role.
- Effective date and policy version.
- Applicable module/API scope.
- Superseding decision if the policy changes later.

Especially for historical orders, do not recalculate them using the current policy if the contract requires preserving the policy at purchase time. Storing **policy version** or the locked quote data helps explain results later.

## 4. Write the Contract Before Writing Code

A contract explicitly states what a component receives, what it requires, what it returns, and what it guarantees after execution.

### 4.1. Contract of the Discount Calculation

**Component name:** `VipDiscountPolicy`.

**Purpose:** calculate the VIP discount amount on pre-discount merchandise subtotal.

**Inputs:**

- `merchandiseSubtotalVnd`: merchandise subtotal, non-negative integer VND.
- `vip`: trusted VIP status already resolved and snapshotted by the caller.

**Preconditions:**

- Subtotal is non-negative.
- VIP status has a reliable result; the caller must not default it when the membership service fails.

**Postconditions:**

- If not VIP or subtotal is less than 200,000 VND, discount equals 0.
- If VIP and subtotal is 200,000 VND or more, discount equals `floor(subtotal * 10 / 100)`.
- Discount is non-negative and does not exceed subtotal.
- Result is in whole VND.

**Side effects:**

- No DB, network, cache, or clock access.
- Does not mutate input data.
- Retains no state between calls.

**Errors:**

- Negative subtotal throws `IllegalArgumentException`.
- Calculation must not silently overflow.
- Membership retrieval errors are handled in the data-fetching layer, never converted into an arbitrary VIP boolean.

### 4.2. Formula

Let:

- \(S\): pre-discount merchandise subtotal in VND.
- \(V\): VIP status (`true` or `false`).
- \(T = 200.000\): minimum threshold.
- \(D\): discount amount.

For valid inputs:

\[
D(S,V)=
\begin{cases}
0 & \text{if } V = false\\
0 & \text{if } S < T\\
\lfloor S/10 \rfloor & \text{if } V = true \land S \ge T
\end{cases}
\]

Dividing by 10 equals 10% rounded down because amounts are represented in whole VND and subtotal is non-negative. For example, 200,019 VND gives a 20,001 VND discount; the 0.9 VND fraction is dropped per decision D8.

### 4.3. Invariants and Out-of-Scope Items

**Invariants:**

- `0 <= discountVnd <= merchandiseSubtotalVnd`.
- Same input and same policy version always produce the same output.
- Calculation does not depend on prior call order.

**Out of scope for this component:**

- Authenticating whether the user can place an order.
- Looking up VIP status from the membership service.
- Calculating tax, shipping fees, and coupons.
- Creating orders, charging payment, refunding, or sending notifications.
- Handling order-creation workflow retries/idempotency.

Explicitly documenting what is out of scope prevents a discount function from turning into the orchestrator for the entire checkout flow.

## 5. Turn the Contract into a Decision Table

Before writing tests, lay out the conditions in a table. The table exposes all important combinations and clarifies which branch applies.

### 5.1. Decision Table for the VIP Discount

| VIP? | Merchandise Subtotal | Result |
| --- | --- | --- |
| No | Any valid value | 0 VND discount |
| Yes | Less than 200,000 VND | 0 VND discount |
| Yes | Equal to or greater than 200,000 VND | 10% discount, rounded down to whole VND |
| Any | Negative subtotal | Reject input |
| Unknown due to membership error | Not calculated | Report dependency error, do not assign VIP status |

This table also reveals a design point: the discount calculation function receives only an **already resolved VIP status**. It should not call the membership service itself or decide how to handle timeouts.

### 5.2. Condition-Style Decision Table

| Condition | R1 | R2 | R3 | R4 |
| --- | --- | --- | --- | --- |
| Valid subtotal? | Yes | Yes | Yes | No |
| VIP? | No | Yes | Yes | Don't care |
| Subtotal >= 200,000? | Don't care | No | Yes | Don't care |
| Action | 0 discount | 0 discount | 10% discount | Report input error |

When a condition does not affect the outcome of the current rule, mark it **Don't care**. For instance, if the customer is not VIP, whether subtotal meets the threshold does not change the VIP discount. This avoids redundant test cases.

### 5.3. Separate Input Validity from Discount Eligibility

These two questions are different:

- **Is the input valid?** A negative subtotal is invalid.
- **Does a valid input qualify for a discount?** A non-VIP customer or an order below the threshold can still be placed—it just receives no VIP discount.

Conflating these two concepts can cause an implementation to reject a normal order simply because the customer does not qualify for the promotion. This is a common semantic mistake when requirements say "do not apply the discount to ineligible orders."

## 6. From Decision Table to Equivalence Partitions and Boundary Values

Each row in the decision table suggests an input group. Next, pick representative values and boundary-adjacent points to test.

### 6.1. Equivalence Classes

| Attribute | Class | Representative Value |
| --- | --- | ---: |
| VIP status | Non-VIP | `false` |
| VIP status | VIP | `true` |
| Subtotal | Negative, invalid | `-1` |
| Subtotal | Zero | `0` |
| Subtotal | Below threshold | `199,999` |
| Subtotal | At threshold | `200,000` |
| Subtotal | Above threshold | `200,001` |
| Fraction after 10% | Divisible by 10 | `200,010` |
| Fraction after 10% | Has remainder | `200,019` |
| Type limit | Maximum `long` value | `Long.MAX_VALUE` |

You do not need to test every number in the domain. Pick representatives capable of flipping branches, changing outputs, or exposing arithmetic bugs.

### 6.2. Values Just Below, At, and Just Above the Threshold

~~~text
199,999 VND       200,000 VND       200,001 VND
     |                  |                  |
     v                  v                  v
 No discount     Discount starts     Discounted
~~~

`200,000` is the decision point between two branches. If an implementation accidentally uses **>** instead of **>=**, testing only `250,000` and `100,000` will stay green; testing right at the boundary catches the bug.

### 6.3. Testing Rounding

Because the contract specifies rounding down to whole VND, include at least:

| Subtotal | Exact 10% | Discount VND |
| ---: | ---: | ---: |
| 200,000 | 20,000 | 20,000 |
| 200,010 | 20,001 | 20,001 |
| 200,019 | 20,001.9 | 20,001 |
| 200,099 | 20,009.9 | 20,009 |

Examples with remainders verify the implementation does not use round-to-nearest outside the contract.

### 6.4. Checking Numeric Ranges and Operations

In Java, integer multiplication can overflow silently without throwing an exception. Writing:

~~~java
long discount = subtotal * 10 / 100;
~~~

can cause the intermediate value to overflow before division. For a 10% policy on a non-negative subtotal, **subtotal / 10** rounds down and avoids intermediate multiplication overflow.

This choice relies on the specific formula. If the rate changes or other percentages are needed, revisit the calculation using **Math.multiplyExact** or **BigDecimal** per the contract and test accordingly. Do not switch numeric types simply out of a belief that `BigDecimal` is always required.

## 7. Building the Test Case List

A good test case specifies **input, conditions, expected result, and purpose**. Never write just "test VIP," because the executor will not know what to verify.

### 7.1. Test Cases for the Discount Function

| ID | VIP | Subtotal VND | Expected Result | Purpose |
| --- | --- | ---: | ---: | --- |
| TC01 | `false` | 200,000 | 0 | Non-VIP receives no VIP discount |
| TC02 | `true` | 0 | 0 | Subtotal 0 is below threshold |
| TC03 | `true` | 199,999 | 0 | Just below threshold |
| TC04 | `true` | 200,000 | 20,000 | Exact threshold, inclusive boundary |
| TC05 | `true` | 200,001 | 20,000 | Just above threshold, rounded down |
| TC06 | `true` | 200,010 | 20,001 | 10% divides evenly |
| TC07 | `true` | 200,019 | 20,001 | Remainder present, rounded down |
| TC08 | `true` | -1 | `IllegalArgumentException` | Negative subtotal rejected |
| TC09 | `false` | `Long.MAX_VALUE` | 0 | Non-VIP large value does not trigger multiplication |
| TC10 | `true` | `Long.MAX_VALUE` | `Long.MAX_VALUE / 10` | No overflow when computing 10% |

### 7.2. Test Cases for the VIP Status Lookup Layer

The pure function does not verify the membership source. An orchestration component needs its own tests:

| ID | Membership Service | Expected Result |
| --- | --- | --- |
| TC11 | Returns VIP | Uses snapshotted VIP status in calculation |
| TC12 | Returns non-VIP | Does not apply VIP discount |
| TC13 | Timeout | Reports dependency error per contract, does not default |
| TC14 | Returns invalid data | Rejects or handles error per data contract |
| TC15 | VIP status changes after quote creation | Snapshotted quote does not auto-change if contract requires immutability |

### 7.3. Test Cases for Order Creation and Retry Workflow

| ID | Scenario | What to Verify |
| --- | --- | --- |
| TC16 | Valid order, first call | Saves one quote and creates one order |
| TC17 | Invalid order | Creates no order and captures no payment |
| TC18 | Retry with same idempotency key and payload | Returns existing result per contract, no duplicate side effects |
| TC19 | Same key with different payload | Rejects conflict or handles per published policy |
| TC20 | Order cancelled before payment | Does not capture payment |
| TC21 | Payment timeout, unknown outcome | Transitions to appropriate state and queries/reconciles instead of assuming failure |

These test cases do not belong to the 10% calculation function alone. They verify the **workflow** and must live at the right test layer.

### 7.4. Determining Test Levels

| Scope | Appropriate Test Type | Examples |
| --- | --- | --- |
| Discount formula | Unit test | TC01–TC10 |
| Membership lookup | Unit test with fake or contract test | TC11–TC15 |
| Order creation, quote persistence | Integration/service test | TC16–TC17 |
| Idempotency and retry | Integration test, coordinated concurrency test | TC18–TC19 |
| Payment and cancellation | Contract/integration test with gateway sandbox or suitable fake | TC20–TC21 |

Placing tests at the right level keeps them fast and meaningful. There is no need to boot the entire Spring application just to test division by 10.

## 8. Implementing the Contract in Java

Once the contract and test cases are clear, the code can be shorter than the analysis. That is normal: **the hard part is defining the right behavior**, not the line count of the implementation.

### 8.1. Implementing the Pure Policy

File **VipDiscountPolicy.java**, using Java 17 or newer:

~~~java
public final class VipDiscountPolicy {
    public static final long MIN_SUBTOTAL_VND = 200_000L;

    private VipDiscountPolicy() {
    }

    /**
     * Computes the VIP discount on merchandise subtotal in whole VND.
     *
     * @param merchandiseSubtotalVnd non-negative merchandise subtotal
     * @param vip trusted VIP status snapshot for this quote
     * @return discount in whole VND, rounded down
     * @throws IllegalArgumentException if subtotal is negative
     */
    public static long discountVnd(
            long merchandiseSubtotalVnd,
            boolean vip) {
        if (merchandiseSubtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "Merchandise subtotal must not be negative");
        }

        if (!vip || merchandiseSubtotalVnd < MIN_SUBTOTAL_VND) {
            return 0L;
        }

        // 10% rounded down; division avoids an overflowing * 10 intermediate.
        return merchandiseSubtotalVnd / 10L;
    }
}
~~~

The implementation preserves the recorded decisions:

- Negative subtotals are rejected.
- Non-VIP or below-threshold orders receive 0 discount.
- Exact threshold qualifies because the check returning 0 is **subtotal < MIN_SUBTOTAL_VND**.
- Integer division by 10 implements the round-down rule.
- The method does not call DB or membership service, holds no state, and creates no side effects.

### 8.2. Why Not Accept VIP From the Client Request?

If an endpoint accepts JSON like:

~~~json
{
  "merchandiseSubtotalVnd": 500000,
  "vip": true
}
~~~

users can edit the **vip** field themselves and claim a discount they are not entitled to. Public APIs should accept only user-supplied inputs they are permitted to provide, while membership status must come from a trusted server source.

Example orchestration layer:

~~~java
public final class QuoteService {
    private final MembershipService membershipService;

    public QuoteService(MembershipService membershipService) {
        this.membershipService = membershipService;
    }

    public long calculateVipDiscount(
            CustomerId customerId,
            long merchandiseSubtotalVnd) {
        boolean vip = membershipService.isVip(customerId);
        return VipDiscountPolicy.discountVnd(
                merchandiseSubtotalVnd, vip);
    }
}
~~~

**MembershipService** and **CustomerId** are illustrative types for this example. If the membership service times out, the call throws an error and produces no calculation; this layer must not silently convert the error into **false** unless an approved fallback decision exists. In a real system, VIP status may need to be snapshotted and stored with the quote so subsequent reads do not depend on current membership status.

### 8.3. Separating Calculation from Order Lifecycle

The **discountVnd** function only returns the discount amount. It does not decide:

- When to create an order.
- Whether to persist the quote.
- When to capture payment.
- How cancelled orders are refunded.
- Whether retries return the prior result or create a new order.

Those decisions belong to the workflow contract. Keeping boundaries clear makes policy testing independent and stops a small function from accumulating the entire checkout state machine.

## 9. Writing JUnit 5 Tests From Test Cases

Tests must verify **results against the contract**, not merely verify that a method executes without throwing an exception.

### 9.1. Testing Input Partitions and Thresholds

File **VipDiscountPolicyTest.java**:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class VipDiscountPolicyTest {
    @ParameterizedTest
    @CsvSource({
        "false, 0, 0",
        "false, 200000, 0",
        "false, 500000, 0",
        "true, 0, 0",
        "true, 199999, 0",
        "true, 200000, 20000",
        "true, 200001, 20000",
        "true, 200010, 20001",
        "true, 200019, 20001"
    })
    void calculatesDiscountForEquivalenceClassesAndBoundaries(
            boolean vip,
            long subtotalVnd,
            long expectedDiscountVnd) {
        assertEquals(
                expectedDiscountVnd,
                VipDiscountPolicy.discountVnd(subtotalVnd, vip));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
                IllegalArgumentException.class,
                () -> VipDiscountPolicy.discountVnd(-1L, true));
    }

    @Test
    void handlesMaximumLongWithoutOverflow() {
        assertEquals(
                Long.MAX_VALUE / 10L,
                VipDiscountPolicy.discountVnd(Long.MAX_VALUE, true));
    }
}
~~~

JUnit Jupiter and Jupiter Params must be declared in the project's test dependencies; they are not included in the JDK. Parameterized tests check multiple data partitions against the same oracle without duplicating assertions.

### 9.2. Testing Invariants

Beyond specific example values, you can check properties that must hold across many inputs:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class VipDiscountPolicyInvariantTest {
    @org.junit.jupiter.api.Test
    void discountIsNeverNegativeOrGreaterThanSubtotal() {
        long[] values = {
            0L, 1L, 199_999L, 200_000L,
            200_019L, 1_000_000L, Long.MAX_VALUE
        };

        for (long subtotal : values) {
            long discount =
                    VipDiscountPolicy.discountVnd(subtotal, true);

            assertTrue(discount >= 0L);
            assertTrue(discount <= subtotal);
        }
    }

    @org.junit.jupiter.api.Test
    void nonVipNeverReceivesVipDiscount() {
        long[] values = {
            0L, 200_000L, 500_000L, Long.MAX_VALUE
        };

        for (long subtotal : values) {
            assertEquals(
                    0L,
                    VipDiscountPolicy.discountVnd(subtotal, false));
        }
    }
}
~~~

Property checks do not replace specific boundary tests. They verify general invariants, while threshold tests validate policy right where off-by-one mistakes occur.

## 10. Extending the Contract to the Order Creation Workflow

A pure discount policy only returns a number. When wired into order creation, you must also define **who can place orders, how quotes are stored, whether retries are safe, and when payment occurs**.

### 10.1. Contract of the Order Creation Operation

Illustrative business-level contract:

**Inputs:**

- Authenticated customer.
- Valid list of line items.
- Idempotency key unique within the customer scope or published scope.

**Processing:**

1. Check permissions and order data.
2. Fetch VIP status from a trusted server source.
3. Generate a quote under the effective policy version.
4. Persist the quote, VIP snapshot, and policy version with the order.
5. Use the idempotency key to ensure retries do not create duplicate orders.
6. Execute payment only according to the separate payment contract and state.

**Postconditions on success:**

- A stable order identifier exists.
- The saved quote is explainable from the stored data and policy version.
- The response returned to the caller matches the created order.

**Failure behavior:**

- Invalid data creates no order and captures no payment.
- Membership service failure is not misinterpreted as a default VIP status.
- Retries with the same key and payload return the prior result per contract.
- Same key with a different payload is detected and handled explicitly.
- Payment timeout is not treated as conclusive proof that no charge occurred.

This is an illustrative contract. Real systems may save a draft order before payment or use asynchronous flows. What matters is that **states and side effects are explicitly described**, not guessed from method names.

### 10.2. Idempotency Is More Than Checking Key Existence

An idempotency contract must answer:

- Over what scope is the key unique: per customer, per endpoint, or system-wide?
- How long is the key retained?
- What happens with the same key and a different payload?
- If the first request is still processing, does the second request wait, receive a pending state, or receive a conflict error?
- If the first request times out after DB commit, what result does the retry return?
- How are two concurrent requests with the same key prevented from racing?

A simple decision table:

| Key | Payload | Prior Status | Expected Behavior |
| --- | --- | --- | --- |
| New | Valid | None | Accept and create one order |
| Existing | Identical | Completed | Return stored result |
| Existing | Identical | In progress | Return in-progress status or wait per contract |
| Existing | Different | Any | Reject conflict |
| New | Invalid | None | Reject, create no side effects |

Storing keys only in one instance's memory is insufficient for multi-node deployments or restarts. Uniqueness must be enforced in shared storage—typically via a unique constraint or equivalent mechanism—alongside proper transactions and race handling.

### 10.3. Membership Timeout Is Different From "Not VIP"

Three states must be distinguished:

1. **VIP:** service returns VIP status.
2. **Not VIP:** service returns a valid result indicating the customer is not VIP.
3. **Unknown:** service times out, fails authentication, or returns invalid data.

Never collapse the third state into the second merely to keep calculating. If the product chooses fail-closed, return an appropriate error and allow safe retries; if the product allows using the latest snapshot, define rules for freshness, source, and expiration.

### 10.4. Workflow Test Cases

| Scenario | Check Condition |
| --- | --- |
| Membership returns VIP | Policy receives VIP snapshot and computes discount correctly |
| Membership returns non-VIP | VIP discount not applied |
| Membership timeout | Does not invoke writer or payment with a default status |
| Validation fails | Does not persist order, does not capture payment |
| Order saved successfully | Quote snapshot and policy version persisted |
| Retry same key/payload | Does not create duplicate order or charge |
| Same key, different payload | Returns conflict error per contract |
| Payment timeout | State reflects unknown outcome with a lookup/reconciliation path |
| Order cancelled | Does not capture if unpaid; if captured, handles refund per separate contract |

## 11. Building a Traceability Matrix From Requirements to Evidence

Once decisions and test cases exist, link them so everyone knows where each promise is verified. This matrix helps reviewers spot **untested requirements** and **tests lacking requirement backing**.

### 11.1. Traceability Matrix

| Decision | Contract | Test Cases | Test Layer |
| --- | --- | --- | --- |
| D1 – VIP from trusted server | Client cannot dictate VIP status | TC11–TC14 | Service/contract test |
| D2 – Snapshot at quote creation | Quote uses a fixed status | TC15 | Service/integration test |
| D3–D4 – 200,000 threshold, inclusive | Eligible only when `subtotal >= 200,000` | TC03–TC05 | Unit test |
| D5 – 10% merchandise discount | `Discount = floor(subtotal / 10)` | TC04–TC07 | Unit test |
| D6 – No discount on shipping/tax | Discountable base is merchandise subtotal only | Breakdown integration test | Pricing integration test |
| D7 – No coupon stacking | Coupons excluded from VIP calculation in this version | Combined policy test | Unit/contract test |
| D8 – Whole VND, rounded down | No fractional VND returned | TC06–TC07 | Unit test |
| D9 – Negative subtotal rejected | `IllegalArgumentException` | TC08 | Unit test |
| D10 – Membership errors don't default | Dependency error propagated/mapped clearly | TC13 | Service test |
| D11 – Pure policy | No I/O, no side effects | Design inspection & isolated unit test | Review/unit test |
| D12 – Idempotent retry | Same key/payload creates no duplicate side effects | TC18–TC19 | Integration/concurrency test |

### 11.2. Spotting Gaps

Read the matrix in both directions:

- **Requirement to test:** what evidence exists for every critical decision? If none, add tests or explain why automated verification is not possible.
- **Test to requirement:** where did the expected value come from? If a test only asserts an implementation detail or an unconfirmed assumption, revisit it.

One test may cover multiple decisions, and one decision may require multiple tests. Do not force a strict one-to-one mapping; the goal is **ensuring no critical promise is forgotten**.

### 11.3. Do Not Confuse Test Count With Contract Coverage

A hundred tests all running a VIP customer at 1,000,000 VND do not replace testing 199,999 and 200,000. Conversely, a single parameterized test with well-chosen rows can cover multiple equivalence classes thoroughly.

Evaluate whether:

- Every conditional branch has a test.
- Values immediately adjacent to thresholds are tested.
- Invalid inputs and dependency failures are tested.
- Invariants and side effects are tested.
- Component interactions and state transitions are tested.
- Expected values are independent of the implementation.

## 12. Reviewing the Implementation Against the Contract

Once the code is written, review should not merely confirm it "looks like" the formula. Check every decision:

| Question | Evidence in Code |
| --- | --- |
| Negative subtotal rejected? | Validation executes before calculation branch |
| Threshold inclusive? | Condition **< MIN** returns 0, so exact threshold enters discount branch |
| VIP from trusted source? | Caller receives membership snapshot from server |
| No coupon stacking? | Policy accepts no coupon; workflow does not combine them |
| Rounded down? | Integer division on non-negative value |
| No overflow? | Does not multiply subtotal by 10 in this implementation |
| No side effects? | Calls no repository, gateway, or clock |
| Retry safe? | Protected in workflow/storage, not inside the pure function |

### 12.1. Names and Signatures Must Reflect the Contract

The name **discountVnd** tells readers the result is a discount amount in VND. A generic **calculate** name might obscure unit or scope. The parameter **merchandiseSubtotalVnd** is longer than **amount**, yet prevents confusion with a grand total that includes fees and tax.

The signature also shows boundaries: a boolean **vip** represents only two states. An "unknown" state cannot fit in a boolean; hence membership failures must be resolved in the calling layer. If business rules ever require the policy to handle a third state, introduce an explicit type such as an enum or stateful result instead of overloading a boolean.

### 12.2. Comments Do Not Replace an Executable Contract

If a comment says "round down" while the code calls **Math.round**, the implementation is still wrong. Conversely, code can be right today without explaining why the threshold is 200,000. Combine:

- Constant and parameter names containing units.
- Javadoc describing inputs, outputs, and exceptions.
- Boundary and rounding tests.
- Specification or business decisions with a confirmed source.

Do not duplicate the full formula in too many places. Maintain **one authoritative source** and link tests/docs to it.

### 12.3. Checking Mutations at Error-Prone Spots

One way to check whether tests catch comparison bugs is to temporarily mutate:

~~~java
if (!vip || merchandiseSubtotalVnd <= MIN_SUBTOTAL_VND) {
    return 0L;
}
~~~

If changing **<** to **<=** leaves all tests green, the suite has not proven that the 200,000 boundary is included. This is the core idea behind **mutation testing**: introducing deliberate small changes to verify whether tests catch wrong behavior.

You do not need a mutation tool for every exercise. For any critical threshold, simply ask: **if the comparison operator flipped, which test would fail?** If there is no answer, add a test.

## 13. Extension Exercise: 15-Minute Inventory Reservation Requirement

Apply this workflow to a different domain. The product team submits a requirement:

> When a customer places an order, the system holds the product quantity in inventory for 15 minutes. If the customer does not pay on time, the system automatically releases the quantity for others to buy. Never oversell available stock.

Do not write code yet. The prompt has many ambiguities regarding time, state, concurrency, and payment outcomes.

### 13.1. Build Your Own Question List

Identify at least one question for each area:

1. **Start time:** do the 15 minutes begin when receiving the request, checking stock, or committing the reservation?
2. **Expiration point:** at exactly 15 minutes, is the stock still held?
3. **Clock:** which timezone? Does it rely on individual host clocks or a shared time source?
4. **Quantity:** how are zero or negative quantities handled?
5. **Inventory:** when two customers order the same item simultaneously, how is overselling prevented?
6. **Payment:** if the gateway times out and might have charged the customer, is stock released immediately?
7. **Retry:** does resending the same request create a new reservation?
8. **Cancellation:** if the customer cancels early, when is stock released?
9. **Multiple items:** if one line item has stock and another does not, do we partially hold or reject everything?
10. **History:** can an expired reservation be reactivated or must a new one be created?

### 13.2. Example Decisions Needing Confirmation

A hypothetical contract might choose:

- The timer starts once the reservation is successfully persisted.
- Use absolute `Instant` timestamps in UTC.
- A reservation expires when **now >= expiresAt**.
- Quantity must be greater than 0.
- Checking and decrementing available stock happen atomically in the storage layer.
- When payment outcome is indeterminate, do not auto-release stock until queried/reconciled per policy.
- Same idempotency key and payload return the existing reservation.
- If any line item lacks stock, the entire reservation fails; no partial holds.

This is only **one practice option**. The product owner and system designer must confirm timing, customer experience, oversell tolerance, and payment recovery.

### 13.3. Deriving Time Boundary Cases

Suppose a reservation is created at **T** and expires at **T + 15 minutes**. If the contract uses **now >= expiresAt**, the cases are:

| Check Time | Result |
| --- | --- |
| T + 14 minutes 59 seconds | Active |
| Exactly T + 15 minutes | Expired |
| T + 15 minutes 1 second | Expired |

For stable tests, pass **Clock** or **Instant now** into the check logic rather than reading the system clock in multiple places. Tests must never use `sleep` to wait 15 minutes.

Example pure check function:

~~~java
import java.time.Instant;
import java.util.Objects;

public final class ReservationExpiry {
    private ReservationExpiry() {
    }

    public static boolean isExpired(
            Instant now, Instant expiresAt) {
        Objects.requireNonNull(now, "now");
        Objects.requireNonNull(expiresAt, "expiresAt");
        return !now.isBefore(expiresAt);
    }
}
~~~

Boundary tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class ReservationExpiryTest {
    private static final Instant EXPIRES_AT =
            Instant.parse("2026-11-16T10:15:00Z");

    @Test
    void isNotExpiredImmediatelyBeforeDeadline() {
        assertFalse(ReservationExpiry.isExpired(
                Instant.parse("2026-11-16T10:14:59Z"),
                EXPIRES_AT));
    }

    @Test
    void isExpiredAtExactDeadline() {
        assertTrue(ReservationExpiry.isExpired(
                EXPIRES_AT, EXPIRES_AT));
    }

    @Test
    void remainsExpiredAfterDeadline() {
        assertTrue(ReservationExpiry.isExpired(
                Instant.parse("2026-11-16T10:15:01Z"),
                EXPIRES_AT));
    }
}
~~~

This snippet checks only the **time condition**. It does not release inventory, update DB rows, or handle races between payment and the expiry worker. Those actions require dedicated workflow and transaction contracts.

### 13.4. Deliverables

Produce four artifacts:

1. **Question table:** at least 10 ambiguities, stating the consequences of each option.
2. **Contract:** actor, inputs, preconditions, postconditions, states, errors, timing, and side effects.
3. **Decision table:** sufficient/insufficient stock, before/at/after deadline, payment succeeded/declined/timeout, retry with same/different payload.
4. **Test plan:** unit tests for time logic, integration tests for atomic inventory hold, concurrency tests against overselling, and recovery tests for payment timeouts.

You do not need to build the entire reservation system. The exercise proves you can turn a requirement sentence into **testable rules and evidence**.

## 14. Evaluating Contract and Test Quality

After completing the exercise, self-assess against this rubric:

| Criterion | Passing | Needs Improvement |
| --- | --- | --- |
| Ambiguity identification | Pinpoints multi-meaning terms and asks specific questions | Only writes "needs clarification" without options |
| Decisions | Has confirmed approver/source and records them | Picks assumptions unilaterally and treats them as requirements |
| Contract | Covers inputs, outputs, errors, side effects, invariants, and boundaries | Merely paraphrases the requirement |
| Boundary cases | Covers below/at/above thresholds and invalid inputs | Only happy paths |
| Oracle | Expected values independent of the implementation | Calls the function under test to generate expected values |
| Test layering | Unit, integration, and contract tests placed properly | Puts everything into one slow end-to-end test |
| Errors and retries | Defines post-error state and side effects | Only asserts exceptions or retries infinitely |
| Traceability | Every key decision links to tests/evidence | Unclear which requirement each test protects |
| Conclusion scope | States what tests prove and what they do not | Claims "system is safe" from a single unit test |

### 14.1. Signs Your Deliverable Is Ready for Implementation

- Business stakeholders can read the contract and confirm it reflects their intent.
- Another developer can implement it without guessing core rules.
- A reviewer can pick any scenario and point to its corresponding test.
- Expected values can be explained from confirmed decisions.
- Critical failure modes have documented behavior.
- Out-of-scope items are explicitly noted.

Not every requirement can be 100% clarified upfront. Where unknowns remain, document **assumptions, the confirming owner, risks, and release blockers**. Never quietly paper over gaps.

## 15. Common Mistakes When Translating Requirements into Tests

**Writing tests immediately after reading the first sentence.** You may be testing an unconfirmed interpretation. Build the question list and decision table first.

**Choosing an assumption because the code is easier to write.** Implementation convenience does not prove a policy is right. Decisions affecting entitlements, money, and state require authorized approval.

**Using the implementation as the oracle.** If expected values are computed using the same formula under test, bugs repeat on both sides and tests stay green.

**Testing only below and above a threshold.** Missing the exact boundary lets **>** versus **>=** mistakes go undetected.

**Skipping rounding checks.** Two modules might both apply 10%, yet one rounds down while the other rounds to nearest.

**Conflating invalid input with ineligibility.** A valid order that does not qualify for a discount can still be placed.

**Letting clients decide permissions.** A `vip` flag or role sent in the request is not a trustworthy source of truth.

**Treating timeouts as definite failures.** An external system may have executed the side effect even if the response was lost.

**Checking only fake call counts and concluding the DB avoids duplicates.** Fakes verify interactions at one layer; they do not prove transactions or uniqueness in real storage.

**Writing oversized tests for small rules.** Use unit tests for pure calculations; reserve integration tests for interactions that actually require verification.

**Not storing the policy version.** Historical outcomes become unexplainable once thresholds or rates change.

**Treating checklists as rubber stamps.** A checked box is not evidence. Know where each test runs and what it proves.

## 16. Reusable Template for the Next Requirement

When receiving a new requirement, copy this template into a ticket or design doc:

~~~text
Requirement name:
User goal:
Confirmed source:
Version / effective date:

1. Unclear terms or conditions
   - Question:
   - Options:
   - Consequences of each option:
   - Confirmer:

2. Agreed decisions
   - D1:
   - D2:
   - D3:

3. Contract
   - Actor:
   - Input:
   - Preconditions:
   - Output:
   - Postconditions:
   - Invariants:
   - Errors:
   - Side effects:
   - Compatibility:
   - Out of scope:

4. Decision table
   - Conditions:
   - Combinations:
   - Actions:

5. Test cases
   - ID:
   - Input:
   - Expected:
   - Oracle:
   - Test level:

6. Unresolved risks
   - Risk:
   - Owner:
   - Mitigation:
   - Release condition:
~~~

This template does not require lengthy documents for every project. For a small function, contracts can live in Javadoc and tests. For payment workflows, authorization, or data migrations, deeper evidence is required.

## 17. Key Takeaways

- Natural-language requirements are a starting point; separate **knowns, missing details, ambiguities, assumptions, and confirmed decisions**.
- Ask clarifying questions with concrete options and consequences; never let developers unilaterally decide business policy.
- Write the contract with **inputs, preconditions, postconditions, invariants, errors, side effects, and scope** before implementing.
- Use decision tables, equivalence partitioning, and **just below / exact / just above** boundary values to derive test cases.
- Expected values must come from an **independent oracle**; tests should verify both expected outcomes and what must not happen.
- Place tests at the proper layer: unit for pure rules, integration/contract for dependencies and workflows, concurrency tests for races/idempotency where needed.
- Record decisions and policy versions so results stay traceable and explainable later.

A solid contract tells developers what to build, reviewers what to check, and operators what the system promises on success or failure. That is the foundation for making code **reliable, understandable, and changeable**.

## 5. Turn the Contract into a Decision Table

Before writing tests, lay out the conditions in a table. The table exposes all important combinations and clarifies which branch applies.

### 5.1. Decision Table for the VIP Discount

| VIP? | Merchandise Subtotal | Result |
| --- | --- | --- |
| No | Any valid value | 0 VND discount |
| Yes | Less than 200,000 VND | 0 VND discount |
| Yes | Equal to or greater than 200,000 VND | 10% discount, rounded down to whole VND |
| Any | Negative subtotal | Reject input |
| Unknown due to membership error | Not calculated | Report dependency error, do not assign VIP status |

This table also reveals a design point: the discount calculation function receives only an **already resolved VIP status**. It should not call the membership service itself or decide how to handle timeouts.

### 5.2. Condition-Style Decision Table

| Condition | R1 | R2 | R3 | R4 |
| --- | --- | --- | --- | --- |
| Valid subtotal? | Yes | Yes | Yes | No |
| VIP? | No | Yes | Yes | Don't care |
| Subtotal >= 200,000? | Don't care | No | Yes | Don't care |
| Action | 0 discount | 0 discount | 10% discount | Report input error |

When a condition does not affect the outcome of the current rule, mark it **Don't care**. For instance, if the customer is not VIP, whether subtotal meets the threshold does not change the VIP discount. This avoids redundant test cases.

### 5.3. Separate Input Validity from Discount Eligibility

These two questions are different:

- **Is the input valid?** A negative subtotal is invalid.
- **Does a valid input qualify for a discount?** A non-VIP customer or an order below the threshold can still be placed—it just receives no VIP discount.

Conflating these two concepts can cause an implementation to reject a normal order simply because the customer does not qualify for the promotion. This is a common semantic mistake when requirements say "do not apply the discount to ineligible orders."

## 6. From Decision Table to Equivalence Partitions and Boundary Values

Each row in the decision table suggests an input group. Next, pick representative values and boundary-adjacent points to test.

### 6.1. Equivalence Classes

| Attribute | Class | Representative Value |
| --- | --- | ---: |
| VIP status | Non-VIP | `false` |
| VIP status | VIP | `true` |
| Subtotal | Negative, invalid | `-1` |
| Subtotal | Zero | `0` |
| Subtotal | Below threshold | `199,999` |
| Subtotal | At threshold | `200,000` |
| Subtotal | Above threshold | `200,001` |
| Fraction after 10% | Divisible by 10 | `200,010` |
| Fraction after 10% | Has remainder | `200,019` |
| Type limit | Maximum `long` value | `Long.MAX_VALUE` |

You do not need to test every number in the domain. Pick representatives capable of flipping branches, changing outputs, or exposing arithmetic bugs.

### 6.2. Values Just Below, At, and Just Above the Threshold

~~~text
199,999 VND       200,000 VND       200,001 VND
     |                  |                  |
     v                  v                  v
 No discount     Discount starts     Discounted
~~~

`200,000` is the decision point between two branches. If an implementation accidentally uses **>** instead of **>=**, testing only `250,000` and `100,000` will stay green; testing right at the boundary catches the bug.

### 6.3. Testing Rounding

Because the contract specifies rounding down to whole VND, include at least:

| Subtotal | Exact 10% | Discount VND |
| ---: | ---: | ---: |
| 200,000 | 20,000 | 20,000 |
| 200,010 | 20,001 | 20,001 |
| 200,019 | 20,001.9 | 20,001 |
| 200,099 | 20,009.9 | 20,009 |

Examples with remainders verify the implementation does not use round-to-nearest outside the contract.

### 6.4. Checking Numeric Ranges and Operations

In Java, integer multiplication can overflow silently without throwing an exception. Writing:

~~~java
long discount = subtotal * 10 / 100;
~~~

can cause the intermediate value to overflow before division. For a 10% policy on a non-negative subtotal, **subtotal / 10** rounds down and avoids intermediate multiplication overflow.

This choice relies on the specific formula. If the rate changes or other percentages are needed, revisit the calculation using **Math.multiplyExact** or **BigDecimal** per the contract and test accordingly. Do not switch numeric types simply out of a belief that `BigDecimal` is always required.

## 7. Building the Test Case List

A good test case specifies **input, conditions, expected result, and purpose**. Never write just "test VIP," because the executor will not know what to verify.

### 7.1. Test Cases for the Discount Function

| ID | VIP | Subtotal VND | Expected Result | Purpose |
| --- | --- | ---: | ---: | --- |
| TC01 | `false` | 200,000 | 0 | Non-VIP receives no VIP discount |
| TC02 | `true` | 0 | 0 | Subtotal 0 is below threshold |
| TC03 | `true` | 199,999 | 0 | Just below threshold |
| TC04 | `true` | 200,000 | 20,000 | Exact threshold, inclusive boundary |
| TC05 | `true` | 200,001 | 20,000 | Just above threshold, rounded down |
| TC06 | `true` | 200,010 | 20,001 | 10% divides evenly |
| TC07 | `true` | 200,019 | 20,001 | Remainder present, rounded down |
| TC08 | `true` | -1 | `IllegalArgumentException` | Negative subtotal rejected |
| TC09 | `false` | `Long.MAX_VALUE` | 0 | Non-VIP large value does not trigger multiplication |
| TC10 | `true` | `Long.MAX_VALUE` | `Long.MAX_VALUE / 10` | No overflow when computing 10% |

### 7.2. Test Cases for the VIP Status Lookup Layer

The pure function does not verify the membership source. An orchestration component needs its own tests:

| ID | Membership Service | Expected Result |
| --- | --- | --- |
| TC11 | Returns VIP | Uses snapshotted VIP status in calculation |
| TC12 | Returns non-VIP | Does not apply VIP discount |
| TC13 | Timeout | Reports dependency error per contract, does not default |
| TC14 | Returns invalid data | Rejects or handles error per data contract |
| TC15 | VIP status changes after quote creation | Snapshotted quote does not auto-change if contract requires immutability |

### 7.3. Test Cases for Order Creation and Retry Workflow

| ID | Scenario | What to Verify |
| --- | --- | --- |
| TC16 | Valid order, first call | Saves one quote and creates one order |
| TC17 | Invalid order | Creates no order and captures no payment |
| TC18 | Retry with same idempotency key and payload | Returns existing result per contract, no duplicate side effects |
| TC19 | Same key with different payload | Rejects conflict or handles per published policy |
| TC20 | Order cancelled before payment | Does not capture payment |
| TC21 | Payment timeout, unknown outcome | Transitions to appropriate state and queries/reconciles instead of assuming failure |

These test cases do not belong to the 10% calculation function alone. They verify the **workflow** and must live at the right test layer.

### 7.4. Determining Test Levels

| Scope | Appropriate Test Type | Examples |
| --- | --- | --- |
| Discount formula | Unit test | TC01–TC10 |
| Membership lookup | Unit test with fake or contract test | TC11–TC15 |
| Order creation, quote persistence | Integration/service test | TC16–TC17 |
| Idempotency and retry | Integration test, coordinated concurrency test | TC18–TC19 |
| Payment and cancellation | Contract/integration test with gateway sandbox or suitable fake | TC20–TC21 |

Placing tests at the right level keeps them fast and meaningful. There is no need to boot the entire Spring application just to test division by 10.

## 8. Implementing the Contract in Java

Once the contract and test cases are clear, the code can be shorter than the analysis. That is normal: **the hard part is defining the right behavior**, not the line count of the implementation.

### 8.1. Implementing the Pure Policy

File **VipDiscountPolicy.java**, using Java 17 or newer:

~~~java
public final class VipDiscountPolicy {
    public static final long MIN_SUBTOTAL_VND = 200_000L;

    private VipDiscountPolicy() {
    }

    /**
     * Computes the VIP discount on merchandise subtotal in whole VND.
     *
     * @param merchandiseSubtotalVnd non-negative merchandise subtotal
     * @param vip trusted VIP status snapshot for this quote
     * @return discount in whole VND, rounded down
     * @throws IllegalArgumentException if subtotal is negative
     */
    public static long discountVnd(
            long merchandiseSubtotalVnd,
            boolean vip) {
        if (merchandiseSubtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "Merchandise subtotal must not be negative");
        }

        if (!vip || merchandiseSubtotalVnd < MIN_SUBTOTAL_VND) {
            return 0L;
        }

        // 10% rounded down; division avoids an overflowing * 10 intermediate.
        return merchandiseSubtotalVnd / 10L;
    }
}
~~~

The implementation preserves the recorded decisions:

- Negative subtotals are rejected.
- Non-VIP or below-threshold orders receive 0 discount.
- Exact threshold qualifies because the check returning 0 is **subtotal < MIN_SUBTOTAL_VND**.
- Integer division by 10 implements the round-down rule.
- The method does not call DB or membership service, holds no state, and creates no side effects.

### 8.2. Why Not Accept VIP From the Client Request?

If an endpoint accepts JSON like:

~~~json
{
  "merchandiseSubtotalVnd": 500000,
  "vip": true
}
~~~

users can edit the **vip** field themselves and claim a discount they are not entitled to. Public APIs should accept only user-supplied inputs they are permitted to provide, while membership status must come from a trusted server source.

Example orchestration layer:

~~~java
public final class QuoteService {
    private final MembershipService membershipService;

    public QuoteService(MembershipService membershipService) {
        this.membershipService = membershipService;
    }

    public long calculateVipDiscount(
            CustomerId customerId,
            long merchandiseSubtotalVnd) {
        boolean vip = membershipService.isVip(customerId);
        return VipDiscountPolicy.discountVnd(
                merchandiseSubtotalVnd, vip);
    }
}
~~~

**MembershipService** and **CustomerId** are illustrative types for this example. If the membership service times out, the call throws an error and produces no calculation; this layer must not silently convert the error into **false** unless an approved fallback decision exists. In a real system, VIP status may need to be snapshotted and stored with the quote so subsequent reads do not depend on current membership status.

### 8.3. Separating Calculation from Order Lifecycle

The **discountVnd** function only returns the discount amount. It does not decide:

- When to create an order.
- Whether to persist the quote.
- When to capture payment.
- How cancelled orders are refunded.
- Whether retries return the prior result or create a new order.

Those decisions belong to the workflow contract. Keeping boundaries clear makes policy testing independent and stops a small function from accumulating the entire checkout state machine.

## 9. Writing JUnit 5 Tests From Test Cases

Tests must verify **results against the contract**, not merely verify that a method executes without throwing an exception.

### 9.1. Testing Input Partitions and Thresholds

File **VipDiscountPolicyTest.java**:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class VipDiscountPolicyTest {
    @ParameterizedTest
    @CsvSource({
        "false, 0, 0",
        "false, 200000, 0",
        "false, 500000, 0",
        "true, 0, 0",
        "true, 199999, 0",
        "true, 200000, 20000",
        "true, 200001, 20000",
        "true, 200010, 20001",
        "true, 200019, 20001"
    })
    void calculatesDiscountForEquivalenceClassesAndBoundaries(
            boolean vip,
            long subtotalVnd,
            long expectedDiscountVnd) {
        assertEquals(
                expectedDiscountVnd,
                VipDiscountPolicy.discountVnd(subtotalVnd, vip));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
                IllegalArgumentException.class,
                () -> VipDiscountPolicy.discountVnd(-1L, true));
    }

    @Test
    void handlesMaximumLongWithoutOverflow() {
        assertEquals(
                Long.MAX_VALUE / 10L,
                VipDiscountPolicy.discountVnd(Long.MAX_VALUE, true));
    }
}
~~~

JUnit Jupiter and Jupiter Params must be declared in the project's test dependencies; they are not included in the JDK. Parameterized tests check multiple data partitions against the same oracle without duplicating assertions.

### 9.2. Testing Invariants

Beyond specific example values, you can check properties that must hold across many inputs:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class VipDiscountPolicyInvariantTest {
    @org.junit.jupiter.api.Test
    void discountIsNeverNegativeOrGreaterThanSubtotal() {
        long[] values = {
            0L, 1L, 199_999L, 200_000L,
            200_019L, 1_000_000L, Long.MAX_VALUE
        };

        for (long subtotal : values) {
            long discount =
                    VipDiscountPolicy.discountVnd(subtotal, true);

            assertTrue(discount >= 0L);
            assertTrue(discount <= subtotal);
        }
    }

    @org.junit.jupiter.api.Test
    void nonVipNeverReceivesVipDiscount() {
        long[] values = {
            0L, 200_000L, 500_000L, Long.MAX_VALUE
        };

        for (long subtotal : values) {
            assertEquals(
                    0L,
                    VipDiscountPolicy.discountVnd(subtotal, false));
        }
    }
}
~~~

Property checks do not replace specific boundary tests. They verify general invariants, while threshold tests validate policy right where off-by-one mistakes occur.

# Fractional amount handling

## 1. Fractional parts of an amount are a business rule

**Fractional amount handling** refers to how a system accepts, computes, stores, allocates, and settles monetary fractions that cannot be represented in the final payment unit.

In the **Rounding Rules** chapter of the **Business Logic Security** module, this directly concerns protecting monetary invariants. A tiny fractional difference can become a large discrepancy when repeated, or become an abuse vector if users control transaction splitting, processing order, and rounding timing.

For example, consider a usage-based billing contract that accrues 0.004 currency units per event. The illustrative payment channel only accepts two decimal places:

~~~text
Round each event to 0.01:
  0.004 -> 0.00
  500 events -> collect 0.00

Aggregate per contract scope before finalizing:
  500 * 0.004 = 2.000
  Finalized amount = 2.00
~~~

Which approach to take is a product decision. If the contract specifies periodic aggregation but the API rounds per request, users can split requests to make fee obligations vanish.

The amounts, precisions, and policies in this article are illustrative assumptions. For real fees, taxes, or invoices, apply the rules defined for the product and operating scope rather than treating one rounding mode as universal.

## 2. Distinguishing precision layers

| Layer | Question to answer | Article example |
| --- | --- | --- |
| Input precision | What is the smallest step the API lets users request? | Transfers accept only multiples of 0.01 |
| Calculation precision | How much precision is kept when multiplying unit prices, rates, or allocations? | Usage fees are calculated to 0.000001 |
| Internal recording precision | Can the sub-ledger record amounts smaller than the payment unit? | Accrual buckets store integers in 0.000001 units |
| Final debit/credit unit | At what step are balance-effective amounts finalized? | Settlement balances use 0.01 |
| Payment channel unit | Which increment does the provider or cash channel accept? | May differ from internal representation |
| Display precision | How many digits does the user see? | Dashboard displays 2 decimal places |

Never infer one layer from another. A UI displaying 0.00 does not prove the accrued obligation is 0. Conversely, calculating 0.004 does not grant permission to transfer or withdraw 0.004 if the product only operates in 0.01 increments.

### 2.1. Scale and quantum are not strictly the same

**Scale** is the number of decimal digits in a representation. **Quantum** is the valid value step of an operation.

For example, two decimal places can represent 1.01, but if a hypothetical channel only accepts steps of 0.05, 1.01 is still invalid. When the amount is already in minor units:

~~~text
amountMinor % quantumMinor == 0
~~~

Checking scale does not replace checking quantum. Never use cash-channel rules to silently alter obligations on an electronic ledger if the two layers have different policies.

### 2.2. Minor units and internal units must be explicit

In the illustrative model:

~~~text
1 major unit      = 100 payable minor units
1 major unit      = 1,000,000 internal units
1 payable minor   = 10,000 internal units
~~~

The same integer 10,000 can mean 100.00 major units in one field, or 0.010000 major units in another. Data types and schemas must therefore bind amounts with currency, unit, amount type, and policy version.

Never assume all currencies have two decimal places. Currency registries and per-operation rules must come from authoritative server-side configuration.

## 3. Authority over fractional amounts belongs to the server

Clients may submit usage quantities, transfer requests, or product selections within allowed bounds. Clients have no authority to choose:

- Booking scale.
- Rounding mode.
- Aggregation scope prior to rounding.
- Remainder recipient.
- "Ignore discrepancy" thresholds.
- Recalculation methods for fractional parts of finalized obligations.

A request like the following is not valid business evidence:

~~~json
{
  "amount": "0.004",
  "roundingMode": "DOWN",
  "roundingScale": 2,
  "discardResidual": true,
  "residualAccountId": "my-wallet"
}
~~~

Money-affecting fields must be derived from approved policy. If a product offers multiple valid options, the server still verifies that the selection matches current permissions, contracts, and state.

### 3.1. Remainders have an owner and a scope

A residual bucket can be identified by:

~~~text
tenant
customer or account
contract or obligation
currency
accrual type
billing period or carry-forward rule
policy version
~~~

Never merge remainders of two customers merely because they share the same currency. Never let clients arbitrarily create a new bucket on every request to reset fractional balances.

Permissions to read, settle, write off, or adjust a bucket must be bound to the proper object. Unpredictable IDs do not replace tenant and account-relationship checks.

### 3.2. Approvals must evaluate the authoritative amount

If approval is required above a monetary threshold, policy must specify whether the threshold checks the calculated amount or the finalized payable amount.

Do not let endpoint A compare pre-rounding amounts while endpoint B compares truncated amounts without justification. Do not let clients split one obligation into multiple pieces below the threshold if policy evaluates contract or period totals.

Approval decisions should link to the calculation snapshot, total payable, obligation scope, and rounding policy version. Whenever a material condition changes, permissions and approvals must be re-evaluated.

## 4. Explicitly choosing how to handle unrepresentable amounts

There are four common approaches, each serving a distinct kind of action:

| Approach | Appropriate when | Safeguard condition |
| --- | --- | --- |
| Reject | User requests transferring an amount that must be exactly representable | Do not silently alter intent |
| Round at booking point | Fees, taxes, or totals are computed under a defined policy | Explicit mode, scope, and version |
| Retain remainder for accrual | Valid accruals are smaller than the payment unit | Clear owner, conservation, and deduplication |
| Integer allocation | Splitting a finalized total across multiple lines or recipients | Sum of shares equals exact original total |

Never apply a single "truncate after two digits" rule across all approaches.

### 4.1. Payment input: prefer checking exact representability

Suppose a transfer API supports only 0.01 increments:

~~~text
"1.23"   -> valid
"1.2300" -> may be valid if contract permits trailing zeros
"1.234"  -> reject; do not silently fix to 1.23
"0.004"  -> reject for this transfer operation
~~~

Yet 0.004 may be valid in a fee accrual event that has a smaller internal unit. Validation must belong to the operation type, not just a generic parsing function.

An API may specify accepting only integer minor units as strings. In that case, there is no "input rounding" step; you only validate format, range, currency, and quantum.

### 4.2. Java example accepting amounts without losing fractions

The snippet below illustrates an API accepting positive decimals using a server-supplied scale. The scale range 0..6 and input size bounds are technical assumptions of the example.

~~~java
static long parsePositiveMinor(
        String raw,
        int payableScale,
        long maximumMinor) {

    if (payableScale < 0 || payableScale > 6 || maximumMinor <= 0) {
        throw new IllegalArgumentException("Invalid server policy");
    }
    if (raw == null || raw.length() > 24
            || !raw.matches("[0-9]{1,12}([.][0-9]{1,6})?")) {
        throw new IllegalArgumentException("Invalid decimal format");
    }

    try {
        BigDecimal exact = new BigDecimal(raw);
        BigDecimal normalized = exact.setScale(
            payableScale, RoundingMode.UNNECESSARY
        );
        long minor = normalized.movePointRight(payableScale)
            .longValueExact();

        if (minor <= 0 || minor > maximumMinor) {
            throw new IllegalArgumentException("Amount out of range");
        }
        return minor;
    } catch (ArithmeticException ex) {
        throw new IllegalArgumentException(
            "Amount cannot be represented exactly", ex
        );
    }
}
~~~

At scale 2, this method accepts 1.2300 and returns 123; it rejects 1.234. This format does not accept commas, exponents, negative signs, or whitespace. That is this example's contract; locale-specific display formatting must be handled separately.

Never take `scale` or `maximumMinor` directly from the request. Checking string length bounds before constructing numbers prevents processing oversized representations.

Scale, decimal arithmetic, and exact conversion behaviors are described in [Java BigDecimal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html). Using decimal types does not automatically determine business rules; policy must still come from an authoritative source.

## 5. Rounding modes do not solve the entire problem

Example rounding to two decimal places:

| Mode | 1.005 | -1.005 |
| --- | --- | --- |
| DOWN | 1.00 | -1.00 |
| FLOOR | 1.00 | -1.01 |
| HALF_UP | 1.01 | -1.01 |
| HALF_EVEN | 1.00 | -1.00 |

`DOWN` moves toward zero; `FLOOR` moves toward negative infinity. `HALF_EVEN` chooses the nearest value and picks an even last digit on ties. Detailed specifications are in [Java RoundingMode](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/RoundingMode.html).

Do not call all of these choices "rounding down." In particular, using `FLOOR` for negatives while using `DOWN` for positives can make debits and credits asymmetric.

`HALF_EVEN` can reduce bias across certain calculation sets, but does not prevent users from controlling how many times rounding occurs or how obligations are split. Protecting business logic requires both aggregation scopes and execution-count constraints.

### 5.1. Double rounding can alter results

~~~text
Calculated value: 1.2449

HALF_UP to 3 digits: 1.245
Then HALF_UP to 2 digits: 1.25

Direct HALF_UP to 2 digits: 1.24
~~~

Therefore, distinguish intermediate calculation precision from monetary booking points. Never use UI-formatted numbers as ledger posting inputs.

For non-terminating divisions like 1/3, a finite decimal cannot retain all digits. The system must choose sufficient intermediate precision per policy or store ratios as numerators/denominators when exactness is required. Never insert an arbitrary rounding call merely to avoid an exception.

### 5.2. Do not use epsilon to legitimize monetary discrepancies

Conditions such as:

~~~java
// Inappropriate for amounts finalized in currency units.
if (Math.abs(expected - actual) < 0.01) {
    accept();
}
~~~

can let numerous transactions pass with errors up to nearly one minor unit. Once normalized to exact integer units, compare exact integers.

If reconciliation allows a valid tolerance, establish a dedicated policy covering currency, discrepancy source, total cap, and adjustment account. That tolerance does not authorize under-payment or over-refund.

## 6. Invariants that preserve fractional amounts

### 6.1. When finalizing a calculated value

Let:

~~~text
rawAmount = postedAmount + roundingDelta
~~~

All three must be interpreted in the same currency and a sufficiently precise unit system. The delta can be negative:

~~~text
raw = 0.006
posted = 0.01
delta = -0.004
~~~

If internal units only support two digits, this delta cannot be stored accurately using that same amount type. You need fields with suitable precision or representation in smaller internal units.

The delta is not by default withdrawable property. Ownership and handling depend on the policy for that obligation type.

### 6.2. When accruing non-negative events

This lesson uses an integer accrual model:

~~~text
U = internal units per payable minor unit
x = new accrual, in internal units
r = retained remainder, in internal units

s = r + x
newPayableMinor = s div U
newResidualInternal = s mod U

r + x = newPayableMinor * U + newResidualInternal
0 <= newResidualInternal < U
~~~

This is integer quotient-and-remainder division for non-negative numbers. It differs from applying `HALF_EVEN` independently to each event.

In this model, settling an amount into a payable or receivable does not mean money has already been collected or disbursed via a bank. If payment fails, never add the original accrual back into the bucket as if it had never been settled.

### 6.3. When allocating a monetary total

~~~text
sum(allocatedMinor[i]) = finalizedTotalMinor
allocatedMinor[i] >= 0
~~~

The finalized total is the authoritative source. Never divide by independently rounding each part and accept a different sum.

### 6.4. When refunding or reversing an operation

~~~text
successfulRefundMinor + pendingRefundMinor + requestedRefundMinor
    <= refundableOriginalMinor
~~~

All values must share the same currency, unit, and original transaction. Original allocations and remainders must be used according to policy rather than recalculating all parts with new data or a new rounding mode.

## 7. Retaining remainders via accrual buckets

### 7.1. Three-event small-amount example

Suppose:

~~~text
Internal scale = 6
Payable scale = 2
U = 10,000 internal units / payable minor
Each valid event accrues 0.004000 = 4,000 internal units
~~~

| Event | Prior remainder | New accrual | Newly settled, payable minor | New remainder |
| --- | ---: | ---: | ---: | ---: |
| E1 | 0 | 4,000 | 0 | 4,000 |
| E2 | 4,000 | 4,000 | 0 | 8,000 |
| E3 | 8,000 | 4,000 | 1 | 2,000 |

After three events:

~~~text
Total accrued = 0.012000
Settled       = 0.01
Retained      = 0.002000
~~~

After 500 events, total accrued is 2.000000; 200 payable minor units have been settled and the remainder is 0. Resubmitting an event must not increase total accruals again.

### 7.2. Accrual step function

Using large integers avoids overflow in intermediate additions in this example:

~~~java
record AccrualStep(
    BigInteger payableMinor,
    BigInteger residualInternal
) {}

static AccrualStep accrue(
        BigInteger oldResidual,
        BigInteger newAccrual,
        BigInteger unitsPerMinor) {

    if (oldResidual == null || newAccrual == null
            || unitsPerMinor == null
            || unitsPerMinor.signum() <= 0
            || oldResidual.signum() < 0
            || oldResidual.compareTo(unitsPerMinor) >= 0
            || newAccrual.signum() < 0) {
        throw new IllegalArgumentException("Invalid accrual state");
    }

    BigInteger[] qr = oldResidual.add(newAccrual)
        .divideAndRemainder(unitsPerMinor);

    return new AccrualStep(qr[0], qr[1]);
}
~~~

This function only handles non-negative accruals per the model. Downward adjustments, usage cancellations, and error corrections must be separate operations with evidence and authorization—never pass negative numbers into this function expecting division to retain the same meaning.

`BigInteger` does not remove resource limits. Bounds on usage quantity, unit price, digit count, and event count must be enforced per contract before calculation.

### 7.3. Bucket and payable updates must be atomic

Anti-pattern:

~~~text
Transaction A: update remainder.
Transaction B: record additional payable.
Transaction C: mark event as processed.
~~~

If the system crashes between transactions, money can be lost, created out of thin air, or an event double-counted.

The proper flow requires a single transaction for an internal event:

~~~text
1. Authenticate event source and verify tenant/contract.
2. Claim business event ID, detecting conflicting payloads.
3. Lock the bucket belonging to the server-determined scope.
4. Check state, policy, and period.
5. Compute x from authoritative usage and unit price.
6. Compute incremental payable and new residual via integer division.
7. Update total accrued, total posted, and residual.
8. If incremental payable > 0, record the corresponding obligation and ledger entry.
9. Persist event outcome and outbox record, then commit.
~~~

If incremental payable is 0, the event still has an accrual effect and must be deduplicated. Never return a "nothing happened" result and discard the remainder.

Responses can distinguish:

~~~json
{
  "eventApplied": true,
  "newPayableMinor": "0",
  "residualRecorded": true
}
~~~

It is not necessary to expose all remainder details to every client. What users may view depends on permissions and contracts, yet the system must keep enough data to explain every outcome.

### 7.4. Concurrent requests must not overwrite remainders

Suppose residual is currently 8,000, and two events each add 4,000:

~~~text
Correct result:
  Total = 8,000 + 4,000 + 4,000 = 16,000
  Incremental settled = 1 minor
  Final residual = 6,000
~~~

If both read 8,000 and both write residual = 2,000, the system might settle 2 minor units or lose one accrual.

Use bucket row locking, optimistic locking with versioning and full-transaction retry, or an equivalent atomic update mechanism. Every instance and every bucket-modifying endpoint must use the same mechanism.

Idempotency only stops the same event from being applied twice; two distinct events still require concurrency control on the shared bucket.

## 8. Data model and bucket lifecycle

### 8.1. PostgreSQL constraint sketch

~~~sql
CREATE TABLE fractional_bucket (
    tenant_id UUID NOT NULL,
    bucket_id UUID NOT NULL,
    owner_id UUID NOT NULL,
    contract_id UUID NOT NULL,
    currency VARCHAR(3) NOT NULL,
    accrual_type VARCHAR(40) NOT NULL,
    period_key VARCHAR(40) NOT NULL,
    policy_version VARCHAR(80) NOT NULL,
    state VARCHAR(20) NOT NULL
        CHECK (state IN ('OPEN', 'CLOSING', 'CLOSED')),
    units_per_minor NUMERIC(24, 0) NOT NULL
        CHECK (units_per_minor > 0),
    accrued_internal NUMERIC(30, 0) NOT NULL
        CHECK (accrued_internal >= 0),
    adjustment_internal NUMERIC(30, 0) NOT NULL DEFAULT 0,
    posted_minor NUMERIC(30, 0) NOT NULL
        CHECK (posted_minor >= 0),
    residual_internal NUMERIC(30, 0) NOT NULL
        CHECK (residual_internal >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, bucket_id),
    UNIQUE (
        tenant_id, owner_id, contract_id,
        currency, accrual_type, period_key
    ),
    CHECK (residual_internal < units_per_minor),
    CHECK (
        accrued_internal + adjustment_internal
        = posted_minor * units_per_minor + residual_internal
    )
);
~~~

`adjustment_internal` separates approved adjustments from original accruals. In normal accrual flows, this field is 0. Each adjustment requires its own record with reason, actor, justification, and ledger link; never modify only the aggregate total.

An event log table should have a unique key on:

~~~text
(tenant_id, producer_id, source_event_id)
~~~

Producers must be authenticated; event IDs must be stable from the business source. If clients can generate new IDs for the same usage event, this unique key is insufficient. Link to the metering source or original obligation to prevent replay under new IDs.

The event record stores the bucket ID, a fingerprint of impactful content, and the committed outcome. Same ID with a different payload must be rejected or routed to a dedicated adjustment workflow.

A complete schema needs tenant-scoped foreign keys to owners, contracts, events, and obligations. A conservation `CHECK` on a single row does not by itself prove that the sum of detailed ledger entries matches the bucket; that requires transactions and reconciliation.

### 8.2. State machine at period close

~~~mermaid
stateDiagram-v2
    [*] --> OPEN: Open period per policy
    OPEN --> CLOSING: Lock out normal accruals
    CLOSING --> CLOSED: Settle or dispose remainder with audit
    CLOSED --> [*]
~~~

Closing a period must coordinate with event ingestion. For example, establish a watermark or cutoff rule to verify that sources have delivered all data.

Late-arriving events must not be silently dropped. Policy may require adjusting the prior period or booking into the next period with a reference to the original period. Never automatically reopen a `CLOSED` bucket solely because a new request arrived.

Updating a policy must not reset residual to 0. You can pin the policy version for the bucket's lifecycle and transition to a new version via a conservation-preserving migration operation or a new period.

### 8.3. At period end, where does the remainder go?

Options must be predefined:

- **Carry-forward:** transfer the remainder to the next period's bucket for the same owner and obligation type.
- **Finalize via rounding policy:** compute an explicit adjustment and settle it.
- **Authorized write-off:** record waiving the fractional obligation via an audited adjustment.
- **Hold pending:** defer full closure until decision criteria are met.

For example, residual = 6,000, U = 10,000, policy permits settling to 1 minor unit:

~~~text
Additional adjustment = +4,000 internal units
Posted increase       = 1 minor
New residual          = 0

6,000 + 4,000 = 1 * 10,000
~~~

If writing off residual = 2,000, adjustment is -2,000 and new residual is 0. Never reduce historical total accruals to hide an adjustment.

Carry-forward requires a single operation linking source and destination buckets. Decreasing the source remainder, recording the transfer movement, and increasing the destination credit must be consistent; never keep the residual on the source while also adding it to the destination.

The destination bucket must record a traceable carry-in amount. When extending the schema, the conservation equation must include carry-in/carry-out terms or treat them as identified transfer adjustments rather than disguising them as new usage accruals.

## 9. Allocating finalized totals without losing minor units

### 9.1. Why dividing evenly and rounding is not enough

A total of 1.00 needs to be allocated across three equal lines:

~~~text
Independent calculation:
  0.333... -> 0.33
  0.333... -> 0.33
  0.333... -> 0.33
  Total = 0.99

Sum-preserving allocation:
  A = 0.34
  B = 0.33
  C = 0.33
  Total = 1.00
~~~

Where the 0.01 goes is a rule, not a discrepancy allowed to be dropped.

### 9.2. Largest remainder method for non-negative totals

Let `T` be the total in minor units, `w_i` be non-negative weights, and `W` be the sum of weights (`W > 0`):

~~~text
numerator_i = T * w_i
base_i = numerator_i div W
remainder_i = numerator_i mod W

K = T - sum(base_i)

Add 1 minor to the K lines with the largest remainders.
If remainders tie, use a stable server-determined business key order.
~~~

Use sufficiently wide integer multiplication to prevent overflow. Never convert to `double` and sort by approximate decimal fractions.

The Java example below illustrates allocation with up to 1,000 lines:

~~~java
record WeightedLine(String stableId, long weight) {}
record Quota(String stableId, long base, BigInteger remainder) {}

static Map<String, Long> allocate(
        long totalMinor,
        List<WeightedLine> lines) {

    if (totalMinor < 0 || lines == null
            || lines.isEmpty() || lines.size() > 1_000) {
        throw new IllegalArgumentException("Invalid allocation");
    }

    Set<String> ids = new HashSet<>();
    BigInteger totalWeight = BigInteger.ZERO;
    for (WeightedLine line : lines) {
        if (line == null || line.stableId() == null
                || line.stableId().isBlank()
                || !ids.add(line.stableId()) || line.weight() < 0) {
            throw new IllegalArgumentException("Invalid line");
        }
        totalWeight = totalWeight.add(BigInteger.valueOf(line.weight()));
    }
    if (totalWeight.signum() == 0) {
        throw new IllegalArgumentException("Total weight must be positive");
    }

    List<Quota> quotas = new ArrayList<>();
    long baseSum = 0;
    for (WeightedLine line : lines) {
        BigInteger numerator = BigInteger.valueOf(totalMinor)
            .multiply(BigInteger.valueOf(line.weight()));
        BigInteger[] qr = numerator.divideAndRemainder(totalWeight);
        long base = qr[0].longValueExact();
        baseSum = Math.addExact(baseSum, base);
        quotas.add(new Quota(line.stableId(), base, qr[1]));
    }

    quotas.sort(
        Comparator.comparing(Quota::remainder).reversed()
            .thenComparing(Quota::stableId)
    );
    int extraCount = Math.toIntExact(
        Math.subtractExact(totalMinor, baseSum)
    );

    Map<String, Long> result = new LinkedHashMap<>();
    for (int i = 0; i < quotas.size(); i++) {
        Quota quota = quotas.get(i);
        long value = Math.addExact(
            quota.base(), i < extraCount ? 1L : 0L
        );
        result.put(quota.stableId(), value);
    }
    return result;
}
~~~

Java snippets in this article require corresponding imports from `java.math` and `java.util`, plus an enclosing class to run as a program.

This function does not check payout eligibility, per-line discount caps, or API ID length contracts. Those domain preconditions must be verified before allocation.

### 9.3. Preserving the total does not automatically prevent splitting

The method above preserves `T`, yet a user might try splitting one line into many lines to increase the odds of receiving remainder units. Therefore:

- Scope and weights must come from authoritative data.
- Lines belonging to the same economic item must be merged per policy before allocation if required.
- Tie-breaking keys must be stable and not arbitrarily chosen by clients just to win fractional units.
- Allocation snapshots must be persisted when finalizing.
- Retries or reordering JSON must never compute a different recipient.

When allocating discounts, also enforce that each line's discount does not exceed its eligible amount. If per-line caps are hit, a defined reallocation algorithm is required; do not push remaining amounts onto arbitrary un-capped lines.

## 10. Partial capture, refunds, and adjustments

An allocated 1.00 transaction:

~~~text
A = 34 minor
B = 33 minor
C = 33 minor
~~~

If refunding line A, the basis is the share recorded for A and prior refunds—do not default to recalculating `100/3` and rounding to 33.

If refunding all three lines, the total must adhere strictly to the original transaction's refundable entitlement. Never let each request round up so the sum of refunds exceeds what was collected.

Requirements:

1. Partial refunds or captures must reference the original obligation and allocation.
2. Include pending amounts in the sum consuming refund/capture entitlement.
3. Allocating across parts must use the defined snapshot and policy.
4. Every operation needs a deduplicating business identifier.
5. Amounts, remainders, states, and ledger entries must update atomically.

Negative adjustments require dedicated policy. For negative allocations, you may allocate the non-negative magnitude and negate per a defined contract; never feed negative numbers into an algorithm meant for `T >= 0` expecting rounding to behave properly.

When canceling an accrual event that already contributed to a payable, do not simply subtract it from the current residual. That money may already have been settled. A provenance-based reversal or adjustment operation is required, also accounting for collected/disbursed payables and refund rights.

## 11. Abuse paths from inconsistent fractional handling

### 11.1. Splitting so fees always round to zero

If a fee obligation should accrue per contract but an endpoint rounds down per request, many small requests can all yield a fee of 0.

The control is determining fee scope from business data and retaining remainders within that scope. Rate limiting only slows exploitation; it does not fix an incorrect formula or scope.

Minimum fees, if any, must be published and approved policy. Never silently inject a minimum fee on every transaction to mask a rounding bug.

### 11.2. Debiting and crediting from two different calculations

Unsafe example:

~~~text
Client requests 0.004.
Debit is truncated to 0.00.
Credit or points awarded are still calculated from 0.004.
~~~

When two legs use different representations, users can receive value without bearing the corresponding obligation.

The safeguard is finalizing an authoritative monetary plan and generating both debits and credits from that plan. If one leg resides in a ledger with different precision, use an explicit unit conversion with a remainder or adjustment account so the difference is never lost.

### 11.3. Using a 0.00 display as proof of zero cost

A small positive amount can display as 0.00. The UI must never use that display string to decide to:

- Skip authorization.
- Ship goods for free.
- Mark as paid.
- Bypass limit checks.
- Erase an obligation or residual.

If the system allows waiving or writing off small amounts, that must be an authoritative decision separate from formatting.

### 11.4. Exploiting policy transitions or account closures

If reopening an account, changing plans, or starting a new period resets residual to 0, users can deliberately trigger resets repeatedly to evade obligations.

Remainder handling rules must bind to the owner and contract, carrying forward when needed. Account closure, ownership transfer, or account merging requires a dedicated workflow that never pulls another person's remainder into the active account.

### 11.5. Reordering lines to claim remainders

When an algorithm gives the extra minor unit to the "first line," clients can reverse the list to switch the beneficiary.

Tie-breaking keys must be server-determined from stable data, and allocation results must be persisted. Never let JSON ordering, thread scheduling, or uncommitted database return order drive monetary decisions.

## 12. Standardizing APIs, storage, and deduplication IDs

### 12.1. Data contracts must be consistent across layers

Verify a flow end-to-end:

~~~text
HTTP input
  -> parse and range check
  -> money/unit type
  -> policy-driven calculation
  -> finalized snapshot
  -> database
  -> event/outbox
  -> provider adapter
  -> display
~~~

Common bugs occur when the server retains 6 digits while the database column keeps 2, or an event serializes to float and the consumer re-parses it. Every boundary must define units, scale, and whether rounding is permitted.

Never rely on database scale coercion to enforce a rounding policy. If an amount cannot be represented in the schema, detect it upfront and handle it per contract instead of letting persistence choose the amount.

If events carry large integers, string-encoded integers can avoid precision loss in clients unable to represent the full range. Formats and limits must be documented uniformly.

### 12.2. Idempotency is more than hashing the amount string

If an API allows 1.23 and 1.2300 to represent the same intent, the business fingerprint should use the authoritative canonical representation:

~~~text
currency
normalized minor or internal units
quantum/scale policy
obligation object and version
action type
outcome-affecting parameters
~~~

Never convert amounts to `double` for normalization. If a contract treats a representational difference as a different payload, specify how to handle it rather than letting endpoints behave inconsistently.

For signed tokens or messages, verify the exact protocol representation before using the content. Never alter a signed payload and assume the old signature still carries the same meaning.

### 12.3. Two complementary deduplication layers

- **Request idempotency key:** handles retries of the same HTTP intent.
- **Event or obligation identifier:** stops the same business effect from being replayed under a new key.

For example, usage event E1 incremented the bucket. A client retrying E1 with key K2 must still not add it again. Conversely, E2 is a genuinely new event and must be applied even if its amount equals E1.

Same event ID with different content must be detected. Correcting a faulty measurement requires creating an adjustment linked to E1, not silently overwriting the already applied record.

Idempotency results and remainder changes must commit together. Before returning a stored result, still verify read permissions on the object in the current context.

### 12.4. Finalized snapshots must not be recalculated on replay

An invoice snapshot might contain:

~~~text
raw total
finalized total minor
rounding delta
per-line allocation
policy version
input sources and versions
~~~

Once the snapshot takes effect, retries, captures, and refunds must rely on it per the corresponding policy. Never rerun with a new rounding mode and overwrite historical outcomes.

An invoice correction or adjustment workflow may create a new version, but it requires authorization, a reason, state transitions, and linked ledger entries. It is not a retry of the old version.

## 13. External payments and mid-flight failures

Once a payable total is settled, submitting the payment request is a subsequent step. Never collapse "fee calculated," "obligation created," and "payment collected" into a single state.

Separate states can track the payment obligation:

~~~text
PAYABLE -> PAYMENT_PENDING -> PAID
                      \-> UNKNOWN -> verify outcome
                      \-> FAILED  -> retry against same obligation
~~~

If a request to collect 2.00 reached the provider and the response was lost:

- Do not add the 500 events back into the bucket.
- Do not create a second invoice for the same payable.
- Do not conclude collection failed solely from a timeout.
- Preserve the payment attempt ID and query or retry per the provider's contract.

An outbox guarantees dispatch after commit, but may redeliver. Consumers must deduplicate by obligation and operation, not just by a delivery event ID.

If an adapter detects the payable amount is below the channel's minimum, apply a policy such as holding the obligation for batching or choosing an allowed channel. Never send `amount = 0` and mark the obligation paid.

Batching multiple payables into one payment requires a payment group linked to constituent obligations, preserving the sum and handling failures consistently. Never mark all obligations paid when merely creating the group.

## 14. Testing invariants and operation sequences

The following examples are intended for controlled test environments. They describe checks required when implementing a system, not instructions to attack live services.

### 14.1. Test matrix

| Category | Scenario | Result to prove |
| --- | --- | --- |
| Input | Transfer 1.234 when payment scale is 2 | Rejected, not silently truncated to 1.23 |
| Input | Send 1.2300 under contract permitting trailing zeros | Same authoritative value as 1.23 |
| Input | 0.004 for transfer vs. valid accrual event | Distinct validation appropriate to each operation |
| Input | Oversized string, unsupported exponent, wrong currency | Controlled rejection before heavy computation |
| Quantum | Scale 2 but amount is not a multiple of allowed quantum | Unrepresentable operation rejected |
| Rounding | 1.005 and -1.005 across supported modes | Results match policy; `DOWN` and `FLOOR` not confused |
| Rounding | 1.2449 across multiple layers | No accidental double rounding |
| Accrual | Three 4,000 events, U = 10,000 | Posted increases by 1 total, residual = 2,000 |
| Accrual | 500 events of 4,000 | Posted = 200, residual = 0 |
| Splitting | One accrual vs. equivalent sub-events in the same scope | Value conserved per aggregation policy |
| Concurrency | Residual 8,000, two distinct 4,000 events | Posted increases by 1, final residual 6,000 |
| Retry | Same event multiple times, possibly with different HTTP keys | Applied exactly once |
| Conflict | Same event ID with changed usage or unit price | New payload is not silently applied |
| Crash | Error after updating residual, before writing payable | Full rollback |
| Crash | Committed but response lost | Retry returns persisted result; no duplicate settlement |
| Allocation | T = 100, three equal weights | 34/33/33 via stable tie-break, total 100 |
| Allocation | Reorder input while keeping business lines intact | Same result by stable ID |
| Allocation | Large T, large weights | No overflow in multiplication or addition |
| Period close | Event arriving concurrently with CLOSING | Handled under one policy branch; no lost event |
| Carry | Retry carrying remainder to next period | Source decreases and destination increases exactly once |
| Refund | Partial refund with two concurrent requests | Sum of successful and pending does not exceed entitlement |
| Authorization | Client selects another tenant's bucket or residual account | Rejected before any data mutation |
| Policy | Policy changed while bucket is active | Does not reset residual or alter finalized snapshots |
| Provider | Collection timeout followed by delayed success | No accrual recalculation or duplicate collection |

Concurrency tests require real transactions and database connections. Sequential tests or mocked repositories will not prove locking and commit constraints.

### 14.2. Properties to verify for every accrual step

~~~text
oldResidual + newAccrual
    = newPayableMinor * U + newResidual

0 <= newResidual < U

Each event is applied at most once.
Sum of incremental payables matches bucket changes.
No other tenant's data is modified.
~~~

For the full bucket including adjustments:

~~~text
accruedInternal + adjustmentInternal
    = postedMinor * U + residualInternal
~~~

When carry-in/carry-out exists, extend the equation per the chosen data model and verify both ends.

### 14.3. Allocation properties

~~~text
All allocated shares are integer minor units.
All shares are non-negative in the non-negative model.
Sum of shares equals T.
Same snapshot and policy yield identical results.
If W > 0, each share is floor(quota) or ceil(quota).
~~~

If a contract allows rotating remainder-recipient order across periods for fairness, that schedule must also be deterministic and stored. Never rely on untraceable randomness when replaying a snapshot.

### 14.4. Action sequence generation testing

Generate sequences such as:

~~~text
accrue -> retry -> accrue -> close -> carry -> retry carry
allocate -> partial capture -> retry -> partial refund
policy change -> accrue -> adjustment -> close
payment timeout -> lookup -> webhook -> retry
~~~

After each step, verify invariants and object-level permissions. Pay attention to points immediately before and after commit, as duplicate and lost-remainder bugs frequently surface there.

When querying multiple tables for reconciliation, use a consistent snapshot or wait for related operations to stabilize. Reading aggregates before commit and journals after commit can trigger false alarms.

## 15. Audit, reconciliation, and operations

A monetary outcome must trace back to:

~~~text
Usage source or obligation
  -> calculated value and unit
  -> aggregation scope
  -> policy version
  -> payable and residual parts
  -> allocation or adjustment
  -> ledger entry
  -> related payment/refund
~~~

Store enough data to explain: tenant, actor/service, contract, bucket, source event ID, raw amount or internal units, U, before/after residual, incremental payable, allocation snapshot, and adjustment reason.

Do not log authentication secrets or sensitive payment data. Financial audit data requires appropriate read permissions; general application logs do not replace a reconcilable movement ledger.

Monitor for signals:

- Many transactions clustering just below a rounding step or free threshold.
- Increases in buckets or contract open/close cycles for the same actor.
- Negative residuals, residuals >= U, or conservation equation violations.
- Unusual spikes in rounding adjustments by customer or staff member.
- Rising event/idempotency conflicts or multiple keys for the same obligation.
- Allocations mismatching totals, payables lacking sources, or sources applied repeatedly.
- Prolonged `UNKNOWN` payments or many payables marked complete with `amount = 0`.

Never arbitrarily adjust balances to "make tables balance" based on a single read. Adjustments must identify the authoritative source, root cause, authorization, and linked ledger entries.

Changing rounding mode, quantum, scale, aggregation scope, or period-end handling can all affect money. Manage versions, effective times, and appropriate approval workflows; never treat them as mere UI formatting changes.

## 16. Design completion criteria

Before enabling a fractional amount flow, clearly answer:

1. Which inputs must be exact and which are allowed internal fractions?
2. Where are currency, quantum, scale, and units defined for each field?
3. Is aggregation scoped to line, invoice, contract, or period, and can users control it?
4. Which rounding point and mode are authoritative?
5. Who owns the remainder, where is it stored, and how is it handled at period close or contract change?
6. Which transaction protects residuals, payables, events, and ledger entries from duplication or lost updates?
7. How is the same effect prevented from being re-executed under a new event ID or idempotency key?
8. Does allocation preserve the total, break ties stably, and persist as a snapshot?
9. Are partial captures/refunds bounded by original entitlements including pending amounts?
10. Can every settled minor unit be reconciled back to its originating sources and remaining residual?

Amounts smaller than a payment unit still require an explainable rule. Only when units, ownership, aggregation scope, and execution counts are all protected can a system prevent small discrepancies from turning into business logic abuse.

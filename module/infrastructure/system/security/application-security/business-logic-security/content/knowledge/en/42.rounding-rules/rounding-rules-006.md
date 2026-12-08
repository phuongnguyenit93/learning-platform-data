# Settlement rounding

## 1. The problem to protect

Settlement rounding is the process of bringing a settlement amount to the unit accepted by a ledger book or payout rail according to a defined policy. Before this step, the amount may contain fractional parts arising from proportional fees, revenue splits, foreign exchange conversion, or carry-over from a prior period.

Consider a hypothetical example where a recipient has an entitlement of 100.01 USD and the fee calculated exactly at the computation step is 2.345 USD:

```text
Pre-rounding obligation: 100.01 - 2.345 = 97.665 USD
Settlement unit:         0.01 USD
HALF_EVEN rule:          97.665 → 97.66 USD
Calculation adjustment:  97.66 - 97.665 = -0.005 USD
```

If another component rounds the fee first to 2.34 USD, the result becomes 97.67 USD instead. Both paths can use exact decimals yet reflect different policies regarding the **rounding point**. The system must know which path the business contract requires rather than letting individual services choose.

In the **Rounding Rules** chapter, the security objective is to stop fractional parts from becoming abuse opportunities: splitting requests to collect extra money, choosing a favorable rounding mode, altering batch scopes, tampering with adjustment amounts, or retrying to settle twice.

Policies and numbers in this article are technical illustrations. Real rules must be defined per product, settlement agreement, currency unit, and rail capabilities. No single rounding mode is right for every system.

## 2. Identifying the exact object being rounded

### 2.1. Settlement is a scoped obligation

A settlement scope can be identified by:

```text
tenant + legal entity + recipient + destination account
+ settlement currency + settlement period/window
+ nettable business group + payout rail
```

Not every system uses all of these dimensions, but every impactful dimension must be determined server-side. Never merge two merchants, two legal entities, or two currencies merely to reduce remainders, unless an explicitly defined and authorized netting operation exists.

The rounding scope may be per event, per fee, per recipient in a batch, or end-of-period total. It is part of policy. Switching from period-total rounding to per-request rounding can change amounts even with the same rounding mode and same underlying transactions.

### 2.2. An equation requiring explicit signs and units

With all components already in the same settlement currency, let:

```text
G = gross entitlements before deductions
F = deductible fees
H = refunds/reversals included in the period
V = reserve holdback per reserve policy
A = signed, approved business adjustment
C = signed carry-over from prior period per contract

N = G - F - H - V + A + C
P = Q(N)
R = P - N

P = N + R
```

`Q` is the approved rounding function. A positive `R` means the result is larger than the pre-rounding value; a negative `R` means it is smaller. This convention must be used consistently across calculations, audits, and reconciliation.

The equation holds only after every component is properly classified and converted under defined rules. Never add USD fees directly to VND revenue. When FX applies, require authoritative exchange rate/quote data, conversion direction, fees, timing, and corresponding rounding order.

If `N` is zero or negative, never turn it into a positive payout instruction using `abs()`. You need policies for negative balances, carry-over, clawback, or suppressing payout creation. That is a separate business decision.

### 2.3. Three unit levels to distinguish

| Level | Hypothetical example | Role |
| --- | --- | --- |
| Calculation precision | Internal fee 2.345 USD | Retain full data before the rounding boundary |
| Storage/booking unit | Smallest unit is 0.01 USD | Represent finalized money in the respective book |
| Transfer quantum | Multiple of 0.01 or another rail step | Final transfer must be divisible by this step |

Quantum is the quantization step, denoted `q`. A hypothetical quantum of 0.05 is not guaranteed merely by `setScale(2)`: 1.02 has two decimal places yet is not a multiple of 0.05. Never infer bank settlement rules from another product's cash rounding rules.

## 3. Rounding policies must be complete and versioned

A configuration with only `scale=2` does not sufficiently describe settlement. Answer the following questions:

| Policy component | Question to finalize |
| --- | --- |
| Currency and storage unit | Which unit does the final integer represent? |
| Quantum | What currency multiple must the result match? |
| Mode | How are fractional parts and exact ties handled? |
| Calculation boundary | Round per fee, per transaction, or total of which scope? |
| Operation order | In what sequence do deductions, FX, allocations, and rounding run? |
| Source data | Which events qualify, with what versions and cutoffs? |
| Remainder allocation | Who gets an extra unit, and how are ties broken? |
| Carry-over/adjustment | Is the difference settled out or retained as an obligation? |
| Limits | Which value ranges, payout caps, and exception thresholds apply? |
| Effective control & approval | Who publishes the policy, when does it apply, and to which batches? |

Rounding policies must bind to the settlement snapshot. If configuration changes while a batch awaits approval, define a transition policy: keep the active snapshot or recalculate and re-approve. Never recalculate with the new mode while reusing an approval meant for the old amount.

### 3.1. Modes affect negative numbers too

Example rounding to 0.01:

| Mode | `2.345` | `-2.345` | Meaning |
| --- | ---: | ---: | --- |
| `HALF_UP` | 2.35 | -2.35 | Nearest; ties away from zero |
| `HALF_EVEN` | 2.34 | -2.34 | Nearest; ties to even multiple index |
| `DOWN` | 2.34 | -2.34 | Toward zero |
| `FLOOR` | 2.34 | -2.35 | Toward negative infinity |

Under `HALF_EVEN`, `2.355` becomes `2.36`. The name `DOWN` does not mean "algebraically smaller" for negative numbers. See [Java documentation for RoundingMode](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/RoundingMode.html).

A mode can reduce bias over a given data distribution, yet does not stop someone deliberately selecting fractional amounts or batch splits. Never use "we used HALF_EVEN" as an excuse to skip anti-splitting checks on settlement.

### 3.2. Error bounds hold only for the defined boundary

For nearest rounding to quantum `q`:

```text
abs(Q(x) - x) <= q / 2
```

This is the bound for **one** nearest-rounding step. It is not authorization to accept any discrepancy between provider-reported amounts and expected obligations. Nor does it apply verbatim to `DOWN` or `FLOOR`.

If rounding spans multiple steps or lines, analyze errors across the full formula. A constant `0.01` threshold lacking currency, quantum, calculation boundary count, and specific reason is insufficient proof that a discrepancy is valid.

## 4. Rounding timing and batch splitting can alter outcomes

### 4.1. Rounding the total differs from summing rounded numbers

With three entitlements of 0.005 USD each and mode `HALF_UP`:

```text
Rounding each item:
    0.005 → 0.01
    0.005 → 0.01
    0.005 → 0.01
    Total = 0.03 USD

Summing first, rounding once:
    0.005 + 0.005 + 0.005 = 0.015
    0.015 → 0.02 USD
```

If policy mandates period-total settlement, yet an API lets recipients turn each item into a separate payout, they can collect extra money simply by changing packaging. All requests could still be type-valid and executed by the legitimate account owner.

The solution is anchoring calculation scope to the authoritative obligation and managing balances/remainders within that scope. Rate limits can slow abuse traffic but do not fix the per-call calculation.

### 4.2. Avoid unintended double rounding

Example with `HALF_UP`:

```text
Direct to two digits:
    1.2449 → 1.24

Via a three-digit intermediate step:
    1.2449 → 1.245 → 1.25
```

The intermediate step altered data needed for the final decision. Never add `setScale` inside arbitrary helpers merely to make data easier to store or display. Which boundaries may lose precision must be defined by policy.

For divisions without finite decimal expansions, use rational representations or intermediate precision with explicit rules and error bounds. Picking an arbitrary number of decimal digits does not prove correctness at every near-boundary point.

## 5. Allocating finalized amounts without creating or losing total value

After finalizing a settlement total, you may need to allocate it across detail lines within the **same allocatable scope**. The lines must sum back to the exact finalized total.

Example splitting 1.00 USD across three equally weighted components in cents:

| Line | Ideal share | Initial integer part | Allocated result |
| --- | --- | ---: | ---: |
| A | 100/3 cents | 33 cents | 34 cents |
| B | 100/3 cents | 33 cents | 33 cents |
| C | 100/3 cents | 33 cents | 33 cents |
| **Total** | **100 cents** | **99 cents** | **100 cents** |

One implementation is the largest remainder method using integers to avoid approximating `1/3`:

```text
T = total units to allocate, T >= 0
w[i] = positive integer weight of line i
W = SUM(w[i])

numerator[i] = T * w[i]
base[i]      = numerator[i] DIV W
remainder[i] = numerator[i] MOD W

delta = T - SUM(base[i])
Sort lines by remainder descending
On ties, use a stable server-controlled key
Add 1 unit to the first delta lines

SUM(result[i]) = T
```

If the quantum exceeds one smallest unit, first express the total in whole quanta, allocate in that unit, and multiply back. The input total must be divisible by the quantum. Never allocate in cents and assume every line satisfies a 0.05 transfer increment.

Tie-breaking keys must be defined—such as a stable server-issued event ID. Never use caller-submitted array order, as callers can reorder items to always receive favorable remainders. Determinism guarantees retries yield identical outcomes, yet if callers can create unlimited lines/weights or pick grouping boundaries, manipulation remains possible; protect allocation source data as well.

The algorithm above applies to positive weights and non-negative totals. Negative amounts, per-line caps, minimum transfer thresholds, or custom priority rules need distinct explicitly defined models. Never run on absolute values and reattach signs in all cases.

Allocating a finalized total differs from forcing lines to match an arbitrary total. If a provider total includes unclassified fees or reserves, never spread that difference across lines under the label "rounding."

## 6. Java example: controlled quantum rounding

The Java 17 example below implements a nearest-rounding boundary. It supports only the two modes selected for this illustration, preventing callers from supplying arbitrary JDK modes.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.util.Objects;

final class SettlementRounding {
    record Policy(
        String version,
        String currency,
        int currencyScale,
        BigInteger quantumMinor,
        RoundingMode mode
    ) {
        Policy {
            Objects.requireNonNull(version);
            Objects.requireNonNull(currency);
            Objects.requireNonNull(quantumMinor);
            Objects.requireNonNull(mode);

            if (version.isBlank() || !currency.matches("[A-Z]{3}")) {
                throw new IllegalArgumentException("INVALID_POLICY_IDENTITY");
            }
            // Supported domain for this illustrative product.
            if (currencyScale < 0 || currencyScale > 9
                    || quantumMinor.signum() <= 0
                    || quantumMinor.toString().length() > 30) {
                throw new IllegalArgumentException("INVALID_QUANTUM");
            }
            if (mode != RoundingMode.HALF_EVEN
                    && mode != RoundingMode.HALF_UP) {
                throw new IllegalArgumentException("MODE_NOT_APPROVED");
            }
        }
    }

    record Result(
        BigDecimal rawNet,
        BigDecimal payable,
        BigDecimal roundingAdjustment,
        BigInteger payableMinor,
        Policy policy
    ) {}

    static Result calculate(BigDecimal rawNet, Policy policy) {
        Objects.requireNonNull(rawNet);
        Objects.requireNonNull(policy);

        // Calculation input bounds; does not replace source-of-funds checks.
        if (rawNet.precision() > 50
                || rawNet.scale() < 0 || rawNet.scale() > 18) {
            throw new IllegalArgumentException("INVALID_CALCULATION_RANGE");
        }

        BigDecimal quantum = new BigDecimal(
            policy.quantumMinor(), policy.currencyScale()
        );

        BigDecimal quantumCount = rawNet.divide(
            quantum, 0, policy.mode()
        );
        BigDecimal payable = quantumCount.multiply(quantum)
            .setScale(policy.currencyScale(), RoundingMode.UNNECESSARY);
        BigInteger payableMinor = payable
            .movePointRight(policy.currencyScale()).toBigIntegerExact();

        if (payableMinor.abs().toString().length() > 30) {
            throw new IllegalArgumentException("PAYABLE_OUT_OF_RANGE");
        }

        return new Result(
            rawNet,
            payable,
            payable.subtract(rawNet),
            payableMinor,
            policy
        );
    }
}
```

Usage with a policy loaded from a trusted source:

```java
var policy = new SettlementRounding.Policy(
    "settlement-rounding-v4",
    "USD",
    2,
    BigInteger.ONE,
    RoundingMode.HALF_EVEN
);

var result = SettlementRounding.calculate(
    new BigDecimal("97.665"), policy
);
// payable = 97.66
// payableMinor = 9766
// roundingAdjustment = -0.005
```

If `quantumMinor=5` and scale is 2, the quantum is 0.05. The function rounds to multiples of 0.05 rather than merely truncating to two decimal places.

`BigDecimal` allows explicit scale and mode specification. Exact division without a mode fails on non-terminating decimals; division in this example intentionally rounds the quantum count to an integer. See [Java documentation for BigDecimal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html).

Preconditions and limitations of this example:

- `rawNet` must already be calculated according to policy ordering, sources, and intermediate precision. The function does not fix upstream errors.
- Policy is loaded server-side by settlement scope. Validating a three-uppercase-letter string does not prove the currency is allowed or metadata is right.
- Precision/scale checks are illustrative supported bounds; input layers must still enforce length limits before creating numeric objects.
- The function accepts negative values to model calculation outputs; payout creation flows must separately decide whether to generate a disbursement instruction.
- The result excludes object permissions, batch selection, allocation, transactions, idempotency, approvals, and ledger posting.
- `roundingAdjustment` may be smaller than the booking unit; being representable in calculation output does not mean it can be written verbatim as a ledger line.

### 6.1. Do not let the DB choose rounding modes for the application

Fixed-scale decimal columns can round values when coerced to column scale. In PostgreSQL, the `numeric` type handles exact ties away from zero; this can differ from `HALF_EVEN` in Java. See [PostgreSQL: Numeric Types](https://www.postgresql.org/docs/18/datatype-numeric.html).

If policy requires `HALF_EVEN`, never write `97.665` straight into a two-decimal column assuming the DB yields `97.66`. Finalize values at the proper boundary, verify final representations, and store source/adjustment fields with appropriate precision. SQL, Java, adapters, and reconciliation tools must share the same calculation contract.

## 7. From calculation to settlement dispatch: state machine and transactions

An illustrative state machine:

```text
+ DRAFT → CALCULATED → APPROVED → SUBMITTED → SETTLED
+            |            |
+            └→ REVISED ←──┘  if critical data changes before submission
+
+ SUBMITTED → UNKNOWN  when external outcome is unclear
+ UNKNOWN   → SETTLED or FAILED_CONFIRMED after verification
```

Never allow callers to jump directly from `DRAFT` to `SETTLED`. Calculating a payout does not prove funds reached the recipient. A timeout is insufficient to conclude failure and spawn a new instruction.

### 7.1. Freeze source set before approval

A settlement snapshot must retain selected obligation events, cutoff/watermark, relevant fees and FX, policy version, rounding outcomes, and allocations. Never let a "fetch all currently eligible lines" query re-run post-approval and alter amounts.

Assigning sources to a batch requires atomic operations or appropriate unique constraints so two workers never settle the same obligation. If business rules permit partial settlement, track server-managed obligation portions and remaining balances; never reopen the entire source merely because one batch paid partially.

Events arriving after the cutoff move into the next period or an adjustment flow per policy. Never sneak them into an already-approved snapshot. A content hash helps verify version integrity, yet source data and permission controls are still required.

### 7.2. Calculating and finalizing monetary instructions

Calculation/approval can be separated from instruction submission, but each step needs proper transactions:

```text
+ Calculate snapshot:
+   Lock protected scope and claim eligible obligations
+   Calculate under chosen policy, verify totals and quantum
+   Persist snapshot, allocations, and version for approval
+
+ Finalize instruction from approved snapshot:
+ BEGIN
+   Claim idempotency key or return existing result after permission check
+   Lock settlement and related carry/obligation states
+   Verify APPROVED status, matching version, and approved contents
+   Verify recipient, route, limits, and active policy
+   Use finalized amount; do not silently recalculate with newer policy
+   Create a single instruction for this settlement version
+   Record obligation/ledger updates per chosen accounting model
+   Record carry-over or adjustment exactly once
+   Write outbox and idempotency result
+ COMMIT
+
+ Worker dispatches instruction with stable idempotency identity
```

Specify at which step carry-overs take effect. Previewing or recalculating an unfinalized snapshot must never add remainders to live balances. If obligations are reserved upon calculation, that reservation also needs states, release permissions, and duplicate-claim prevention.

Never hold a DB transaction waiting on a slow network call to a provider. An outbox ensures instructions and messages commit alongside local state; workers may redeliver, requiring external-boundary idempotency and outcome reconciliation.

### 7.3. Two layers of deduplication

Request idempotency keys must be scoped to tenant/operation type and bound to settlement ID/version and meaningful command fields. Same key with a changed batch, recipient, or money instruction must be rejected.

Additionally, enforce business uniqueness ensuring the same settlement version cannot spawn two instructions merely because the caller rotated keys. Source events and carry-over entries must also be protected from double application.

If commit succeeded yet the response was lost, retries return the old instruction/result after permission checks. Never recalculate remainders under a new policy or re-claim sources to create another independent batch.

## 8. Permissions, approvals, and configuration changes

A `SETTLEMENT_EXECUTE` permission is insufficient. The server must verify which tenants, legal entities, merchants, recipients, and routes the caller may act upon. An arithmetically balanced settlement paid to the wrong bank account is still a critical failure.

Critical fields bound to approval include:

- Source obligation set and cutoff.
- Recipient, destination account, and settlement currency.
- Policy version, quantum, rounding mode, and calculation order.
- Fees, FX, reserves, adjustments, and carry-over data.
- Final amount and entitlement-affecting allocations.

Modifying these fields after approval must create a new version or invalidate approval per policy. Never bind approval merely to a `batchId` while allowing internal contents to change.

Rounding mode, quantum, and adjustment accounts are not arbitrary parameters of a payout endpoint. They are money-impacting configurations requiring scoped modification permissions and release controls. When maker/checker separation is required, enforce it server-side for the exact configuration or settlement version.

When policies change concurrently with instruction finalization, enforce a clear effective boundary. Lock or version-check atomically; reading config from cache and stamping `policyVersion` into the DB does not eliminate races. Approved snapshots may proceed only if the transition policy permits.

## 9. Differences, carry-over obligations, and ledgers

### 9.1. Calculation differences are not always a ledger line item

In the opening example, `R = -0.005 USD`. If the book only posts integer cents, never create a half-cent entry just because a calculation sheet can hold it.

Distinguish:

| Data type | Management approach |
| --- | --- |
| Difference below booking unit | Keep in calculation records or a policy-controlled fractional accumulator |
| Difference representable in the book | May be allocated/booked as an adjustment per approved accounting policy |
| Unsettled obligation due to quantum/rail limits | Continue tracking as open remainder if the contract does not waive it |
| Unclassified fees, reserves, or shortfalls | Classify by substance; never rename as rounding to ignore |

If using a fractional accumulator, track currency, precision, bearer/beneficiary, version, movement history, and rules when a bookable unit is reached. Accumulated fractional totals must never be reset or shifted to another entity when switching batches.

### 9.2. Carry-over is not automatic revenue

Suppose the recorded obligation is 1.02 currency units, the rail only transfers multiples of 0.05, and a hypothetical contract requires transferring down to 1.00 while carrying 0.02 to the next period:

```text
+ Prior obligation:         1.02
+ Transferred:              1.00
+ Remaining/carry-forward:  0.02
+
+ 1.02 = 1.00 + 0.02
```

This example uses a custom round-down transfer rule rather than the Java helper's nearest mode. The 0.02 remains an obligation if the contract specifies so; never simultaneously book it as rounding revenue.

If the contract settles the obligation at the rounded figure with a corresponding adjustment, that is a different model. Explicitly specify who bears/receives the difference and how it is booked. Never both carry a remainder forward and record that same remainder as settled in the platform's favor.

When a dispatch definitively fails or is canceled, define rules to release/reverse held obligations and related carry-overs. While outcome is `UNKNOWN`, never release and allow a new payout to disburse the same obligation again.

### 9.3. Adjustments require a source and bounds

A client-submitted `roundingAdjustment` field is insufficient as valid documentation. The server must recalculate from snapshot and policy, checking sign, currency, quantum, and scope.

If an adjustment ledger line is needed, the offsetting account is determined server-side per book policy. Retain links to settlement, calculation source, version, and approver. Journals must balance per book/currency and commit atomically with related changes.

Never alter finalized journals or payouts to force new reports to match. Post-booking errors require linked, authorized adjustment operations. Rounding accounts must not absorb arbitrary reconciliation discrepancies.

## 10. Reconciling with providers and real outcomes

### 10.1. Adapter contracts must specify units explicitly

One rail may accept integer minor units; another may accept decimal strings under a specific contract. Adapters must know exact currency, scale, and quantum, then verify the outbound payload represents the exact approved amount.

Never re-round inside an adapter merely because the target type has fewer digits. If a finalized amount cannot be represented, halt or follow a valid recalculation workflow before sending. Never change currency to bypass unit errors.

If a provider mandates different rules, settlement configuration must reflect them before batch finalization. Two systems both using the label "settlement" does not guarantee identical fee scopes, timing, or gross amounts.

### 10.2. Compare matching monetary roles

| Amount | What to verify |
| --- | --- |
| Approved obligation | Authoritative source, policy, recipient, and final amount |
| Instruction amount | Matches outbound definition per adapter contract |
| Debited amount | May involve separate fees; classify and match accurately |
| Credited recipient amount | May differ from sent amount due to contractual fees/FX; require corresponding evidence |
| Unclassified variance | Hold as exception for investigation; never label as rounding automatically |

Never compare gross against net or amounts across different currencies and dismiss discrepancies with a tolerance. Actual fees/FX must reconcile against authoritative data for that exact transaction.

Upon receiving callbacks, authenticate the message, then match transaction ID, merchant, recipient where protocol allows, currency, amount role, and the actual provider-declared state. Frontend callers have no authority to self-declare payout success.

On post-send timeout, use the original instruction identity to query or retry per the idempotency contract. Never create a new instruction, change quantum, or switch rails before learning whether the prior attempt executed.

### 10.3. Tolerances require explainable sources

A valid rounding delta must derive from the same source set and formula. If a finalized instruction was 97.66 USD yet a callback reports a different number, a difference under one cent does not automatically prove validity.

If reconciliation genuinely defines an exception tolerance, specify currency, scope, cause, follow-up action, and approver. A triage/alerting threshold does not implicitly authorize changing obligations, auto-settling, or disbursing extra funds.

Every adjustment must trace back through `N`, policy, `P`, `R`, and external data. A missing fee, a duplicate payout, and a scale mismatch can all shift amounts; difference magnitude alone cannot distinguish them.

## 11. Abuse patterns and signals to monitor

| Abuse pattern | Threatened invariant | Required safeguard |
| --- | --- | --- |
| Splitting an obligation into many near-boundary requests | Total payout depends on request packaging | Server-controlled obligation scope and carry-over |
| Altering rounding mode or quantum in payload | Caller picks favorable amounts | Trusted scoped policy; prevent mass assignment |
| Reordering allocation lines | Caller captures remainders | Stable tie-breaking with controlled identifiers |
| Creating fake lines or duplicating weights | Inflated entitlements | Authoritative allocation source and deduplication |
| Rotating keys to resubmit the same settlement | Double disbursement | Business-level unique instruction and request idempotency |
| Two workers finalizing the same batch | Double application of sources/carry-over | Atomic claim, locking/versioning, and uniqueness constraints |
| Editing amount or recipient after approval | Approval no longer matches content | Content version/hash and state validation |
| Merging scopes across currencies/tenants | Cross-entity netting or remainder theft | Object permissions and settlement boundaries |
| Treating every small variance as rounding | Masking fraud or fee bugs | Recompute deltas, classify causes, audit adjustments |
| Resetting remainders on new batch creation | Recipient obligations lost | Per-entity fractional ledger/carry updated exactly once |
| Retrying after timeout with a new instruction | Funds may already have moved | `UNKNOWN` state and reconciliation of original instruction |

Traceability metadata should include:

- Settlement scope identity, source set/cutoff, and settlement version.
- Snapshots of relevant fees, exchange rates, reserves, adjustments, and carry-overs.
- Currency, storage unit, quantum, mode, calculation order, and policy version.
- Pre-rounding value, final value, delta, and per-line allocations.
- Creator, approver, finalizer, timestamps, and exception reasons.
- Journal/instruction IDs, idempotency identities, and provider outcomes.

Secrets and full sensitive banking details do not belong in logs just to compute rounding deltas. Sensitive data must remain in appropriately permissioned storage and be referenced by IDs when possible.

Monitor delta signs and magnitudes by merchant, policy, quantum, line counts, batch counts, and time windows. An entity consistently seeing favorable deltas or sudden spikes in tiny near-boundary batches warrants investigation against source data. Unexpected distributions are investigation signals, not automatic proof of fraud: modes and transaction mixes can create known legitimate biases.

## 12. Testing boundaries and attack scenarios

### 12.1. Test matrix

| Scenario | Result to prove |
| --- | --- |
| Values just below, at, and just above a quantum step | Outcome matches chosen policy |
| Ties `2.345` and `2.355` with `HALF_EVEN`, scale 2 | Yield 2.34 and 2.36 respectively; no implicit `HALF_UP` |
| Negative values at the same boundaries | Preserves mode semantics; `DOWN` not confused with `FLOOR` |
| Quantum 0.05 with input 1.02 | Result is a multiple of 0.05, not merely two decimals |
| Direct rounding vs. intermediate rounding steps | Production flow executes only policy-defined steps |
| Changing API packaging while preserving source obligations | Settlement total unchanged by caller-split requests outside allowed scope |
| Splitting 100 units across three equal weights | Allocation sums to 100 with repeatable tie-breaking |
| Reordering line array while keeping authoritative IDs/weights | Allocation unaffected by request order |
| Fake lines, duplicate source IDs, or tampered weights | Rejected without inflating entitlements |
| Negative numbers passed to positive-only allocation | Rejected or handled via dedicated defined model |
| Client supplies mode, quantum, delta, or adjustment account | Cannot alter server decisions |
| Sources/merchants/recipients from another tenant | Cannot read or finalize out-of-scope settlements |
| Fees/FX or totals change post-approval | New snapshot routed through re-approval workflow |
| Two workers racing to claim the same obligation | Same obligation never enters two payout instructions |
| Two concurrent finalizations, same or different idempotency key | At most one instruction per settlement version |
| Crash between ledger write, carry update, and outbox write | All local changes commit or roll back atomically |
| Repeated previews or recalculations | Never double-counts carry-overs or consumes obligations |
| Retry after commit when response is lost | Returns prior result; no new policy calculation or extra payout |
| Provider timeout with unknown outcome | Does not release sources to spawn new payouts arbitrarily |
| Rounded result equals 0 | Never sends unauthorized zero instruction; obligation/remainder follows policy |
| Remainder below booking unit | Never creates mistyped entry or drops carry-over data |
| Period-to-period carry-over | Remainder follows entity/currency and applies exactly once |
| Writing a tie to a lower-scale numeric column | DB never alters mode relative to finalized result |
| Value exceeding storage range or oversized numeric string | Controlled rejection before monetary effects |
| Provider reports different amount within old tolerance | Not auto-classified as rounding; requires valid explanation source |
| Policy upgrade while batch is `APPROVED` | Follows exact effective/transition rules without mixing versions |

Transaction and concurrency tests must run against real database mechanisms with synchronization barriers to trigger real races. Testing arithmetic helpers alone or running sequential requests will not verify duplicate-claim or lost-carry prevention.

At the provider boundary, inspect call counts, instruction IDs, currencies, and actual outbound amounts. Asserting HTTP 200 alone misses duplicate payouts or adapter re-rounding.

### 12.2. Mathematical and business properties

For nearest-rounding policy in the Java example on supported domain inputs, verify:

```text
+ payable is a multiple of quantum.
+ payable = rawNet + roundingAdjustment.
+ abs(roundingAdjustment) <= quantum / 2.
+ Q(Q(x)) = Q(x), under the same policy.
+ Q(-x) = -Q(x), for symmetric HALF_UP/HALF_EVEN in the example.
+ SUM(allocation) = finalized total in the same allocation unit.
+ Request permutations preserve allocations when tie-breaking keys stay unchanged.
```

These properties alone do not prove overall business correctness. For instance, `Q(Q(x)) = Q(x)` does not validate step-by-step rounding across different quanta; a sum-preserving allocation could still belong to the wrong merchant.

Verify business invariants separately:

```text
+ A source obligation portion is never settled twice.
+ Approval applies to the exact finalized content and recipient.
+ Disbursed amounts, remaining obligations, and valid adjustments conserve value.
+ Only policy-defined variances are classified as rounding.
+ Replays never increase payouts, ledger effects, or carry-overs.
```

With property/fuzz data, emphasize near-tie values, numerous small lines, varied source orders, negative numbers, and numeric limits. Expected values should come from an independent specification or explicit reference vectors—avoid reusing the production helper itself as the test oracle.

## 13. Design smells to review

| Smell | Risk | Remediation |
| --- | --- | --- |
| Each service calls `setScale(2)` independently | Mismatched timing, modes, and currencies | Named calculation boundaries and versioned policies |
| `scale=2` treated as enough for quantum 0.05 | Sending amounts indivisible by rail step | Round to integer quantum multiples |
| Using `double` for fees, FX, or exact net | Precision loss near boundaries | Decimal/rational math per precision contract |
| Automatically booking any small difference to rounding | Masks source bugs or duplicate payouts | Compute delta from snapshot, classify cause, audit adjustments |
| Assigning full remainder to client's last line | Callers reorder lists to gain differences | Deterministic allocation on controlled identifiers |
| Resending batch with new key to work around timeout | Potential double payout | Deduplicate by settlement/instruction and reconcile |
| Remainders held only in worker temporary variables | Obligations lost on crash/period rollover | Transactional carry-over records with history |
| Payout uses content differing from approved snapshot | Bypasses limits and authorization | Immutable snapshots, locking/versioning at finalization |
| DB or adapter performs extra rounding | Results violate policy | Validate final representation at every integration boundary |

A settlement rounding flow meets requirements when it can explain **which source created the obligation, which scope was rounded, which formula produced the final amount, who owns the difference, and why retries cannot generate extra money**. Those answers must exist in policy, persisted data, and commit-time enforcement guards.

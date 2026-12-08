# Tax rounding — Safe rounding of tax amounts

## 1. Objectives and scope

Tax rounding is the rule for converting high-precision tax calculation results into amounts that can be booked, collected, or refunded in a specified currency unit. It is part of business logic: the same data rounded at different points or scopes can yield different tax totals.

In the **Rounding Rules** chapter, this lesson focuses on protecting monetary invariants against tax calculation tampering, rounding mode changes, line splitting, remainder abuse, and duplicate refunds. Key controls include server-authoritative data, policy versioning, state machines, object-level authorization, transactions, and idempotency.

Tax rates and amounts in this article are hypothetical examples used to explain algorithms. Real policies must be configured for the business scope and applicable tax rules; `LANG=vi` does not by itself determine tax rates, tax types, or rounding methods.

After this lesson, you will be able to:

- Distinguish rounding per item unit, per line, per tax group, and per document.
- Design the calculation sequence of prices, discounts, tax bases, and payable totals.
- Use exact arithmetic to avoid binary floating-point errors and double rounding.
- Allocate finalized tax amounts so the parts sum to the exact total.
- Prevent over-refunding tax beyond recorded amounts during retries or concurrent requests.
- Specify tests for logic attacks at rounding boundaries.

## 2. A discrepancy of one smallest unit can still be a security flaw

Suppose an example currency has a smallest booking unit of `0.01`. Two line items, each priced `0.05` tax-exclusive, are both subject to a hypothetical 10% tax rate.

| Line | Taxable base | Unrounded tax | HALF_UP to 0.01 |
| --- | --- | --- | --- |
| L1 | 0.05 | 0.005 | 0.01 |
| L2 | 0.05 | 0.005 | 0.01 |

If rounded per line, total tax is `0.02`. If taxable bases are summed and rounded once for the same tax group:

```text
(0.05 + 0.05) × 10% = 0.010 -> 0.01
```

Both outcomes arise from intentional calculations; what determines the right outcome is the **applicable authorized policy**. You cannot pick whichever option is more favorable after seeing the numbers.

Microsoft Dynamics 365 documents separate settings for precision, rounding methods, tax groups, and line-level vs. total-level calculation. This illustrates that a label like "tax rounding" is not enough to specify an algorithm. See [Tax calculation rounding rules](https://learn.microsoft.com/en-us/dynamics365/finance/localizations/global/tax-calculation-rounding-rules).

If clients can choose `roundingMode`, alter calculation scope, or split one business operation into another form so the server handles them inconsistently, small differences can be exploited at scale. The security issue lies in authority over rules and the ability to preserve finalized amounts.

## 3. A tax policy requires more than a rounding mode

The server should identify a policy by ID and version, while storing enough data to explain the calculation.

```text
tax_policy_id, tax_policy_version
currency, posting_scale, rounding_increment
price_mode: TAX_EXCLUSIVE | TAX_INCLUSIVE
calculation_scope: UNIT | LINE | TAX_GROUP | DOCUMENT
rounding_mode
eligible_tax_codes, tax_rates, effective_context
basis_rules, discount_allocation_rule, shipping_tax_rule
grouping_rule, remainder_allocation_rule
negative_amount_rule, refund_rule
```

These fields are a conceptual model, not a requirement to let clients pass them in an API. Most of them must be determined from authoritative configuration, product type, tax location/context, and verified customer data.

| Decision | Examples of differences to specify |
| --- | --- |
| Taxable base | Before or after discount; whether shipping fees are taxable |
| Tax-inclusive prices | Extract tax from a fixed total or add tax onto a base price |
| Rounding scope | Per item unit, per line, or per group on the invoice |
| Calculation groups | Currency, tax code, tax rate, tax scope, and inclusion mode |
| Rounding unit | `0.01` vs. a `0.05` or `1` step |
| Remainders | Which lines receive them under a stable rule |
| Negative adjustments | How credit notes, refunds, or reversals are handled |
| Policy changes | When new versions take effect and how history is preserved |

Do not merge tax codes merely because they share the same percentage rate. They may belong to different obligations or payable accounts. Compound/cascading taxes must likewise not be replaced by summing rates if the subsequent tax's base includes the prior tax.

Currency, scale, and rounding increment are three related yet distinct concepts. `setScale(2)` does not make numbers multiples of `0.05`. Cash rounding at payment time, if any, requires a separately specified adjustment; never replace recorded tax amounts with cash-rounded totals.

## 4. Invariants to protect

| Code | Invariant | Expected safeguard |
| --- | --- | --- |
| T1 | Tax is calculated from authoritative data | Prices, tax codes, rates, and exemptions verified server-side |
| T2 | Same content and policy version produce deterministic results | Independent of request order or newer config on retry |
| T3 | Total tax equals the sum of allocated parts per group/currency | Allocation rules and exact sum checks |
| T4 | Payable total matches finalized components | Addition/subtraction formulas persisted and verified |
| T5 | Charged content matches approved content | Intent/version and fingerprint of all monetary fields |
| T6 | Never refund more than allowed principal and tax | Counters/original allocations, transactions, remaining bounds |
| T7 | Retries create no extra tax, refund, or remainder | Durable idempotency and business constraints |
| T8 | No partial monetary updates when tax calculation fails | Shared commit/rollback for state, ledger, and results |

For tax-exclusive pricing in a simple example:

```text
taxable_net = gross_items_before_tax - allocated_discount + taxable_fees
tax = sum of taxes finalized per policy
payable = net_components + tax + non_taxable_fees
```

Components must share the same currency when summed. Actual formulas may vary by product, yet each item must appear exactly once. Never subtract a discount twice or re-add tax already included in the price.

For tax-inclusive pricing with one tax component in the example:

```text
gross = net + tax
```

After finalizing the tax amount at booking precision, derive the remaining component to maintain the equality. Never round all three numbers independently and ignore the discrepancy.

## 5. Choose the rounding scope before calculating

### 5.1. Per item unit vs. per line

A line with quantity 2, unit price `0.05`, tax rate 10%:

```text
UNIT: round(0.05 × 10%) × 2 = 0.01 × 2 = 0.02
LINE: round((0.05 × 2) × 10%) = round(0.010) = 0.01
```

Multiplying a single unit's rounded tax is not equivalent to computing on the extended line value. Large quantities can amplify the discrepancy.

### 5.2. Per line vs. per tax group

With three `0.05` lines at the same tax rate:

```text
LINE: 0.01 + 0.01 + 0.01 = 0.03
TAX_GROUP: round(0.15 × 10%) = round(0.015) = 0.02
```

If `TAX_GROUP` is chosen, the `0.02` must be allocated down to lines for recording and refunds; never store `0.01` line tax for all three while booking a total of `0.02`.

A group key might consist of:

```text
(currency, tax_jurisdiction_context, tax_code, rate,
 price_inclusion_mode, tax_policy_version)
```

This is an illustrative key; grouping rules must reflect the actual tax model. Never arbitrarily group an entire invoice across different currencies, tax codes, or calculation modes just to reduce rounding frequency.

### 5.3. Splitting lines does not always preserve the total

Do not impose an invariant that "splitting or merging any lines must preserve tax" if the valid policy is per-line rounding. That property does not hold arithmetically.

Instead, define what a tax-calculation line or unit means in business terms. Clients must not alter calculation scope via flags or element ordering. If the product treats two submissions as the same business line, normalize them via server-side rules. If they are genuinely separate documents, process them under the corresponding policy while monitoring anomalous splitting behavior.

## 6. Understanding rounding modes accurately

The table below rounds to two fractional digits:

| Value | HALF_UP | HALF_EVEN | DOWN | CEILING | FLOOR |
| --- | --- | --- | --- | --- | --- |
| 0.005 | 0.01 | 0.00 | 0.00 | 0.01 | 0.00 |
| 0.015 | 0.02 | 0.02 | 0.01 | 0.02 | 0.01 |
| -0.005 | -0.01 | 0.00 | 0.00 | 0.00 | -0.01 |

`HALF_UP` chooses the nearest value, with ties away from zero. `HALF_EVEN` chooses the side with an even last digit on ties. `DOWN` moves toward zero, not always negative infinity; `CEILING` moves toward positive infinity and `FLOOR` moves toward negative infinity. See [Java RoundingMode API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html).

Differences on negative numbers are crucial for credit notes or tax adjustments. Never assume a language or database "round up" function carries the same meaning as business policy.

Do not pick `HALF_EVEN` solely because it is commonly used to reduce cumulative bias, or `HALF_UP` solely out of familiarity. The chosen mode must be part of a versioned policy, not a random choice by individual developers or services.

### Double rounding

With `HALF_UP`:

```text
Direct: 0.0149 -> scale 2 -> 0.01
Via intermediate: 0.0149 -> scale 3 -> 0.015 -> scale 2 -> 0.02
```

Adding one intermediate digit does not guarantee a correct final outcome. Round only at specified boundaries. For non-terminating divisions, use an algorithm sufficient to decide the final result directly rather than guessing that some guard digits always suffice.

## 7. Tax-exclusive and tax-inclusive calculations

Let `r = 0.10` be an illustrative 10% rate.

### Tax-exclusive pricing

```text
N = 100.00
tax_raw = N × r = 10.0000
tax_posted = 10.00
gross = N + tax_posted = 110.00
```

### Tax-inclusive pricing

With a single tax levied on the tax-exclusive price:

```text
G = 100.00
tax_raw = G × r / (1 + r) = 9.090909...
tax_posted = round(tax_raw) = 9.09
net_posted = G - tax_posted = 90.91
```

Never use `G × r = 10.00` to extract tax included in a price. When total `G` is fixed, likewise never compute rounded net in another branch and arbitrarily add the difference to the amount charged to the customer.

Discounts must be allocated before or after tax according to policy. An invoice-wide discount must be applied proportionally across the relevant taxable groups; never deduct it entirely from the highest-rate tax group just to reduce total tax. Tax exemption status must also be verified via permissions and business data, not trusted from `taxExempt: true` sent by a browser.

The formulas above apply only to a single proportional tax component example. Cascading taxes, fixed per-unit taxes, or multiple taxes with distinct bases require dedicated formulas and explicitly stored orderings.

## 8. Java example: direct rounding to minor units

When the taxable base is already in integer minor units and the rate is a fraction `n/d`, unrounded tax in minor units is:

```text
tax_minor_exact = taxable_base_minor × n / d
```

This can be computed using an exact integer numerator and divided directly to the final integer. The example below serves tax-exclusive pricing, non-negative bases, and a booking increment of exactly one minor unit.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.util.Objects;

final class TaxRounding {
    static long exclusiveTaxMinor(
            long taxableBaseMinor,
            long rateNumerator,
            long rateDenominator,
            RoundingMode policyMode) {

        Objects.requireNonNull(policyMode, "policyMode");
        if (taxableBaseMinor < 0 || rateNumerator < 0 || rateDenominator <= 0) {
            throw new IllegalArgumentException("Invalid tax inputs");
        }

        BigInteger numerator = BigInteger.valueOf(taxableBaseMinor)
                .multiply(BigInteger.valueOf(rateNumerator));

        return new BigDecimal(numerator)
                .divide(BigDecimal.valueOf(rateDenominator), 0, policyMode)
                .longValueExact();
    }
}
```

Usage for 10% = `10/100`:

```java
long lineTax = TaxRounding.exclusiveTaxMinor(
        5, 10, 100, RoundingMode.HALF_UP); // 1 minor unit

long groupedTax = TaxRounding.exclusiveTaxMinor(
        10, 10, 100, RoundingMode.HALF_UP); // 1 minor unit
```

Two independent lines each with base 5 give total tax 2 under a per-line policy. Grouping base 10 gives tax 1 under a per-group policy. This function does not choose scope for the caller; the caller must obtain scope and mode from authoritative policy.

`BigInteger` prevents overflow during multiplication; `longValueExact()` rejects results outside storage range. The business layer must additionally validate amount limits, allowed tax rates, currency, and operation permissions. This method does not implicitly support negative numbers, `0.05` steps, or other tax models.

For tax-inclusive pricing under the same simple conditions, the fraction in minor units is `gross_minor × n / (d + n)`. If implemented, denominator addition must also guard against overflow. Round directly at the final result, then derive net via exact subtraction from the finalized gross.

### Notes on using BigDecimal

Construct business decimals from exact strings or integers with explicit units. `new BigDecimal(double)` carries the binary representation of `double`. `MathContext(2)` specifies two significant digits, not two decimal places. `compareTo()` compares numerical value, whereas `equals()` also compares scale. See [Java BigDecimal API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html).

## 9. Allocating remainders without creating extra tax

Suppose policy rounds by group, yet the system needs per-line tax amounts. With three `0.05` lines, 10% tax rate, booking unit `0.01`, and `HALF_UP`:

```text
Raw tax per line = 0.005 = 0.5 minor unit
Group tax = round(1.5 minor units) = 2 minor units
```

You cannot assign 1 minor unit to all three lines because the sum would become 3. A pre-selected allocation rule is needed. One illustrative option for non-negative groups is largest remainder allocation:

1. Express each line's raw tax in minor units as an exact fraction `p_i / Q`.
2. Compute floor `a_i = floor(p_i / Q)` and remainder `rem_i = p_i mod Q`.
3. Compute total group tax `T` by rounding `sum(p_i) / Q` per policy.
4. Compute remaining minor units to allocate `R = T - sum(a_i)`.
5. Add 1 to the `R` lines with the largest remainders; on ties, break ties by immutable server-managed line ID order.

In the example:

| Line | Raw tax in minor units | Integer part | Tie-break order | Allocated tax |
| --- | --- | --- | --- | --- |
| L1 | 0.5 | 0 | 1 | 1 minor unit |
| L2 | 0.5 | 0 | 2 | 1 minor unit |
| L3 | 0.5 | 0 | 3 | 0 minor units |
| Total | 1.5 | 0 | — | 2 minor units |

This rule is applied **after** selecting group scope and must never be used to turn a per-line policy into a per-group policy. It must also be permitted by the product's tax policy.

With integers, compute quotients and remainders directly; there is no need to round remainders as `double`. Numerators can be large, requiring bounded value domains or arbitrary-precision integers.

Tie-breaking IDs must be stable. Reordering arrays from the client must not shift remainders to a different line. Never allocate remainders to tax-exempt lines or different tax codes merely because a line appeared last. If all remainders are zero, `R` must equal zero.

The algorithm above is for non-negative amounts and a quantum of one minor unit. Credit notes, mixed positive/negative groups, or other rounding steps require dedicated rules; do not mechanically apply the positive group's `floor`.

### Remainders are not arbitrary adjustments

There is no API allowing clients to send `roundingAdjustment = -0.01` to obtain a lower total. Any adjustment must be server-calculated from policy, traceable to source, and clearly recorded.

If the ledger requires a rounding variance account, post only algorithmically permitted differences under matching currency and document. Never use this account to mask line sums failing to equal invoice totals or to force arbitrary bad data to balance.

## 10. Persisting tax snapshots and binding to approval

A tax calculation record must suffice to explain results without altering numbers on finalized documents:

```text
tax_document_id, tenant_id
order_id, order_version
currency, posting_scale, rounding_increment
price_snapshot_id
basis_inputs, allocated_discounts, taxable_fees
tax_context, tax_codes, rates
price_inclusion_mode, calculation_scope
policy_id, policy_version
raw_tax_components_or_exact_fractions
rounded_tax_by_group
allocated_tax_by_line
net_minor, tax_minor, payable_minor
calculation_fingerprint
status, created_at
```

You do not necessarily store non-terminating decimals in the database. You can persist exact inputs, fractions, and algorithm versions for reproducibility. Intermediate decimal values truncated solely for display must never become a source for monetary recalculation.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> TAX_QUOTED: Calculate from server data
    TAX_QUOTED --> APPROVED: Approve specific content
    TAX_QUOTED --> INVALIDATED: Content or context changed
    APPROVED --> INVALIDATED: Execution preconditions no longer hold
    APPROVED --> POSTED: Final checks and commit
    INVALIDATED --> DRAFT: Draft new content
    POSTED --> [*]
```

Approvals must bind to order version, currency, calculation base, tax, payable total, policy version, and relevant payor/payee entities. Changing shipping address, discount, tax code, or quantity can alter tax outcomes; never preserve `approved = true` for new contents.

Pinning a version does not mean an expired policy may be used in all circumstances. Rules must define when tax obligations arise and quote expiration windows. If execution requires a different policy or context, invalidate the old content and recreate approval per workflow. Never silently collect a new total under a grant that approved an old total.

Operations tools must also enforce proper permissions when editing tax codes or adjusting documents. Support staff must not directly change rounding modes on already-posted transactions. Adjustments must be separate operations with references and audit trails.

## 11. Transactions and idempotency protect finalized results

The pseudocode below illustrates finalizing a tax document tied to an internal payment. Decision-relevant data is assumed to reside in the same transactional database.

```text
finalizeTaxedPayment(actor, orderId, taxDocumentId, authorizationId, key):
    requireAuthenticated(actor)
    validateCommandShape()

    begin transaction
        command = canonicalCommandFromVerifiedContext(actor, IDs)
        idem = claimOrLoadIdempotency(actor, operation, key)
        requireSameFingerprintIfExisting(idem, command)

        order = lockOrderInVerifiedTenant(orderId)
        taxDoc = lockTaxDocument(taxDocumentId)
        requireActorMayAccessOrderAndTaxDocument(actor, order, taxDoc)

        if idem has a committed result:
            requireActorMayReadResult(actor, idem.result)
            commit and return existing result

        requireNoExistingPostingForThisBusinessOperation()
        grant = lockAuthorization(authorizationId)
        lockPermissionAndMoneyStateInStableOrder()

        requireCurrentObjectPermissions(actor)
        requireOrderAndTaxDocVersionsMatch(order, taxDoc)
        requireTaxDocApprovedAndExecutable(taxDoc)
        requireCurrentTaxContextAndPolicyPermitExecution(taxDoc)
        requireGrantMatchesExactAmountsAndCurrency(grant, taxDoc)
        requireAllocatedTaxSumsEqualGroupTotals(taxDoc)
        requirePayableEqualsApprovedComponents(taxDoc)

        debitAndCreditWithMoneyGuards(taxDoc.payable)
        appendBalancedLedgerForNetTaxAndFees(taxDoc)
        consumeAuthorizationOnce(grant)
        markTaxDocumentAndOrderPosted()
        appendOutboxEventWithTaxSnapshotReference()
        saveIdempotencyResult(idem)
    commit
    return committed result
```

Fingerprints or immutable content bindings must cover document versions and significant monetary data. Same key with a changed order, policy version, tax document, or amount must not become a new transaction. Idempotency scope relies on tenant, verified actor, operation, and key; never include client-sent rounding modes in the scope to evade change detection.

Enforce a unique constraint per document-finalization business operation, not solely per key. For example, a single-payment product can use `(tenant, payment_intent_id)` to prevent a new key from creating a second posting. For multiple captures, uniquely identify each capture and enforce total caps separately.

Lost responses after commit must be handled by returning the persisted result, not by recalculating tax under current policy. Before returning an old result, still check access permissions; knowing a key does not grant permission to read someone else's invoice.

If external tax services are used, fetch results bound to snapshots/versions before entering long lock scopes. At commit, verify the result still matches the executed content. Never hold a database transaction across a slow external call assuming the result stays valid, and never assume local rollback can undo an already-succeeded external charge.

## 12. Tax refunds must rely on recorded figures

Consider a line with quantity 3, unit price `0.05`, tax rate 10%, and per-line policy:

```text
Line base = 0.15
Original tax = round(0.15 × 10%) = 0.02
```

If each single-unit return recalculates `round(0.05 × 10%) = 0.01`, three returns will refund `0.03` in tax—more than the `0.02` recorded. Retries are not the only cause: three separate commands can all be valid in quantity yet wrong in total tax.

In this example's document-referenced return flow, choose one of the following designs per authorized policy.

### 12.1. Persist original allocations for refundable parts

Allocate the `0.02` tax as `[0.01, 0.01, 0.00]` across three identifiable units or parts. When refunding a part, use the exact tax attached to that part; never let clients cherry-pick high-tax parts and collect repeatedly.

Each part may be refunded only once; persist references to original parts and unique constraints for each refund. Unit splitting must fit the merchandise model: do not fabricate three discrete units if the product is sold by continuous weight/volume.

### 12.2. Cumulative refund target calculation

If parts are not pre-allocated individually, a design can calculate against the cumulative refunded base:

```text
B = original refundable base
T = original refundable tax
S = total base approved for refund, with 0 <= S <= B

target_refunded_tax(S) = round(T × S / B)
new_tax_refund = target_refunded_tax(S_new) - refunded_tax_already_committed
```

`B` must be positive; the `B = 0` case requires a dedicated rule. Use exact arithmetic and the same policy throughout. When `S` equals `B`, the target equals `T`, so full refund returns the exact permitted tax without creating extra tax.

Cumulative designs may allocate different tax amounts per installment depending on return order. This must be specified. If amounts are pre-approved, reserve the allocation or revalidate approval contents at execution; never silently change an approved command's amount because another refund committed in the meantime.

### 12.3. Protecting totals under concurrent requests

In a simple model, a refund balance row enforces constraints:

```text
0 <= refunded_base_minor <= original_refundable_base_minor
0 <= refunded_tax_minor <= original_refundable_tax_minor
```

Parameterized guard example, where original values already incorporate any valid adjustments:

```sql
UPDATE tax_refund_balance
SET refunded_base_minor = refunded_base_minor + :refund_base_minor,
    refunded_tax_minor = refunded_tax_minor + :refund_tax_minor
WHERE tenant_id = :verified_tenant_id
  AND tax_document_id = :original_tax_document_id
  AND line_id = :original_line_id
  AND currency = :original_currency
  AND :refund_base_minor > 0
  AND :refund_tax_minor >= 0
  AND :refund_base_minor <= original_refundable_base_minor - refunded_base_minor
  AND :refund_tax_minor <= original_refundable_tax_minor - refunded_tax_minor
RETURNING refunded_base_minor, refunded_tax_minor;
```

Schemas must protect non-negativity and upper bounds; calculations must also stay within integer range. Amounts in the statement are server-computed from allocations, not arbitrary client data. Exactly one row must be returned before proceeding with the refund.

Total guards do not replace per-part checks: an attacker can still target double-refunding one part while total balance remains. Verify original part identity, refund permissions, state, and business rules as well.

Updating refund balances, ledger entries, refunded part status, idempotency, and outbox must share one transaction in a single-database model. For provider refunds, maintain processing state and stable identifiers to reconcile unknown outcomes rather than sending a new refund command after a timeout.

The rules in this section describe refunds against original obligations. If tax must be corrected due to reclassification or new events, issue a valid adjustment document with separate lineage; never alter original figures or exceed refund limits by sending negative amounts through sales APIs.

## 13. Abuse paths to block

| Action | Design flaw | Safeguard |
| --- | --- | --- |
| Send `taxAmount = 0` | Trusting client tax values | Server calculates or looks up authoritative result |
| Send `roundingMode = DOWN` | Letting client pick policy | Server determines policy/version |
| Split one line into multiple parts to alter outcome | Calculation scope depends on request shape | Define and normalize calculation units per business rules |
| Reorder lines to capture remainders | Tie-breaking by client order | Stable IDs, persist allocations |
| Use one address when calculating tax, then change after approval | Tax context not bound to version | Invalidate prior quotes/approvals |
| Repeat small partial refunds | Recalculating tax each time | Original allocation or cumulative target and remaining bounds |
| Send concurrent refunds | Total check outside protected region | Lock or conditional update in transaction |
| Reuse key with different policy | Idempotency not bound to content | Fingerprint/version and content conflict check |
| Ask to ignore "just one cent" difference | Unfounded tolerance | Exact total match or authorized server adjustment |
| Use operations privileges to edit posted tax | Internal path bypasses workflow | Least privilege, adjustment documents, auditing |

Never accept a condition like `abs(clientTotal - serverTotal) <= 0.01` as a general safeguard. Discrepancies can come from wrong scope, wrong currency, or data tampering, and can be repeated many times. When two systems have legitimately different rules, specify a reconciliation/adjustment mechanism rather than trusting client-declared amounts.

Payment callbacks with valid signatures must still match payment reference, merchant, currency, receivable amount, and appropriate state. Tax or total discrepancies must route to reconciliation; never mark an order fully paid just because the difference looks small. Money collected externally must also retain evidence and be handled rather than erased from history because internal validation rejected order completion.

## 14. Test specification for logic attack scenarios

The following cases should be built during implementation; this is not a test execution report. Verify amounts, state, allocations, ledger, and retry behavior.

| Test case | Input/Action | Expected result |
| --- | --- | --- |
| Per-line | Two 0.05 base lines, 10%, HALF_UP | Total tax 0.02 if policy is LINE |
| Per-group | Same data, TAX_GROUP policy | Total tax 0.01 and allocations sum to 0.01 |
| Per-unit vs. per-line | Quantity 2, unit price 0.05, 10% | Exactly 0.02 or 0.01 per scope, never mixed |
| Tie boundaries | 0.005 and 0.015, scale 2 | HALF_UP gives 0.01/0.02; HALF_EVEN gives 0.00/0.02 |
| Both sides of tie | 0.0049 and 0.0051, scale 2 | Results land on opposite sides of the boundary |
| Negative numbers | -0.005 in credit-note policy | Matches specified negative mode, not implicit positive rules |
| Double rounding | 0.0149 | Direct scale-2 result is 0.01, not 0.02 from extra step |
| Inclusive pricing | Gross 100.00, single 10% tax | Tax 9.09, net 90.91, total remains 100.00 |
| Remainder allocation | Three 0.05 lines, group calculation | Total tax 0.02; stable allocation, not 0.03 |
| Reorder request | Same line IDs, permuted array order | Recipient of remainder does not change |
| Incompatible groups | Different currency, tax code, or inclusion mode | Never wrongly merged in scope |
| Post-approval edit | Change quantity, address, or tax exemption | Old content cannot be used to collect new amount |
| Client alters policy | Send different mode, tax amount, or adjustment | Does not alter authoritative rules |
| Large value domain | Base/rate out of range, result overflows long | Controlled rejection, no overflow or partial booking |
| Retry after commit | Lost response then resend same command | Same original result, no recalculation under new version |
| Old key, new content | Change tax document/version | Conflict and no new posting |
| Split refunds | Original tax 0.02, return 3 parts | Total refunded tax does not exceed 0.02 in document-referenced flow |
| Concurrent refunds | Two requests with different keys race for remainder | Only valid total commits |
| Mid-transaction failure | Error after balance update, before ledger | Full rollback of local effects |
| Cross-privilege/tenant | Use another person's document to refund | No disclosure or modification outside authority |

Properties to maintain:

```text
sum(allocated_line_tax_minor) = rounded_group_tax_minor
sum(group_tax_minor) = document_tax_minor, per currency
posted_payable_minor = sum of policy-specified components
same input snapshot + same policy version -> same result
full refund of eligible parts -> refunds exact originally permitted tax
no refund or retry causes totals to exceed business limits
each ledger transaction balances per currency
```

Order-permutation invariance applies only if order has no business meaning and identities remain identical. Split/merge invariance applies only within the scope policy treats as the same taxable object. Do not write tests demanding every transformation preserve totals when the algorithm permits distinct outcomes.

Race tests require two independent commands, distinct keys, and explicit concurrency coordination. Resending a single key primarily tests idempotency and does not prove refund limits hold across multiple operations.

## 15. Calculation trail and design review approach

A tax decision must connect evidence:

```text
actor/workload + tenant
  -> order ID/version + price snapshot
  -> tax context + policy ID/version
  -> base, raw tax, and group outcomes
  -> line allocations and payable total
  -> approval/payment intent
  -> posting + ledger transaction
  -> refund/credit-note references if any
```

Internal logs can use codes such as `TAX_POLICY_MISMATCH`, `TAX_CONTEXT_CHANGED`, `ALLOCATION_SUM_MISMATCH`, `REFUND_TAX_LIMIT_EXCEEDED`, or `PAYABLE_MISMATCH`. Every amount needs explicit currency/units. Never log tokens, callback secrets, or sensitive customer data unnecessary for investigation.

Monitor unusual frequencies of line splitting, repeated post-quote context changes, repeated tiny refunds, and total rounding adjustments by merchant/actor. Many small individual items can produce significant cumulative variance. Such signals should be reconciled against policy and history; do not assume every rounding variance is fraud.

When reviewing a design, identify:

1. Authoritative sources for taxable bases, tax rates, tax codes, and exemptions.
2. Scope, mode, quantum, and rounding order at each boundary.
3. Sum-preserving allocation method and stability when requests are reordered.
4. Which content version is approved, collected, and booked.
5. How retries, policy changes, and partial refunds use original data.
6. Transaction safeguards preventing over-totals or partial updates.

Safe tax rounding requires a rule explainable from input to document. When calculation scope, remainder allocation, and refund limits are consistently enforced at commit time, small discrepancies cannot turn into paths to fabricate money or alter approved obligations.

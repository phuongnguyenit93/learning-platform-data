# Currency conversion audit

## 1. Objectives of conversion auditing

In the **Currency Handling** chapter, currency conversion auditing is the ability to explain and verify a conversion transaction from initial intent through recorded effects. Storing only the two numbers "debited" and "credited" is not enough to prove whether the system used the right quote, fees, beneficiary, and rounding rules.

A conversion record must be able to answer:

- Who was authorized to debit the source account and credit the destination account?
- Which quote and terms did the user accept?
- What was the exchange rate direction, and did it apply before or after fees?
- Which calculation rules produced the final amount?
- Was the transaction executed once, pending, or of unknown outcome?
- Do the ledger, provider, and reporting data describe the exact same effect?

This is a business logic security control. It helps detect rate tampering, currency code swapping, quote reuse, skipped approvals, or multiple effects from a single request. Audit records do not replace those checks; they must be produced by the exact flow that enforces them.

## 2. Distinguishing currency types and rates

### 2.1. Do not use one `currency` field for every meaning

A single transaction may concurrently involve:

| Concept | Meaning |
| --- | --- |
| Source currency | Currency debited from the source account |
| Target currency | Currency credited to the receiving account |
| Fee currency | Currency used to collect each fee |
| Provider settlement currency | Currency actually settled on the external rail |
| Reporting currency | Currency used for aggregation or reporting valuation |

Never substitute a reporting rate for the rate committed to the customer. Likewise, the provider's actual settlement amount is not necessarily equal to an internal pre-completion estimate.

In real integrations, Stripe distinguishes presentment and settlement currencies and has amount representation rules and exceptions per operation type. That demonstrates a single currency code does not fully describe an adapter contract. See [Stripe: Supported currencies](https://docs.stripe.com/currencies).

### 2.2. Specify exchange rate direction

Instead of storing only `rate = 0.923456`, define:

```text
base_currency = USD
quote_currency = EUR
rate = 0.923456 EUR per 1 USD
converting USD to EUR: target_exact = source_basis × rate
```

If the quote runs in the reverse direction, the formula may be division. Never infer direction from field-name character order, and never take the reciprocal of a rounded rate and treat it as an equivalent quote.

Distinguish market reference rates, customer-accepted rates, and provider execution rates. Differences among them may contain spread or reflect different timestamps. When multiple rates exist, each value must carry its own purpose and provenance.

## 3. A fully reconstructible example

All figures below are illustrative data, not current market rates:

```text
Source currency:                  USD
Target currency:                  EUR
Total source debit:               100.00 USD
Fixed fee deducted at source:       1.25 USD
Conversion basis:                  98.75 USD
Customer rate:                     0.923456 EUR / USD
Exact result:                      91.19128 EUR
Booking rule:                      scale 2, HALF_EVEN
Target credit:                     91.19 EUR
rounding_delta = booked - exact = -0.00128 EUR
```

Here, the fee is deducted **before** conversion and in USD. If the fee is charged on top of 100.00 USD or deducted on the EUR side, the formula and funds to check will differ. The record must store that policy rather than merely storing a unitless `fee = 1.25`.

The `rounding_delta` quantity may have higher precision than the ledger booking unit. It is calculation evidence; never create an extra ledger entry at a precision the account does not support. If the system tracks sub-unit remainders in a sub-ledger, a separate model and allocation rule are needed.

### 3.1. Pre-fee and post-fee amounts must reconcile

Under the illustrative model:

```text
source_gross = source_fee + source_basis
100.00 USD   = 1.25 USD   + 98.75 USD

target_exact   = source_basis × customer_rate
target_booked  = round(target_exact, target_policy)
rounding_delta = target_booked - target_exact
```

Spread already baked into the customer rate must not be added again as a second fee. If spread revenue must be broken out for reporting, define a separate analytical rule without altering the accepted obligation.

### 3.2. Balance separately per currency

One way to illustrate internal movements:

| Scope | Account | Movement |
| --- | --- | --- |
| USD | Customer source wallet | -100.00 USD |
| USD | USD liquidity account | +98.75 USD |
| USD | USD fee account | +1.25 USD |
| EUR | EUR liquidity account | -91.19 EUR |
| EUR | Customer destination wallet | +91.19 EUR |

Plus/minus signs illustrate the example's movements and do not define Debit/Credit rules for all account types. USD lines balance separately and EUR lines balance separately. Never sum `100 USD` and `91.19 EUR` arithmetically and conclude the journal is short by 8.81.

TigerBeetle presents a structurally similar pattern: currency exchange is modeled as atomically linked transfers between pairs of accounts in the same currency ledger. See [TigerBeetle: Currency Exchange](https://docs.tigerbeetle.com/coding/recipes/currency-exchange/).

## 4. Minimum audit record data

### 4.1. Identifiers and authorization context

Record `conversion_id`, `execution_id`, tenant, initiator, executing service, source/destination accounts, and business-object references such as orders. If delegated authority applies, record the principal and the scope authorizing the operation.

Identifiers in the record must come from server-authenticated data. A client-sent `userId` field is not proof that the user actually initiated or was authorized to execute the transaction.

### 4.2. Quote and rule snapshots

| Group | Data to retain |
| --- | --- |
| Quote | Quote ID, revision, rate provider, creation time, expiry, usage conditions |
| Currencies and units | Source/target currency codes, scales, adapter unit conventions, currency config version |
| Exchange rate | Accepted exact decimal value, base/quote, direction, purpose |
| Fees | Fee type, value, currency code, bearer, pre-/post-conversion or additive |
| Calculation | Conversion basis, unquantized result, booked amount, rounding delta |
| Policy | Formula version, rounding mode, quantum, rounding point, and aggregation scope |
| Acceptance | Accepted contents or snapshot, revision, timestamp, and confirmation mechanism |

"Exact decimal value" here means the value chosen as the contract input, not a claim that market rates possess infinite precision. If the input was already quantized by a provider, store that exact value and precision.

When division yields a non-terminating decimal, also store intermediate precision policy and algorithm version. Never label a result truncated at an arbitrary precision as an exact mathematical result.

### 4.3. Effects and states

Keep links to the journal, entries, debit/credit amounts, funds-check results, idempotency scope, outbox events, and provider references. Separate business occurrence time, system booking time, and external confirmation time.

States such as `QUOTE_ACCEPTED`, `RESERVED`, `SUBMITTED`, `CONFIRMED`, `FAILED_FINAL`, and `UNKNOWN` carry distinct meanings. Exact names depend on the application, yet never collapse all of them into `success = true` the moment a network call is sent.

## 5. Binding audit records to authoritative quotes

### 5.1. Clients submit intent, not rate decisions

An API may receive:

```json
{
  "quoteId": "quote-7e2c",
  "sourceWalletId": "wallet-usd-1",
  "destinationWalletId": "wallet-eur-1",
  "expectedQuoteRevision": 4
}
```

The server looks up the quote and verifies permissions on all involved objects. Never let the client silently override `rate`, `fee`, `sourceScale`, `roundingMode`, or `targetAmount` when executing an accepted quote.

If the design uses self-contained signed quotes, the server must still verify the signature, bound objects, operation type, expiry, audience, and reuse rules. A valid signature does not prove the destination account belongs to the caller or that the quote has not exceeded its allowed use count.

### 5.2. Protecting expiry and usage count

This lesson assumes one quote is used for one conversion. Check validity and claim quote usage within the same decision boundary using locks or conditional status updates paired with appropriate unique constraints.

```text
ISSUED -> CONSUMED: accepted for execution exactly once
ISSUED -> EXPIRED: overdue before acceptance
```

Replaying an already-accepted transaction must look up the existing execution. Never mechanically reject because the quote has since expired and then create a new execution under another quote. Conversely, a new request must not use an expired quote simply because it was previously viewed in the UI.

A service may permit multiple uses of a quote, yet usage count, limits, and subjects must be explicitly defined. Never infer reusability from the fact that the quote row has not been deleted.

### 5.3. Policy version is part of the evidence

The record must identify the exact rate version, fee formula, currency metadata, and algorithm applied. Historical reconstruction must never read "current configuration" and treat it as an old transaction's configuration.

If policy changes before execution, the system must decide whether the old quote remains honored or requires re-confirmation. Never silently alter fees or target amounts while recording that the user accepted the old version.

## 6. Reproducible calculation in Java

The example below reconstructs the data from Section 3 using a trusted snapshot. It omits authorization, quote validation, and transaction management:

```java
long grossMinor = 10_000L;
long feeMinor = 125L;
int sourceScale = 2;
int targetScale = 2;

long basisMinor = Math.subtractExact(grossMinor, feeMinor);
if (grossMinor <= 0 || feeMinor < 0 || basisMinor <= 0) {
    throw new IllegalArgumentException("Invalid conversion basis");
}

BigDecimal basis = BigDecimal.valueOf(basisMinor, sourceScale);
BigDecimal rate = new BigDecimal("0.923456");
BigDecimal exact = basis.multiply(rate);
BigDecimal booked = exact.setScale(targetScale, RoundingMode.HALF_EVEN);
long targetMinor = booked.movePointRight(targetScale).longValueExact();
BigDecimal roundingDelta = booked.subtract(exact);
```

Decimal APIs, scale control, and checked integer conversions are documented in [Java SE 21: BigDecimal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html). The snippet uses a decimal string for the rate and never goes through `double`.

In production, bound amount ranges, rate string length, precision/scale, and outputs. Do not let arbitrary exponents or lengths trigger unbounded compute costs. If the rounded amount becomes 0 or falls outside adapter bounds, handle per policy rather than recording a meaningless conversion.

When exchanging data with clients that use floating-point numbers, large minor units and decimals can be represented as canonical strings. What matters is specifying types, units, and parsing rules in the contract rather than passing large integers through numeric types that drop digits.

### Illustrative calculation snapshot

```json
{
  "schemaVersion": 1,
  "conversionId": "conv-82a1",
  "quoteId": "quote-7e2c",
  "quoteRevision": 4,
  "source": {"currency": "USD", "scale": 2, "grossMinor": "10000"},
  "fee": {"currency": "USD", "minor": "125", "position": "BEFORE_CONVERSION"},
  "sourceBasisMinor": "9875",
  "rate": {
    "baseCurrency": "USD",
    "quoteCurrency": "EUR",
    "value": "0.923456"
  },
  "target": {"currency": "EUR", "scale": 2, "bookedMinor": "9119"},
  "calculation": {
    "unroundedTarget": "91.19128",
    "roundingMode": "HALF_EVEN",
    "roundingDelta": "-0.00128",
    "roundingDeltaConvention": "BOOKED_MINUS_UNROUNDED"
  },
  "pricingPolicyVersion": "fx-pricing-v3",
  "currencyMetadataVersion": "money-units-v2",
  "calculationVersion": "fx-engine-v5"
}
```

This is only the arithmetic snapshot. A complete audit record still needs identities, acceptance, timestamps, permissions, states, and the execution links noted earlier. Having all fields in JSON does not by itself prove those fields came from the right source.

## 7. Writing monetary effects and evidence in the same consistency boundary

### 7.1. Fully internal conversions

The illustrative flow below assumes wallets and liquidity accounts reside in the same database:

```text
authenticate actor
normalize intent and verify access to source/destination

BEGIN
  claim idempotency scope with a unique constraint
  compare the normalized request fingerprint
  if an execution already exists for this intent:
      verify access and return its recorded result

  lock quote and verify revision, binding, expiry and usage policy
  lock affected accounts in a stable order
  verify account currencies, states, authority and available funds
  compute from the immutable quote/policy snapshot
  verify target liquidity and all business limits

  create execution and consume quote once
  write balanced entries separately for each currency
  update balance projections consistently
  persist mandatory conversion audit facts and calculation snapshot
  record the result and business/audit events in an outbox
COMMIT
return committed result
```

Merely annotating `@Transactional` does not prevent two requests from consuming the same quote or spending the same balance. You need locks, conditional updates, or concurrency controls tailored to each invariant, plus unique constraints on execution.

Events forwarded to an audit warehouse may arrive late or be delivered multiple times. Outboxes protect forwarding intent after commit; consumers must still deduplicate by stable event ID. Mandatory records explaining monetary effects must persist atomically with the commit rather than relying on a `logger.info()` call that can be disabled or dropped.

If mandatory snapshots fail to persist inside the transaction, never commit the money transfer alone hoping to reconstruct it later from current rates. Conversely, failure of an optional telemetry metric should not be conflated with missing mandatory financial evidence. Separate these two data classes clearly in design.

### 7.2. Conversions involving external providers

A local transaction cannot roll back money already converted externally. Persist an execution and a stable provider operation key before dispatching, then record each observed outcome:

```mermaid
flowchart LR
    Q[Accepted quote snapshot] --> E[Execution and source fund hold]
    E --> O[Outbox dispatches command]
    O --> P[Provider processes]
    P --> I[Authenticated callback or lookup]
    I --> J[Finalize effects and journal per outcome]
    J --> R[Reconciliation and reporting]
    P --> U[Unknown outcome]
    U --> I
```

Records must distinguish sent requests, received responses, confirmed data, and unknown outcomes. A timeout does not prove the provider failed to convert funds. Never create a new operation or release holds solely because an HTTP client timed out.

If an external quote expires while waiting on a worker, handle per that quote's contract. Never automatically resubmit at a new rate and overwrite the accepted snapshot. Record the expiry response, execution state, and decision to cancel or request confirmation of a new quote.

## 8. Three reconciliation layers to keep separate

### 8.1. Reconstructing calculation decisions

Use historical snapshots to recompute:

1. Source amount and fee components in exact currency codes.
2. Multiplication/division basis in the exact rate direction.
3. Intermediate precision and defined quantization points.
4. Final target amount, rounding delta, and related bounds.
5. Exact match between recomputed results and actually booked amounts.

Never call live rate APIs during replay. Independent verification tools or reference datasets can reduce the risk of repeating bugs in the original engine. However, arithmetic reproducibility alone does not prove the initial quote was authoritative; check quote provenance and acceptance too.

### 8.2. Reconciling ledger and balances

Per currency, reconcile total debits, credits, fees, holds, and liquidity accounts. Every finalized execution must match exact effects—no missing journals, duplicate journals, or updated projections lacking postings.

In Section 3's example, you must be able to explain the 100.00 USD source debit, the 1.25 USD fee, and the 98.75 USD conversion basis. On the EUR side, explain which liquidity source supplied the 91.19 credit. A single `convertedAmount = 91.19` column on a business table does not replace that evidence.

### 8.3. Reconciling external execution and settlement

Match internal executions against provider operation IDs, reports, or statements: status, source/target amounts, fees, timestamps, and rate types. Initial estimated rates, customer rates, and actual business costs may differ per product model; store each value, purpose, and variance instead of rewriting history to make them match.

Never apply a blanket "ignore discrepancies under 1%" rule across all entities. Tolerances need units, discrepancy types, reasons, responsible parties, and handling procedures. When recomputing exact decimal multiplication under the same policy, exact matching to the quantized result can usually be required; partner-side differences must be categorized separately.

Small discrepancies biased consistently in one direction can indicate wrong rounding rules or large-scale abuse. Track counts, aggregate values, and directional distribution, not only the single largest per-transaction variance.

## 9. Protecting record integrity and access

### 9.1. Separate financial facts from operational logs

Financial records store facts needed to reconstruct transactions. Operational logs serve error diagnostics, latency tracking, and system observability. Security logs record parameter tampering, permission failures, state-bypass attempts, and anomalous behavior. All three can link via correlation IDs, yet should not rely on each other as complete substitutes.

OWASP advises logging sufficient context on time, location, subject, and action while restricting direct logging of secrets and sensitive data. Applied to currency conversion, select fields intentionally rather than dumping full requests/responses by default. See [OWASP: Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

### 9.2. Disallow post-execution tampering with evidence

Locked facts such as quote snapshots, booked amounts, and journal links must be protected against arbitrary updates or deletes. Newly observed states can be appended as supplemental events, with current projections updated in a controlled manner.

Restrict write privileges of applications and admin tools; monitor rate-configuration changes, record read/export access, and adjustment activity. Append-only storage, tamper-evident mechanisms, or integrity digests can be used where architecturally appropriate.

Content hashes detect tampering only when reference digests or trust anchors are protected. If an attacker can alter both the record and the hash in the same place, that hash does not prove record integrity. Signatures also require key management, signing context, and proper verification rules.

If canonicalizing for hashing or signing, define field ordering, decimal representation, units, timezone, and schema version. For instance, `1.0` and `1.00` are numerically equal yet differ as strings; never let services produce different fingerprints for the same intent.

### 9.3. Data confidentiality and log injection

Permission to view a transaction does not always include permission to view full commercial quotes, evidence, or reconciliation reports. Enforce permissions by tenant, object, and usage purpose. Replay lookups must also check current permissions before returning data.

Never log access tokens, signing secrets, or full payment method details. For external beneficiary names, error codes, or notes, bound length and use structured logging so newline characters cannot forge fake log entries. Retention periods and exports must follow product needs and applicable obligations rather than defaulting to one number for every system.

## 10. Adjustments and refunds must not rewrite rate history

If a locked conversion was wrong, create an adjustment operation with a new identifier linked to the original execution and journal. Record the reason, approver, policy, supplemental postings, and execution outcome. Never edit the old transaction's `rate` to make reports look cleaner.

Distinguish among:

- Reversing the original effects in the exact booked amounts, if policy allows.
- Executing a new reverse conversion under a new quote.
- Refunding under the order's refund contract, which may or may not include fees and FX differences.

These three approaches can produce different results. Never take the old target amount multiplied by a new rate and call it "restoring original state" without an explicit business decision.

Adjustment chains must stay linked to the original to track total refunded amounts, pending amounts, and operation authority. Record goodwill credits or FX variances under their corresponding operation types rather than hiding them inside rounding deltas.

## 11. Testing logic abuse scenarios

### 11.1. Inputs, quotes, and permissions

| Scenario | Outcome to verify |
| --- | --- |
| Client changes target currency code while keeping quote ID | Blocked for violating quote binding |
| Altering rate, fee, mode, or scale in payload | Does not overwrite server snapshot; handles invalid parameters per contract |
| Using another person's or tenant's quote | Rejected without leaking unauthorized data |
| Selecting an out-of-scope destination account | Rejected despite valid quote and amount |
| Quote expired before new acceptance | No new execution created with that quote |
| Reversed rate direction or gross/net confusion | Re-computation and verification catch discrepancy |
| Submitting amount or rate outside supported bounds | Rejected prior to monetary effect without unbounded compute cost |

### 11.2. Versioning and arithmetic

Use fixed datasets covering source fees, target fees, additive fees, and currencies with different units. Run only models the product actually supports; never invent combinations outside the contract.

Keep a locked transaction, change current configuration, and replay. Historical outputs must remain unchanged and cite the old version accurately. Test values near rounding midpoints, multi-digit rates, and divisions with non-terminating decimals. For this lesson's example, replay must recover exactly `91.19 EUR` and a `-0.00128 EUR` delta from the snapshot.

### 11.3. Concurrency, duplicates, and mid-flight failures

- Two concurrent commands using the same single-use quote: at most one execution is accepted per policy.
- Same key and same intent: locates existing execution; does not debit/credit again.
- Same key with different account or revision: conflict; does not rebind key to a different intent.
- New key reusing an already-consumed quote: produces no second effect.
- Inject failure when persisting mandatory snapshot after posting entries in transaction: all local effects roll back.
- Lost response after commit: replay retrieves the existing result.
- Duplicate outbox or callback delivery: creates no duplicate journal or completion record.
- Provider processed yet client timed out: stays in unknown state and queries with the same identifier.
- Callback with invalid signature, wrong currency code, or wrong amount: does not finalize success merely because an event arrived.

Contention tests must use independent connections and transactions against the target database. Inspect post-commit state across wallets, journals, executions, quotes, and audit records—not merely HTTP status codes.

### 11.4. Automatically verifiable invariants

```text
Every finalized execution has a snapshot sufficient to reconstruct the decision.
Booked amounts match results computed from the snapshot and historical policy.
Ledger entries balance per currency.
One single-use intent/quote never produces two finalized effects.
No committed monetary transaction lacks mandatory audit facts.
Every adjustment preserves a traceability link to the original transaction.
Unknown outcomes never automatically flip to definite failure.
```

## 12. An audit-reading workflow during investigation

When a customer asks why 100.00 USD yielded only 91.19 EUR, follow this sequence:

1. Identify the conversion, authorized principal, and accepted quote.
2. Check whether 100.00 was the gross debit or the conversion basis.
3. Verify the 1.25 USD fee was deducted prior to conversion, leaving 98.75 USD.
4. Read the rate `0.923456 EUR/USD` and the rule version applied.
5. Recompute `91.19128` and quantize to `91.19` per the snapshot.
6. Reconcile the USD leg, EUR leg, and provider status.
7. If a discrepancy exists, classify it as fee, spread, rounding, execution error, or missing data; initiate a justified adjustment if needed.

Being able to answer this chain of questions from persisted facts—rather than guessing from today's configuration—is the hallmark of an audit trail fulfilling its business logic security purpose.

# Price calculation audit: verifying the pricing calculation process

## 1. What questions must a price calculation audit answer?

In the **Pricing Rules** chapter, *price calculation audit* is the ability to explain, reconstruct, and verify how the system moved from input data to an amount that was quoted, approved, or actually collected.

Merely storing `total = 54.83` does not indicate whether that price is right. A pricing record must answer:

- From which source and effective version was each product price fetched?
- Who qualified for promotions, and on which line items?
- In what order were fees and taxes calculated?
- Where was rounding performed, using what mode and unit?
- Were there any manual adjustments or special approvals?
- Which quote was accepted and tied to which payment collection?
- Under retries or concurrency, were any extra monetary obligations created?

In business logic security, a wrong total can stem from tampering with prices in a request, using unauthorized coupons, changing quantities after approval, applying stale invalid rules, or charging multiple times. Audits must distinguish those root causes rather than merely logging "checkout succeeded".

Auditing does not create authorization and does not by itself prove calculations are right. A record stating "discount allowed" is merely an assertion without evidence of data, rules, and authorization decisions. Auditing must be combined with business invariants, object-level authorization, state machines, transactions, idempotency, and abuse testing.

This lesson uses the hypothetical currency **U**, accounting unit **0.01 U**, and illustrative pricing rules. Fee rates, tax rates, and promotional terms do not represent legal requirements or policies of any real system.

## 2. Distinguishing diagnostic logs, pricing evidence, and monetary transactions

### 2.1. Three data layers with different purposes

| Layer | Examples | Purpose |
|---|---|---|
| Diagnostic logs | Processing latency, service call errors, request IDs | Troubleshoot operational issues |
| Pricing evidence | Input snapshots, rule versions, step-by-step calculations, totals | Explain prices and reconstruct outcomes |
| Monetary transactions | Charge instructions, ledger entries, provider transactions, refunds | Prove actual financial impact |

Logs may be sampled, rotated, or lost when processes stop. Therefore, ordinary logs should never be the sole store of evidence for an accepted price.

Conversely, a pricing calculation record does not prove money was collected. It must link to actual state and transactions, distinguishing viewed quotes, accepted quotes, authorized amounts, captured amounts, and refunded amounts per product model.

### 2.2. Distinguishing calculation runs from accepted snapshots

A **calculation run** is a single execution of the pricing algorithm. There may be many runs as users edit carts, enter coupons, or request re-quotes.

An **accepted pricing snapshot** is the immutable price content that a business decision accepted for use. That snapshot must be bound to the order version, an authorized confirming identity, and corresponding monetary instructions.

A failed or rejected calculation run must never be presented as an approved price. An accepted snapshot must also never be mutated in place to reflect a new calculation.

Example:

~~~text
Order O1, version 4:
  Run R10 → quote Q10: 54.83 U.

User changes quantity, order becomes version 5:
  Run R11 → quote Q11: 72.10 U.
~~~

The payment instruction for version 5 must not use Q10 merely because it is cheaper. If the product allows honoring old prices under certain conditions, that must be expressed through explicit policies and valid relationships.

### 2.3. Correlation is not authorization

`requestId`, `traceId`, and `correlationId` connect operational events. They do not prove the actor is permitted to view an order or use a quote.

Knowing an audit ID does not grant permission to read all calculation details. Unguessable identifiers also do not replace tenant, object-relationship, and action-permission checks.

## 3. Data needed so calculations can be reconstructed

### 3.1. Inputs must have clear provenance

| Input | Authoritative decision source | Evidence to retain |
|---|---|---|
| Unit price | Catalog or offer verified by server | Price ID, version, amount, and currency |
| Quantity | Validated command within order context | Order version and accepted quantity |
| Coupon conditions | Promotion service or rules | Coupon reference, rule version, eligibility outcome |
| Customer tier | Verified profile or entitlements | Reference or minimal snapshot of entitlement |
| Shipping fee | Shipping policy or accepted quote | Method, zone, or required rating inputs |
| Illustrative tax rate | Server-selected tax policy | Applicable group, version, and tax basis |
| Exchange rate (if any) | Permitted rate source and snapshot | Currency pair direction, data time, and validity |
| Manual adjustments | Separately authorized workflow | Actor, reason, approval, and delta amount |

The client may propose SKU, quantity, coupon code, or shipping address. Those proposals do not by themselves establish prices, discount rights, or accepted fees.

Never use `clientUnitPrice`, `isVip`, or `discountApproved` sent by the request as authoritative facts. If stored for abuse analysis, label them clearly as client-proposed values, separate from server-verified data.

### 3.2. Code versions alone may be insufficient

A label like `pricing-v3` cannot reconstruct a price if configuration data under that same name changed.

Depending on design, retain references or snapshots for:

~~~text
pricingAlgorithmVersion
ruleSetVersion
catalogPriceVersion
promotionVersion
feePolicyVersion
taxPolicyVersion
roundingPolicyVersion
allocationPolicyVersion
featureConfigurationVersion
externalQuoteReference
~~~

If rules depend on time, region, segment, or product experiments, store the required decision context. During replay, never read the customer's current tier and treat it as representing the earlier checkout time.

Also define the timestamp at which rules take effect: quote issuance, acceptance, or another step. A timestamp without clear business meaning is insufficient.

### 3.3. Snapshots must be sufficient yet bounded

Storing only an ID pointing to a mutable record destroys reconstructability. Use immutable records, version-historied data, or accompanying minimal snapshots.

It is unnecessary to copy the entire customer profile. If pricing only needs delivery zone and entitlement group, store those facts or suitable references along with verification evidence. Avoid placing full addresses, access tokens, or sensitive payment data into traces just to "have complete info".

A hash of data does not replace the data or version store needed for replay. A hash only compares against known content; it cannot recover lost content.

## 4. Complete example: from list price to payable total

### 4.1. Illustrative policy

Suppose conditions are determined by the backend:

~~~text
Line A: 2 units, price 19.95 U per unit, eligible for discount.
Line B: 1 unit, price 10.00 U, not in promotional group.

Promotion: 10% off total of eligible lines.
Illustrative tax: 8% on post-discount merchandise total.
Shipping fee: 5.00 U, excluded from tax base in this example.
Service fee: 0.25 U, excluded from tax base in this example.

Discounts and taxes round HALF_UP to 0.01 U.
~~~

This is a simple tax group with no subsidies or currency conversion. Products with different rules must store their exact order and basis.

### 4.2. Pricing trace with business semantics

| Step | Calculation | Pre-rounding value | Used result |
|---|---|---:|---:|
| Line A price | `19.95 × 2` | `39.90` | `39.90` |
| Line B price | `10.00 × 1` | `10.00` | `10.00` |
| Gross | `39.90 + 10.00` | `49.90` | `49.90` |
| Promo basis | Only line A eligible | `39.90` | `39.90` |
| Discount | `39.90 × 0.10` | `3.990` | `3.99` |
| Merchandise net | `49.90 - 3.99` | `45.91` | `45.91` |
| Tax | `45.91 × 0.08` | `3.6728` | `3.67` |
| Shipping | Confirmed fee rate | `5.00` | `5.00` |
| Service fee | Fixed fee policy | `0.25` | `0.25` |
| Payable | `45.91 + 3.67 + 5.00 + 0.25` | `54.83` | `54.83` |

Audits must also record why B received no discount, such as decision code `PRODUCT_NOT_IN_PROMOTION_SCOPE` tied to the promotion version. Recording only total discount `3.99` makes it hard to detect cases where the backend selected the wrong set of lines.

At the tax step:

~~~text
rawTax = 3.6728 U
settledTax = 3.67 U
roundingDelta = -0.0028 U
roundingPoint = GROUP_TAX_TOTAL
~~~

`roundingDelta` is explanatory data for the calculation and can be smaller than the accounting unit. Do not automatically post it as a standalone monetary entry.

### 4.3. Retaining allocations for refunds and reconciliation

In the example, the entire discount belongs to A. If total tax `3.67` is allocated by net using the largest-remainder method:

| Line | Gross | Discount | Net | Allocated tax |
|---|---:|---:|---:|---:|
| A | `39.90` | `3.99` | `35.91` | `2.87` |
| B | `10.00` | `0.00` | `10.00` | `0.80` |
| Total | `49.90` | `3.99` | `45.91` | `3.67` |

Shipping and service fees have separate refund policies. Never assume that refunding line A automatically refunds all order-level fees.

Pricing records must retain allocation rules and results when those determine refund entitlements. Recalculating with current catalog prices or current configurations can alter the original transaction's entitlements.


## 5. Designing structured audit records

### 5.1. Use meaningful fields instead of a plain log string

A calculation record might have the simplified structure below:

~~~json
{
  "schemaVersion": "1",
  "eventType": "PRICE_CALCULATION_COMPLETED",
  "calculationRunId": "calc-101",
  "pricingSnapshotId": "price-snapshot-101",
  "inputSnapshotId": "pricing-facts-101",
  "tenantId": "tenant-1",
  "orderId": "order-1",
  "orderVersion": 4,
  "actorId": "actor-1",
  "currency": "U",
  "ruleSetVersion": "pricing-rules-v7",
  "phase": "CALCULATED",
  "steps": [
    {
      "sequence": 70,
      "stepId": "GROUP_TAX",
      "ruleId": "TAX_AFTER_ORDER_DISCOUNT",
      "ruleVersion": "tax-rule-v3",
      "inputs": {
        "taxBase": "45.91",
        "taxRate": "0.08"
      },
      "rawResult": "3.6728",
      "settledResult": "3.67",
      "quantum": "0.01",
      "roundingMode": "HALF_UP",
      "roundingPoint": "GROUP_TAX_TOTAL"
    }
  ],
  "totals": {
    "gross": "49.90",
    "discount": "3.99",
    "net": "45.91",
    "tax": "3.67",
    "shipping": "5.00",
    "serviceFee": "0.25",
    "payable": "54.83"
  }
}
~~~

The `steps` array in the example shows only the tax step. A real record must store the steps and decisions needed to explain the full total, or reference corresponding immutable data.

Amounts use decimal strings to avoid passing through binary floating-point representation unintentionally. Integer minor units can be used for settled money, while intermediate calculation data still needs sufficient precision.

`phase = CALCULATED` indicates this is a calculation result, not proof that a quote was accepted or money collected. Record new events or linked records at acceptance and collection. Never mutate old calculation events to turn history into a different state.

### 5.2. Record both applied and non-applied decisions

For promotions, a useful trace might record:

~~~text
ruleId: PROMO_10_PERCENT_ELIGIBLE_PRODUCTS
ruleVersion: promo-v12
eligibleLineIds: [A]
excludedLines:
  B → PRODUCT_NOT_IN_PROMOTION_SCOPE
eligibleBase: 39.90 U
rawDiscount: 3.990 U
settledDiscount: 3.99 U
eligibilityEvidenceReference: entitlement-check-51
~~~

Entitlement grounds must originate from the server or verified sources. Saving `eligible=true` sent by the client does not create valid evidence.

Reason codes should be stable and structured. Freeform strings like "discounted because valid" are hard to query, hard to test, and easily obscure real conditions.

Never log verbatim unbounded client values. Such data can be oversized, contain control characters, or mislead readers into mistaking client-written content for server decisions.

### 5.3. Maintain referential relationships

Important links typically include:

~~~text
calculationRunId → inputSnapshotId + ruleSetVersion
pricingSnapshotId → calculationRunId + immutable output
acceptanceId → pricingSnapshotId + actor + authority + approval
paymentIntentId → acceptanceId + expectedAmount + currency
providerTransactionId → paymentIntentId
ledgerTransactionId → paymentIntentId or corresponding monetary transaction
refundId → original transaction + original allocation or refund entitlement
~~~

Not every system needs these exact tables. What must hold are tight enough relationships so one order's audit can never be mispaired with another order's money.

If data spans services, protect uniqueness and detect missing links. A `correlationId` propagated through logs does not replace constrained business relationships.

## 6. Java illustration: computing one step and returning evidence

The snippet below shows how a tax step returns both the amount and explanatory data. It uses a power-of-ten quantum model; currency U in the example applies a scale of two.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Map;

record TrustedTaxFacts(
        String inputSnapshotId,
        String currency,
        BigDecimal taxableBase,
        BigDecimal taxRate) {}

record TaxRuleSpec(
        String ruleId,
        String version,
        int scale,
        RoundingMode roundingMode) {}

record CalculationStep(
        String stepId,
        String ruleId,
        String ruleVersion,
        String inputSnapshotId,
        Map<String, String> inputs,
        String rawResult,
        String settledResult,
        String quantum,
        String roundingMode,
        String roundingPoint) {}

record TaxComputation(
        BigDecimal amount,
        CalculationStep evidence) {}

TaxComputation calculateTax(
        TrustedTaxFacts facts,
        TaxRuleSpec rule) {

    // Facts and rule have already been resolved, validated, and bounded server-side.
    BigDecimal rawTax = facts.taxableBase().multiply(facts.taxRate());

    BigDecimal settledTax = rawTax.setScale(
            rule.scale(), rule.roundingMode());

    CalculationStep evidence = new CalculationStep(
            "GROUP_TAX",
            rule.ruleId(),
            rule.version(),
            facts.inputSnapshotId(),
            Map.of(
                    "currency", facts.currency(),
                    "taxBase", facts.taxableBase().toPlainString(),
                    "taxRate", facts.taxRate().toPlainString()),
            rawTax.toPlainString(),
            settledTax.toPlainString(),
            BigDecimal.ONE.movePointLeft(rule.scale()).toPlainString(),
            rule.roundingMode().name(),
            "GROUP_TAX_TOTAL");

    return new TaxComputation(settledTax, evidence);
}
~~~

Key takeaways:

- Audit data is taken from the exact inputs and results actually used in the calculation step.
- Pre-rounding and post-rounding values are distinguished.
- Rule version and input snapshot are explicitly linked.
- Money is not converted through `double` for logging.
- Evidence is structured data, not merely a concatenated string message.

This is a component sketch, omitting authentication, null checks, bounds validation, persistence, or transactions. The name `TrustedTaxFacts` only describes the contract; it does not turn a client-constructed object into trusted data. The calling layer must actually resolve facts from authoritative sources.

If the quantum is `0.05`, `setScale` in the example is insufficient. The engine must apply the appropriate quantum rule and record that exact rule in the evidence.

An engine that computes wrongly while accurately logging how it computed wrongly still produces a consistent trace. Thus, instrumentation does not replace independent verification of formulas, eligibility conditions, and input sources.

## 7. Persisting evidence alongside the business decision

### 7.1. Invariants at price acceptance

Conditions can be established as:

~~~text
Accepted price references an immutable snapshot.
Snapshot matches tenant, order, version, and currency.
Actor is authorized to confirm and has corresponding monetary authority.
Approval matches the exact content being accepted.
Conditions still requiring checks at acceptance are protected consistently.
Monetary instructions use exact amount and currency of the accepted snapshot.
Retries do not create an out-of-scope acceptance or collection.
Core evidence is durably persisted together with the decision.
~~~

A usage-limited coupon cannot merely be checked when creating a quote and then redeemed casually later. If policy requires reserving uses or budget, that reservation and consumption state must participate in proper concurrency control.

Similarly, checking spending authority before a transaction may be insufficient if permission is revoked while the request waits. Permission-change and command-acceptance flows must both obey defined validity rules.

### 7.2. Reference local sequence

~~~text
BEGIN
  Claim idempotency key within the proper scope.
  If command already completed, verify read access and return old result.

  Lock order, quote, and required permission data in a consistent order.
  Verify tenant, order version, status, validity, and permissions.
  Verify or consume required approvals, promo uses, and limits.

  Persist acceptance decision referencing the immutable pricing snapshot.
  Create payment intent with expectedAmount, currency, and snapshot reference.
  Write core audit evidence of the decision.
  Transition order state per the state machine.
  Write outbox if external steps are needed.
  Save idempotency result.
COMMIT
~~~

This example creates a payment intent; it does not yet assert that external funds have been collected. If the flow only moves internal funds within the same database, corresponding balance and ledger updates can participate in the same local transaction.

Never place HTTP calls to a gateway inside the transaction function and assume external side effects can roll back with the database.

### 7.3. If the audit system fails

Separate the following:

- **Core evidence:** data needed to prove the price and monetary decision. In this lesson's model, do not accept new decisions if this part cannot be durably persisted.
- **Exports to search systems or dashboards:** can be dispatched asynchronously via outbox, with retries and reconciliation.
- **Diagnostic telemetry:** for operations, which may have separate load-shedding mechanisms.

If writing core evidence fails before commit, the transaction must leave no partial monetary decision.

If committed yet the audit search system has not received the event, retry exporting data. Never recreate a payment intent or charge extra money to "recover audits".

Outboxes ensure durable persistence of event-emission intent. Consumers still need deduplication by event or business ID and detection of missing records. Search index state should never serve as an authoritative pricing decision source.

## 8. Replay, policy verification, and financial reconciliation are three distinct checks

### 8.1. Historical replay

Replay takes the input snapshot and historical rule versions to recalculate the result. The goal is to answer: "given the recorded facts, does the engine reproduce the same output?"

A reference flow:

~~~text
Read snapshot and verify required relationships and integrity.
Load the exact algorithm version and configuration.
Use recorded effective time, exchange rates, and entitlements.
Run the pure calculation engine.
Compare every component, total, and allocation.
Save verification result under a new identifier.
~~~

Replay must not trigger captures, coupon redemptions, or real refunds. It also must not depend on current time, current catalog prices, or current experiment configurations.

If old code versions are unavailable, keeping just a version name is insufficient for replay. An artifact-retention policy or reconstruction capability matching the product's historical needs is required.

### 8.2. Verifying decision validity

Replaying to the same `54.83` does not prove the price was valid if inputs used the wrong price or discounted an ineligible user.

Additional checks required:

- The price reference actually belonged to the right product and effective time.
- Coupons were permitted on those lines and for that subject.
- Customer facts originated from verified sources.
- Approvals or overrides had valid authority and matching content.
- Concurrency, budget, or usage-count conditions were protected at acceptance.

A boolean `eligible=true` cannot replace evidence of source and decision. For conditions depending on entitlement usage history, related events or transaction records may be needed for verification.

### 8.3. Reconciling actual monetary amounts

Reconciliation links:

~~~text
Accepted pricing snapshot
    → expected payment intent
    → actual authorize/capture or fund transfer
    → ledger
    → related refunds and adjustments
~~~

In the example's full-collection model, expected gross charge is `54.83 U`. A validly signed callback reporting a lower amount must not automatically transition the order to fully paid.

Compare matching quantities. Provider net payout after fees may differ from gross collected; that is not automatically a pricing calculation error. Gross charge, provider fees, net settlement, and each party's entitlement must be named and reconciled under separate models.

With multiple captures or multiple currencies, verify by collection schedule and matching currency. Never add different currency units directly to claim full payment.

When discrepancies are found, record a finding or a referenced adjustment operation. Never edit the original snapshot to match the collected amount and erase signs of the error.


## 9. Manual adjustments and rule changes must also be audited

### 9.1. Do not audit checkout alone

A calculation can follow configuration accurately while the configuration itself was altered without authority. Therefore, track the provenance of rules as well:

~~~text
Who created or edited the price list.
Who changed promotion conditions.
Effective time and scope.
Before and after versions.
Reason and approval if required by workflow.
Published rule artifact or content.
~~~

Price-editing, rule-publishing, approval, and fund-collection permissions must not be inferred from a client-passed `role=ADMIN` string.

If the product requires separating creator and approver, the backend must verify both identities and bind approval to the exact content, version, scope, and effective window.

### 9.2. Overrides must be named operations

Do not use endpoints like "set total to any number" without explaining which component changed.

In the section 4 example, there could be a shipping-waiver operation:

~~~text
Old snapshot:
  shipping = 5.00 U
  payable = 54.83 U

Permitted override: WAIVE_SHIPPING.
New snapshot:
  shipping = 0.00 U
  payable = 49.83 U
~~~

Because shipping is excluded from the illustrative model's tax base, tax remains `3.67 U`. Products that tax shipping fees must calculate and record evidence under different rules.

An override record needs:

~~~text
overrideId
originalPricingSnapshotId
replacementPricingSnapshotId
operationType
requestedBy
approvedBy if required
reasonCode
authorityReference
changedComponents
beforeAmount
afterAmount
effectiveAt
~~~

Never overwrite the old snapshot. If the order is already paid, waiving a fee may require a separate refund or financial adjustment; creating a new snapshot alone does not return money.

Retrying the waiver operation must reference the same override or valid intent. Never apply "subtract another 5" each time a request arrives.

### 9.3. New policies do not rewrite history

A new price can apply to new quotes. Already-accepted transactions must follow historical commitments and corresponding change workflows.

Never reuse an old version name while swapping its internal contents. Versions must identify immutable content or reliable history distinguishing publications.

If an old rule is found to be wrong, record a finding, impacted scope, and authorized corrective operations. Preserve links to original evidence so both the initial decision and remediation can be explained.

## 10. Protecting audit evidence

### 10.1. Append-only requires access control

Audit records can be designed as append-only events or records. Corrections are expressed via referenced superseding or correcting events, never deleting old values.

However, naming a table `audit_log` does not make it immutable. Control:

- Which identities may write each event type.
- Whether accepted data can be updated or deleted.
- Who may read, export, or replay data per tenant.
- Which administrative operations also require separate trails.
- How backups, long-term retention, and integrity checks are performed.

Audit read permissions may be broader than regular buyer permissions, yet must still be explicitly granted. A customer-support page should not merely filter in the UI while sending every tenant's audits to the browser.

### 10.2. Hashes detect changes under specific conditions

A digest helps compare a snapshot against known content. When used, specify a canonical representation:

~~~text
Schema version.
Field names and order per rules.
Monetary and currency representations.
Meaningful calculation step order.
Rules for absent fields and null fields.
Scope of data covered by the digest.
~~~

If `"1.0"` and `"1.00"` are considered equal values, apply corresponding normalization rules before hashing. If array ordering expresses rule application order, never sort arbitrarily and destroy that meaning.

A hash stored right next to data does not prevent someone with write access from editing both. MACs, signatures, or privilege-separated storage can strengthen tamper detection and attribution, depending on threat model and key management.

A hash chain also needs a trust anchor or suitable verification mechanism; do not assume it proves on its own that history was never rewritten.

More importantly, integrity does not prove correctness. A signed record can still contain the wrong price if the engine or approval workflow was flawed.

### 10.3. Minimize sensitive data and bound audit inputs

Do not log tokens, secret keys, or unnecessary sensitive payment data into calculation traces.

Identifying info and pricing conditions can also be sensitive. Separate calculation fields from identifying data, enforce access controls, and apply appropriate masking when displaying or exporting.

Hashing personal data does not automatically make it anonymous. Storage and usage permissions must still be designed for the underlying data.

Bound size, depth, and format of audit fields. Use structured data and clearly distinguish client-proposed fields from server-made decisions. This helps prevent log injection or readers mistaking client-submitted content for system-confirmed events.

## 11. Testing based on logic abuse scenarios

The cases below check both evidence and monetary effects. Do not merely assert that "a log line exists".

| Scenario | Result to prove |
|---|---|
| Calculate illustrative order from section 4 | Gross `49.90`, discount `3.99`, net `45.91`, tax `3.67`, payable `54.83`; provenance and versions traceable |
| Client alters A's unit price to a lower value | Backend uses authoritative price; audit distinguishes client proposal if stored |
| Client sends `isVip=true` or unauthorized coupon | Grants no discount entitlement; retains basis from verified sources |
| Line B mistakenly included in discount-eligible set | Tests catch wrong discount or scope decision |
| Moving rounding from group total to per-line | Test data near half-quantum detects difference and trace logs exact point |
| Changing quantity after quote approval | Does not pay new version using old approval outside policy |
| Actor fetches another user's or tenant's snapshot | Rejected; neither reads details nor creates unauthorized monetary commands |
| Two requests using the same quote charge only once | Single monetary effect; audit references same intent or outcome per policy |
| Same idempotency key with different quote | Conflict; accepted content unchanged |
| Timeout after commit followed by retry | Returns old result; no extra calculation or charge |
| Core evidence write fails before commit | Leaves no partial monetary decision or entitlement consumption |
| Audit search system temporarily down | Core evidence remains durable; outbox can be re-sent without extra charge |
| Export event delivered twice | Consumer does not create two distinct business records for the same event |
| Current catalog price changes post-transaction | Historical replay still uses exact stored prices and configuration |
| Historical rule version missing | Reports inability to verify fully; never substitutes current rule |
| Input snapshot modified | Designed verification mechanism catches discrepancy per its trust anchor |
| User with order-view permission only calls override | Rejected; neither alters price nor waives fees |
| Authorized `5.00` shipping-waiver override | New snapshot is `49.83`; old snapshot and reason still exist |
| Retries same shipping-waiver override | Does not subtract another `5.00` |
| Source-valid callback with wrong amount or currency | Not confirmed as fully paid; creates status or finding to handle |
| Provider net settlement differs from gross charge | Reconciles fee components accurately without comparing mismatched quantities |
| Partial refund after pricing policy changes | Uses original entitlements and allocations per historical policy |
| Replay a transaction | Never triggers charge, refund, redemption, or real monetary effects |
| Client injects fake event string into reason field | Does not cause readers or systems to treat it as a server decision |
| Audit reader lacks tenant permission | Cannot access or export using guessable IDs |

For calculation cases, expected values should be derived independently from policy and small verifiable datasets. Never generate expected values by calling the exact engine under test.

For concurrency cases, control when transactions meet using barriers or appropriate mechanisms. After both finish, re-read the accepted snapshot, monetary instructions, used budget, and ledger. Two responses showing the same amount do not prove only one charge occurred.

For fault injection, distinguish pre-commit and post-commit failures. Rejection evidence may exist, yet monetary data and entitlements must not remain in an inconsistent state outside the defined state machine.

## 12. Operating and using audit results

### 12.1. Monitoring evidence quality

Useful signals include:

~~~text
Monetary decision lacks a valid pricing snapshot.
Snapshot lacks required rule version or input reference.
Totals diverge from components.
Allocation sum diverges from finalized total.
Replay fails to reproduce the result.
Monetary instruction or ledger mismatches accepted price.
Override lacks required permission or approval per policy.
Audit outbox delayed or missing links.
Cross-tenant audit access errors.
~~~

Aggregate metrics can surface trends, yet evidence for accepted monetary decisions should never be sampled out solely to save telemetry volume.

Evidence retention, rule versions, and replay capability must match the product's refund, dispute, and audit needs. Never purge input data while still claiming full transaction reconstructability.

### 12.2. Preserving causal relationships rather than ordering by timestamp alone

Clocks across services can drift and events can arrive out of order. Use object versions, sequences within appropriate scopes, and referential links to establish which event depended on which.

An evidence chain can look like:

~~~mermaid
flowchart LR
    F[Trusted input snapshot] --> C[Calculation run]
    R[Rule versions] --> C
    C --> Q[Immutable pricing snapshot]
    Q --> A[Acceptance decision]
    A --> P[Payment intent]
    P --> T[Monetary transactions and ledger]
    T --> U[Refund or adjustment]
    Q --> U
~~~

Arrows represent business relationships, not merely log lines happening to share a request ID.

### 12.3. Using findings to fix rules and tests

When a discrepancy is discovered:

1. Determine whether the error lies in calculation, input facts, application permissions, or monetary reconciliation.
2. Preserve original snapshots and evidence to explain historical decisions.
3. Record a finding referencing affected transactions.
4. Execute adjustments via authorized, deduplicated operations if needed.
5. Add a regression scenario using synthetic data containing no real customer info.

A useful audit report can clearly state: **which price was computed, using which facts and rules, who was authorized to accept it, how much was actually collected, and what failed to match**. When answers have durable relationships, the system can detect price tampering, promotion abuse, approval bypasses, and duplicate execution without guessing from a bare total or scattered log lines.

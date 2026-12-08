# Chargeback amount reconciliation

A dispute record showing 1,000,000 VND does not automatically mean the merchant account was just debited 1,000,000 VND. Part of it may have been refunded, funds may be on hold, fees may be booked in a separate transaction, or part of the funds may have been recovered after the dispute concluded.

In the **Chargeback Rules** chapter, chargeback amount reconciliation is the process of linking dispute records to the original transaction, actual financial movements, and expected rules. The logic-security goal is to prevent duplicate notifications, out-of-order statuses, wrong account scopes, or flawed netting calculations from causing unexplained financial loss or invalid refund authority.

## 1. Objectives and scope

After this lesson, you should be able to:

- Distinguish disputed amount from debited principal, holds, and fees.
- Link chargeback movements to the exact payment/capture, account, tenant, and currency.
- Reconcile refunds and chargebacks without dropping real cash flows or deducting the same effect twice.
- Design idempotent processing, transactions, and data versioning for webhooks, reports, and reconciliation jobs.
- Test duplicate, missing, late, out-of-order, or misattributed data scenarios.

This lesson uses server-normalized financial movements. VND amount examples assume a zero-decimal configuration. Status names, hold mechanisms, fees, and recovery booking depend on the integration contract; the examples are not universal rules across all providers.

The formulas represent an in-application reconciliation model and do not replace an organization's accounting policies or dispute terms.

## 2. Three perspectives that must not be merged into one

### 2.1. Dispute case

A case record may contain:

- The disputed payment or capture.
- The amount and currency the customer is disputing.
- Reason, stage, status, and handling milestones.
- Documents or evidence to provide.

This is the view of the dispute claim and workflow progress. The amount on the case may change across stages or data updates; it is not by itself a new money movement.

### 2.2. Financial movements

A provider may record separately:

- Principal debit caused by the chargeback.
- Credit to recover or adjust principal.
- Chargeback fee.
- Fee refund, if applicable.
- Balance holds or releases belonging to the integration's reserve mechanism.

Reconciling actual funds must rely on movements with explicit identifiers and semantics. Never treat every case status change as a money debit.

### 2.3. Balances and payouts

A provider balance or payout also includes captures, refunds, processing fees, transfers, reserves, and other adjustments. A total payout lower than revenue does not prove the difference is a chargeback.

Compare within the exact same account, balance type, currency, and data cutoff. An available-balance report cannot be compared directly against a table holding pending items without explaining transitions between buckets.

| Data | Question answered | Do not infer directly |
| --- | --- | --- |
| Disputed amount | How much is the customer or case disputing? | That exact amount was already deducted |
| Principal debit | How much principal has been debited? | That fees or holds are included |
| Principal recovery | How much principal has been credited back? | That all fees were also returned |
| Hold/reserve | Which portion of funds has restricted use? | That an independent extra loss occurred |
| Fee debit/credit | How much fee was actually charged or refunded? | That it equals the disputed amount |
| Case status | What stage is the workflow in? | That all corresponding financial movements are posted |

## 3. Running example: refund, chargeback, and fee

Suppose the original transaction captured 1,000,000 VND and already refunded 200,000 VND. Later, a dispute record appears displaying an amount of 1,000,000 VND.

In this example, authoritative integration data confirms:

| Movement | Amount | Impact |
| --- | ---: | --- |
| Original capture | 1,000,000 VND | Credit under the example's cash-flow model |
| Executed refund | 200,000 VND | Separate debit |
| Chargeback principal debit | 800,000 VND | Principal debit after integration accounted for refund |
| Chargeback fee | 50,000 VND | Separate fee debit |
| Principal recovery after favorable outcome | 800,000 VND | Principal credit back |
| Fee recovery | 0 VND | Fee not refunded under example policy |

Net chargeback impact alone:

```text
principalNetDebit = 800,000 - 800,000 = 0 VND
feeNetDebit       = 50,000 - 0        = 50,000 VND
chargebackNetDebit                    = 50,000 VND
```

Considering only the listed movements and ignoring other fees or payouts:

```text
1,000,000 - 200,000 - 800,000 - 50,000 + 800,000
= 750,000 VND
```

Two common errors:

1. Using the 1,000,000 disputed amount instead of the actual 800,000 principal debit, creating an artificial 200,000 shortfall in reconciliation.
2. Automatically crediting back the 50,000 fee when the case is marked favorable, despite lacking evidence the fee was returned.

Another integration might debit 1,000,000 and then credit a 200,000 adjustment in a separate movement. In that case, preserve both real movements and link the adjustment rather than rewriting history into an 800,000 debit that erases the trail.

## 4. Trust boundaries and object linkage

### 4.1. Who decides which data?

| Data | Authoritative source |
| --- | --- |
| Tenant and operator permissions | Authentication context and application policy |
| Original payment/capture | Established internal payment binding |
| Provider account and environment | Integration config and transaction record |
| Dispute case | Verified provider notification or API |
| Recorded money movements | Authoritative financial transactions/reports per integration |
| Expected fees, fee refunds, and timing | Versioned policy config and source facts |
| Decisions to fix mismatches or issue extra refunds | Business command with proper authority and approval |

A UI request must never set `reconciled = true`, self-declare returned funds, or switch merchant accounts to make numbers match.

### 4.2. Reconciliation keys must carry sufficient scope

Conceptual linkage:

```text
provider + providerAccount + environment
    → payment/capture reference
    → dispute reference and relevant stage
    → financial posting reference
    → internal payment/capture
    → tenant, order, and related allocations
```

Never link data solely by amount and nearby dates. Two orders can easily pay 1,000,000 VND on the same day. Identical IDs across two accounts or environments also do not necessarily refer to the same object.

Tenant may not appear in provider records; it must be derived from server-side bindings. Arbitrary metadata previously supplied by a client does not become trustworthy proof merely because it echoes inside a signed webhook.

In multi-account platforms, distinguish the account where the movement occurred, the fee-bearing party, and the tenant allocated the cost. Never assume all fees on a platform account belong to a tenant whose order ID matches metadata.

### 4.3. Do not turn payload URLs into confirmation sources

Supplemental lookups must use endpoints, accounts, and credentials from trusted config. References used in lookups must be checked within the appropriate scope.

Never call an arbitrary URL inside an uploaded file or payload to "verify the amount." Never let users upload a CSV and treat every row as an authoritative financial movement.

## 5. Normalize movements before reconciling

### 5.1. Separate movement types and sign conventions

A normalized model can use types:

```text
PRINCIPAL_DEBIT
PRINCIPAL_RECOVERY
FEE_DEBIT
FEE_RECOVERY
HOLD_PLACED
HOLD_RELEASED
```

For the first four types, store non-negative amounts and use the movement type to indicate direction. Alternatively, the system can use signed numbers; what matters is consistency across adapters, data stores, and reconciliation formulas.

Never store a debit as negative and then subtract it again in calculations. Never fold fees into principal from one source while adding fees separately from another.

### 5.2. Holds differ from debits

A held amount may reduce available funds yet is not equivalent to a posted chargeback debit under the chosen financial model.

If a hold later converts into a debit, the system must model the corresponding release or bucket transition. Never sum the hold and the debit of the same transition as two independent losses.

If a provider represents holds via balance ledger transactions, normalize them by exact account/balance bucket and transition links. Excluding holds from the principal-impact formula does not mean ignoring hold effects on liquidity.

### 5.3. Cumulative snapshots differ from incremental postings

A webhook may report "total debited so far is 800,000." Two events containing this number are not two 800,000 debits.

If the source is a snapshot, update a versioned projection or derive deltas per the data contract. If the source is a posting, use stable posting identifiers. Never mix both models by summing every received amount.

### 5.4. Every movement must retain its source trail

A normalized record should retain:

```text
provider, provider_account_id, environment
source_financial_reference, source_component_reference
dispute_reference, payment_or_capture_reference
component_type, amount_minor, currency
posting_state, effective_at, observed_at
source_version or fields supporting change detection
```

If one source transaction splits into principal and fee, each normalized piece needs its component identifier and a sum check. Never book both the whole source transaction and each of its parts.

## 6. Reconciliation invariants and formulas

### 6.1. Conservation of confirmed movements

Within the same account, currency, and finalized posting set:

```text
principalNetDebit =
    sum(PRINCIPAL_DEBIT) - sum(PRINCIPAL_RECOVERY)

feeNetDebit =
    sum(FEE_DEBIT) - sum(FEE_RECOVERY)

chargebackNetDebit = principalNetDebit + feeNetDebit
```

Holds are tracked separately. Formulas never add across different currencies.

Net value in a period can be negative if that period contains only recoveries for a prior period's debits. Never clamp results to 0 to make reports look "valid"; preserve time boundaries and historical links.

### 6.2. A posting must never apply multiple times

```text
Same source movement and component identity
    → same authoritative normalized effect
```

Event ID alone is insufficient as a key because one posting may arrive via webhook, API, and reconciliation file. Conversely, two genuinely distinct posting IDs must not be merged merely because amounts match.

If the same finalized posting identity arrives with a different amount or currency, inspect per the source contract. Never silently upsert in a way that erases history. Sources permitting adjustments must be modeled using versions or linked adjustment postings.

### 6.3. Expected vs. actual

```text
difference(component, currency) =
    actualPosted(component, currency)
  - expectedPosted(component, currency)
```

Expectations must be grounded in status/stage, accounted refunds, fee policy, account data, and reconciliation cutoff. "Wanting a non-negative balance" is not grounds to alter actuals.

Compare gross components as well. Two duplicate debits and two duplicate recoveries of equal size yield a zero net difference yet remain discrepancies to catch.

### 6.4. Do not impose an invalid ceiling across all chargebacks

Principal plus fees can exceed the capture amount. FX conversion differences can also make settlement-currency figures differ from naive expectations.

Principal allocation or cap invariants must be defined accurately per model. Never use `chargebackTotal <= captured` as a reason to reject saving a real movement.

If actual data exceeds expectations, record it faithfully and open an exception. Enforcing invariants never means deleting evidence to force numbers to match.

## 7. Refunds and chargebacks: reconcile overlaps, don't subtract mechanically

### 7.1. The same item portion can appear in both workflows

A customer may receive a partial refund and still dispute the original transaction. The system needs to know:

- Which refunds actually succeeded.
- Which transaction value segment they relate to.
- Whether the provider already accounted for that refund in the principal debit.
- Whether a separate adjustment or recovery posting exists.

Never blindly compute:

```text
remaining = captured - refunded - disputedAmount
```

`disputedAmount` may be only a case value, not an actual debit. Conversely, if both refund and chargeback actually moved funds outward, never drop one merely because they "seem for the same purpose."

### 7.2. Separate cash reality from what needs correction

Suppose 200,000 VND was refunded, and later the account is still debited 1,000,000 VND for the chargeback. If both movements are real, the system must record both.

If policy and evidence show the refund should adjust the dispute, a 200,000 VND correction may be expected. Until that correction posts, it is a receivable to track, not returned money.

When the correction arrives, link it to the appropriate debit/case. Never edit the debit from 1,000,000 to 800,000 while also keeping the 200,000 correction, which would reduce the impact twice.

### 7.3. Refund eligibility must be re-checked

A new refund path may need blocking or review while a transaction is disputed, depending on policy. Never let a job see the customer hasn't received a "successful refund" yet and send extra money while a chargeback exists.

Local locks on the capture coordinate internal commands, yet cannot stop concurrent external financial events. Handle late outcomes and reconcile effects that actually occurred rather than promising local transactions eliminate all overlaps.

## 8. Dispute state machine and reconciliation state

### 8.1. Case outcomes are not posting evidence

Two state dimensions can be separated:

```text
Dispute workflow:
  open / in progress / outcome recorded / follow-up stage

Financial reconciliation:
  insufficient data / awaiting posting / matched / discrepancy
```

Specific names must reflect the integration. Never assume closed cases can never have follow-up stages or late movements.

| Observation | What must not happen automatically |
| --- | --- |
| Case opened | Recording a debit without corresponding financial evidence |
| Funds held | Adding as an independent principal debit |
| Favorable outcome | Auto-creating unoccurred recoveries or fee refunds |
| Unfavorable outcome | Deducting previously debited principal a second time |
| Case closed | Marking reconciliation done while postings are missing |
| Case changes stage | Creating money effects purely from stage state |

A status can change expectations: for example, after a favorable outcome, the system tracks an expected recovery per contract. It does not replace an actual posting.

### 8.2. Reconciliation state can reopen

```mermaid
stateDiagram-v2
    [*] --> COLLECTING
    COLLECTING --> WAITING_POSTING: Expectation exists but postings incomplete
    COLLECTING --> MATCHED: Data complete and aligned
    COLLECTING --> EXCEPTION: Discrepancy requires explanation
    WAITING_POSTING --> MATCHED: Expected postings received
    WAITING_POSTING --> EXCEPTION: No longer explainable per policy
    EXCEPTION --> MATCHED: Valid evidence or adjustment arrived
    MATCHED --> COLLECTING: New data or correction arrived
```

`MATCHED` means only that data matched within the scope, version, and cutoff of a given check. Never use that status to permanently ignore new webhooks.

History of prior reconciliation runs stays intact. New results reference new facts and policies rather than overwriting and erasing the basis of prior conclusions.

## 9. Safe ingestion and reconciliation pipeline

### 9.1. Conceptual processing steps

```text
1. Verify webhook, API, or imported report source.
2. Persist durable observation/inbox with account and environment context.
3. Normalize data type: snapshot, posting, hold, or case status.
4. Resolve payment/capture and dispute via authoritative bindings.
5. Determine canonical identity of the financial movement.
6. Inside a transaction:
   - verify existing records and payload compatibility;
   - write unapplied actual posting;
   - update versioned allocations/projections;
   - mark observation processed and write outbox if needed.
7. Create a reconciliation run with explicit scope and cutoff.
8. Compute expectations using facts under the same policy version.
9. Compare each component and currency; classify discrepancies.
10. Save outcomes, referenced facts, and required follow-up actions.
```

Never perform long network calls inside lock-holding transactions. After fetching external data, re-read appropriate internal objects under concurrency control before applying.

### 9.2. Merging sources without duplicating postings

The same balance transaction can appear in webhooks, APIs, and reports. Each source gets its own observation ID, yet must point to the same normalized posting once identified as the same effect.

If a webhook carries only case state without clear financial identifiers, store it as an observation for further lookup. Never rush to write a fake debit keyed on event ID and then import the real debit from a report.

Never use "same amount, same day" as an auto-merge algorithm. Cases lacking sufficient identifiers should be quarantined or matched by evidenced rules with auditability.

### 9.3. Deduplication constraints

Example index, assuming required identity components are non-null:

```sql
CREATE UNIQUE INDEX uq_chargeback_source_component
ON normalized_chargeback_postings (
    provider,
    provider_account_id,
    environment,
    source_financial_reference,
    source_component_reference
);
```

On conflict, the application must inspect the payload. Same posting and same data indicates a duplicate delivery. Different amount or currency must not simply be ignored via `ON CONFLICT DO NOTHING` and treated as matched.

If the source allows new versions to revise data, handle via source version/correction rules. For postings defined as immutable, payload changes are exceptions requiring investigation.

### 9.4. Allocating one movement across multiple objects

One posting may contain an aggregate value requiring allocation across multiple cases or orders. Then:

```text
Sum of allocated amounts <= posting amount

If marked fully allocated:
  sum of allocated amounts == posting amount
```

Transactions or conditional updates on the shared posting/allocation scope are needed so two workers cannot both spend the full amount.

Never assign the entire 800,000 VND posting to two cases and let each case report 800,000 fully reconciled. Allocations must carry identifiers and trails tracing back to the single source posting.

### 9.5. Matching amounts does not guarantee complete data

An import interrupted mid-pagination can accidentally net out to the expected total. Never mark completion based on totals alone.

A reconciliation run must track whether all pages or files were read, which accounts were covered, report version, pending/posted status, and data cutoff. If sources are incomplete, results must reflect that limitation.

## 10. Currencies, FX rates, and cutoffs

### 10.1. Reconcile per currency

A purchase may be in currency A while fees or settlement are in currency B. Disputed amounts in transaction currency must never be summed straight into debits in settlement currency.

Store at least the facts genuinely present in the data contract:

- Original amount and currency.
- Account-posted amount and currency.
- Conversion data or FX rate reference if provided.
- Role of each amount: claim, principal, fee, or settlement.
- Source movement timestamp and identifier.

If authoritative data lacks a bridge between two currencies, keep a needs-reconciliation state rather than grabbing today's FX rate to force a match.

### 10.2. Recoveries may differ in converted value from initial debits

Debits and recoveries occur at different times and may convert differently per the integration. A difference in settlement currency may be an FX conversion variance to explain, not automatically a chargeback fee or unpaid principal.

Never rewrite historical amounts with current FX rates. Never dump all FX variances into fees just to balance a table unless the source supports that interpretation.

### 10.3. Time has multiple meanings

Distinguish:

```text
when the business event occurred
when the posting took effect
when the provider recorded it
when the application observed it
cutoff of the reconciliation run
```

A recovery received today but effective in the prior period must follow period-accounting policy with an audit trail. Never treat webhook receipt time alone as financial effective time.

Never hardcode "won today means funds arrive within one day" unless specified by the integration. Within valid waiting windows, record a pending expectation; when unexplainable, open an exception per configured policy.

If rounding tolerance is allowed, define it by calculation type and currency unit. Never let users supply arbitrary tolerances or use wide percentages to hide an extra deduction.

## 11. Java example: aggregating normalized movements

The code below aggregates four recorded money components for a single currency. Inputs must be verified, classified, properly scoped postings; excluding holds, cumulative snapshots, or status-only events.

```java
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class ChargebackAmounts {
    public enum Component {
        PRINCIPAL_DEBIT, PRINCIPAL_RECOVERY,
        FEE_DEBIT, FEE_RECOVERY
    }

    public record Posting(
            String normalizedKey,
            String currency,
            Component component,
            long amountMinor) {

        public Posting {
            Objects.requireNonNull(normalizedKey);
            Objects.requireNonNull(currency);
            Objects.requireNonNull(component);
            if (normalizedKey.isBlank() || currency.isBlank()
                    || amountMinor <= 0) {
                throw new IllegalArgumentException("Invalid posting");
            }
        }
    }

    public record Totals(
            String currency,
            long principalDebits,
            long principalRecoveries,
            long feeDebits,
            long feeRecoveries) {

        public long principalNetDebit() {
            return Math.subtractExact(principalDebits, principalRecoveries);
        }

        public long feeNetDebit() {
            return Math.subtractExact(feeDebits, feeRecoveries);
        }

        public long totalNetDebit() {
            return Math.addExact(principalNetDebit(), feeNetDebit());
        }
    }

    public static Totals summarize(
            String currency, List<Posting> postings) {

        Objects.requireNonNull(currency);
        Objects.requireNonNull(postings);
        Set<String> seen = new HashSet<>();
        long principalDebits = 0;
        long principalRecoveries = 0;
        long feeDebits = 0;
        long feeRecoveries = 0;

        for (Posting posting : postings) {
            if (!currency.equals(posting.currency())) {
                throw new IllegalArgumentException("Currency mismatch");
            }
            if (!seen.add(posting.normalizedKey())) {
                throw new IllegalStateException("Duplicate posting input");
            }

            switch (posting.component()) {
                case PRINCIPAL_DEBIT ->
                    principalDebits = Math.addExact(
                            principalDebits, posting.amountMinor());
                case PRINCIPAL_RECOVERY ->
                    principalRecoveries = Math.addExact(
                            principalRecoveries, posting.amountMinor());
                case FEE_DEBIT ->
                    feeDebits = Math.addExact(
                            feeDebits, posting.amountMinor());
                case FEE_RECOVERY ->
                    feeRecoveries = Math.addExact(
                            feeRecoveries, posting.amountMinor());
            }
        }

        return new Totals(currency, principalDebits,
                principalRecoveries, feeDebits, feeRecoveries);
    }

    private ChargebackAmounts() {}
}
```

Limitations to understand:

- `normalizedKey` must encompass source scope and component, not just event ID or amount.
- The function throws on duplicate inputs; the ingestion pipeline must resolve duplicates and conflicting payloads earlier.
- Two postings with distinct identifiers are both summed, even with identical amounts. If one is anomalous, catch it via expectation reconciliation rather than deleting it.
- Gross principal and fees stay separate; do not output only the net sum.
- Net values can be negative in a recovery-only period. The code does not clamp to 0.
- `Math.*Exact` catches arithmetic overflow; business limits, data completeness, and access permissions still need separate checks.

This is pure aggregation, not a `MATCHED` conclusion. Concluding requires comparing against sourced expectations, checking cutoffs, allocations, and pending data.

## 12. Classify discrepancies before deciding fixes

A difference alone does not explain its cause. You can classify:

| Category | Example | Direction |
| --- | --- | --- |
| Insufficient data | Missing report page or unfetched postings | Complete data, keep incomplete status |
| Timing lag | Recovery expected but not yet posted | Track expectation and appropriate cutoff |
| Mislinkage | Valid debit linked to wrong capture/account | Fix allocation under control, keep source posting |
| Duplicate observation | Webhook and file describe same balance transaction | Link to one normalized posting |
| Financial duplicate | Two distinct unexpected debit IDs recorded | Keep both, investigate, and track correction |
| Unaccounted refund | Principal debit differs from expected due to overlapping refund | Cross-check links and provider facts |
| Fee policy mismatch | Fee refund expected but absent | Check policy version; never fabricate money |
| Currency or FX mismatch | Comparing original amount against settlement figure | Reconcile by currency and conversion facts |
| Conflicting source content | Same finalized posting changes amount | Quarantine, query, and determine correction/version |
| Missing authority or fake data | User enters recovery figure lacking source | Do not apply as actual; preserve audit trail |

### 12.1. Equal net totals can still be wrong

Suppose expected is:

```text
Principal debit:       800,000
Principal recovery:    800,000
Fee debit:              50,000
Fee recovery:                0
Net debit:              50,000 VND
```

While actual is:

```text
Principal debit:     1,600,000
Principal recovery:  1,600,000
Fee debit:              50,000
Fee recovery:                0
Net debit:              50,000 VND
```

Comparing net alone reports a match despite doubled gross movement. This could reflect duplicate imports or real movements needing explanation.

Compare each component, posting count/identity, and business links. Different posting counts are not automatically errors if valid parts exist; they are a signal to inspect alongside source data.

### 12.2. One payment may have multiple cases or stages

Never place `UNIQUE` on payment/capture ID alone to enforce "one chargeback only." The model may need multiple cases or stages for the same transaction per integration.

Case, cycle/stage, and financial posting links must be clear. A new stage status notification is not automatically a new debit, yet a genuine new posting must never be dropped just because the payment already had an older case.

### 12.3. Never edit actuals to match expectations

If actual debit is 900,000 VND while expected is 800,000 VND, never update actual down to 800,000 to close the exception.

Either expectation is wrong, allocation is wrong, or an external extra deduction occurred. Each cause has its own handling. Editing projections or expectations requires versioning and grounds; recording a financial correction requires matching evidence.

## 13. Authority to fix discrepancies and take follow-up action

### 13.1. View permission differs from adjustment permission

Separate permissions for:

- Viewing cases and data in authorized tenants.
- Importing or triggering fetches from configured sources.
- Proposing link or allocation fixes.
- Approving adjustments per policy.
- Executing financial commands or communicating with providers.
- Marking check outcomes with reason and evidence.

Someone allowed to read reports cannot automatically change amounts or merchant accounts. Someone handling disputes cannot automatically refund customers extra money.

All write paths—including admin UIs, batches, background jobs, and ops scripts—must preserve the same data-source boundaries and invariants.

### 13.2. Exception resolution commands must be specific

A command contract can accept:

```http
POST /reconciliation-exceptions/ex_701/resolutions
Content-Type: application/json

{
  "expectedExceptionVersion": 6,
  "resolutionType": "LINK_VERIFIED_POSTING",
  "postingId": "posting_901",
  "reason": "Added link from verified record"
}
```

The backend checks authorization, status, tenant, version, unallocated amount, and posting suitability. The client only proposes a resolution; it does not certify a posting as authoritative.

If accepting a discrepancy under policy without funds returning, the status must state it was an accepted or explained variance. Never label it "recovered" when no recovery occurred.

### 13.3. Reconciliation does not grant money-transfer authority

A 200,000 VND difference is not sufficient to auto-issue a 200,000 VND refund. The customer may already have received that portion via chargeback or an earlier refund.

If requesting an adjustment from the provider, create an operation with a stable identifier, execution authority, and anti-duplication. Retrying a reconciliation job must not send a new financial request on every run.

An outbox stores intent within the local transaction; consumers and receivers still must recognize the same operation. External data never becomes part of a local database transaction.

Likewise, `MATCHED` status does not auto-reopen canceled orders, re-ship items, or create new customer debt. Those decisions belong to separate business workflows.

## 14. Testing logic attack scenarios

Tests must inspect actual postings, allocations, expectations, reconciliation results, and follow-up actions.

| Scenario | Invariant to verify |
| --- | --- |
| Same chargeback webhook delivered twice | No two actual postings written for one effect |
| Webhook and report contain same balance transaction | Two observations link to one normalized posting |
| Two different posting IDs with same amount | Not auto-merged; both reconciled with evidence |
| Same finalized posting ID with different currency/amount | Not silently skipped or overwritten; triggers conflict handling |
| Client edits tenant, account, or payment reference | Data not bound to out-of-scope objects |
| TEST data injected into LIVE flow | Production obligations and reports untouched |
| User-supplied file claims a recovery | Does not become authoritative actual merely by valid format |
| Case-open event contains disputed amount | Not auto-treated as posted principal debit |
| Hold converts into debit | Same transition not counted twice |
| Case marked favorable without recovery yet | Pending expectation kept; no fake credit created |
| Unfavorable case after principal already debited | Not debited again solely from status |
| Provider already netted refund into debit | Refund not subtracted again from chargeback debit |
| Both refund and debit genuinely occurred | Both stored; neither deleted to force match |
| Late refund correction arrives | Correction linked and affected result reopened |
| Duplicate debit and recovery keep net matched | Gross and identity checks catch anomaly |
| Fee unrefunded despite principal returned | Fee recovery not auto-invented |
| Fee in settlement currency differs from principal | Two currencies not summed directly |
| Recovery FX conversion differs from debit | Historical data preserved; variance classified by source |
| Import stops mid-pagination while totals happen to match | Run not marked complete with insufficient coverage |
| Two workers import or allocate one posting concurrently | Single effect; total allocated does not exceed amount |
| Failure after writing posting before updating projection | Local transaction rolls back or idempotently recovers per model |
| Stale event arrives after MATCHED | Not ignored; new result versioned with proper facts |
| One payment has multiple valid cases or stages | Postings not dropped merely because payment had an old case |
| Job reruns on same exception | No duplicate adjustment or refund requests created |
| Read-only user tries closing exception by editing amount | Authorization enforced per command type and data |

To test concurrency, place synchronization points so two threads reach the posting write or allocation step together. Afterward, inspect committed data, not just HTTP codes or logs.

A full test sequence might be:

```text
capture
→ partial refund
→ dispute opened
→ hold
→ principal debit
→ report repeats that debit
→ favorable outcome
→ late recovery
→ fee remains
→ old webhook replayed
```

Results must account for each component and never collapse holds, disputed amounts, debits, and refunds into synonyms.

Arithmetic tests should include large values, potential overflows, negative net amounts in recovery-only periods, and rounding allocations. Never use floating-point "approximately equal" checks in place of defined currency-unit rules.

## 15. Case-level vs. account-level cross-checking

Per-case reconciliation may pass while account totals still drift due to unassigned postings. Conversely, matching account totals do not prove every case was allocated accurately: two cases could be swapped with identical amounts.

Two complementary checks are required:

1. By case/capture: components, overlapping refunds, expectations, and linkages.
2. By account/currency/balance bucket: all movements in the period plus unallocated items.

In a consistent balance ledger, the conceptual formula is:

```text
closingBalance =
    openingBalance + sum(allPostedSignedMovements)
```

Use the exact same account, currency, balance bucket, and cutoff. `allPostedSignedMovements` covers all movement types in that ledger, not just chargebacks. Payouts or internal transfers already inside the movement set must not be added/subtracted again from summary reports.

Never compare net payout directly against gross chargeback totals. Walk through components and reports sharing identical semantics.

Traces of a reconciliation run should include:

- Provider account, environment, currency, and case scope.
- Cutoff, source version, and data-completeness status.
- List or reference set of postings used.
- Expected policy version and related refund facts.
- Gross totals per component, net totals, and discrepancies.
- Unallocated, pending, or reasoned-accepted items.
- User or task that created, approved, and resolved exceptions.

Logs must not contain access tokens, sensitive dispute documents, or unnecessary personal data. Source evidence must be protected in line with access rights and retention policies.

Useful alerts include long-unassigned postings, conflicting payloads for the same source identity, projections diverging from actual totals, or closed cases with unexplained financial expectations. Alerts never grant automatic authority for adjusting entries or money transfers.

## 16. Design self-check

Before considering a chargeback reconciled, answer:

1. Is the compared number disputed amount, hold, principal, fee, or settlement amount?
2. Which source provided the actual posting, and is it bound to the right account, environment, and payment/capture?
3. Which identifier consolidates the same movement appearing across multiple sources?
4. Did the provider already account for refunds in the debit, or is a separate correction expected?
5. Do gross amounts per component match, beyond net totals?
6. Are currencies and conversion facts stored separately and historically accurately?
7. Is the data period complete and evaluated at the same cutoff?
8. Did the case outcome merely update expectations, or does real money evidence exist?
9. Who may edit links, accept variances, or issue follow-up financial requests?
10. When new postings or late corrections arrive, how are prior results updated and audited?

Trustworthy chargeback reconciliation must account for the amount, source, and relationships of every movement. When dispute cases, actual cash flows, and business expectations are kept distinct yet tightly linked, duplicate callbacks, delayed data, or flawed netting will not silently turn into lost funds or unauthorized refunds.

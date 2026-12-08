# Currency conversion authority

## 1. Who has authority to decide conversion outcomes?

**Currency conversion authority** is determining which component is permitted to select the exchange rate, conversion direction, fees, rounding rules, and final amounts that the system will record or settle.

In the **Currency Handling** chapter of the **Business Logic Security** module, the problem goes beyond multiplying a number correctly. The system must also protect the conversion decision against abuse such as:

- Altering the exchange rate or amount in the request.
- Using a quote belonging to another customer, account, or order.
- Picking a favorable timestamp or reusing an expired quote.
- Changing the currency while keeping the integer amount unchanged.
- Bypassing approvals when the converted amount exceeds a threshold.
- Resubmitting requests to record a conversion, payment, or refund multiple times.

Foundational principle: **the client may request a currency pair and confirm a choice, but the authoritative decision must come from the server with authority**. That outcome must be bound to the exact subject, purpose, obligation, and expiration.

### 1.1. "Authority" covers permission to create, use, and modify decisions

There are three distinct kinds of authority:

1. **Supplying rate data:** which source is authorized to provide input data.
2. **Issuing executable quotes:** which service is authorized to choose the applicable rate, fees, and committed amounts.
3. **Accepting and executing:** which subject is authorized to apply that quote to a specific account or obligation.

A rate provider may be trusted to supply reference data, yet that does not grant it authority to change the system's sales fees. A user authorized to view prices is not necessarily authorized to transfer funds from a corporate account.

A valid signature on a quote proves integrity under the signing mechanism. It does not by itself prove the caller is authorized to use the quote, that the quote is still valid, or that it has not already been used.

### 1.2. Distinguishing currency types within a transaction

| Role | Meaning | Example |
| --- | --- | --- |
| Original price currency | Currency used to price goods or an obligation | Product price is 100 USD |
| Display currency | Currency used to show amounts to the user | Product page displays a reference price in VND |
| Charge/presentment currency | Currency actually used to request payment | User approves paying 2,500,000 VND |
| Settlement currency | Currency the payment provider settles to the business | Business receives settlement in EUR |
| Accounting/reporting currency | Currency used for reporting under accounting policy | Revenue reports convert into VND |

Conversions across these layers may use different sources and timestamps. A display rate is not automatically a payment rate; a settlement amount is not automatically the amount committed to the buyer.

The distinction between presentment and settlement is also described in [Stripe: Supported currencies](https://docs.stripe.com/currencies). This lesson uses general design examples and does not assume any specific provider supports every currency pair or payment method.

## 2. Example: server has the right formula but the wrong decision source

An order costs 100 USD. The server sets the applicable quote as:

~~~text
1 USD = 25,000 VND
Payment amount = 2,500,000 VND
~~~

Exchange rate numbers in this lesson are illustrative only, not market quotes.

If the backend receives a request like the following and trusts all of its data:

~~~json
{
  "orderId": "ord-842",
  "fromCurrency": "USD",
  "toCurrency": "VND",
  "sourceAmount": "100.00",
  "exchangeRate": "100.00",
  "targetAmount": "10000"
}
~~~

a user can cause the system to charge 10,000 VND for a 100 USD order. The multiplication is still mathematically right for the client-supplied rate; the bug is letting the client decide the authoritative rate.

An equally incomplete fix is having the server recompute it:

~~~java
// Intentionally unsafe: rate and currency are still decided by the client.
BigDecimal target = request.sourceAmount()
    .multiply(request.exchangeRate());
~~~

Validating `rate > 0` only filters out some invalid inputs. It does not prove that `rate` is permitted for this order.

Another example: the server stores quote Q for order A, but the payment endpoint only checks that Q exists. The caller can attach Q to a higher-value order B. Thus, permission to use a quote and binding it to the obligation are just as critical as the conversion formula.

## 3. Decision authority matrix

A design can allocate authority as follows:

| Data or action | Authoritative source | What the client may do |
| --- | --- | --- |
| Base price and obligation amount | Order/pricing service with a defined version | Select products and quantities within allowed scope |
| Supported currency pairs | Server-side business configuration | Choose from the supported list |
| Reference exchange rate | Configured feed or rate service | View published information |
| Buy/sell direction, spread, fees | Approved server-side policy | View and accept terms |
| Final amount and expiry | Authoritative quote service | Confirm a specific quote |
| Debited/credited accounts | Business binding and object-level permissions | Choose accounts they are authorized to use |
| Quote execution | Conversion/payment service | Submit execution request and idempotency key |
| Rate change or override | Specialized operational role, per workflow | Cannot send a flag to bypass the workflow |
| External provider outcome | Verified response, lookup, and reconciliation | Query status; cannot self-declare success |

The rate service and quote service can reside in the same application. What matters is the authority and data contract, not splitting into multiple microservices.

Internal services also require authentication and scoped authorization. Naming an endpoint "internal" or relying on self-asserted headers does not confer authority.

## 4. Money, units, and rate direction must be explicit

### 4.1. Amount always travels with currency and unit

~~~text
Money = amount + currency + unit convention
~~~

In the example:

~~~text
100 USD = 10,000 USD minor units
2,500,000 VND = 2,500,000 VND units
~~~

Never interpret the integer 10,000 the same way across every currency. Nor should you have a bare amount field and infer currency from the browser locale.

Decimal places in the domain model and amount encoding in a provider API must be managed separately. Some providers have per-currency or per-operation (charge/payout) exceptions; build adapters to their contracts instead of applying a single multiply-by-100 formula to all. See [Stripe's amount rules and special cases](https://docs.stripe.com/currencies).

### 4.2. Specify the units of the exchange rate

If:

~~~text
rate = number of target currency units per one source currency unit
~~~

then:

~~~text
targetMajor = sourceMajor * rate
targetMinor = round(targetMajor * 10^targetExponent)
sourceMajor = sourceMinor / 10^sourceExponent
~~~

Example:

~~~text
sourceCurrency = USD
targetCurrency = VND
sourceExponent = 2
targetExponent = 0
sourceMinor = 10000
rate = 25000 VND/USD

sourceMajor = 10000 / 100 = 100 USD
targetMinor = round(100 * 25000 * 1) = 2500000
~~~

Multiplying `sourceMinor` directly by `rate` and treating the result as VND makes the amount wrong by a factor of 100.

Avoid ambiguous field names like `rate: 25000` without base/quote currency and units. Express it clearly such as `targetUnitsPerSourceUnit` or an equivalent well-defined contract.

### 4.3. The reverse direction is not simply the reciprocal

The rate for buying USD with VND can differ from selling USD for VND due to spread and fees. Executable currency pairs may also face different limits and conditions.

Therefore:

- Do not take a USD → VND quote and use it as a VND → USD quote.
- Do not derive a new executable quote merely by taking `1/rate`.
- If using a cross-rate through an intermediary currency, store the source, direction, timestamp, and calculation rules.
- Never promise that converting back and forth yields the exact original amount.

A rate suitable for reporting is not necessarily a tradable rate. Authority must distinguish reference data from execution commitments.

## 5. From a rate feed to an effective quote

### 5.1. Controlling sources and data quality

The rate service must specify:

- Which source is permitted to supply which currency pair.
- The rate timestamp, receipt time, and quote issuance time.
- Maximum data age per purpose.
- Value bounds and volatility checks to enforce.
- How to handle missing data, slow feeds, or unsupported pairs.
- Authority to change sources, margins, and fallback rules.

Never allow the client to pass an arbitrary rate-feed URL for the server to fetch. Aside from picking favorable data, that mechanism can also create unintended network access paths.

Caches must distinguish currency pair and conversion direction, source, product, fee tier, or any affecting conditions. Two tenants with different spread policies must not share a quote result merely because they use the same currency pair.

### 5.2. Do not use silent fallbacks that alter commitments

If a feed fails, options must be defined by policy, such as:

- Pausing issuance of new executable quotes.
- Using an approved fallback source and recording that source.
- Using data still within the allowed age threshold for that purpose.
- Displaying only reference prices and notifying that payment cannot yet be confirmed.

Never default to `rate = 1`, take the client's price, or use stale rates indefinitely just to "keep the flow running."

For a validly issued fixed quote, market movement does not automatically turn the quote into a new price. That quote is used under its published terms and validity window, barring a clearly defined revocation workflow. If the product does not commit to a fixed price, it must accurately present the quote type and require acceptance of the final execution amount.

### 5.3. Fees, spread, and rounding are part of the decision

The following two policies yield different results:

~~~text
Policy A:
  Deduct fee in source currency first.
  Convert remaining source amount.
  Round target currency.

Policy B:
  Convert full source amount.
  Deduct fee in target currency.
  Round in the defined order.
~~~

Do not switch from A to B after the user has accepted a quote.

In the implementation sections below, the example chooses:

~~~text
sourceDebit = total source amount debited
sourceFee   = fee in source currency
sourceNet   = sourceDebit - sourceFee
targetCredit = round(sourceNet * effectiveRate in target currency units)

0 <= sourceFee < sourceDebit
targetCredit > 0
~~~

`effectiveRate` is the executable rate after spread if applicable; spread must not be added a second time as a hidden fee. The policy version determines these components precisely.

## 6. Quotes must bind to the exact transaction

A quote can store:

~~~json
{
  "quoteId": "fxq-842",
  "tenantId": "tenant-a",
  "customerId": "customer-19",
  "sourceAccountId": "wallet-usd-19",
  "targetAccountId": "wallet-vnd-19",
  "purpose": "WALLET_CONVERSION",
  "obligationId": "conversion-intent-301",
  "sourceCurrency": "USD",
  "sourceExponent": 2,
  "sourceDebitMinor": "10000",
  "sourceFeeMinor": "0",
  "targetCurrency": "VND",
  "targetExponent": 0,
  "targetCreditMinor": "2500000",
  "targetUnitsPerSourceUnit": "25000",
  "rateSnapshotId": "rate-snapshot-917",
  "pricingPolicyVersion": "fx-policy-v7",
  "roundingPolicyVersion": "fx-rounding-v3",
  "createdAt": "2026-11-22T03:00:00Z",
  "expiresAt": "2026-11-22T03:00:30Z",
  "state": "QUOTED"
}
~~~

These IDs and timestamps are illustrative data. Amounts are represented as integer strings in this JSON to avoid precision loss on clients using bounded numeric types; a real API must specify a consistent format.

Quotes for order payments must additionally bind the order ID and order version. Quotes for wallet transfers must bind source/destination accounts. The `purpose` field prevents a quote generated for display pricing from being used for withdrawal or refund.

The client does not need to receive all internal metadata. Published fields must be sufficient for the user to understand which currency is debited, which is credited, fees, and expiration, while the server retains the authoritative record.

### 6.1. Server-stored quotes and signed quotes

**Server-stored quotes:** the client sends the quote ID; the server loads stored data within the authorized scope and checks its state.

**Signed quotes:** the server can verify that the payload has not been tampered with, along with issuer, audience, expiration, and key version per design. However, the system still needs a single-use state or a unique execution record to prevent replay.

Never let the client choose the verification algorithm at will or accept an unverified payload simply because parsing succeeded. Managing signing-key permissions and quote-modification privileges is part of authority.

Switching the data source from a database to a signed token does not eliminate checks for permissions, limits, balances, obligation state, and duplicate-execution prevention.

### 6.2. Approvals must bind to execution contents

If conversions above a threshold require manager approval, the approval must bind at least to the subject, obligation, accounts, currency pair, amounts, and accepted pricing terms.

When a quote expires and a new quote must be issued, explicitly decide whether and within what bounds the old approval still applies. If a slippage tolerance is permitted, that tolerance must be server-approved and checked, rather than accepting an arbitrary `maxSlippage` field as permission to expand the amount on demand.

Binding authorization to transaction data and verifying before execution aligns with the [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html). Quote and policy fields in this lesson are illustrative design models.

## 7. Invariants to protect

This lesson uses one primary model: **converting between two internal wallets of the same customer**, using a fixed, single-use quote where all ledger postings happen inside one database transaction.

The FX counterparty accounts and fee accounts belong to the system and are selected from server-side configuration. This model illustrates data consistency; it does not assume the system traded FX on the open market merely because two wallets were updated.

Invariants:

1. Quote, obligation, customer, and both wallets belong to the exact tenant and have permitted relationships.
2. Source/target wallet currencies match the currency pair in the quote exactly.
3. The actor has permission to convert from the source wallet to the target wallet for that purpose.
4. The quote has not been cancelled, superseded, expired, or executed.
5. The quote is the currently selected quote for the obligation; the obligation is not yet completed.
6. Debit, credit, and fee amounts equal the locked values in the quote.
7. Source available balance is sufficient; target counterparty liquidity is also sufficient per policy.
8. Each quote and each obligation produces at most one effective execution.
9. Ledger entries balance separately per currency, never summing two currencies directly.
10. Execution record, balance movements, journal, quote/obligation states, and outbox commit together.

If the system also supports holds, available balance must subtract held funds. A valid quote does not automatically mean source funds or target liquidity have been reserved. To guarantee both, a separate reservation with expiration and release rules is needed.

### 7.1. Per-currency balancing

Suppose a zero-fee quote converts 100 USD to 2,500,000 VND:

~~~text
USD:
  Customer USD wallet         -10,000 minor units
  FX USD counterparty account +10,000 minor units
  USD total                         0

VND:
  FX VND counterparty account -2,500,000 units
  Customer VND wallet         +2,500,000 units
  VND total                            0
~~~

This is a signed-movement illustration, not a complete accounting chart of accounts.

If there is a fee in the source currency:

~~~text
-sourceDebit + sourceNet + sourceFee = 0 in source currency
-targetCredit + targetCredit = 0 in target currency
~~~

Do not write invariants like "USD debited equals VND credited" by comparing two raw numbers. Exchange differences, fee revenue, and revaluation rules require appropriate accounts and policies.

### 7.2. Approval thresholds and limits must not be client-converted

Suppose an operational limit is managed in USD while the transaction is in EUR. The server must choose the conversion source and risk evaluation time per policy.

The converted value used for limit checks may differ from the committed transaction amount. Both bases must be persisted; never use a client-supplied exchange rate to make a large transaction appear below the threshold.

If a policy limits daily totals or groups of obligations, checking and updating counters must share the same concurrency protection mechanism. Splitting into multiple small requests must not bypass the aggregation scope defined by policy.

## 8. Quote and execution state machine

### 8.1. Atomic internal flow

~~~mermaid
stateDiagram-v2
    [*] --> QUOTED: Issue quote
    QUOTED --> EXECUTED: Validate and post atomically
    QUOTED --> EXPIRED: Expired
    QUOTED --> CANCELLED: Cancelled with authority
    QUOTED --> SUPERSEDED: New quote selected for obligation
    EXECUTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    SUPERSEDED --> [*]
~~~

In this model, issuing a new quote for the same obligation supersedes the previously selected quote by updating the `active_quote_id` link under the obligation lock. This is an illustrative policy to prevent arbitrarily picking among multiple quotes; other products may define different selection mechanics but must control them explicitly.

Usage conditions:

~~~text
quote.state == QUOTED
obligation.active_quote_id == quote.id
obligation has no execution yet
authoritativeNow < quote.expires_at
current approvals and permissions are valid
~~~

The expiry-check timestamp must be captured after acquiring necessary locks, avoiding stale timestamps from the start of the request after long lock waits. The decision boundary must be defined consistently; this lesson treats claiming the quote inside a short transaction without network calls as the acceptance point.

A background job marking `EXPIRED` may lag. That does not authorize using an already overdue quote.

### 8.2. Two different concurrency hazards

**Two requests for the same quote:** only one request executes; the other returns the appropriate result or indicates it has already been used.

**Two different quotes for the same obligation:** locking the obligation plus a unique constraint on execution prevents double execution. A unique constraint solely on quote ID does not protect this case.

For two independent obligations spending from the same source wallet, locking or conditional updates on the shared balance are required. Quote-reuse prevention does not replace balance controls.

## 9. API and transaction flows

### 9.1. Quote creation request

~~~http
POST /conversion-intents/intent-301/quotes
Content-Type: application/json

{
  "targetCurrency": "VND",
  "expectedIntentVersion": 4
}
~~~

For wallet conversions, the source amount and accounts are confirmed in the validated conversion intent. For order payments, the server retrieves the amount from the order version and authoritative pricing service.

The rate snapshot can be fetched before the short transaction, then checked for age, obligation version, and related conditions when issuing the quote. Do not read the order at version 4, wait on a rate feed, and then issue a quote as if the order were still at version 4 if it has changed.

The response publishes the values the user must confirm: source debit, target credit, fees, currency pair, expiration, and quote ID.

### 9.2. Execution request

~~~http
POST /conversion-intents/intent-301/executions
Idempotency-Key: 1d975342-7db9-46c2-af74-51f385d06301
Content-Type: application/json

{
  "quoteId": "fxq-842",
  "expectedIntentVersion": 4
}
~~~

The request does not need to resend an authoritative rate. If it includes the amounts the user saw for verification, they serve only as discrepancy-detection checks; the server still uses the stored snapshot.

The following sequence can be applied:

~~~text
1. Authenticate principal and check access to the obligation/quote.
2. Claim idempotency operation by tenant, client, and operation type.
3. Lock the obligation; verify the currently selected quote.
4. Lock the quote; verify binding and state.
5. Lock involved accounts in a stable order.
6. Check execution permission, balance, liquidity, approval, limits, and expiry right before claiming.
7. Create the unique execution per obligation and quote.
8. Record journal and update balances using the locked amounts.
9. Transition quote to EXECUTED, complete the obligation, and write outbox.
10. Save idempotency result and commit.
~~~

All flows locking multiple objects—including re-quoting, cancellation, expiration, and adjustments—must follow compatible lock ordering. For accounts, sort by a stable identifier rather than having one flow lock source first while a reverse flow locks target first.

### 9.3. Java service outline

This is pseudocode illustrating the business contract; repositories, policies, and transaction mechanisms must be implemented appropriately for the application.

~~~java
@Transactional
public ConversionResult execute(Principal principal, ExecuteCommand cmd) {
    ConversionRef ref = intents.findAccessibleRef(principal, cmd.intentId());
    permissions.requireConversionAccess(principal, ref);

    String fingerprint = fingerprints.forExecution(
        principal.tenantId(), principal.clientId(),
        cmd.intentId(), cmd.quoteId(), cmd.expectedIntentVersion()
    );

    OperationClaim op = operations.claimOrLoad(
        principal.tenantId(), principal.clientId(),
        "EXECUTE_FX", cmd.idempotencyKey(), fingerprint
    );

    if (op.completed()) {
        return op.savedResult();
    }

    ConversionIntent intent = intents.lock(
        principal.tenantId(), cmd.intentId()
    );
    FxQuote quote = quotes.lock(principal.tenantId(), cmd.quoteId());

    policies.requireMatchingIntentAndSelectedQuote(intent, quote);
    intent.requireVersion(cmd.expectedIntentVersion());
    intent.requireNotExecuted();

    // Includes source wallet, target wallet, FX accounts, and required fee accounts.
    LockedAccounts locked = accounts.lockAllInStableOrder(
        policies.accountIdsFor(quote)
    );

    permissions.requireExecution(principal, intent, quote, locked);
    policies.requireMatchingCurrenciesAndOwnership(quote, locked);
    approvals.requireValidFor(intent, quote);
    limits.checkAndConsumeAtomically(principal, quote);
    locked.requireSourceFundsAndTargetLiquidity(quote);

    Instant decisionTime = time.authoritativeNowAfterLocks();
    quote.requireUsableAt(decisionTime);

    FxExecution execution = executions.insertUnique(intent, quote);
    Journal journal = journals.buildBalancedFxPostings(execution, quote);
    balances.applyExactly(locked, journal);
    journals.insert(journal);

    quote.markExecuted(execution.id());
    intent.markExecuted(execution.id());
    outbox.appendConversionExecuted(execution);
    return operations.complete(op, execution);
}
~~~

Do not recalculate the target amount using a new market rate mid-execution. A fixed quote is the basis for locking amounts; new rates are only used to issue a new quote through the workflow.

If any write step fails, the transaction must roll back limits, balances, journal, and states together. Rollback configuration must cover the actual exception types thrown. Success responses must only be sent after commit, never emitting external notifications prior to commit.

### 9.4. Database constraints

Minimal PostgreSQL example for execution:

~~~sql
CREATE TABLE fx_execution (
    tenant_id UUID NOT NULL,
    execution_id UUID NOT NULL,
    obligation_id UUID NOT NULL,
    quote_id UUID NOT NULL,
    source_currency VARCHAR(3) NOT NULL,
    source_debit_minor NUMERIC(20, 0) NOT NULL
        CHECK (source_debit_minor > 0),
    source_fee_minor NUMERIC(20, 0) NOT NULL
        CHECK (source_fee_minor >= 0),
    target_currency VARCHAR(3) NOT NULL,
    target_credit_minor NUMERIC(20, 0) NOT NULL
        CHECK (target_credit_minor > 0),
    executed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, execution_id),
    UNIQUE (tenant_id, obligation_id),
    UNIQUE (tenant_id, quote_id),
    CHECK (source_currency <> target_currency),
    CHECK (source_fee_minor < source_debit_minor)
);
~~~

A complete schema needs tenant-scoped foreign keys to quote, obligation, and journal. Currency/account binding and quote-amount matching must be enforced in the write design, not solely checked via the `CHECK` constraints above.

A quote can be claimed with a conditional update inside the same transaction:

~~~sql
UPDATE fx_quote
SET state = 'EXECUTED',
    execution_id = :execution_id,
    used_at = :decision_time
WHERE tenant_id = :tenant_id
  AND quote_id = :quote_id
  AND obligation_id = :obligation_id
  AND state = 'QUOTED'
  AND expires_at > :decision_time
RETURNING quote_id;
~~~

Returning zero rows means the claim failed. If other writes have already occurred in this transaction, roll back instead of ignoring the error and committing the postings anyway.

The `UPDATE` statement above does not by itself prove the user has permission, that the quote is the active selection, or that the wallet has sufficient funds. It is one part of the overall guarded check.

If locks already protect the quote and obligation, updates can go through a repository in the same transaction. What matters is that state is never decided from a stale read and then overwritten unconditionally.

## 10. Exact arithmetic and rounding policies

Do not use `double` for authoritative amounts or rates. Never convert a rate string into binary floating point and then back into decimal.

Example target-amount function for the source-fee-first model:

~~~java
static long targetMinor(
        long sourceDebitMinor,
        long sourceFeeMinor,
        int sourceExponent,
        int targetExponent,
        BigDecimal targetUnitsPerSourceUnit,
        RoundingMode roundingMode) {

    // Example supports only exponents 0..6; retrieved from server-side registry.
    if (sourceExponent < 0 || sourceExponent > 6
            || targetExponent < 0 || targetExponent > 6) {
        throw new IllegalArgumentException("Unsupported exponent");
    }
    if (sourceDebitMinor <= 0 || sourceFeeMinor < 0
            || sourceFeeMinor >= sourceDebitMinor) {
        throw new IllegalArgumentException("Invalid source amounts");
    }
    if (targetUnitsPerSourceUnit == null
            || targetUnitsPerSourceUnit.signum() <= 0
            || targetUnitsPerSourceUnit.precision() > 24
            || targetUnitsPerSourceUnit.scale() < 0
            || targetUnitsPerSourceUnit.scale() > 12
            || roundingMode == null) {
        throw new IllegalArgumentException("Invalid rate or rounding");
    }

    long sourceNetMinor = Math.subtractExact(
        sourceDebitMinor, sourceFeeMinor
    );
    BigDecimal sourceMajor = BigDecimal.valueOf(
        sourceNetMinor, sourceExponent
    );
    BigDecimal rawTargetMinor = sourceMajor
        .multiply(targetUnitsPerSourceUnit)
        .movePointRight(targetExponent);

    long result = rawTargetMinor
        .setScale(0, roundingMode)
        .longValueExact();

    if (result <= 0) {
        throw new IllegalArgumentException("Target amount too small");
    }
    return result;
}
~~~

This is an illustrative function for supported currencies and bounds; it does not replace currency-pair validation, amount thresholds, and product-level rate validation. Rate inputs must be parsed with length bounds before calling the function, then checked against valid bounds for the exact pair.

Example invocation with a rate constructed from a string:

~~~java
long target = targetMinor(
    10_000L, 0L, 2, 0,
    new BigDecimal("25000"),
    RoundingMode.HALF_EVEN
);
// target = 2_500_000 VND
~~~

`HALF_EVEN` is simply the example's choice. Policy must explicitly specify the rounding mode and rounding point. The [Java BigDecimal specification](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html) explains decimal operations and rounding control.

### 10.1. Do not round at multiple points outside policy

Example with the same rate of 1.6 target units per source unit:

~~~text
Two source items, 1 unit each:

Round each item to integer:
  round(1.6) + round(1.6) = 2 + 2 = 4

Sum first then round:
  round(1.6 + 1.6) = round(3.2) = 3
~~~

Either can be valid under different contracts, but the system must choose consistently. If the client can arbitrarily split an obligation and combine target amounts, rounding differences become an abuse vector.

If splitting a locked total across multiple lines, use a deterministic remainder-allocation rule so the sum of the lines equals the committed total. Do not calculate each part with new rates and treat that sum as the original quote.

### 10.2. Do not use arbitrary tolerances to ignore price mismatches

A condition like:

~~~text
abs(clientAmount - serverAmount) < 1000
~~~

is inappropriate if currency and units are not explicitly considered. A large tolerance can turn into a repeatable discount.

When executing a fixed quote, compare the exact locked values in minor units. If a tolerance exists for reconciliation or slippage, it must have its own scope, reason, and policy; never use it to silently change an amount the user approved.

## 11. Idempotency, replay, and duplicate execution

### 11.1. Idempotency handles retries of the same request

An operations table can have a unique key on:

~~~text
(tenant_id, client_id, operation_type, idempotency_key)
~~~

The fingerprint includes at least the intent ID, quote ID, and obligation version affecting the action. The record must link to the execution and committed result.

| Situation | Required behavior |
| --- | --- |
| Same key, same payload, already succeeded | Return the authorized result; do not create a new execution |
| Same key, different payload | Return conflict error |
| Same key arriving concurrently | Only one operation executes; the other waits or retries per contract |
| Different key, same quote | Quote and execution uniqueness block a second execution |
| Different key, different quote, same obligation | Obligation lock and obligation uniqueness block a second execution |
| Old key past retention period | Completed obligation still must not execute again |
| Timeout with uncertain outcome | Query or retry with the same key before creating a new intent |

Authentication and object-read authorization must occur before returning a stored result. A key must never become a way to read another tenant's results or read after permissions were revoked.

Do not store idempotency keys in a separate cache and post to the ledger independently without a consistency guarantee. A crash between the two steps can lose duplicate-prevention evidence or mark success without an execution.

### 11.2. Single-use quote and single-use obligation solve two different problems

A user may request several quotes before choosing one. If each quote is single-use yet a single obligation can be paid via two different quotes, the system still double-posts.

Therefore, enforce both:

~~~text
Each quote: at most one execution.
Each obligation in this lesson's model: at most one effective execution.
Each execution: one set of ledger postings applied exactly once.
~~~

Issuing a new quote does not grant permission to re-execute an already completed obligation. To convert more funds, the user must create a new intent subject to the corresponding permissions, balances, and limits.

### 11.3. Do not "refresh expiration" via a read operation

A GET quote endpoint must not silently extend expiration. Modifying the expiration date of an old quote destroys traceability of the original commitment.

To refresh:

1. Verify the obligation has not executed and is not awaiting an unverified execution.
2. Obtain eligible rate data and create a new quote.
3. Verify obligation version, policy, and approvals.
4. Atomically replace the selected quote.
5. Require the user to approve the new amount and terms when needed.

Do not create a replacement quote while an external execution is `UNKNOWN` and use it to execute the obligation again.

## 12. When an external provider executes the conversion

The `QUOTED → EXECUTED` state machine above only fits when all effects commit inside the same database. HTTP calls to providers do not sit inside the local transaction.

An integration model needs additional states for execution:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Accept quote and hold funds
    PENDING --> SUCCEEDED: Confirm execution and post
    PENDING --> FAILED: Confirm non-execution and release
    PENDING --> UNKNOWN: Timeout or ambiguous response
    UNKNOWN --> SUCCEEDED: Lookup confirms success
    UNKNOWN --> FAILED: Lookup confirms no effect
    SUCCEEDED --> [*]
    FAILED --> [*]
~~~

This is an extended model and should not be mechanically combined with the minimal execution schema from the previous section. In this model, the execution record exists starting at `PENDING` and already claims the obligation's single-execution right.

Reference flow:

1. Verify the quote is valid at the acceptance point, along with permissions and approvals.
2. Within the local transaction, create a `PENDING` execution, mark the quote as accepted for execution, hold source funds, and write the outbox.
3. The worker sends the request using the execution's stable operation identifier.
4. On timeout, keep `UNKNOWN` state and do not treat funds as released.
5. Query or retry under the provider's idempotency contract.
6. Upon proof of success, convert the hold into debit/credit postings or record appropriate receivables/payables.
7. Only release funds when there is verified basis that no external effect occurred or under a controlled compensating workflow.

A quote validly accepted before expiry must be processed under the commitment for that execution. Never silently alter the customer's amount after a timeout because the market rate moved. If the provider does not guarantee the same commitment, the product needs a policy for price risk, failure, and re-acceptance.

Never fail over to provider B merely because A timed out without confirming A did not execute. If both succeed, separate per-provider idempotency keys will not prevent a double transaction.

Webhooks must have their source verified and bind to the exact provider object, execution, currency pair, and amounts. Deduplicate events and guard execution state, because multiple events with different IDs may describe the same operation. Never allow an old event to reverse a final decision.

Outboxes and retry mechanisms may redeliver events. Consumers must record against the business execution/event so funds are never credited twice.

## 13. Payments, captures, and refunds must not re-select rates

### 13.1. Lock both amount and currency of payment requests

If a 100 USD order was approved for payment at 2,500,000 VND, the request to the payment provider must carry that exact amount and currency per adapter convention.

Do not lock only the rate while letting the source amount or target currency change. Nor should you use the browser's current display currency to reconstruct the payment request.

When the provider performs currency conversion for the customer itself, do not also apply a merchant conversion on top as if it were the same service. Determine which party is responsible for pricing, fees, and the commitment presented to the payer.

### 13.2. Order changes alter the decision

Changing quantity, discounts, shipping fees, source account, or recipient can invalidate the quote's scope.

For changes requiring repricing, create the appropriate obligation version and new quote, re-evaluate approvals, and handle prior holds per workflow. Never edit the amount inside an already signed or accepted quote.

If partial capture is supported, define the relationship between each partial amount and the approved total. Never fetch a new rate per capture and still treat the sum as the locked transaction.

### 13.3. Refunds are a separately controlled obligation

Suppose a buyer was charged 2,500,000 VND. A policy for refunding the exact original payment must look at the captured VND amount and prior refunds.

Do not default to taking 100 USD multiplied by a new rate to decide the refund amount. Doing so can over-refund the capture or create an out-of-policy arbitrage opportunity.

An appropriate invariant when refunding in the original capture's currency:

~~~text
refundedMinor + pendingRefundMinor + newRefundMinor
    <= refundableCapturedMinor
~~~

Every amount in this invariant uses the same currency and unit convention. Pending refunds must also consume refundable capacity so two concurrent requests cannot both pass validation.

If the product supports refunding into a different currency, define clear policies on who bears the FX difference, exchange rate, fees, refund quote, and required acceptance. A new conversion transaction must not be disguised as a simple reversal.

For partial refunds, allocate rounding remainders and fees so the total of parts never exceeds the original transaction's refund authority. Each refund obligation needs its own replay-protection identifier and a link to the initial capture.

## 14. Abuse paths and blocking points

| Behavior | Exploited design flaw | Control |
| --- | --- | --- |
| Editing rate or target amount in JSON | Client acts as pricing authority | Server issues quotes; execute stored amounts |
| Changing USD to JPY while keeping integer amount | Missing currency and unit binding | Clear Money type, registry, and adapter |
| Using another customer's quote | Only checking quote ID existence | Object-level permissions and tenant/customer binding |
| Using order A's quote for order B | Missing obligation and version link | Bind quote to order/intent and version |
| Using display quote for withdrawal | Unbound purpose | Purpose and per-operation permissions |
| Sending reversed currency pair | Single ambiguous rate number | Directed pair and rate applied in exact direction |
| Using expired quote while job lags | Trusting stored state without timestamp check | Check expiry at the acceptance point |
| Sending multiple keys for same quote | Idempotency cache only | Protect quote and execution in database |
| Sending two quotes for same obligation | Unique only on quote | Lock and unique constraint on obligation |
| Splitting to exploit rounding differences | Client chooses aggregation/rounding scope | Aggregation, allocation, and scoped limit rules |
| Holding multiple quotes and picking best past expiry | Arbitrary quote extension or selection | Expiry, selected quote, and replacement rules |
| Altering rate to evade approval threshold | Client computes risk amount | Server evaluates threshold per policy |
| Staff overrides rate and self-approves | Overly broad operational privileges | Separation of duties, override limits, and audit |
| Timing out then retrying on another provider | Treating network errors as business failure | `UNKNOWN` state, lookup, reconciliation, and fixed ID |
| Uncontrolled refunding at current exchange rate | Unbound to original capture | Refund cap, original currency, and dedicated policy |

Rate limits and anomaly checks help curb high-frequency abuse. They do not replace amount and state controls: just two rate-limit-compliant requests can cause double-posting.

## 15. Testing logic abuse scenarios

Tests must inspect the entire lifecycle of quote creation, approval, execution, retry, and refund in a controlled environment—not merely HTTP 200 or valid signatures.

### 15.1. Scenario matrix

| Category | Scenario | Result to prove |
| --- | --- | --- |
| Decision source | Client edits rate, fee, or target amount | Server uses authoritative quote or rejects mismatch |
| Units | USD exponent 2 to currency exponent 0 | No factor-of-100 error |
| Adapter | Currency with special provider conventions | Provider payload matches operation contract |
| Direction | Send USD → VND quote for VND → USD request | Rejected |
| Permissions | Tenant A uses tenant B's quote/intent/wallet | Cannot read or modify unauthorized data |
| Scope | Valid quote, wrong account, purpose, or order version | Rejected; no monetary posting |
| Approval | New quote changes amount beyond approved authority | Re-evaluated or requires new approval |
| Validity | `now` equals `expiresAt` | Quote not accepted |
| Validity | Request waits on lock until quote expires | Re-checks fresh time before claiming |
| Replacement | Old quote still has valid timestamp but is `SUPERSEDED` | Old quote not executed |
| Retry | Same key and payload after lost response | Same execution; no duplicate ledger entry |
| Key conflict | Same key but changed quote or intent | Conflict; no out-of-scope result leaked |
| Replay | Two keys for same quote | At most one execution |
| Replay | Two quotes for same obligation | At most one execution |
| Balance | Two obligations spend one wallet insufficient for both | No negative balance; only valid portion executes |
| Liquidity | Source wallet sufficient, target FX account insufficient | Does not debit source wallet and leave incomplete |
| Atomicity | Error after debit before credit | Full rollback |
| Atomicity | Error before saving idempotency result | No success state decoupled from execution |
| Feed | Rate too old, negative, zero, wrong pair, or out of policy bounds | No bad executable quote issued |
| Precision | Amount/rate has too many digits or excessive scale | Controlled rejection |
| Rounding | Split a total into multiple parts | Sum of allocations matches commitment; no out-of-policy gain |
| Provider | Timeout followed by late success webhook | Neither released nor double-posted |
| Refund | Two refunds race for remaining refundable amount | Committed plus pending does not exceed limit |
| Operations | Rate editor self-approves beyond authority | Workflow blocks and audits |

Concurrency tests need real database transactions/connections and start-point synchronization. Mock repositories cannot prove locks or unique constraints work.

### 15.2. Assertions after each scenario

~~~text
No wallet goes negative outside defined policy.
Each obligation has at most one effective execution.
Each quote links to at most one execution.
Execution amount and currency match the accepted quote.
Total delta equals 0 per currency in the journal.
No journal or balance change is applied more than once.
No successful execution lacks its corresponding postings.
Completed quote/intent links to the exact committed execution.
Unknown external states do not arbitrarily release funds.
Committed plus pending refunds never exceed the refundable cap.
~~~

When cross-checking tables, read inside a consistent snapshot or after operations settle to avoid false failures from reading at two different points in time.

You can also add randomized operation-sequence generation: create quote, replace quote, accept, retry, expire, and execute. Check invariants after every step to find edge paths missed by isolated per-endpoint tests.

## 16. Audit and operational controls

An execution must be explainable via the data chain:

~~~text
obligation and version
  -> rate snapshot and source
  -> fee/spread/rounding policy
  -> issued quote
  -> principal and approval
  -> execution
  -> journal, balances, and provider reference
~~~

Data to persist includes tenant, principal/service identity, involved accounts, source/target currencies, debit/fee/credit, rate snapshot, feed and quote timestamps, expiry, policy version, idempotency operation, decision reason, and outcome.

Never put signing keys, provider tokens, OTPs, or authentication secrets into logs. Restrict access to logs containing financial and customer data.

Changes that can affect money require authorization controls: adding feeds, changing spreads, increasing max rate age, changing rounding, enabling pairs, editing counterparty account mappings, or allowing overrides. For changes requiring independent approval, verify creator and approver have distinct authority per policy.

Overrides must not silently edit an old quote. Create a new decision with scope, expiration, reason, and audit trail, then require re-approval or re-acceptance when transaction terms change.

Monitor operational indicators:

- Quotes rejected due to expiry, superseded state, or bad binding.
- Spikes in quotes per obligation or conflicted requests.
- Slow feeds, out-of-bounds rates, increased fallbacks, or unusual policy edits.
- Prolonged `UNKNOWN` executions, unlinked webhooks, or amount/currency mismatches.
- Unbalanced per-currency journals, balance-to-ledger drift, or orphaned holds.
- Repeated refunds and small transaction chains generating material rounding differences.

Reconciliation detects discrepancies; it does not grant permission to arbitrarily adjust balances. Adjustments require basis, authorization, link to the original transaction, and audit.

## 17. Design completeness checklist

A currency conversion authority design must clearly answer:

1. Who supplies rates, who issues quotes, and who is permitted to execute?
2. Which quotes are reference-only and which are executable commitments?
3. Where are the actual amount, currency, units, rate direction, and fees locked?
4. Which tenant, subject, accounts, purpose, and obligation is the quote bound to?
5. At what point are pricing version, approvals, and expiry checked?
6. What prevents two keys or two quotes from executing the same obligation?
7. What keeps balances and journals consistent under concurrency or crashes?
8. If a provider times out, how does the system hold funds and verify outcomes?
9. Which amount/rounding rules apply to partial captures and refunds?
10. Can every ledger entry be traced back to the rate snapshot and accepted decision?

A conversion calculation is business-secure only when decision authority, usage scope, and execution count are all protected. Clients must never be able to turn display selections, rate data, or a valid quote into permission to alter committed amounts.

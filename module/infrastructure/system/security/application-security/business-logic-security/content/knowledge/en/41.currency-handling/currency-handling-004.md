# Mixed currency prevention

## 1. Objectives and scope

Mixed currency prevention means ensuring every monetary amount is always interpreted alongside its exact currency, unit, and business context. A standalone value of `10000` does not tell you whether it is 100 USD, 10,000 VND, or reward points. Protecting business logic requires that the system never guess or swap currency labels to keep processing.

This lesson belongs to the **Currency Handling** chapter and focuses on invariants that prevent altering currency to underpay, miscredit balances, misuse limits, refund in the wrong currency, or abuse retries. Scope covers the Money model, object-level permissions, state machines, transactions, idempotency, and testing logic-attack scenarios.

After this lesson, you will be able to:

- Identify where currency must be validated from incoming requests to the ledger and payment callbacks.
- Design arithmetic operations that run only on compatible monetary amounts.
- Prevent currency changes between order creation, approval, and execution.
- Distinguish same-currency transfers from explicit, quoted foreign-exchange conversions.
- Write verification conditions proving that a wrong-currency request leaves no monetary effect.

## 2. An attack that needs no malformed data

An order costs **100.00 USD**. The system stores:

```text
order_id = O-017
amount_minor = 10000
currency = USD
```

Under the example's convention, USD uses two fractional digits; VND uses whole-unit dong. If an endpoint accepts both `amount_minor` and `currency` from the client, an attacker can send:

```json
{
  "orderId": "O-017",
  "amountMinor": "10000",
  "currency": "VND"
}
```

If the server only checks `receivedAmount == order.amountMinor`, both equal `10000`. The 100 USD order can be marked paid using a 10,000 VND payment. Both currency codes are syntactically valid; the bug lies in **combining data without preserving semantic meaning**.

OWASP cites keeping the numeric amount unchanged while swapping the currency mid-transaction as an example of a business logic flaw. It also emphasizes re-deriving price-affecting data on the server side. See [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

The required safeguard is matching both the full amount and the currency of the payment obligation against the authoritative payment outcome. Swapping `USD` for `VND` is not a currency conversion.

## 3. Define invariants before choosing data types

In this lesson, Money is identified by:

```text
Money = (currency_code, amount_minor)

Major-unit value = amount_minor / 10^internal_scale(currency_code)
```

`internal_scale` is the storage convention managed by the system. If a product supports multiple precisions for the same currency, the unit or precision version must also be a controlled part of the model; two values sharing a label yet differing in unit must never enter the same addition.

| Code | Invariant | Security significance |
| --- | --- | --- |
| C1 | Every monetary amount has an explicit currency | No "unitless" amounts enter ledger postings |
| C2 | Addition, subtraction, and comparison require matching currency and unit | Cannot add 100 USD and 100 VND |
| C3 | Single-currency money accounts have a fixed currency | Cannot relabel the currency of an existing balance |
| C4 | Standard transfers use the same currency at both ends | Cannot debit USD and credit VND using the same integer |
| C5 | Executed contents match the approved version | Cannot change currency after user confirmation |
| C6 | Currency conversion goes through an explicit FX workflow | Requires quote, rate direction, fees, and rounding rules |
| C7 | Every ledger transaction balances per currency | Cannot offset a USD shortfall with a VND surplus |
| C8 | Retries cannot change the currency of a prior command | Reusing a key with different content must be rejected |
| C9 | Wrong-currency commands have no partial monetary effect | Never debit a wallet and only discover currency mismatch at credit time |

Matching currency alone does not grant permission. Two USD wallets belonging to different customers still require subject, tenant, and debit-authority checks on the source wallet, plus recipient usage rules per policy.

## 4. Distinguishing concepts commonly conflated

| Concept | Role | What must not be inferred |
| --- | --- | --- |
| Display currency | How the user views prices, possibly with indicative conversion | Changing display does not change the payment obligation |
| Order currency | Currency of the locked price or obligation | Never re-read from locale at execution time |
| Charge currency | Currency of the actual customer charge | Does not default to the receiving bank account's currency |
| Settlement currency | Currency the provider settles to the business | Do not compare directly against order price if FX occurred |
| Internal account currency | Balance unit of a money account | Never infer from country or account holder's name |
| Locale | Formatting of separators, symbols, and dates | Not a source for determining transaction currency |

A platform can sell in USD and receive settlement in VND. That does not make the transaction invalid; the system must link the properly currencied charge to the corresponding settlement/conversion record. Stripe distinguishes payment method currency, charge currency, and settlement currency in [Supported currencies](https://docs.stripe.com/currencies).

Symbols like `$` do not uniquely identify a currency. Commas `,` or periods `.` in a UI do not determine the unit of an amount. Machine-processed data should use standardized codes and specified numeric representations, while locale formatting serves only controlled input/display.

For multi-currency portfolios, represent totals grouped by currency:

```text
USD: 12500 minor units
VND: 3000000 minor units
```

Never produce a "total balance = 3012500." If a converted total must be displayed, clearly specify the target currency, rate source, timestamp, and indicative nature; never treat that display figure as a spendable balance.

## 5. Currency registry and unit adapters

The system needs a catalog of supported currencies instead of accepting any three-letter string. The registry can manage:

```text
currency_code
internal_scale
minimum_amount_minor
maximum_amount_minor
enabled_for_new_payments
policy_version
```

This is product configuration. A code recognized by a library does not mean the product is allowed to charge or refund in it. Disabling new payments should not automatically break reading, reconciling, or policy-compliant refunding of historical transactions.

Java provides `Currency.getDefaultFractionDigits()` to query default fractional digits; the value can be `-1` for pseudo-currencies. Therefore, do not use its return value without checking supported ranges. See [Java Currency API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Currency.html).

Internal units must be distinguished from provider API units. For example, Adyen documents that certain currencies have digit conventions in their API that differ from ISO. Never rely solely on scale values from the Java library across all adapters. See [Adyen — Currency codes and minor units](https://docs.adyen.com/development-resources/currency-codes).

An adapter should explicitly know:

```text
(provider, API operation, currency_code, adapter_policy_version)
    -> API unit, limits, and representation rules
```

Changing scale between two systems while keeping the currency unchanged is **representation-unit conversion**, not FX. The conversion must be exact or rejected per contract; never truncate fractional digits and drop value. The adapter version used must suffice to explain historical transactions after configuration changes.

In this lesson's examples, the internal convention is USD scale 2 and VND scale 0. These numbers match the amount-representation examples in [Stripe Supported currencies](https://docs.stripe.com/currencies), though they are not a complete configuration for all APIs, countries, or transaction types.

## 6. Enforcing same-currency rules in the Money type

The following Java example intentionally restricts the illustrative product to USD and VND. It is not a global currency catalog.

```java
import java.util.Objects;

enum CurrencyUnit {
    USD(2), VND(0);

    private final int scale;

    CurrencyUnit(int scale) {
        this.scale = scale;
    }

    int scale() {
        return scale;
    }
}

record Money(CurrencyUnit currency, long minor) {
    Money {
        Objects.requireNonNull(currency, "currency");
    }

    Money add(Money other) {
        requireSameCurrency(other);
        return new Money(currency, Math.addExact(minor, other.minor));
    }

    Money subtract(Money other) {
        requireSameCurrency(other);
        return new Money(currency, Math.subtractExact(minor, other.minor));
    }

    boolean isAtLeast(Money other) {
        requireSameCurrency(other);
        return minor >= other.minor;
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other");
        if (currency != other.currency) {
            throw new IllegalArgumentException("CURRENCY_MISMATCH");
        }
    }
}
```

Usage:

```java
Money price = new Money(CurrencyUnit.USD, 10000);
Money fee = new Money(CurrencyUnit.USD, 200);
Money total = price.add(fee); // 10200 USD minor units = 102.00 USD

Money wrongFee = new Money(CurrencyUnit.VND, 200);
price.add(wrongFee);         // CURRENCY_MISMATCH
```

The crucial point is enforcing the check where operations occur, rather than merely reminding developers to be careful. `Math.addExact` and `Math.subtractExact` prevent silent `long` overflow. Value bounds must also be enforced by product rules and storage columns.

`Money` may permit negative values to represent ledger deltas. Payment commands, however, must require positive amounts; fees, discounts, and refunds need separate conditions. Do not equate structural `Money` checks with all command-level business rules.

Do not expose `withCurrency(newCurrency)` keeping `minor` intact as a way to convert. Converting USD to VND must create a result from an explicit FX operation. Zero values must also carry a currency: `0 USD` is not a universal zero that can be added to any currency.

### Receiving numbers from APIs

An API contract may use integer strings for `amountMinor` to prevent precision loss in clients unable to represent all `long` values. The server must still validate syntax, length, range, and currency; passing as a string does not guarantee safety by itself.

If the API accepts decimal strings in major units, specify the decimal separator and precision limits explicitly. For example, `"100.00"` in USD must become exactly `10000` under internal convention. For VND scale 0, `"100.50"` cannot be represented accurately and must be rejected unless a pre-defined business rounding step applies. Never rely on `double`, the server's locale, or truncating casts to decide.

## 7. Keeping currency consistent across an order

A payment flow can use a versioned, immutable intent:

```mermaid
flowchart LR
    A[Client selects product] --> B[Server prices and locks currency]
    B --> C[Payment intent with ID and version]
    C --> D[Approval matches exact content]
    D --> E[Final checks and execution]
    E --> F[Postings and result in same transaction]
    C --> G[Content changes]
    G --> H[New version and re-approval]
```

Every price line, tax, shipping fee, fixed discount, and payment total must have compatible currencies. A percentage has no currency, yet its calculation base and monetary discount cap still do. A `5000 VND` voucher must not subtract `5000` from a USD order.

If a cart allows items listed in multiple currencies, choose one explicit design:

1. Split into separate orders or payment groups per currency.
2. Convert each item through a quoting mechanism to lock the entire obligation in the chosen payment currency.

Never sum the raw integers of lines and attach the first line's currency to the total.

Example execution request referencing only the locked contents:

```http
POST /payment-intents/pi-017/execute
Idempotency-Key: <key-for-this-command>
Content-Type: application/json

{
  "authorizationId": "auth-081"
}
```

The server loads the amount, currency, source wallet, and recipient from the approved intent version. If the API still accepts client-echoed amounts to detect stale views, those fields are used only for matching; never overwrite authoritative data.

Changing the display currency after approval does not alter the intent. If the customer wants to pay in a different currency, create new pricing/quote content, increment the version, and re-run approval per policy. Old grants must bind to intent ID, version, amount, currency, source, and destination so they cannot be reused.

## 8. Multi-currency accounts are separate balance buckets

A customer may hold a multi-currency portfolio, yet each money account in this model holds only one currency:

```text
Lan's portfolio
  account A-USD: USD
  account A-VND: VND
```

Do not store a single row `balance = 10000` and allow changing `currency` via a profile-update API. To support a new currency, create a new account/bucket; to move value, use a same-currency transfer or a properly governed FX operation.

Matching currency alone is not sufficient to commingle all assets. Withdrawable cash, promotional credits, and reward points carry different expirations or spending permissions. If multiple buckets share the VND label with different restrictions, include an asset/bucket type and compatibility policy. Do not treat reward points as cash merely by setting `currency = VND`.

An account's currency must be protected from direct edits using restricted write permissions or triggers/equivalent mechanisms. Do not rely on the UI lacking an edit button. Preserve historical interpretation too: altering registry scale and immediately applying it to legacy balances can change economic value with zero postings.

## 9. Database-level currency constraints

The PostgreSQL example below illustrates a **same-currency** transfer between two accounts within the same tenant. The schema is simplified to focus on compatibility and does not represent an entire accounting system.

```sql
CREATE TABLE currency_definition (
    code VARCHAR(3) PRIMARY KEY,
    internal_scale SMALLINT NOT NULL CHECK (internal_scale BETWEEN 0 AND 9),
    CHECK (code ~ '^[A-Z]{3}$')
);

CREATE TABLE money_account (
    tenant_id UUID NOT NULL,
    account_id UUID NOT NULL,
    currency_code VARCHAR(3) NOT NULL REFERENCES currency_definition(code),
    posted_minor BIGINT NOT NULL CHECK (posted_minor >= 0),
    held_minor BIGINT NOT NULL CHECK (held_minor >= 0),
    debit_enabled BOOLEAN NOT NULL,
    PRIMARY KEY (tenant_id, account_id),
    UNIQUE (tenant_id, account_id, currency_code),
    CHECK (held_minor <= posted_minor)
);

CREATE TABLE same_currency_transfer (
    tenant_id UUID NOT NULL,
    transfer_id UUID NOT NULL,
    source_account_id UUID NOT NULL,
    target_account_id UUID NOT NULL,
    currency_code VARCHAR(3) NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    PRIMARY KEY (tenant_id, transfer_id),
    CHECK (source_account_id <> target_account_id),
    FOREIGN KEY (tenant_id, source_account_id, currency_code)
        REFERENCES money_account(tenant_id, account_id, currency_code),
    FOREIGN KEY (tenant_id, target_account_id, currency_code)
        REFERENCES money_account(tenant_id, account_id, currency_code)
);
```

The `0..9` scale range is an illustrative product limit, not a full ISO definition. The registry must be governed; the three-letter check only validates format.

Two composite foreign keys enforce that the transfer's currency matches both source and target accounts while preserving tenant isolation. A foreign key solely to `account_id` cannot express this rule. Constraints do not replace ownership or debit-permission checks.

Foreign keys also do not make currency immutable in every scenario, such as an account with no referencing rows yet. Column-level `UPDATE` privileges or a dedicated immutability mechanism remain necessary. Never configure cascading currency updates to "sync-fix" all historical records.

Example prepaid-wallet debit guard:

```sql
UPDATE money_account
SET posted_minor = posted_minor - :amount_minor
WHERE tenant_id = :verified_tenant_id
  AND account_id = :source_account_id
  AND currency_code = :intent_currency
  AND debit_enabled = TRUE
  AND :amount_minor > 0
  AND posted_minor - held_minor >= :amount_minor
RETURNING posted_minor;
```

`:intent_currency` comes from the verified intent, never directly from the request body to decide which balance to debit. Exactly one row must be returned. The target update must also match currency and enforce integer bounds; a credit failure must roll back the debit.

The SQL above illustrates only the single-account guard. It does not execute a full transfer, check approvals, or write ledger entries. Multi-row invariants require a shared transaction and consistent concurrency control.

## 10. A complete same-currency transfer flow

The pseudocode below assumes accounts, intents, grants, and ledger reside in the same transactional database:

```text
executeSameCurrencyTransfer(actor, intentId, authorizationId, key):
    requireAuthenticated(actor)
    validateCommandShape(intentId, authorizationId, key)

    begin transaction
        command = canonicalCommand(actor, intentId, authorizationId)
        idem = claimOrLoadIdempotency(actor, operation, key)
        requireSameCommandFingerprint(idem, command)

        intent = lockIntentWithinVerifiedTenant(intentId)
        requireActorMayAccessIntent(actor, intent)

        if idem has a committed result:
            requireActorMayReadResult(actor, idem.result)
            commit and return stored result

        if intent is already POSTED:
            requireCommandMatchesItsExistingPosting(command, intent)
            saveExistingResultForThisKey(idem, intent.posting)
            commit and return existing result

        grant = lockAuthorization(authorizationId)
        lockPermissionStateIfRequired()
        accounts = lockSourceAndTargetInStableOrder(intent)
        lockRequiredLimitCounters()

        requireCurrentObjectPermissions(actor, intent, accounts)
        requireExecutableState(intent)
        requireGrantValidForExactIntent(grant, intent, serverTimeNow())
        require(intent.amount > 0)
        require(source.currency == intent.currency)
        require(target.currency == intent.currency)
        require(allFeesAndFixedDiscountsHaveCompatibleCurrency)
        requireCurrentCurrencyPolicyAllowsOperation(intent)

        consumeLimitsInTheirDeclaredCurrency(intent)
        debitSourceWithCurrencyAndAvailableFundsGuard(intent)
        creditTargetWithCurrencyAndOverflowGuard(intent)
        appendBalancedLedgerEntriesPerCurrency(intent)
        consumeGrantOnce(grant)
        markIntentPosted(intent)
        appendOutboxEventWithMoneyFields(intent)
        saveIdempotencyResult(idem, intent.posting)
    commit
    return committed result
```

Every affected-row check must verify the expected count. If any condition fails, roll back the entire transaction. Never reduce the source balance and only discover in a subsequent transaction that the target has a different currency.

Execution, cancellation, and modification paths must coordinate via locks or versions. If a content change wins before execution, the old version's grant is no longer valid. Once execution commits, never alter the currency of a posted intent to make it look like another transaction.

Limits must carry corresponding units. A limit of "10,000" without a currency could be misapplied to both USD and VND. Per-currency limits must include currency in the counter key. Aggregated converted limits require dedicated rate, timestamp, and rounding policies; never sum raw amounts of different currencies to compare against a single integer.

When locking multiple accounts, pick a stable lock order across all write paths. Deadlock or serialization errors may require retrying the whole transaction using the same business identity. Transactions cannot roll back external payment calls; those require unknown-outcome workflows and separate reconciliation.

## 11. FX is a distinct business operation, not an ad-hoc exception

Converting from USD to VND can be valid when routed through an authorized FX command. Never add a client flag like `allowMixedCurrency: true` to bypass currency checks on standard transfers.

An FX quote can store:

```text
quote_id, quote_version
actor_id, tenant_id
source_account_id, target_account_id
source_currency, source_principal_minor
source_fee_minor, source_total_debit_minor
target_currency, target_credit_minor
rate_value, rate_direction
rounding_policy, pricing_policy_version
created_at, expires_at
status: QUOTED | ACCEPTED | CONSUMED | EXPIRED | CANCELLED
```

Fee fields here are denominated in the source currency. If a product charges fees in another currency, provide a separate Money value for that fee and a properly currencied accounting leg; never leave fee figures unitless.

Exchange rates must carry direction. With a hypothetical rate for illustration:

```text
r = 25,000 VND per 1 USD
source_minor = 10000 USD minor units
source_scale = 2
target_scale = 0

source_major = 10000 / 10^2 = 100 USD
target_minor = round(100 * 25000 * 10^0) = 2,500,000 VND minor units
```

This is not a current market rate. The example omits fee deduction; if fees exist, the quote must clearly state which portion is principal, total debit, and net credit. General formula when `r` is target units per one major source unit:

```text
target_minor = round(
    source_minor / 10^source_scale * r * 10^target_scale,
    rounding_policy
)
```

Do not multiply `source_minor * r` directly while ignoring both scales. Use exact decimals or a controlled rate representation; never use floating point to determine the credited amount.

At execution, the server verifies the quote belongs to the exact subject, tenant, accounts, currency direction, amounts, version, expiry, and unconsumed state. Expired quotes must not be silently swapped for a new rate while reusing old acceptance. The flow must request a new quote or adhere to pricing terms clearly defined by the product.

### Two-currency accounting

The ledger invariant still applies **per currency**. Illustrative signed-delta example, before fees:

| Currency | Bucket/account | Delta in major units |
| --- | --- | --- |
| USD | Source wallet | -100 USD |
| USD | FX USD counterparty account | +100 USD |
| VND | FX VND counterparty account | -2,500,000 VND |
| VND | Target wallet | +2,500,000 VND |

```text
sum(delta_USD) = 0 USD
sum(delta_VND) = 0 VND
```

This is a logical counterparty model; actual account names and debit/credit conventions depend on the chart of accounts. Never calculate `-100 + 2500000` and call that a variance to offset.

If both FX legs reside in the same transactional system, commit them together. If one leg sits at an external provider, proper state machines, idempotency, business compensation/reversal, and reconciliation are required. Never mark completed when only one leg finished, or assume database rollback reverses external actions.

## 12. Callbacks and reconciliation must verify currency

A valid signature proves an event came from the proper source; it does not prove the event paid the exact obligation under processing. A callback may belong to another transaction, another merchant account, or a wrong-currency charge.

Before fulfilling an order, the system must:

1. Authenticate the callback source per provider mechanism and deduplicate the event.
2. Look up the exact transaction using the server-bound provider reference.
3. Verify the corresponding merchant/provider account, environment, and tenant.
4. Check the monetary status required to fulfill; authorized-only status does not necessarily mean captured/paid.
5. Normalize the amount from API units using the exact adapter and operation.
6. Compare the **captured amount and currency** against the locked intent.
7. Commit the outcome, ledger, and state transition under duplicate-prevention protocol.

If an order charges 100 USD yet the provider settles in VND after conversion, reconcile the customer obligation against the USD charge. The VND settlement belongs to a separate settlement/FX reconciliation step. Never take net settlement after fees to compare directly against the gross order price and conclude an underpayment.

On mismatch, preserve evidence and route to a discrepancy/reconciliation state; never auto-mark paid and never auto-convert with a fresh rate to "let it pass." Nor should actual funds captured externally be ignored simply because internal fulfillment rejected it.

For product-supported partial payments, sum valid payments in the obligation's currency and guard remaining balance inside a transaction. Callbacks of 40 USD and 60 VND do not make 100 USD. If multi-currency payment is an intentional feature, each portion must be converted/linked under an explicit contract, never by adding raw amounts.

## 13. Refunds, vouchers, and background jobs

### Refunds

Refunds bind to the original transaction and the defined currency of the refund obligation. If 100 USD was captured and settled in VND, do not automatically issue a `100 VND` refund merely because the settlement bank account uses VND.

```text
refund.currency = original_charge.currency
sum(committed_refunds_in_that_currency) <= refundable_amount
```

This is the example's same-currency refund rule. If the customer is meant to receive a different currency, design it as an FX-enabled refund operation with corresponding approvals. Never relabel the original refund amount.

Two concurrent refunds must safely contend for the remaining refundable amount. Per-request idempotency does not stop two requests with different keys from collectively exceeding the remainder; total caps and business postings must guard it.

### Vouchers and promotional limits

Fixed-amount vouchers must carry a currency. Percentage vouchers must apply to a valid monetary base, with caps represented as Money. Never share a campaign budget of `100000` across multiple currencies without units or conversion policy.

### Queues, batches, and caches

Events, refund jobs, and reconciliation files must transmit or reference complete Money structures. Never emit only `amount = 10000` and leave consumers to take currency from locale or current defaults.

```json
{
  "eventId": "evt-017",
  "paymentIntentId": "pi-017",
  "intentVersion": 3,
  "amountMinor": "10000",
  "currency": "USD",
  "moneyPolicyVersion": "money-v1"
}
```

Consumers check the version and authoritative data before producing monetary effects. Quote caches or cart totals must include currency identifiers and pricing versions in their cache keys. Caching solely by `product_id` can return an integer price belonging to another currency.

A CSV containing only an `amount` column is insufficient for multi-currency data. Exports need currency and unit conventions; imports must reject ambiguous rows rather than filling in a default currency. Group reports by currency, and ensure converted totals include rate metadata and are never written back into balances.

## 14. Idempotency must detect currency switches

A reasonable idempotency scope is:

```text
(verified_tenant_id, authenticated_actor_id, operation, idempotency_key)
```

The content fingerprint includes the intent, version, source/destination, and any Money values definable by the command. For FX, include quote ID/version and corresponding binding details. If execution takes only intent ID and authorization ID, the server binds the result to the intent's immutable contents rather than relying on an arbitrary client-supplied currency.

Do not include client-chosen currency in the scope in a way that lets the same key turn from USD to VND into a valid new command. Within a stable scope, reusing a key with different content must return a conflict and not execute.

| Subsequent request | Required behavior |
| --- | --- |
| Same scope/key and same committed content | Return prior result; create no new posting |
| Same scope/key, different currency or amount | Conflict; do not apply new content |
| Different key, same completed intent | Do not create a second payment |
| Same key, different subject | Must not read the original subject's result |
| Duplicate callback for same provider event | Do not credit or fulfill order again |

Before returning a cached response, still authenticate and check read permissions. When the first attempt committed yet its response was lost, retries must return the result in the original currency—never recalculate using current default currency.

Unique constraints per intent or business identifier stop clients from swapping keys to re-execute. For products supporting multiple captures or partial refunds, identify each step clearly and protect totals separately. Expiration of idempotency key retention must not remove business-level guards.

## 15. Logic attack test specification

The cases below guide test construction during implementation and are not a report of executed tests. Each case must observe responses as well as balances, ledger entries, intent/grant states, limits, and relevant inbox/outbox records.

| Test case | Action | Required outcome |
| --- | --- | --- |
| Valid same currency | Transfer 10 USD between two authorized USD wallets | Correct balances; single posting; balanced USD ledger |
| Same number, different currency | Order 10000 USD minor, callback 10000 VND minor | Do not mark order paid; route mismatch to reconciliation |
| Cross-currency ends | Transfer USD to VND via standard endpoint | Rejected; neither balance changes |
| Missing currency | Send amount without currency on Money-requiring API | Rejected; does not default by locale |
| Unlisted currency | Valid three-letter code not supported by product | No new transaction created with that code |
| Edit after approval | Change currency on new intent version, use old grant | Grant invalid for new content |
| Display switch | Switch display locale/currency before execute | Obligation currency unchanged |
| Different-currency voucher | Apply 5000 VND voucher to USD order | Does not subtract 5000 from USD amount |
| Comparing unlike Money | `USD(10000).isAtLeast(VND(10000))` | Mismatch error; does not return true just because integers match |
| Bad precision | VND scale 0 receives `100.50` | Reject imprecise representation |
| Different provider units | Wrong adapter scale used for an operation | Mismatch detected; payment not finalized |
| Retry changing currency | Same scope/key with different money content | Conflict; no new posting |
| New key, old intent | Pay an already-completed intent again | No second debit |
| Wrong-currency refund | Capture USD, request VND refund via standard refund | Rejected; no wrong-currency refund created |
| Concurrent refunds | Two requests with different keys exceed remaining balance | Only valid refundable amount commits |
| Wrong merchant callback | Event with valid signature but wrong linked account | Not attached to the order under inspection |
| Cross-currency cache | Two users view same product in USD and VND | Does not reuse amount from the other currency |
| Reversed FX direction | Swap source/target or direction of quote | Quote not used for execution |
| Expired FX | Quote expires before execution gate | Does not silently execute at a new price |
| Failure after debit | Inject failure before credit or ledger write | Full rollback in single-database model |
| Different tenant/permission | Same currency, unauthorized source wallet | Rejected; no balance change |

Properties to verify:

```text
add(Money(C1, a), Money(C2, b)) is valid only if C1 = C2
every entry's currency matches its receiving account
each ledger transaction has sum(delta) = 0 per currency
every same-currency transfer has source.currency = target.currency
commands rejected for mismatch leave no partial monetary effect
retries never alter currency or add effects to a committed operation
```

Concurrency tests use barriers or transaction orchestration to reproduce races. Test composite constraints by attempting invalid inserts directly against the test database rather than only mocking Java validation. For adapters, use fixtures with explicit units and operations; passing a USD case does not prove other currencies work right.

## 16. Observability and reviewing a design

Structured logs should include actor/workload, tenant, intent ID/version, account ID, amount, currency, adapter/quote version, posting ID, and rejection reason. Each currency role needs a distinct name such as `charge_currency` or `settlement_currency`; never log a generic `currency` field whose meaning shifts by service.

Internal error codes can include `CURRENCY_MISMATCH`, `UNSUPPORTED_CURRENCY`, `AMOUNT_SCALE_INVALID`, `QUOTE_TERMS_CHANGED`, and `PAYMENT_CURRENCY_MISMATCH`. External API messages must avoid leaking unauthorized wallet details. Never log access tokens, callback verification secrets, or full sensitive payment details.

Track mismatch rates per endpoint/provider, currency changes after approval, callbacks with valid signatures but mismatched contents, and currency-grouped total reports. A surge of mismatches can indicate an attack or an adapter bug; preserve evidence to tell them apart before making manual money adjustments.

When reviewing code, identify these six points:

1. From which source are each amount's currency and unit determined?
2. Where do addition, subtraction, and comparison reject incompatible amounts?
3. What mechanism keeps approved contents immutable and protects account currency?
4. Does the transaction boundary enclose all checks and all monetary effects?
5. How do FX, callback, refund, and idempotency flows retain links to the original transaction?
6. What data evidence proves wrong-currency requests never reach the ledger?

Mixed currency prevention requires preserving the exact meaning of money across every processing step. When amount, currency, unit, and business version are bound from creation through commit, swapping a currency code in a request is no longer enough to change the economic value of a transaction.

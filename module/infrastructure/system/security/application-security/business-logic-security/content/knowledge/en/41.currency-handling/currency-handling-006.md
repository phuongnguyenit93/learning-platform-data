# Currency display consistency

## 1. Displaying money is part of business correctness

In the **Currency Handling** chapter, currency display consistency means that everywhere an amount is presented, it preserves the exact **value, currency, unit, and business meaning** of that amount. Separators, language, and symbol placement may change by locale; the amount actually confirmed, charged, or refunded must remain consistent with authoritative data.

For example, for the same amount worth 1,234.56 USD:

| Illustrative presentation | Meaning |
| --- | --- |
| `1,234.56 USD` in en-US formatting | One thousand two hundred thirty-four USD and 56 cents |
| `1.234,56 USD` in vi-VN formatting | Same value and currency |
| `1.234,56 VND` | A different currency; not merely a locale change |
| `123.456 USD` when separators are misread | Can be misunderstood as a different value |

Examples in this lesson prefer ISO codes to make units unambiguous. Actual strings produced by formatting libraries may differ in symbols, spacing, or code placement depending on locale data and runtime version.

A display defect can lead to business consequences:

- The customer sees a total in one currency yet is charged in another currency.
- An approver perceives an expense as small because decimals or units were obscured.
- A refund API re-parses a formatted string and refunds the wrong amount.
- A stale quote stays on screen while the confirmation request uses a newer one.
- A receipt or report pairs one transaction's number with another transaction's symbol.

Within business logic security, the goal is protecting the monetary pair and target object that the user or approver confirms, while preventing presentation data from becoming an avenue to alter amounts, swap currencies, or bypass approvals.

## 2. Invariants to preserve from quote to receipt

An authoritative monetary amount consists minimally of:

```text
Money = (amountMinor, currency, unitScale)

Decimal value = amountMinor × 10^(-unitScale)

Example:
    (123456, USD, 2) → 1234.56 USD
    (123456, VND, 0) → 123456 VND
```

`unitScale` describes how to interpret the storage unit in the data contract. It must come from server-controlled metadata or snapshots, not arbitrary client selection. Never assume every amount has two decimal places.

Key invariants:

1. The amount and currency of a display element must come from the exact same object and data version.
2. Changing locale changes presentation only, never `amountMinor`, `currency`, or `unitScale`.
3. Confirmed money must match the authoritative snapshot referenced by the confirmation action.
4. Changes to charges, fees, or currency material to approval must pass through re-confirmation/re-approval per policy.
5. Actual data sent to providers and recorded outcomes must match the locked payment intent.
6. Receipts and history read from actual recorded transactions, never recalculated from the current cart or live exchange rates.

"Consistency" does not require every screen to show identical strings. An English email and a Vietnamese screen may use different separators, yet must explain the exact same money tuple and business action.

## 3. Separate monetary data from presentation strings

### 3.1. Structured data contract

An illustrative quote response:

```json
{
  "quoteId": "quote-421",
  "version": 7,
  "charge": {
    "amountMinor": "1050",
    "currency": "USD",
    "unitScale": 2
  },
  "breakdown": {
    "subtotalMinor": "1000",
    "feeMinor": "50"
  },
  "pricingPolicyVersion": "pricing-v3",
  "moneyMetadataVersion": "money-metadata-v2"
}
```

In this example, subtotal and fee share currency/scale with `charge` per the response contract. If components use different currencies, provide separate Money objects and explicit conversion rules; never add integers of different units.

`amountMinor` is transmitted as an integer string so layers do not accidentally lose precision using bounded numeric types. Clients must use an appropriately exact numeric representation rather than converting the string to floating point and assuming integrity remains intact. Structured inputs must still undergo type, range, and size validation on receipt.

Server-generated display strings may accompany the payload, yet must belong to the exact same snapshot and locale. They do not replace Money fields in machine protocols and must never act as authoritative amounts for payment APIs.

### 3.2. Do not reverse-parse display strings to create transactions

Flows like the following are error-prone:

```text
"1.234,56 USD"
    → strip dots/commas by assumption
    → parseDouble
    → send amount to refund API

"$100.00"
    → guess USD from the $ symbol
    → create payment
```

Separators vary by locale; symbols can apply to multiple currencies; Unicode whitespace and negative formatting also vary. Human-readable strings are not money-storage contracts.

A refund API should accept the payment identity and an amount in a well-defined representation, or a narrowly scoped full-refund command. The server reads currency from the original payment and checks permissions, state, remaining refundable balance, and operation atomicity.

If the product needs user monetary input, treat that as a dedicated **input** flow: publish the locale/convention, parse strictly, validate ranges, and display the normalized result before confirmation when needed. Never run a multi-locale guessing parser on strings copied from arbitrary screens.

## 4. Locale, currency codes, and currency roles

### 4.1. Locale does not authorize switching currencies

Locale governs details like separators, digits, symbol placement, and negative signs. Currency determines the monetary unit. Both parameters must be passed separately to formatters.

A user viewing the app in Vietnamese may still be paying in USD. Never use `Locale.getDefault()` or browser language to re-infer an order's currency. Nor is the list of UI locales an allowlist of payable currencies.

### 4.2. Symbols must be unambiguous at decision points

Showing only `$` can be ambiguous in a system supporting multiple dollars. On confirmation, approval, refund, or receipt screens, show clear currency codes such as `USD`, `CAD`, or context-appropriate full names. The code must sit tightly with the amount, not tucked in a corner easily overlooked.

Unicode CLDR describes locale-based currency formatting and combining symbols with ISO codes to resolve ambiguity. Adding clear codes can preserve native number formatting. See [Unicode TR35: Numbers — Currency Formats](https://www.unicode.org/reports/tr35/tr35-numbers.html).

Example confirmation layout:

```text
Items:                   10.00 USD
Buyer fee:                0.50 USD
Total to be charged:     10.50 USD

[Confirm payment 10.50 USD]
```

The values above come from the exact same snapshot. Button label, total display, accessibility text, and confirmation request must all reference that snapshot.

### 4.3. Distinguish charge amount, estimate, and settlement amount

| Information type | What must be made clear |
| --- | --- |
| Charge currency | Which currency the customer is actually being asked to pay |
| Display conversion | Whether the displayed conversion is an estimate or a committed quote |
| Settlement currency | Settlement unit with merchant or provider |
| Reporting currency | Converted unit used for reporting |

Example using a **hypothetical rate for illustration only** of 25,000 VND/USD:

```text
Total to be charged:     10.50 USD
Estimated conversion:    262,500 VND
Illustrative rate:       25,000 VND per 1 USD
```

Estimates must be clearly labeled as estimates and kept separate from the actual charge. If the product genuinely switches to charging VND, issue an authoritative VND quote with corresponding fee policy, expiry, and confirmation. Never swap the USD label to VND on the same amount and treat it as converted.

Never display the merchant's net payout after fees as if it were the total the customer pays. A single transaction may involve multiple valid amounts; each needs a label identifying its role and fee bearer.

## 5. Rounding and precision must have an owner

### 5.1. Formatters do not decide payment prices

Formatting libraries can round to configured decimal digits. If a screen rounds a 10.49 USD total to 10 USD while the server charges 10.49 USD, the displayed string fails to reflect the confirmed charge accurately.

At confirmation or approval points, display the full precision actually charged or disbursed by business logic. Compact formats like `1.2M` or `1.2K` suit only contexts allowing approximation; full values are needed wherever decisions are made.

ECMA-402 defines formatting parameters and currency digits for `Intl.NumberFormat`. A formatter's defaults are not the application's pricing policy. When implementing in browsers, configure formatting per currency contract and test across supported runtimes. See [ECMA-402: NumberFormat Objects](https://tc39.es/ecma402/2026/#numberformat-objects).

### 5.2. Line items and totals must reconcile

Internal item prices, taxes, or exchange rates may have higher precision than the final charge. Pricing policy must decide whether rounding occurs per line or after summing, then output an authoritative breakdown.

Never let the frontend round lines independently while the backend rounds the total differently. A screen whose lines visually add to 10.50 USD yet shows a 10.51 USD total must be explained by rules and valid adjustments, never by an arbitrary "plug adjustment" line.

The safer flow is for the server to compute prices and fees under a versioned policy, create a snapshot of lines and total, and let channels format that data only. If payment-method cash rounding applies, distinguish that adjustment from a formatting error and include it in the confirmed total.

### 5.3. Historical data preserves original units

Never read an old payment's integer and apply a newly changed storage unit from global configuration. Store necessary metadata or immutable version references to read historical amounts accurately.

Changing translations, separators, or symbol placement may change appearance only. Changing scale, currency, or pricing rules changes monetary meaning and must be governed at the business layer.

## 6. Java example: formatting from a Money snapshot

The Java 17 example below accepts minor-unit integers and scale from a snapshot. The formatting function handles presentation only; selecting currency, pricing, and authorization checks belong to upstream business flows.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.text.DecimalFormat;
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;
import java.util.Objects;

final class MoneyDisplay {
    record MoneySnapshot(
        BigInteger amountMinor,
        String currency,
        int unitScale
    ) {
        MoneySnapshot {
            Objects.requireNonNull(amountMinor);
            Objects.requireNonNull(currency);

            if (!currency.matches("[A-Z]{3}")) {
                throw new IllegalArgumentException("INVALID_CURRENCY_CODE");
            }
            // Value bounds of the illustrative product, not all systems.
            if (unitScale < 0 || unitScale > 9
                    || amountMinor.abs().toString().length() > 30) {
                throw new IllegalArgumentException("INVALID_MONEY_RANGE");
            }
        }
    }

    static String formatExact(MoneySnapshot money, Locale displayLocale) {
        Objects.requireNonNull(money);
        Objects.requireNonNull(displayLocale);

        BigDecimal value = new BigDecimal(
            money.amountMinor(), money.unitScale()
        );

        NumberFormat candidate = NumberFormat.getCurrencyInstance(displayLocale);
        if (!(candidate instanceof DecimalFormat format)) {
            throw new IllegalStateException("UNSUPPORTED_FORMAT_PROVIDER");
        }

        format.setCurrency(Currency.getInstance(money.currency()));
        format.setMinimumFractionDigits(money.unitScale());
        format.setMaximumFractionDigits(money.unitScale());
        format.setMaximumIntegerDigits(30);
        format.setRoundingMode(RoundingMode.UNNECESSARY);
        format.setGroupingUsed(true);

        return format.format(value) + " [" + money.currency() + "]";
    }
}
```

Illustrative invocation:

```java
var money = new MoneyDisplay.MoneySnapshot(
    new BigInteger("123456"), "USD", 2
);

String vi = MoneyDisplay.formatExact(money, Locale.forLanguageTag("vi-VN"));
String en = MoneyDisplay.formatExact(money, Locale.US);
```

Both strings may differ in symbols and separators, yet both represent 1,234.56 USD. The ISO code is appended so output does not rely solely on the symbol chosen by the locale. Combining codes and symbols in real UIs can be tailored to layout and locale libraries.

Key practices to uphold when applying:

- Construct `BigDecimal` directly from integer and scale; never go through `double`.
- Set currency and fraction digits explicitly from a controlled snapshot.
- Instantiate formatters per call so mutable state is never shared across requests.
- Use `DecimalFormat` to format `BigDecimal` directly; the example rejects other providers instead of assuming every `NumberFormat` shares identical capabilities.
- `UNNECESSARY` catches cases needing rounding outside this function's contract; it does not replace pricing-step rounding policies.
- The 30-digit limit and `0..9` scale are example choices; production must align with data contracts and product bounds.

In Java, `setCurrency` does not automatically update fraction-digit limits. Nor is `NumberFormat` guaranteed to be thread-safe when shared without synchronization. See [Java SE 21 NumberFormat documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/NumberFormat.html).

This function does not prove a currency is authorized for payment or that the scale is business-valid: the caller must provide an authoritative snapshot. If a historical currency code is unsupported by the formatting runtime, provide a verified fallback display path preserving exact decimals and the original code, or state that it cannot be formatted. Never swap to another currency for convenience.

On the frontend, verify that libraries can accept and retain the exact numeric representation returned by the API. Never convert very large integers into insufficient-precision number types just to call a formatter. A formatter running without throwing does not prove input precision survived intact.

## 7. Protecting the version the user confirms

### 7.1. One version per confirmation

Suppose the screen shows quote `quote-421/version=7` with a total of 10.50 USD. Fees then update, and the server creates version 8 totaling 11.00 USD. If the confirm button still displays 10.50 while the request implicitly grabs the latest version, the user confirms one amount and gets charged another.

A narrow confirmation API can accept:

```http
POST /orders/order-123/confirm-payment
Idempotency-Key: confirmation-key
Content-Type: application/json

{
  "quoteId": "quote-421",
  "expectedQuoteVersion": 7
}
```

The server looks up the quote within the caller's authorized scope and verifies the order link, expiry, state, and current version. If version 7 is no longer acceptable, return a conflict/re-quote requirement per contract so the UI redisplays and asks for confirmation.

Never silently switch to version 8 and still treat the click from version 7 as consent for the new amount. If policy allows holding old prices within a validity window, version 7 must remain a valid server-verified snapshot rather than data resent by the client.

### 7.2. Illustrative transaction flow

```text
+ Receive quoteId + expectedVersion + idempotency key
+ Authenticate caller and determine tenant from trusted source
+
+ BEGIN
+   Claim idempotency key within operation scope
+   If result already exists: check permissions, return exact prior result
+
+   Lock/version-check quote and order objects
+   Verify ownership, state, expiry, approvals
+   Verify expectedVersion per confirmation policy
+
+   Retrieve amount/currency/scale and breakdown from snapshot
+   Check currency policy and route at effective point
+   Create payment intent bound to immutable snapshot
+   Write outbox and idempotency result
+ COMMIT
+
+ Worker dispatches payment intent's amount to provider
```

The transaction guards local state; provider calls need their own idempotency and outcome handling. A UI change after commit must never cause the worker to reread new prices from the cart and alter the charge.

Confirmation fingerprints must bind the command to the exact quote, version, order, and involved objects. If the API takes a money tuple, the canonicalized tuple must also be bound and matched against authoritative data. Never hash just the string `"10.50 USD"` as monetary identity: changing locale can change the string even when the value did not change.

### 7.3. Consent and evidence

Persist quote ID/version, money tuple, meaningful breakdown, confirmer, approver when required, timestamp, and policy version. This evidence helps explain what decision was accepted.

From a single request alone, the server cannot prove the user literally read every pixel in the browser. The engineering goal is binding actions to authoritative data and designing reliable UIs on supported clients. Client-supplied screenshots or `displayedTotal` fields do not replace that check.

If using signed quotes, the server must still check subject scope, expiry, state, and replay protection. A signature does not by itself stop a valid quote from being applied to the wrong order or confirmed multiple times.

## 8. Consistency across channels and points in time

| Presentation point | Data source to use | What must be clarified |
| --- | --- | --- |
| Product listing | Listed price or versioned pricing data | Base price or inclusive of fees/taxes |
| Cart | Current pricing snapshot | Whether provisional and still subject to change |
| Confirmation screen | Effective quote being confirmed | Actual total to charge, currency, and fees |
| Approval screen | Versioned content requiring approval | Target object, amount, and decision authority |
| Payment intent/provider | Locked money tuple | Route and adapter currency unit |
| Receipt | Actual recorded payment | How much was charged/refunded, in which currency |
| Reports | Transaction data and reporting rules | Transaction currency vs. converted currency, rate timestamp |

Product listing prices do not always have to equal the final confirmed total if valid fees or configuration changes apply. Clearly present transitions and require confirmation once all details are known. The invariant breaks when material terms silently change while a prior action still authorizes the new amount.

### 8.1. Reconciling with providers

Before sending requests, adapters must map the money tuple to the exact currency and unit required by the provider route. Scaling errors must never be resolved by altering display strings to match the wrongly sent number.

When receiving callbacks or querying results, authenticate the source and then match payment ID, merchant, amount, and currency against the corresponding payment intent. A signed callback with the wrong currency must never automatically flip a payment to `PAID`.

On mismatch, store evidence and route to exception/reconciliation handling. Neither ignore external funds that may have moved nor silently edit the payment intent's currency to match the callback.

### 8.2. Receipts and refunds

Receipts read captured or refunded amounts from recorded transaction data, never reconstructed from current product prices. Changing language may reformat historical amounts, yet never recalculates rates or fees to alter original values.

A refund needs clear labeling, such as `Refund amount: 10.50 USD`. If screens show signed numbers, maintain conventions consistent with the view type: a balance-movement line represents a refund differently from a positive refund command. Never strip negative signs with `abs()` merely to make the UI look uniform.

Refunds retain the original payment's currency per business contract. If a product supports payouts in a different currency, represent it separately with dedicated conversion and approval rules rather than logging it as an in-place refund.

## 9. Frontend, caching, and shared state

### 9.1. Avoiding mixing data from two responses

A UI race can happen when a user switches currencies or quantities rapidly:

```text
+ Send request A for old-version USD quote
+ Send request B for new-version VND quote
+ B returns first: updates VND label and new total
+ A returns later: overwrites only the amount portion with old USD price
+ Screen shows amount from A paired with currency from B
```

The UI should treat a quote as an atomic immutable object and update total, currency, breakdown, version, and confirmation-button state together. Discard responses no longer matching the current selection; old requests can be aborted to reduce work, yet response/version checks remain necessary.

Without a consistent quote, never enable the confirm button with stitched data. The server must still validate versions since any frontend guard can be bypassed or run on outdated clients.

### 9.2. Caches must not mix amounts or viewers

Display-string cache keys must include the source data and every configuration that actually affects output—such as tenant/data scope, quote or payment ID, version, locale, and presentation version. If caching by value instead of ID, include full amount, currency, and scale.

Never cache numeric strings alone and pair them with currency pulled from separate state. Never key caches solely on `productId` when products have multiple price lists or currencies by store.

Caches or CDNs holding private values must enforce corresponding access controls. Even a properly formatted monetary string is a data leak if served to someone unauthorized to view the order.

### 9.3. Do not share mutable formatters arbitrarily

A singleton formatter whose currency is set to USD by request A, then VND by request B, and then formatted by request A can emit wrong labels. Digit counts and rounding settings can bleed across too.

Create formatters per request/call or use verified thread-local/synchronized storage. A formatter-cache design must ensure callers cannot mutate cached instances and cache keys include all parameters, not just locale.

### 9.4. Never take authoritative money from DOM or browser storage

Values in text nodes, hidden inputs, or `localStorage` can be tampered with. APIs must reference server data and check consistency rather than accepting `totalFormatted` as proof of an amount.

Render monetary strings and labels with appropriate text-rendering/escaping mechanisms. Merchant-supplied display metadata must not inject HTML to hide units, insert fake figures, or alter confirmation-screen structure. Currency names and canonical codes at decision points should come from controlled sources.

## 10. Layout, accessibility, and signs of amounts

### 10.1. Do not lose units on small screens

On mobile, high zoom, or narrow table columns, currency codes and negative signs can get clipped while digits stay visible. At decision points, never apply ellipsis truncation that turns `10.50 USD` into `10.50`, or makes a negative amount look positive.

Keep amount and unit grouped together, allow intentional line wrapping when needed, and test with long values. Tooltips may provide supplemental detail, yet should never be the sole place displaying currency or fractional digits of a confirmed amount.

Red/green coloring alone is insufficient to convey credits, debits, or refunds. Use explicit labels and sign formatting. If using accounting parentheses for negative numbers, ensure context and assistive technologies preserve that meaning.

### 10.2. Visual content and screen-reader content must express the same amount

A button displaying `Pay 10.50 USD` while its `aria-label` still reads `Pay 10 USD` creates two conflicting meanings. Screen-reader text, totals, and button labels should be generated from the exact same snapshot and formatting/semantic rules.

Full currency names can help listeners understand clearly, provided they never contradict the displayed code. When a quote updates, live announcements should state the new amount and that re-confirmation is required.

### 10.3. Bidirectional text and Unicode whitespace

Some locales use right-to-left scripts or directional characters inside formatted strings. Do not arbitrarily strip all invisible Unicode characters assuming strings will turn out cleaner. Layouts should isolate monetary spans with proper bidi controls and test digit, sign, and currency ordering across supported locales.

Conversely, never accept user-injected control characters inside canonical currency codes. Machine inputs and localized outputs have distinct contracts: API codes may demand strict ASCII, while valid formatters may emit non-breaking spaces.

String tests should know when whitespace represents an acceptable formatting variation. Never run a "strip all punctuation and whitespace" normalizer to compare two amounts, as that can also strip meaningful minus signs or decimal points.

## 11. Auditing and reconciling consistency

Traceability data for a confirmation or approval should connect every step:

```text
+ quote_id / quote_version
+ order_id / payment_intent_id
+ amount_minor / currency / unit_scale
+ breakdown and meaningful pricing version
+ actor / approver / decision timestamp
+ idempotency scope and operation links
+ provider transaction ID / actual outcome
```

Locale, presentation version, and message template ID may also be stored for investigation. They explain how information was rendered, never replace canonical monetary data, and need not become business identity fields when only presentation changes.

Never log payment tokens, secret keys, or full sensitive data purely for display debugging. For untrusted data, limit length and escape per log format; a label containing injected control characters must not forge new audit lines.

Useful reconciliations:

| Reconciliation | Discrepancy to detect |
| --- | --- |
| Confirmed quote vs. payment intent | Wrong version, amount, currency, or scale |
| Payment intent vs. outbound provider request | Currency/unit mapping error or wrong route |
| Provider outcome vs. recorded transaction | Actual capture differs from expected amount |
| Payment/refund vs. receipt | Receipt uses current pricing or wrong transaction type |
| Canonical money data vs. display channels | Channel uses wrong locale, non-contract rounding, or drops units |

Role-distinct fees, conversions, and settlements require role-specific reconciliation rules; never compare two numbers in different units and treat the difference as a bug. For asynchronously updated records, reconcile at matching states or cutoffs to separate latency from true discrepancies.

If the wrong amount has already been charged, fixing a display template fixes only future output. Identify affected transactions, preserve history, and process adjustments through workflows with proper permissions, limits, and evidence. Never alter an old payment record to match what was mistakenly displayed.

## 12. Testing logic attacks and presentation defects

### 12.1. Scenario matrix

| Scenario | Result to prove |
| --- | --- |
| Switch locale vi-VN to en-US | Money tuple and amount sent to provider do not change |
| Multiple dollar types in a table or flow | Currency is explicit, not relying solely on `$` |
| VND/JPY scale 0 and USD scale 2 under test config | Integers interpreted in exact units; never defaults to two decimals |
| Large amount exceeding precision of frontend numeric type | No digits lost across API and formatter |
| Total has fractions, screen uses compact notation | Decision point still shows full value and exact currency |
| Fee/tax lines require rounding | Breakdown and total follow the same locked policy |
| Request currency differs from quote yet both are supported | Does not create payment with mismatched source pair |
| Tamper with `totalFormatted`, DOM, or hidden field | Does not alter authoritative amount |
| Caller uses another tenant's quote | Rejected; leaks no amounts or receipts |
| Use stale quote version when price/fee changed | Server enforces version policy and requires re-confirmation when needed |
| Two quote responses arrive out of order | Never mixes amount/currency/version across responses |
| Cache same product across different tenants/currencies | Never returns wrong amount or private data |
| Two concurrent requests use shared formatter with different currencies | No symbol, scale, or sign leaks from the other request |
| Same idempotency key, swapped quote or money tuple | Command conflict; no new effect |
| Retry after payment committed yet response lost | Returns prior result if authorized; no double charge |
| Provider adapter uses wrong scale | Caught by contract tests and reconciliation; never masked by relabeling |
| Callback with valid signature but wrong amount/currency | Not auto-marked succeeded; exception evidence kept |
| Product price changes after payment | Receipt still reflects the executed transaction |
| Refund a historical payment under a new locale | Source amount/currency preserved; formatting only changes |
| Negative amounts, accounting style, or refunds with distinct labels | Sign and business direction never lost or inverted |
| Mobile, high zoom, narrow tables | Sign, currency, and fractions not clipped at decision points |
| Screen reader and visible text | Express the same total, currency, and action |
| Right-to-left locales or Unicode whitespace | Number/currency order and grouping clear; no meaning-breaking filter |
| Merchant-supplied name/label contains markup or control chars | Cannot inject content altering monetary interpretation |
| Report uses converted currency | Labeled clearly with rate timestamp and link to original currency |

For version-conflict or out-of-order response tests, use synchronization points to reproduce the race order reliably. For shared formatters, sequential tests cannot prove race safety.

API tests should inspect both persisted data and call counts/payloads sent to mocked providers. UI tests must check actual layout and accessibility content; merely asserting a string contains `USD` does not prove the currency was not clipped off-screen.

### 12.2. Properties to preserve

```text
+ For the same Money snapshot, changing locale does not alter business amounts.
+ For the same quote/version, UI components read from the same source data.
+ Currency changes cannot occur merely by changing display symbols.
+ Confirmation produces effects solely from the server-accepted snapshot.
+ Replaying the same operation never increases charge/refund counts.
+ Receipts never change values when current price lists or rates change.
```

Do not define correctness by re-parsing rendered strings to compare numbers, because the parser itself can hide locale or symbol bugs. Verify canonical values at the domain layer, formatting outputs on representative cases plus layout/semantics, and actual outbound payloads at integration boundaries.

Some strings may shift across runtime or locale-data upgrades, such as symbols and whitespace. Separate monetary-invariant checks from versioned presentation checks, and review output changes on decision-critical screens carefully rather than blindly updating all snapshot tests on diffs.

## 13. Designs prone to divergence

| Symptom | Consequence | Fix |
| --- | --- | --- |
| Inferring currency from locale | Changing language alters monetary meaning | Take currency from source object; locale formats only |
| Showing ambiguous symbols alone | Users or approvers misread units | Show clear currency codes or names at decision points |
| Formatting via floating point after exact API delivery | Loses precision before rendering | Keep exact representations end-to-end |
| Submitting formatted strings for server re-parsing | Confuses separators, symbols, and scale | Use structured Money contracts |
| Frontend recalculates totals and fees separately | Displays different amount than server charges | Use authoritative pricing snapshot |
| Amount and currency held in separate state/cache | Mixes labels and prices across versions | Update atomically by quote snapshot |
| Confirmation request says "use latest price" | Stale click silently approves new amount | Bind quote/version and expiration policy |
| Singleton formatter mutated per request | Bleeds currency, scale, or rounding across users | Avoid shared mutable state or synchronize properly |
| Receipt recalculated from current cart | Distorts transaction history | Read recorded payment/refund |
| Editing labels to match mis-sent provider amount | Hides integration bug, retains real money mismatch | Keep evidence and remediate affected transactions |

A display flow succeeds when it cleanly connects **the calculated amount, confirmed information, payment intent, provider request, and receipt**. Each step may render differently across languages, yet amount, currency, version, and business meaning must hold true across every boundary.

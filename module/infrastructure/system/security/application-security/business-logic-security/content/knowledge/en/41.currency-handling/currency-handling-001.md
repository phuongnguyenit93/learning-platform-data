# Currency allowlist

## 1. Why is currency selection a security rule?

In the **Currency Handling** chapter, a currency allowlist is the set of currencies that the system permits for **an operation within a defined context**. For example, one store may be allowed to accept VND payments through a specific provider route, while another store is allowed to accept USD. The permission to use a currency does not automatically transfer from one store to another.

If an API only checks whether the `currency` field has three characters or is recognized by a library, a user can select a currency that the product, store, account, or payment route does not support. The flaw is even more severe if the system takes the amount from the order while taking the currency from the user's request.

```json
{
  "orderId": "order-123",
  "amountMinor": 100000,
  "currency": "USD"
}
```

Suppose the order has an original price of `100000` minor units of VND. Changing the currency code to USD in this example does not produce a valid currency conversion: with USD configured to have two decimal places, `100000` minor units represent 1,000 USD. The **amount and currency** pair now has a completely different meaning, even though the integer did not change.

A well-designed currency allowlist prevents out-of-scope currency selection, yet still requires related invariants:

- The currency is allowed for the exact tenant, store, product, operation, and processing route.
- The payment currency must match the authoritative order or quote.
- After the business lock-in point, the currency code must not be changed while keeping the same amount.
- Refunds must be tied to the original transaction and a dedicated refund policy.
- Configuration changes must not reinterpret historical data.

This is a **business logic security** issue: a request can be valid JSON from an authenticated account and still violate the currency rules of the transaction.

## 2. Distinguishing well-formed, recognized, and allowed

The following validation layers address different questions:

| Layer | Question | Example |
| --- | --- | --- |
| Input contract | Is the field of the right type, present when required, and non-duplicated? | `currency` must be a single string |
| Currency code syntax | Does the string match the canonical representation accepted by the API? | Exactly three ASCII characters from `A` to `Z` |
| Reference catalog | Does the system have controlled metadata for that code? | Code, currency units, and provider mapping exist |
| Business allowlist | Is that code permitted to be used here and for this operation? | Store A is allowed to accept VND via route R |
| Transaction consistency | Does the code match the source object and current state? | Payment matches the currency of the locked quote |

The regex `[A-Z]{3}` only validates syntax when using a full-string match. It does not prove that the code exists or is supported by the business. Similarly, a code being present in a currency catalog does not implicitly authorize it for collecting payments.

In Java, `Currency.getInstance(code)` supports looking up runtime currency data. `Currency.getAvailableCurrencies()` may also include obsolete ISO 417 codes. Therefore, do not use the entire set returned by the JDK as a payment allowlist. See [Java SE 21 Currency documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Currency.html).

The reference catalog and support configuration need a controlled update process. Upgrading the JDK or synchronizing metadata should not automatically enable additional currencies for customers.

OWASP distinguishes syntax validation from semantic business validation and requires verifying selections against the allowed set even when values come from a UI dropdown. A currency allowlist must enforce that principle on the server. See [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).

### 2.1. Input representation conventions

A straightforward API contract can require exact ASCII uppercase codes:

| Input | Handling in the illustrative contract |
| --- | --- |
| `"VND"`, `"USD"` | Proceed to catalog and policy checks |
| `"usd"` | Reject because it does not match the published API representation |
| `" USD"`, `"USD "` | Reject; do not silently trim whitespace |
| `"ＵＳＤ"` | Reject; these are fullwidth characters, not ASCII |
| `"US$"`, `"$"` | Reject; display symbols are not API codes |
| Strings with invisible characters or Latin lookalikes | Reject under the ASCII contract |
| `null`, empty string, or missing field when required | Reject; do not fall back to another currency |
| Array, object, or number | Reject due to wrong type |

An API can be designed to accept lowercase and normalize to uppercase, but this must be documented and executed consistently before comparison, fingerprinting, and storage. This lesson uses a strict contract to avoid differing interpretations across components.

JSON with two `currency` fields must be handled by the parser or request-intake layer under a duplicate-key rejection policy. If the gateway inspects the first value while the service uses the last value, a request can bypass the currency check even though each layer believes it validated properly.

Do not infer the payment currency code from the browser locale, the `$` symbol, IP address, or UI language. That data may inform display suggestions; transactional decisions must be bound to configuration and authoritative business objects.

## 3. Allowlists must be scoped

A global setting such as `supportedCurrencies = [VND, USD, JPY]` is usually insufficient. You must identify the dimensions that affect the decision:

| Context dimension | What the rule may depend on |
| --- | --- |
| Tenant and legal entity | Business scope and configured currency books |
| Store or merchant | Money-processing contract and merchant account |
| Product | Price list, limits, and supported currency units |
| Channel | Web checkout, partner API, operational tasks |
| Operation | New charge, refund, payout, currency conversion |
| Provider route and account | Actual processing capability of the specific merchant account |
| Timestamp and policy version | The rule in effect at the decision point |

For a charge operation, the effective allowed set can be modeled as:

```text
AllowedCharge(context)
  = PlatformChargeCurrencies
  ∩ TenantChargeCurrencies
  ∩ StoreChargeCurrencies
  ∩ ProductChargeCurrencies
  ∩ RouteChargeCurrencies
```

The intersection operator means the currency must satisfy **every mandatory constraint**. Using a union would weaken the policy: a currency merely known to a product could slip through even though the store is not permitted to accept it.

Hypothetical configuration example:

```text
Platform accepts:    {VND, USD, JPY}
Tenant A accepts:    {VND, USD}
Store A1 accepts:    {VND}
Product P accepts:   {VND, USD}
Route R accepts:     {VND, USD}

Result for A1/P/R:   {VND}
```

The sets above only illustrate the algorithm and do not describe the current capabilities of any specific provider. Each set must be looked up in its exact scope; a missing configuration value must not default to "allow all". If the system supports inheritance, clearly distinguish `INHERIT` from an empty set meaning no currency is allowed.

The route must also be selected by the server from routes granted to that entity. Do not allow the caller to pass a `merchantAccountId` belonging to another tenant simply because that account supports the currency they want to use. If the route is decided after currency selection, the routing algorithm must consider only valid routes and then verify the final decision before creating any monetary effect.

### 3.1. Distinguishing currency roles

| Role | Meaning |
| --- | --- |
| Display currency | Unit used to display prices or estimates |
| Charge currency | Currency the customer is actually charged |
| Settlement currency | Currency settled along the provider route |
| Balance currency | Unit of a wallet or balance account |
| Reporting currency | Unit used in converted reports |

Permitting USD display does not mean permitting USD charges. A route may charge one currency and settle in another under an explicit conversion policy. Do not force these two values to be mechanically equal, and do not use the settlement allowlist to authorize charges.

Each role needs its own field name and rules. If conversion occurs, there must be a quote, exchange rate, fee, expiration, and appropriate acceptance; swapping the `currency` string is not a currency conversion.

## 4. Establishing authoritative data sources

| Data | Authoritative source |
| --- | --- |
| Caller's tenant | Server-authenticated identity and relationships |
| Store, product, order | Looked up within the authorized subject's scope |
| Operation type | Server-side endpoint and state machine |
| Supported currencies | Published policy and corresponding route configuration |
| Currency and amount to charge | Locked order or quote |
| Refundable currency | Verified original transaction |
| External payment outcome | Authenticated message matched against the payment intent |

The client may propose a selection during quote creation. The server must validate that selection, calculate the price in the appropriate currency, and persist the result. When confirming payment, a narrow API typically only needs `quoteId` or `orderId` along with an idempotency key. The server retrieves the locked currency/amount pair from the source object.

If the confirmation API still accepts `currency`, treat it as an expectation check to match against, not as permission to alter the order's currency. A request with a code that is in the allowlist yet differs from the locked code must still be rejected or routed through a re-quoting workflow.

Edit endpoints, imports, partner APIs, background jobs, and callbacks must enforce the same business boundary. Checking only in the checkout controller leaves bypass paths through admin APIs or bulk update jobs.

## 5. Binding currency decisions to the state machine

An illustrative state machine for payments:

```text
DRAFT
  → QUOTED
  → PAYMENT_PENDING
  → PAID

Changing currency selection in DRAFT:
  Check policy → recalculate price → issue a new quote

Changing currency selection after a payment intent exists:
  Do not modify in place
  Go through a valid cancel/replace workflow and verify prior outcomes
```

A quote should be bound to the tenant/store/product, currency/amount pair, pricing version, policy version, and expiration. Do not allow a `quoteId` to be transferred to another tenant's order. If changing the currency is needed, the server issues a new quote; approvals based on the previous price must also be re-evaluated.

The confirmation flow can be structured as follows:

```text
Authenticate caller and normalize command
BEGIN
  Claim idempotency key within the appropriate scope
  If already completed: verify permissions and return stored result

  Lock order/quote to confirm
  Check ownership, state, version, and expiration
  Retrieve the locked money tuple from the source object

  Load policy for the exact scope and effective point
  Select an authorized and capable route
  Validate currency against current confirmation policy
  Verify currency/amount matches the locked data

  Create payment intent with an immutable money tuple
  Record policy decision, outbox, and idempotency result
COMMIT

Worker handles external provider interaction under a dedicated protocol
```

This transaction protects local changes. It does not make external provider calls part of the SQL transaction. You must clearly define which policy the worker applies before sending a money-affecting request and how uncertain outcomes are handled.

Do not let the client override `policyVersion` to re-select an older version that still allowed a disabled currency. The policy version applied must be determined by the server and recorded as evidence.

## 6. Java example: operation-scoped allowlist gate

The example below uses Java 17 syntax. `PolicySnapshot` must be loaded by the service from an authoritative source for the **exact context**, after intersecting the mandatory constraint sets. Users must not supply the rule map or select this snapshot themselves.

```java
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

final class CurrencyAllowlist {
    private static final Pattern CODE = Pattern.compile("[A-Z]{3}");

    enum Operation {
        NEW_PAYMENT,
        REFUND
    }

    record CurrencyRule(
        int minorUnit,
        boolean newPaymentAllowed,
        boolean historicalRefundAllowed
    ) {
        CurrencyRule {
            // The 0..9 range is an illustrative product limit.
            if (minorUnit < 0 || minorUnit > 9) {
                throw new IllegalArgumentException("INVALID_CURRENCY_METADATA");
            }
        }
    }

    record PolicySnapshot(
        String version,
        Map<String, CurrencyRule> effectiveRules
    ) {
        PolicySnapshot {
            Objects.requireNonNull(version);
            if (version.isBlank()) {
                throw new IllegalArgumentException("MISSING_POLICY_VERSION");
            }
            effectiveRules = Map.copyOf(effectiveRules);
        }
    }

    record AllowedCurrency(
        String code,
        int minorUnit,
        String policyVersion
    ) {}

    static AllowedCurrency requireAllowed(
        String requestedCurrency,
        Operation operation,
        PolicySnapshot policy,
        String originalPaymentCurrency
    ) {
        Objects.requireNonNull(operation);
        Objects.requireNonNull(policy);

        if (requestedCurrency == null
                || requestedCurrency.length() != 3
                || !CODE.matcher(requestedCurrency).matches()) {
            throw new IllegalArgumentException("INVALID_CURRENCY_FORMAT");
        }

        CurrencyRule rule = policy.effectiveRules().get(requestedCurrency);
        if (rule == null) {
            throw new IllegalArgumentException("CURRENCY_NOT_ALLOWED");
        }

        switch (operation) {
            case NEW_PAYMENT -> {
                if (!rule.newPaymentAllowed()) {
                    throw new IllegalArgumentException("CURRENCY_NOT_ALLOWED");
                }
            }
            case REFUND -> {
                if (!rule.historicalRefundAllowed()) {
                    throw new IllegalArgumentException("CURRENCY_NOT_ALLOWED");
                }
                if (originalPaymentCurrency == null
                        || !requestedCurrency.equals(originalPaymentCurrency)) {
                    throw new IllegalArgumentException("CURRENCY_MISMATCH");
                }
            }
        }

        return new AllowedCurrency(
            requestedCurrency,
            rule.minorUnit(),
            policy.version()
        );
    }
}
```

Important usage conditions:

- `Operation` is determined from the server-side business flow. Do not let a payment request self-declare as `REFUND` to use a more permissive policy.
- `originalPaymentCurrency` is read from the verified original transaction after authorization checks, never taken from the request.
- `effectiveRules` is the result evaluated for the exact tenant, store, product, and route; a global map does not satisfy this precondition.
- Metadata and keys in the snapshot are validated during the configuration publishing workflow. `Map.copyOf` prevents unintended mutation of the snapshot, not proof that the configuration is authoritative.
- The function only checks the allowlist and the refund currency. It does not yet check the amount, status, refundable limits, object permissions, or transaction mechanics.
- The check result must be used for the same decision for which the policy was loaded. Do not validate with this snapshot and then send the payment over a different, unexamined route.

Example of a hypothetical snapshot for a specific scope:

```java
var policy = new CurrencyAllowlist.PolicySnapshot(
    "currency-policy-v12",
    Map.of(
        "VND", new CurrencyAllowlist.CurrencyRule(0, true, true),
        "USD", new CurrencyAllowlist.CurrencyRule(2, false, true)
    )
);
```

In this snapshot, USD has been disabled for new payments but can still pass the historical refund gate if it matches the original payment's currency. The final refund decision still depends on source conditions and the refund route's processing capability.

### 6.1. An allowed currency still requires unit validation

Only after determining the currency code and metadata should the server interpret the amount according to the corresponding rules. Example of converting a decimal string to minor-unit integer:

```java
BigInteger toMinorUnits(String decimalAmount, int minorUnit) {
    BigDecimal exact = new BigDecimal(decimalAmount)
        .setScale(minorUnit, RoundingMode.UNNECESSARY);
    return exact.movePointRight(minorUnit).toBigIntegerExact();
}
```

This snippet requires imports from `java.math`; it only illustrates exact conversion. The request-intake layer must also limit string length, numeric range, require positive values per operation, and enforce storage bounds. Do not use `double` and then convert to `BigDecimal` for money requiring precision.

If the data is already an integer `amountMinor`, do not multiply by the scale again. Provider adapters must have their own unit contracts and verified mappings; do not assume every provider uses the same representation for every currency.

The `minorUnit` used to interpret a stored amount must be tied to the transaction's metadata or snapshot. For historical refunds, check the currency against current refund policy but calculate the amount from the original transaction's data and units. Do not use newly altered metadata to reinterpret a historical integer.

## 7. Retiring a currency while preserving history

A single `enabled` flag shared across all operations easily causes bugs: disabling a currency to stop new sales can accidentally break all refunds for prior orders. Policies must be modeled per operation and scope.

| Illustrative policy state | New payments | Reading history | Refunds of old payments |
| --- | --- | --- | --- |
| Supported | Per contextual allowlist | Allowed if authorized | Per refund policy |
| Historical only | No | Allowed if authorized | May be allowed if matching original payment and route can still process |
| Monetary operations blocked | No | Preserve data and appropriate read permissions | Requires an explicitly defined workflow; never swap currency automatically |

"Historical only" does not mean anyone can issue a request labeled as a refund. There must be an original payment belonging to an accessible object, sufficient remaining refundable balance, the proper state, and an appropriate route.

Rules to standardize when removing a currency from new flows:

1. Do not delete the currency code from the catalog referenced by historical data.
2. Do not change the currency of completed orders, ledger entries, or payments.
3. Distinguish stopping new creation from handling outcomes of operations already started.
4. Define how to handle unexpired quotes, pending payments, and unsent refunds.
5. Record the version, effective timestamp, approver, and impacted scope.

A callback reporting that an old payment succeeded must still be authenticated, persisted, and reconciled even if the currency has been disabled for new transactions. If callback data conflicts with the payment intent, preserve the evidence and route it to an exception-handling workflow; do not mark it as succeeded automatically, and do not drop the trace of actual funds simply because the current allowlist changed.

If the old route no longer supports refunds, do not swap the currency code in the refund and resubmit the same integer. An authorized exception workflow is required, with separate monetary calculations and evidence if payout truly must occur via another method or unit.

## 8. Policy changes, caching, and concurrency

### 8.1. At what point is the decision made?

Suppose two actions occur concurrently:

```text
+-----------------------+-----------------------------------+
| Payment flow          | Admin flow                        |
+-----------------------+-----------------------------------+
| Reads USD is enabled  |                                   |
|                       | Disables USD, publishes v13       |
| Writes payment on v12 |                                   |
+-----------------------+-----------------------------------+
```

You cannot evaluate the outcome merely by saying "the allowlist was read before writing." You must define the decision point and the policy for in-flight work.

Two possible business choices are requiring all new confirmations to follow the current policy or allowing eligible quotes to proceed within a controlled window. Whichever choice is made, it must be enforced explicitly by the server; the client must not pick an older version on its own.

If the requirement is that once disabling a currency commits, no new confirmation decisions commit under the old policy, the two flows must synchronize at that boundary. For example, when configuration and payments share the same DB:

- The confirmation flow holds a shared lock on the policy version row for the relevant scope, reads the rule set, and writes the decision within the same transaction.
- The configuration-change flow must acquire an exclusive/conflicting lock on that same row, update the rules, and increment the version within the same transaction.
- Every path that modifies or consumes rules must follow the locking protocol; merely recording `policy_version` on the payment does not create synchronization by itself.

This is a protocol pattern; choose lock types and lock ordering suited to your actual DB. If the policy lives in another service, a corresponding version-confirmation or lease protocol is required. Reading from a remote cache does not form a shared transaction with the payment DB.

The point of authorizing payment intent creation and the point of actually dispatching commands to the provider may differ. An emergency stop intended to halt even commands sitting in the outbox must be checked at the worker, with a policy for operations already dispatched whose outcome is uncertain. Disabling configuration does not automatically reverse an external request already executed.

### 8.2. Caches must be fully context-aware

Policy cache keys must include the dimensions that actually influence the decision, such as tenant, store, product, operation type, route/merchant account, and version. Caching solely by `currency` can cause one tenant's configuration to be applied to another tenant.

Expiration, invalidation, and version publication must be clearly defined. If a sufficiently trustworthy policy cannot be determined for a new monetary transaction, return a temporary error or reject per design; never fall back to opening all currencies just to keep traffic flowing.

A UI-facing cache may only assist with displaying choices. Money-affecting decisions still require a server-side gate at the defined decision point. If the UI and server are on different versions, the server can require reloading choices or obtaining a new quote.

### 8.3. Allowlist administration is a privileged operation

Adding a currency can enable new charge, payout, or conversion capabilities. Configuration APIs must verify that the modifier has permissions on the exact tenant/legal entity, the scope being edited, and the associated routes. A role limited to store administration must not implicitly be able to edit the platform-wide allowlist.

High-impact changes may require approval. Approvals must bind to the exact configuration content or version; modifying the currency set or route after approval must trigger re-evaluation. Audit before/after values, actor, approver, reason, and effective time.

## 9. Idempotency must bind the currency

A request fingerprint for an operation proposing a currency must include the normalized currency along with all meaningful monetary and object fields. For a confirmation API using only `quoteId`, the quote version and money tuple are bound by the server-side immutable quote.

```text
+ Same key, same completed command:
+   Return prior result after authorization check; produce no new effect.
+
+ Same key, different currency or funding source:
+   Reject because the command has changed.
+
+ New key, same already-processed payment event:
+   Business constraints must still prevent duplicate charges/postings.
```

Returning the receipt of an already completed operation is not granting permission to create a new transaction in a disabled currency. However, if the previous attempt stopped in a pending state before sending the monetary request, whether it may proceed must follow the policy for pending operations.

When a provider returns a timeout and it is unknown whether payment succeeded, do not immediately switch to another route or currency and retry. First query/reconcile the outcome using the original operation identity and that route's idempotency protocol. Otherwise, a fallback mechanism can double-charge or create two non-equivalent charges.

## 10. Storing data without losing monetary meaning

The storage model must separate the currency catalog, operational policy, and transaction data:

| Data group | What to store | What to avoid |
| --- | --- | --- |
| Reference catalog | Canonical code, versioned metadata, required mappings | Automatically allowing every newly synced code |
| Support policy | Scope, operation, route, effective time, version | A single global flag shared by new sales and historical handling |
| Quote/order | Currency, amount, storage unit, version, and expiration | Taking currency from the request separately from the amount's source |
| Payment intent | Locked money tuple, source, merchant/route, policy decision | Mutating currency in place after processing begins |
| Refund | Link to original payment, money tuple, limits, and state | Swapping currency to bypass an unsupported-currency error |
| Audit | Configuration evidence and applied decision | Recording only "validated" without knowing which policy applied |

A foreign key from transactions to the catalog prevents codes lacking reference data. It does not automatically check whether a code is still permitted for new payments. Conversely, if historical transactions directly reference an allowlist row that gets deleted upon retirement, deletion can break history or be unexpectedly blocked.

Preserve the identifiers and metadata needed to read amounts back. Retiring support is expressed via effective policies, not by deleting data that history depends on. Configuration changes must never make `amountMinor=100000` of an older payment mean something else.

At the domain layer, represent money using a type pairing amount and currency, such as `Money(amountMinor, currency)`. Adding or comparing different currencies must be rejected unless routed through a defined conversion operation. This reduces the risk of a service passing a raw integer around and losing its unit.

## 11. Errors, audit, and observability

### 11.1. Distinguishing failure reasons

| Illustrative internal error | Meaning | Appropriate handling |
| --- | --- | --- |
| `INVALID_CURRENCY_FORMAT` | Wrong type or code representation | Fix the request to match the contract |
| `CURRENCY_NOT_ALLOWED` | Not in the effective set for the operation | Choose an allowed option or stop the operation |
| `CURRENCY_MISMATCH` | Does not match the source quote/payment | Reload data or go through a re-quoting flow |
| `CURRENCY_POLICY_UNAVAILABLE` | No reliable policy decision available | Temporary error; never widen permissions as fallback |
| `QUOTE_EXPIRED` or `ORDER_VERSION_CONFLICT` | Source data is no longer usable | Obtain a new quote/version per the state machine |

Not every internal error code should be returned verbatim to the caller. Before returning details, verify object permissions; errors must not help an unauthorized caller infer another tenant's currencies, routes, or private settings.

User-facing responses can suggest selecting another currency if they are at a valid selection step. For locked amounts or operations in an uncertain state, never suggest "change currency and try again" as a generic remedy.

### 11.2. Decision evidence

For any money-affecting allow or deny decision, you should be able to trace:

- Operation type and command/idempotency identifier within the proper scope.
- Tenant, store, source object, and actual route used.
- Requested currency and the source's authoritative currency.
- Policy version, decision timestamp, and check outcome.
- Actor or service principal and reason code.

Log data must be length-bounded, properly encoded for the log format, and avoid containing secrets or full payment payloads. Invalid input may contain control characters; do not write it raw into a log line where entries could be forged.

Useful indicators include currency-rejection counts by scope, quote conflicts, requests using outdated policies, and mismatches between payment intent currency and provider events. A burst of requests probing multiple currency codes or merchant accounts can indicate business-limit probing.

## 12. Testing abuse scenarios

Tests must observe persisted effects and outbound provider calls, not just UI messages. For a request rejected before monetary execution, verify that no new payment intent was accepted, no disbursement task was queued, and no ledger postings occurred as a result of that request.

| Scenario | Result to prove |
| --- | --- |
| Send `usd`, `USD `, fullwidth, or invisible characters under strict contract | Rejected before business processing |
| Missing/null/wrong-type currency field when required | Does not silently fall back to a default currency |
| Send a valid three-letter code with no rule | Rejected; regex alone does not grant permission |
| Send a JDK-recognized code not yet supported by the product | No transaction created |
| For USD, tenant A allows it while tenant B does not | Each tenant gets the right decision; no wrong cache reuse |
| Send another tenant's store or merchant account | Rejected by object authorization |
| Product allows it, but store or route does not | Rejected by constraint intersection |
| Primary route supports it, fallback route does not | Invalid request not sent over fallback route |
| Currency is in allowlist but differs from quote | Does not mutate money tuple or create wrong payment |
| Modify currency via PATCH, import, or admin API | All write paths uphold the same invariant |
| Change currency after payment intent creation | Not altered in place; follows proper cancel/replace flow |
| Send request with two conflicting `currency` keys | Parser/contract rejects; gateway and service do not use two different values |
| Disable currency after quote creation, before confirmation | Outcome matches defined transition policy |
| Policy change concurrent with confirmation | No decision commits past the committed effective boundary |
| Stale cache or failure to load policy | Does not automatically expand the currency set |
| Caller sends an old `policyVersion` | Not used to bypass server policy |
| Same key, changed currency or funding source | Idempotency conflict; no additional effect |
| Retry completed operation after currency disabled | Returns old result if authorized; does not double-charge |
| Refund old USD payment when USD is historical-only | Evaluated per refund policy and original data |
| Label request as refund without a valid original payment | Does not pass the gate via refund policy |
| Refund in a different currency from the original payment | Rejected or routed through a separately authorized exception workflow |
| Late callback with currency matching old payment | Saved/processed via historical flow without losing evidence |
| Callback with valid signature but currency different from payment intent | Not automatically marked paid; evidence preserved for conflict handling |
| Two currencies with different minor units | Same integer is never reused with different monetary meaning |
| Modify allowlist without permission or modify after approval | Rejected or requires re-approval for the exact version |

Concurrency tests need synchronization points to control the ordering of policy reads, version publication, and confirmation commits. Two sequential requests only test sequential flow.

For the effective allowlist computation function, properties to verify include:

```text
+ Result is a subset of every mandatory constraint set.
+ Narrowing any constraint set never widens the result.
+ Any empty mandatory set produces an empty result.
+ A NEW_PAYMENT rule does not implicitly grant REFUND or PAYOUT permission.
+ Different tenant/store/route contexts do not share out-of-scope decisions.
```

You do not need to copy the entire currency catalog into every test. Representative cases should distinguish syntactically valid unsupported codes, historical-only codes, contexts with different permissions, and different currency units.

## 13. Common design pitfalls

| Design | Why it is dangerous | Mitigation |
| --- | --- | --- |
| "The JDK knows this code, so accept payment" | Runtime metadata does not express business permission | Publish allowlists per scope and operation |
| Checking only a frontend dropdown | Callers can invoke APIs directly | Enforce server-side checks at the decision boundary |
| Denylisting a few unsupported codes | Other or newly added codes can slip through | Default-deny outside the configured set |
| Taking amount from order and currency from request | Combining two sources creates a distorted monetary amount | Use an authoritative money tuple |
| Swapping currency when a processing route fails | Changing unit without converting amount | Pick a valid route or use an explicit conversion workflow |
| Deleting the code across the whole system upon retirement | Breaks reading history and handling prior transactions | Keep catalog; change per-operation policy |
| Letting client choose tenant, route, and policy version for validation | Callers can hunt for a less restrictive context | Server determines scope from relationships and permissions |
| Using one config for display, charge, and settlement | Display permission becomes money-processing permission | Separate currency roles and rules |
| Controlling both payment and refund with a single `enabled` flag | Hard to stop sales while safely handling history | Per-operation and source-transaction rules |

A currency decision is sound when the system can answer: **who is allowed to use this currency, where, for which operation, via which route, at what time, and which source amount must it match**. That answer must hold intact from validation to monetary effect, with enough evidence for later traceability.

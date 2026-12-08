# Cross Field Constraints: Constraints Across Business Data Fields

In the **Business Input Rules** chapter, cross field constraints are conditions that can only be evaluated by examining multiple fields together. Each value may have the right type, valid format, and lie within its individual allowed range, yet their combination still contradicts itself or produces an invalid business outcome.

In the business logic security module, these constraints help prevent total tampering, invalid processing branch selection, preserving approvals across modified content, or exploiting partial updates. They must be combined with authoritative data sources, object-level authorization, state machines, transactions, and idempotency.

This lesson uses an order with delivery or in-store pickup as an example. Pricing calculations in the example are simplified to clarify relationships between fields; production systems must fully model all charges and policies of their own.

After this lesson, you will be able to:

- Recognize invalid combinations even when every individual field is valid.
- Model conditional required, mutual exclusion, comparison, and aggregation constraints across fields.
- Distinguish client intent from reference data and server-computed values.
- Validate the candidate state after a PATCH rather than validating only the request body.
- Maintain constraints when data or resources change concurrently.
- Design test cases targeting combinations susceptible to abuse.

## 1. Per-Field Validation Does Not Prove Business Validity

Suppose fields have individual rules:

```text
quantity > 0
unitPrice >= 0
discountAmount >= 0
shippingFee >= 0
total >= 0
```

The following payload can still pass those checks:

```json
{
  "quantity": 10,
  "unitPrice": 100000,
  "discountAmount": 0,
  "shippingFee": 25000,
  "total": 1
}
```

Each number satisfies its individual rule, yet the total does not match its components. If the server trusts `total`, the caller can propose buying ten items while paying only one currency unit.

A non-monetary example:

```json
{
  "fulfillmentMode": "PICKUP",
  "shippingAddressId": "address-a",
  "pickupPointId": "store-7"
}
```

Under the example policy, in-store pickup must have a pickup point and must not have a shipping address. If two parts of the system branch on different fields, the application might charge pickup fees while performing home delivery.

The question to answer is:

> Do these fields together describe a valid business intent, and do the values derived from them still match authoritative data?

## 2. Common Forms of Constraints

| Constraint type | Example | Potential bug |
| --- | --- | --- |
| Order or comparison | `startsAt < endsAt`, `min <= max` | Inverted time window or price interval |
| Conditionally required | Delivery requires an address | Entering a processing branch missing data |
| Mutual exclusion | Only one discount representation per contract | Unintentionally applying both fixed and percentage discounts |
| Exactly one choice | Either shipping address or pickup point per mode | Two components disagree on how to process |
| Arithmetic relationship | Total equals the sum of defined components | Altering totals or creating negative numbers via discounts |
| Unit consistency | Amounts and limits must share the same currency | Comparing two numbers with incompatible meanings |
| Reference consistency | Address and order belong to the same permitted scope | Attaching someone else's or another tenant's resource |
| State consistency | Approved content cannot change while keeping old evidence | Bypassing re-approval |

Not every constraint simply compares fields within the same JSON object. Some require stored objects, pricing data, memberships, or server-verified decisions.

Authorization must also be distinguished from validity. A unit price might satisfy the total formula, yet the customer still has no authority to set unit prices. Validation does not replace field authorization.

## 3. Classify Data Sources Before Writing Formulas

For an order, data can be classified as:

| Group | Examples | How to handle |
| --- | --- | --- |
| Client-proposed intent | Products, quantities, fulfillment mode, promo code | Validate schema, permissions, and business conditions |
| Authoritative reference data | Product prices, address scope, promo code policy | Load and verify on the server |
| Derived values | Merchandise subtotal, actual discount, fees, payable total | Computed by server under chosen rules |
| Version preconditions | `expectedVersion`, quote revision | Compare against stored data; never treat as self-declared proof |
| Workflow evidence | Payment or approval results | Obtained from verified flows; never accepted via body flags |

The client may propose `couponCode`, but never decide `discountPercent = 90`. The client may send a total representing the displayed price if the contract supports it, yet that value serves only to detect discrepancies, never to replace the server-determined total.

Checking `total = quantity × unitPrice` solely on client-sent numbers can still accept a tampered unit price. A correct formula over unauthoritative data is not enough to protect the business.

## 4. Example Contract for an Order

Suppose the system defines these rules:

- An order has at least one item line; the same product ID may not repeat in this example's command.
- Quantity is a positive integer within product and policy limits.
- `DELIVERY` requires `shippingAddressId` and forbids `pickupPointId`.
- `PICKUP` requires `pickupPointId` and forbids `shippingAddressId`.
- Unit prices, actual discounts, and fees are determined by the server.
- An order uses only one currency; terms in formulas must share the same unit.
- In the simplified formula, discount applies to merchandise subtotal and cannot exceed subtotal; shipping fee is non-negative.
- For pickup, the delivery fee in this model is 0. If a product has a separate handling fee, model that fee explicitly per policy.
- Content may only be edited under permitted states and authorizations; placing an order requires a valid quote matching the exact content.

Example valid intent:

```json
{
  "items": [
    {"productId": "product-a", "quantity": 2},
    {"productId": "product-b", "quantity": 1}
  ],
  "fulfillmentMode": "DELIVERY",
  "shippingAddressId": "address-a",
  "pickupPointId": null,
  "couponCode": "WELCOME",
  "expectedOrderVersion": 7
}
```

The server must verify the address, products, and code, then construct pricing data. Do not accept `tenantId`, payment status, approver, or internal pricing fields to let the client steer the flow.

Rules on duplicate products, fees, or discounts may differ in other systems. What matters is choosing clear semantics and applying the same semantics across validation, pricing, storage, and execution.

## 5. Decision Tables for Conditional Branches

For fulfillment mode, write a table before writing `if` statements:

| Mode | Shipping address | Pickup point | Outcome in example |
| --- | --- | --- | --- |
| `DELIVERY` | Valid value present | Absent | Proceed to further checks |
| `DELIVERY` | Absent | Absent | Missing required address |
| `DELIVERY` | Present or absent | Present | Contradictory combination |
| `PICKUP` | Absent | Valid value present | Proceed to further checks |
| `PICKUP` | Absent | Absent | Missing required pickup point |
| `PICKUP` | Present | Present or absent | Contradictory combination |
| Unsupported | Any | Any | No valid business branch |

In the example's create command, an omitted field may be represented internally as null. Empty or whitespace-only strings must not count as valid IDs. For PATCH, omission carries different meaning and must be handled separately.

Do not branch by "if an address exists then deliver, otherwise pickup" while another component reads only `fulfillmentMode`. Both components must rely on the same validated intent representation.

After shape checks, references must still be validated:

- The address belongs to the user or scope permitted for the order.
- The pickup point belongs to the tenant, is active, and supports the items.
- The address falls within the service area per policy.
- Changes affecting prices or conditions must trigger corresponding recalculation.

A well-formed mode–address–pickup triple does not prove the caller is authorized to use those IDs.

## 6. Arithmetic Constraints Must Rest on an Explicit Money Model

Suppose the server has verified VND pricing lines:

```text
Product A: 2 × 120,000 = 240,000
Product B: 1 ×  80,000 =  80,000

subtotal = 320,000
discount =  30,000
shipping =  25,000
total    = 315,000 VND
```

In this example model without other charges:

```text
subtotal = sum(quantity × unitPrice) across lines
0 <= discount <= subtotal
shipping >= 0
total = subtotal - discount + shipping
```

If taxes, handling fees, rounding, or adjustments exist, they must be explicitly defined components with clear calculation sources. Never use a simplified formula and add an arbitrary total field to absorb unmodeled items.

Items to specify:

- Which unit and currency represent monetary amounts.
- How many decimal places are permitted per currency and contract.
- Whether rounding occurs at the line, discount, or order level.
- Application order when multiple discount rules may be combined.
- Maximum value range and overflow handling.

Do not assume every currency has two decimal places. If using integers in minor units, verify that multiplication and addition cannot overflow. If using `BigDecimal`, construct values from exact decimal representations and apply consistent scale and rounding rules; never use binary floating-point error as a payment basis.

Number length or extreme exponents must also be bounded on input. Choosing an exact numeric type does not replace parser and validation resource limits.

## 7. Java Illustration: Branch Validation and Controlled Calculation

The example uses Java 16+ records. `TrustedPricing` is constructed from verified server pricing and policies, with quantities bound to the exact order intent; it is not a DTO receiving unit prices or discounts directly from the client.

```java
import java.util.List;
import java.util.Objects;

enum FulfillmentMode {
    DELIVERY, PICKUP
}

record FulfillmentIntent(
        FulfillmentMode mode,
        String shippingAddressId,
        String pickupPointId) {
}

record PricedLine(long quantity, long unitPriceMinor, String currency) {
}

record TrustedPricing(
        String currency,
        List<PricedLine> lines,
        long discountMinor,
        long shippingMinor) {
    TrustedPricing {
        Objects.requireNonNull(currency);
        lines = List.copyOf(lines);
    }
}

record OrderTotals(
        String currency,
        long subtotalMinor,
        long discountMinor,
        long shippingMinor,
        long totalMinor) {
}

final class CrossFieldRules {
    private CrossFieldRules() {
    }

    static void validateFulfillment(FulfillmentIntent intent) {
        Objects.requireNonNull(intent);
        Objects.requireNonNull(intent.mode());

        switch (intent.mode()) {
            case DELIVERY -> {
                require(hasText(intent.shippingAddressId()),
                        "SHIPPING_ADDRESS_REQUIRED");
                require(intent.pickupPointId() == null,
                        "PICKUP_POINT_NOT_ALLOWED");
            }
            case PICKUP -> {
                require(hasText(intent.pickupPointId()),
                        "PICKUP_POINT_REQUIRED");
                require(intent.shippingAddressId() == null,
                        "SHIPPING_ADDRESS_NOT_ALLOWED");
            }
        }
    }

    static OrderTotals calculate(
            FulfillmentMode mode, TrustedPricing pricing) {
        Objects.requireNonNull(mode);
        Objects.requireNonNull(pricing);
        require(!pricing.lines().isEmpty(), "ITEMS_REQUIRED");
        require(pricing.shippingMinor() >= 0, "NEGATIVE_SHIPPING");
        require(mode != FulfillmentMode.PICKUP
                        || pricing.shippingMinor() == 0,
                "PICKUP_SHIPPING_MUST_BE_ZERO");

        try {
            long subtotal = 0;
            for (PricedLine line : pricing.lines()) {
                require(line.quantity() > 0, "INVALID_QUANTITY");
                require(line.unitPriceMinor() >= 0, "INVALID_UNIT_PRICE");
                require(pricing.currency().equals(line.currency()),
                        "CURRENCY_MISMATCH");
                long lineTotal = Math.multiplyExact(
                        line.quantity(), line.unitPriceMinor());
                subtotal = Math.addExact(subtotal, lineTotal);
            }

            require(pricing.discountMinor() >= 0
                            && pricing.discountMinor() <= subtotal,
                    "INVALID_DISCOUNT");
            long afterDiscount = Math.subtractExact(
                    subtotal, pricing.discountMinor());
            long total = Math.addExact(
                    afterDiscount, pricing.shippingMinor());

            return new OrderTotals(pricing.currency(), subtotal,
                    pricing.discountMinor(), pricing.shippingMinor(), total);
        } catch (ArithmeticException overflow) {
            throw new IllegalArgumentException("AMOUNT_OUT_OF_RANGE", overflow);
        }
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    private static void require(boolean valid, String code) {
        if (!valid) {
            throw new IllegalArgumentException(code);
        }
    }
}
```

The two methods perform two separate responsibilities: validating the fulfillment combination and calculating a deterministic total model. The service must invoke all appropriate steps rather than calling one function and treating the whole order as valid.

The example does not yet check per-product quantity limits, duplicate IDs, address authorization, price source, coupon validity, or maximum order value under policy. Those conditions are still needed before commit.

`Math.multiplyExact` and `Math.addExact` detect arithmetic overflow; they do not determine whether a large amount is business-reasonable. Both permitted value ranges and proper API error mapping are required.

## 8. PATCH Must Be Validated on the Complete Candidate State

Suppose the stored order has:

```json
{
  "fulfillmentMode": "DELIVERY",
  "shippingAddressId": "address-a",
  "pickupPointId": null
}
```

The client sends:

```json
{
  "fulfillmentMode": "PICKUP"
}
```

If only fields in the request body are validated, `PICKUP` is a valid enum value. Yet once merged with existing data, the order still has a shipping address and lacks a pickup point. The resulting state violates the constraint.

Under a contract requiring the client to make branch transitions explicit, a payload might be:

```json
{
  "expectedOrderVersion": 7,
  "fulfillmentMode": "PICKUP",
  "shippingAddressId": null,
  "pickupPointId": "store-7"
}
```

Processing flow:

```text
load current authoritative state
distinguish omitted fields from fields explicitly set to null
check permissions for each field and clear operation
construct candidate from existing data plus permitted changes
validate all constraints on the candidate
recalculate affected derived data
persist only when all conditions and version match
```

Do not write fields one by one onto a managed entity before validating, because listeners or business code could observe an intermediate state. Never leave partial changes persisted when validation fails.

A system may alternatively use a dedicated `changeFulfillmentMode` command that builds the new state per contract. Either way, effects like clearing the old address or recalculating fees must be explicit; never rely on differing implicit behaviors between mapper and service.

## 9. Organize Validation into Ordered Layers

A flow can be structured as follows:

```mermaid
flowchart TD
    A["Data types, schema, and size limits"] --> B["Normalize representations per contract"]
    B --> C["Authenticate actor, tenant, and object permissions"]
    C --> D["Build candidate state from permitted fields"]
    D --> E["Validate field relationships and combinations"]
    E --> F["Load authoritative prices, policies, and evidence"]
    F --> G["Compute derived data and validate invariants"]
    G --> H["Protect current data, conditional update, and commit"]
```

The diagram shows responsibilities rather than requiring all reads to sit outside the transaction. Mutable data must be loaded or re-verified at an appropriate consistency boundary prior to commit.

Cheap checks depending solely on command structure can run early. Conclusions such as a coupon still having remaining uses, an object still being in draft, or a quote not having expired must not be treated as permanently true after a stale read.

Do not take a client flag `validated=true` or UI validation results to bypass these layers. Commands coming from workers, imports, or batch APIs must also carry sufficient data and satisfy conditions to establish a valid state.

## 10. Quotes and Approval Evidence Must Match Content

When placing an order from a quote, the server must ensure the quote applies to the exact data affecting pricing:

- Products and quantities.
- Permitted currency or market.
- Promotion codes and rules.
- Fulfillment mode, pickup point, or delivery zone needed for fee calculation.
- Data versions and expiration windows specified by policy.

A valid `quoteId` belonging to another order, another tenant, or an old cart is not enough. A client must not keep a pickup quote and switch to home delivery to enjoy zero shipping fees.

If the business involves exception price approval, the approval must also point to the exact reviewed content. Changing quantities, discounts, or recipients in ways affecting the decision may require re-evaluation rather than merely keeping `approved=true`.

A total matching the formula does not prove the order has been paid. `paymentStatus = PAID` is the outcome of a workflow with its own evidence. Arithmetic constraints, field authorization, and workflow ordering complement one another.

If content changes render an old quote or approval inapplicable, return a response requiring re-review per contract. Do not silently lock in a new price the user has not agreed to when the action requires consent to a specific price.

## 11. Transactions Protect Conditions Depending on Mutable Data

Some constraints look like field comparisons yet involve shared resources:

```text
requestedQuantity <= availableQuantity
couponUses + newUse <= couponLimit
approvedAmount + reservedAmount <= budgetLimit
```

Two requests can read the same stale value and both pass, causing the combined result to violate the invariant. Pure DTO validation cannot prevent this execution schedule.

An order placement flow might look like:

```text
BEGIN TRANSACTION
  claim processing right for idempotency key
  load and protect order within tenant and permitted scope
  check expectedVersion and permitted state
  build and validate candidate
  verify prices, quote, and applicable evidence
  protect shared inventory or coupon quota per chosen protocol
  claim resource portion if sufficient via conditional update
  compute and persist derived values with finalized content
  update state, version, mandatory audit, and outbox
  save operation result
COMMIT
```

Locking only the order does not automatically protect coupon usage counts or shared inventory. A consistency mechanism is needed on the contended data itself, and all related write paths must follow it.

A local transaction also cannot cover an effect already sent to an external system. Persist intent durably, use stable operations, and handle unknown outcomes per protocol; never call external systems before knowing the content combination can be accepted.

## 12. Normalize Units, Time, and Representations Consistently

Cross-field constraints break easily when layers interpret data differently:

| Data | What must be specified |
| --- | --- |
| Money | Currency, unit, scale, and rounding |
| Quantity | Integer vs. fraction, product unit, and limits |
| Time | Instant vs. local date, timezone, and comparison boundaries |
| Value intervals | Inclusive vs. exclusive endpoints |
| IDs or codes | Canonical representation and comparison rules |
| Absent fields | Keep unchanged, default, or invalid per command |

For example, `startsAt < endsAt` must compare instants of the same meaning rather than strings with differing formats or timezone offsets. With local calendar schedules, define the business timezone before deriving actual time intervals.

If the contract includes percentage discounts, distinguish 10% from rate `0.10` and integer `10`. Do not let one layer interpret a rate while another interprets percentage points.

Normalization must occur consistently before comparisons and command fingerprinting. Do not "helpfully fix" a contradictory combination by picking the value most favorable to the client or silently dropping a meaningful business field.

With duplicate field names or multiple representations of the same attribute, the parser and validator must share the same interpretation. Ambiguous payloads must never allow the validation layer to read one value while the persistence layer uses another.

## 13. Constraint Errors Must Be Clear and Never Leak Out-of-Scope Data

An error result can use stable codes, such as:

```json
{
  "code": "INVALID_FULFILLMENT_COMBINATION",
  "fields": ["fulfillmentMode", "shippingAddressId", "pickupPointId"]
}
```

Those fields belong to the contract the client is allowed to use. There is no need to return a full entity, cost price, or internal investigation details to explain an invalid combination.

Distinguish:

- Syntax or input value errors.
- Invalid business combinations.
- Lack of permission to edit a field or use a referenced object.
- Version conflicts or changed quotes.
- Required service unavailable so result cannot be determined.

Specific HTTP status codes should follow the API contract. A pricing lookup error must not be turned into a default price of 0, and a code-verification failure must not be treated as a fully applied promo code.

On failure, do not commit partial business data unless the contract intentionally supports partial progress with explicit states. For the example order placement command, never persist a new discount with an old total or claim inventory while forgetting to create the order.

## 14. Idempotency Must Preserve the Exact Validated Intent

Retries typically occur when a client does not receive a response. The same already-committed intent must not be reprocessed into a new order, deduct inventory again, or redeem a coupon again.

Command fingerprints must bind to tenant, actor, target object, and meaningful data such as:

```text
products, quantities, and normalized representations
fulfillment mode and related references
proposed code, accepted quote, or revision
command version precondition
```

If omitting a field and sending `null` have different semantics on an endpoint, they must not be arbitrarily collapsed into the same intent. If line ordering carries no meaning under the contract, lines may be canonicalized deterministically before comparison.

When an earlier command has succeeded, return the stored result subject to current read permissions rather than recalculating with new prices and overwriting the old result. If no prior success occurred and the quote has expired, never use an idempotency key as grounds to allow the stale price.

Using the same key while changing pickup to delivery, changing quantities, or changing the quote constitutes changing intent under a normal contract. The server must detect this rather than keeping part of the old data and merging it with the new part into an untested combination.

Idempotency does not replace validation, object-level permissions, or concurrency control. It helps identify the same command; each new execution still requires complete valid grounds.

## 15. Test Combinations Instead of Only Individual Fields

A discriminating test case keeps other conditions valid and breaks only the relationship under test. If a test simultaneously omits a required field and violates object permissions, the returned error does not prove the cross-field constraint worked.

| Test case | Result to preserve |
| --- | --- |
| Delivery with valid address and no pickup point | Passes branch check when other conditions are valid |
| Pickup with valid pickup point and no address | Has its own success case; does not over-block all modes |
| Delivery with pickup point, or pickup with address | Rejects contradictory combination |
| Valid mode missing required reference | Does not proceed using defaults |
| Well-formed address belonging to someone else | Blocked by reference permissions |
| Lines with different currencies | Not summed into a single total |
| Discount equals merchandise subtotal | Handled accurately at policy boundary, not mistaken for negative |
| Discount exceeds merchandise subtotal | Does not create negative total or wrapped overflow |
| Multiplication or sum exceeds numeric range | Controlled error, never wraps to a small value |
| Same product repeated across lines | Rejected per example contract, does not bypass quantity limit |
| PATCH changing only mode | Validates candidate state, not just the enum in the body |
| PATCH clearing a required field | Does not persist incomplete state |
| Client sends total matching self-modified unit price | Does not trust client unit price even if arithmetic holds |

Test boundaries below, at, and above limits—not just a few middle values. For percentage discounts or multiple rounded items, use numbers that clearly distinguish different rounding rules.

Test oracles should be computed independently from business tables and expected values. Calling production code to compute expected totals makes it hard to catch flawed formulas.

## 16. Testing Properties, State, and Contention

Properties usable for the example model:

```text
every accepted order satisfies the mode–address–pickup table
all components in the total share the same currency
0 <= discount <= subtotal
total = subtotal - discount + shipping
pickup has no non-zero shipping fee per example policy
```

If line order carries no meaning per contract, permuting line order must not change the total. If policy has order-dependent steps, test according to those semantics instead of applying an unsuitable property.

Important integration cases:

| Scenario | What to verify |
| --- | --- |
| Switching mode after obtaining quote | Old quote does not apply if price-affecting data changed |
| Changing quantity after exception price approval | Old evidence not preserved for unapproved new content |
| Order leaves draft state during a PATCH | Candidate not saved based on stale state |
| Two requests racing for last coupon redemption | Cannot both exceed quota from a stale snapshot |
| Two orders racing for remaining inventory | Resource invariant remains true after all commits |
| Failure after claiming resources but before finalizing order | Rolls back or recovers per designed protocol |
| Lost response after commit and retry | Does not create duplicate order, reservation, or coupon use |
| Worker picks up old command after quote expiration | Checks exact validity boundary of command or operation |

Inspect the order, lines, price snapshot, inventory, promo ledger, outbox, and external calls. Returning an HTTP error is insufficient if a side effect already occurred prior to failure.

Concurrency tests require controlled execution schedules and proper storage backends. Pure validators can be unit-tested separately, yet mocked current data cannot prove transactions prevent two competing requests.

## 17. Design Mistakes That Easily Break Constraints

| Practice | Problem | Remedy |
| --- | --- | --- |
| Attaching only per-field validation | Fails to see relationships across values | Validate at the command or candidate-state level |
| Validating only the PATCH body | Blind to remaining old data | Merge permitted edits then validate full result |
| Checking formulas on client prices | Client controls both inputs and total | Load authoritative prices and policies |
| Each service branches on a different flag | Fee calculation and fulfillment may diverge | Normalize intent and share one contract |
| Treating empty string, null, and absent identically everywhere | Can delete or keep required data wrongly | Define explicit semantics per command |
| Adding monetary amounts with different units | Arithmetic result is meaningless | Check currency and unit before calculation |
| Skipping checks when caller is admin or worker | Internal paths can still create invariant-breaking data | Explicit exception workflows, never turning off constraints |
| Reading quota then writing unconditionally | Individually valid commands can violate global invariant | Transactions and consistency mechanisms on shared resources |
| Persisting data before reporting validation errors | Can leave partial edits or side effects | Commit only a fully accepted state |

Database constraints can supplement conditions expressible at that layer. Do not expect a single-row `CHECK` to verify address authorization, external quote validity, or invariants spanning multiple records.

## 18. How to Apply Cross Field Constraints to a Business Command

1. List fields permitted for proposal, server-managed fields, and authoritative reference sources.
2. Write out tables for conditional branches, required combinations, and forbidden combinations.
3. Explicitly define formulas, units, boundaries, rounding, and numeric ranges.
4. For partial updates, model absence and null, then validate the complete candidate state.
5. Check permissions on the object, individual fields, and references before using sensitive data or persisting changes.
6. Recalculate derived values and verify quotes or approvals match current content.
7. Protect concurrently mutable data with versions, locks, or conditional updates at the commit boundary.
8. Design errors and idempotency so parts of two distinct intents are never combined.
9. Test positive baselines, invalid combinations, arithmetic bounds, PATCH, and side effects under errors or concurrency.

Cross field constraints protect the collective meaning of data. A command should be accepted only when the fields, authoritative sources, and business state together describe a valid outcome, and that outcome is persisted via a consistent mechanism.

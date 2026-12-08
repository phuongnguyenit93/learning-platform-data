# Quantity parameter tampering — Defending against quantity manipulation to abuse business logic

## 1. When quantity becomes a logic attack vector

**Quantity parameter tampering** is the modification, duplication, or creation of differing interpretations of a quantity parameter to make the system calculate payments, reserve inventory, enforce quotas, process refunds, or fulfill deliveries in violation of business rules.

Not every quantity change is an attack. A user can legitimately update a cart from 2 to 3 items. A vulnerability arises when the backend trusts client-submitted quantities without checking semantics, authority, state, and consistency across the entire workflow.

This lesson belongs to the **Parameter Tampering** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. The focus is on preserving the same quantity semantics from the request through pricing, reservation, committed orders, and downstream effects—while preventing bypasses via negative numbers, duplicate lines, replays, or concurrency.

OWASP describes parameter tampering as manipulating parameters exchanged between client and server, with price and quantity among the data susceptible to modification. Hidden fields, cookies, or JavaScript-sent values do not become trustworthy simply because normal users do not see an input box. [OWASP: Web Parameter Tampering](https://community.owasp.org/attacks/Web_Parameter_Tampering).

The running example is a shopping cart with items sold in integer units:

- Quantity edits are allowed only when the cart is in `DRAFT`.
- The set-quantity API accepts an absolute value, never implicitly treated as an increment.
- Per-line quantity is within `[1, 1000]`; line removal uses a separate action.
- Total per SKU is subject to an order cap, while total purchases within a window are subject to a separate quota.
- Authoritative prices, packaging specs, warehouses, and stock levels are determined by the server.
- Checkout locks a single demand set to calculate pricing, reserve inventory, and create the order.

These limits are illustrative policies and should be replaced with actual rules during implementation.

## 2. Ways quantity is tampered with and business consequences

| Tampering method | Exploitable design flaw | Consequence |
| --- | --- | --- |
| Negative quantity | Checking only the upper bound or subtracting stock directly | Negative totals; increasing inventory/quota instead of consuming |
| Zero quantity | Using 0 as an undefined special branch | Receiving undeserved promotions, reservations, or states |
| Fractional numbers for discrete items | Silent casting or rounding | Paying for one amount, processing another |
| Extremely large numbers | Overflowing addition/multiplication or unbounded parsers | Incorrect totals, resource exhaustion, bypassing caps |
| Same parameter name appearing multiple times | Different layers picking first vs. last value | Validator checks one number, business logic uses another |
| Multiple lines with the same SKU | Checking caps per line individually | Exceeding product limit per order |
| Two concurrent requests | Reading remaining amount then writing separately | Overselling or exceeding quota |
| Retrying an increment-quantity command | Missing idempotency | Increasing quantity, reserving stock, or creating orders repeatedly |
| Changing quantity after locking quote/approval | Failing to bind decision data to execution contents | Using old quantity's price or approval for new quantity |
| Faking quantity in cancel/return actions | Trusting client-claimed amount to release resources | Returning more than actually reserved/purchased |

A short buggy example:

```java
long subtotal = trustedUnitPriceMinor * quantity;
stock.availableUnits -= quantity;
```

If `quantity = -5` slips through, deducting stock turns into adding stock, and subtotal becomes negative. If the system only checks that subtotal does not exceed a limit, a negative value even passes that check.

With multiple lines, a positive final total does not prove every line's quantity is valid. One negative line can offset part of a positive line's cost while leaving behind unbacked fulfillment obligations.

## 3. Clearly defining what quantity means

### 3.1. Absolute values and deltas are two distinct command types

```text
SetQuantity(5): quantity after the operation must be 5.
AddQuantity(5): quantity after the operation equals old quantity plus 5.
RemoveLine: remove the line according to cart policy.
```

Do not let the same endpoint treat `quantity` as a new total in one situation and an increment in another. A retry of `AddQuantity(5)` can add again if not recognized as the same operation.

Example set-quantity API:

```http
PUT /carts/{cartId}/lines/{lineId}/quantity
Idempotency-Key: set-line-quantity-01
Content-Type: application/json

{
  "quantity": 3,
  "expected_cart_version": 12
}
```

In this contract, quantity is an absolute positive integer. `0` does not implicitly delete the line; negative numbers do not become returns. If a product uses another convention, it must be defined and checked separately, without letting individual adapters guess.

### 3.2. Units and packaging must have a trusted source

`quantity = 2` could mean two pieces, two boxes, or two kilograms. If a box contains 12 pieces, the client must not override `pack_size` from 12 down to 1 to pay less while the warehouse still ships two boxes.

The main example uses integer units and a server-determined packaging spec per SKU. If selling by weight, one may choose the smallest unit like grams or a decimal contract with an explicit scale, then apply it uniformly to pricing, caps, and inventory. Do not cast `0.9` to `0` as a normalization step.

Fields like warehouse, unit, conversion factor, and fulfillment quantity must not be arbitrarily taken from the body to override verified product/order data.

### 3.3. Choosing the right key for aggregation

Per-SKU caps must sum lines of the same SKU. Product-group quotas may need to sum multiple variants in the same group, while reservations may split by warehouse.

Thus, there is no single grouping for all limits. One must specify:

- Aggregation key for per-order caps.
- Quota key by subject/tenant/window.
- Allocation key by SKU, base unit, and stock location.

In the simplified example, a cart uses a server-selected warehouse and same-SKU quantities are aggregated before checkout.

## 4. One quantity representation validated and used consistently

### 4.1. Rejecting ambiguous inputs

With a JSON integer contract, clearly handle missing values, nulls, negative numbers, overly large numbers, decimals, or numbers formatted as strings. Do not expect each layer to coerce them into a "plausible" value.

Cases to include in tests:

```http
quantity=1&quantity=10000
```

```json
{
  "quantity": 1,
  "quantity": 10000
}
```

Or the URL specifies quantity 1 while the body specifies quantity 10. If one layer checks the query while the billing layer uses the body, the result is no longer protected by the first validation.

The example contract picks a single source for the quantity field and rejects repeated values when a scalar is expected. OWASP WSTG highlights parameter pollution risks when components interpret repeated parameters differently; actual stack behavior must be tested rather than assuming all frameworks behave alike. [OWASP WSTG: HTTP Parameter Pollution](https://wstg.owasp.org/latest/11-Injection/03-HTTP_Parameter_Pollution/).

### 4.2. Do not mutate bad values to continue

Avoid practices like:

```java
quantity = Math.abs(quantity);
quantity = Math.max(1, Math.min(quantity, maxQuantity));
quantity = (int) parsedDecimal;
```

These can alter intent, mask anomalous data, or create discrepancies across the idempotency hash layer, pricing layer, and fulfillment layer. An out-of-range value should be rejected or routed through a defined exception workflow.

Valid normalization, if any, must be pre-specified and the normalized result shared consistently. Do not re-decode, re-parse, or re-interpret the raw parameter in a downstream service using different rules.

### 4.3. Controlling parse cost and request size

Limit body size, number length, line count, and object depth before or during parsing. Blocking a million-digit number after the parser has exhausted memory is too late.

Avoid unbounded regexes or number conversions on very long inputs. Parse failures must not fall back to quantity 0 or 1 and proceed with the order.

## 5. Checking cart permissions and state before changing quantity

### 5.1. Line ID must belong to the right cart and tenant

A completely valid quantity can still target someone else's cart line. The backend must verify tenant context, cart operation permissions, and line–cart relationship before writing.

```sql
SELECT l.*
FROM cart_line l
JOIN cart c
  ON c.tenant_id = l.tenant_id
 AND c.id = l.cart_id
WHERE c.tenant_id = :verified_tenant_id
  AND c.id = :cart_id
  AND l.id = :line_id;
```

Valid data relationships do not replace actor permissions on the cart. The line's actual SKU comes from server data; a quantity update request must not simultaneously change `sku_id`, tenant, owner, or price.

### 5.2. Edit quantity only in permitted states

The example policy allows cart edits only in `DRAFT`. After checkout, quantity becomes part of an immutable order/reservation under this flow. Subsequent changes must go through appropriate adjustment/cancellation/return actions.

Do not let a generic update-line API continue working on a `CHECKED_OUT` cart simply because the user is still the owner. A valid owner does not have the right to bypass the state machine.

### 5.3. Versioning prevents stale commands from overwriting newer context

Two tabs editing the same line or a delayed old request arriving late can revert quantity to stale data. `expected_cart_version` helps detect when the client is acting on a different version.

Every meaningful line change must participate in the cart's versioning rules. Changing quantity must invalidate an old quote or make it no longer match the version/hash; do not retain old prices or approvals as if the contents had not changed.

## 6. Java example for the SetQuantity action

### 6.1. DTO restricting fields the client can submit

```java
public record SetQuantityInput(
    @NotNull @Min(1) @Max(1000) Integer quantity,
    @NotNull @Min(0) Long expectedCartVersion
) {}
```

Annotations belong to Jakarta Validation. The entry point must actually run validation, configure parsing per contract, and handle extra fields appropriately. Annotations do not automatically protect service/job calls that bypass that mechanism.

The DTO has no `unit_price`, `line_total`, `reserved_quantity`, `fulfillment_quantity`, or `skip_stock_check`. These data points must not be set by the client via a quantity edit action.

### 6.2. Application service skeleton

The example uses Spring's `TransactionTemplate`; dependencies are illustrative contracts, not a complete application.

```java
public QuantityReceipt setQuantity(
        SetQuantityCommand cmd, TrustedActor actor) {

    inputRules.requireValidSetQuantity(cmd);

    return transactions.execute(tx -> {
        VerifiedTenantContext tenant = tenantContexts.resolve(actor, cmd.tenantId());
        Cart cart = carts.lockByTenant(tenant, cmd.cartId());

        cartAccess.requireCanReadReceipt(actor, tenant, cart);

        IdempotencyClaim claim = idempotency.claim(
            tenant.id(), actor.principalId(), "SET_CART_QUANTITY",
            cmd.idempotencyKey(), fingerprints.setQuantity(cmd));

        if (claim.isCompleted()) {
            return claim.originalReceipt();
        }

        cartAccess.requireCanEdit(actor, tenant, cart);
        cart.requireDraftAndVersion(cmd.expectedCartVersion());

        CartLine line = lines.findByTenantCartAndId(
            tenant, cart.id(), cmd.lineId());

        long requested = cmd.quantity();
        List<CartLine> currentLines = lines.readForLockedCart(tenant, cart.id());

        quantityPolicy.requireAllowedReplacement(
            actor, cart, currentLines, line, requested);

        lines.setQuantityOrThrow(tenant, cart, line, requested);
        carts.advanceVersionAndInvalidateQuoteOrThrow(cart);

        QuantityReceipt receipt = audit.appendQuantityChanged(
            tenant, cart, line, actor, requested);

        outbox.appendCartQuantityChanged(receipt);
        idempotency.complete(claim, receipt);
        return receipt;
    });
}
```

Mandatory assumptions:

- `cmd.tenantId()` is a selector, verified by the resolver before building the context. Cart and line are queried within the same tenant and parent.
- `inputRules` blocks out-of-range quantities and malformed commands; checks do not happen solely on the frontend.
- `requireAllowedReplacement` computes the projected state after **replacing** the line's quantity, not adding the new quantity onto the old quantity if the action is set. It evaluates SKU/order caps and relevant contextual conditions.
- Every writer mutating cart lines locks the cart first, increments the version consistently, and never bypasses state. If multiple lines of the same SKU are supported, checks must aggregate all lines; if prohibited, the schema needs a corresponding uniqueness constraint.
- Provisional prices/quotes, if returned, must be computed by the server per policy. The example flow does not reserve stock while editing a draft; final checks and reservations happen at checkout.
- Line, cart version, quote invalidation, audit, outbox, and idempotency result commit or roll back together.

In the audit, the pre-change line snapshot and new quantity must be captured accurately to avoid recording incorrect before/after values. A replayed receipt reflects the prior set operation's outcome, not an assertion that the current quantity could not have been changed by another action.

## 7. Checkout must use a single authoritative demand set

### 7.1. Do not bill one quantity and reserve another

A request might try sending multiple similar fields:

```json
{
  "quantity": 1,
  "billing_quantity": 1,
  "fulfillment_quantity": 10,
  "reserved_quantity": 0
}
```

Normal actions must not let the client independently control these quantities. If multiple quantity types validly exist, their relationships must be modeled; do not pass the raw body to separate services so each picks a different field.

In this lesson's no-backorder checkout model, build a normalized `Demand` from the locked cart, containing SKU, base unit, server-determined stock location, and valid total quantity.

```text
Verified Demand
    -> pricing input data
    -> caps and quotas
    -> reservation
    -> committed order lines
    -> events used for fulfillment.
```

Subsequent steps use the same `Demand` or corresponding immutable record. Do not calculate totals from list A while reserving stock using list B still drawn from the client payload.

### 7.2. Duplicate lines must not bypass caps

If SKU P's cap is 100, two lines of 60 and 60 must be rejected or merged into 120 and rejected. Each line passing a 1,000 limit is insufficient.

If the schema elects one line per SKU/cart, a unique constraint `(tenant_id, cart_id, sku_id)` reinforces the invariant. The add-line API must still handle concurrency and semantics when the SKU already exists, rather than catching a unique violation and blindly adding an unchecked amount.

Caps may apply across a variant group or principal across multiple orders. Deduplicating lines within one cart alone does not solve cumulative quotas or behavior creating multiple carts/keys.

### 7.3. Quotes or approvals must bind to the exact quantity

Quotes must be bound to tenant, cart, demand version/contents, currency, pricing/policy data, validity conditions, and required references. A signature protecting a quote does not prevent misusing it on another object or replaying it if the backend skips binding/state checks.

Checkout may accept only cart ID, quote ID, and expected version, reading quantities from the locked cart. If quantities are still accepted in the command, a strict reconciliation contract is needed; do not let services arbitrarily pick one copy over another.

When quantity changes exceed limits or alter approved contents, old approval outcomes do not automatically apply. The right snapshot/version must be evaluated or the order routed back through the process per policy.

### 7.4. Checkout skeleton demonstrating a single source of truth

```java
return transactions.execute(tx -> {
    Cart cart = carts.lockByTenant(tenant, cmd.cartId());
    checkoutAccess.requireAllowed(actor, tenant, cart);

    IdempotencyClaim claim = idempotency.claim(
        tenant.id(), actor.principalId(), "CHECKOUT_CART",
        cmd.idempotencyKey(), fingerprints.checkout(cmd));

    if (claim.isCompleted()) {
        return claim.originalCheckoutResult();
    }

    cart.requireDraftAndVersion(cmd.expectedCartVersion());
    Demand demand = quantityPolicy.fromPersistedLines(
        tenant, cart, lines.readForLockedCart(tenant, cart.id()));

    VerifiedQuote quote = quotes.requireMatchingCurrentDemand(
        tenant, actor, cart, demand, cmd.quoteId());

    allocation.lockAndReserveOrThrow(tenant, actor, cart, demand);
    Order order = orders.createFromVerifiedDemand(tenant, actor, cart, demand, quote);

    reservations.attachToOrderOrThrow(tenant, cart, order, demand);
    carts.markCheckedOutOrThrow(cart, order.id());

    CheckoutResult result = audit.appendCheckoutCommitted(order, demand);
    outbox.appendOrderReadyForFulfillment(order, demand);
    idempotency.complete(claim, result);
    return result;
});
```

This is an illustrative skeleton, not a complete allocation implementation. `allocation` must enforce caps/quotas and reserve inventory in the same transaction, following a deterministic lock order. Temporary reservation records inside the transaction are attached to the order or rolled back; never leave reservations without a business owner after commit.

A one-order-per-cart model can also use a unique constraint `(tenant_id, cart_id)` on the order table to block duplicate order creation. Fulfillment consumers read committed quantities or events derived from that data, rather than an unverified original request payload.

## 8. Atomic reservations and protecting concurrent operations

### 8.1. "Sufficient stock" must hold at write time

If available stock is 8 and two checkouts both buy 6, two separate reads may both see 8. Do not merely check in Java and then increment reservation with an unconditional update.

Example stock table:

```sql
CREATE TABLE inventory_stock (
    tenant_id      uuid NOT NULL,
    warehouse_id   uuid NOT NULL,
    sku_id         uuid NOT NULL,
    on_hand_units  bigint NOT NULL,
    reserved_units bigint NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, warehouse_id, sku_id),
    CHECK (on_hand_units >= 0),
    CHECK (reserved_units >= 0 AND reserved_units <= on_hand_units)
);
```

Reservation update:

```sql
UPDATE inventory_stock
SET reserved_units = reserved_units + :verified_quantity
WHERE tenant_id = :verified_tenant_id
  AND warehouse_id = :server_warehouse_id
  AND sku_id = :verified_sku_id
  AND :verified_quantity > 0
  AND :verified_quantity <= on_hand_units - reserved_units;
```

Verify that exactly one row was updated. Zero matching rows or insufficient stock never means skipping reservation. The quantity passed in is the verified amount from `Demand`, not a separate client-asserted reservation field.

In PostgreSQL `READ COMMITTED`, when an update waits for another transaction modifying the same row, the condition is re-evaluated against the updated row before proceeding. This underpins how conditional statements like the above protect inventory alongside constraints and transaction protocols. [PostgreSQL: Read Committed](https://www.postgresql.org/docs/current/transaction-iso.html#XACT-READ-COMMITTED).

### 8.2. Multiple SKUs and quotas require a shared boundary

Lock/update buckets in a deterministic order; every path reserving, consuming, and releasing the same resource must follow a compatible protocol. Failure on one SKU must roll back previously reserved parts if the API promises atomic checkout.

Buyer, tenant, or window quotas must also update conditionally or under appropriate locks. Splitting across multiple carts or using different keys must not multiply the quota.

If inventory lives in another service, local database transactions cannot maintain cross-service atomicity. A reservation protocol, idempotency, and failure/compensation handling are required; do not call two systems sequentially and assume no failure window exists.

### 8.3. Addition, multiplication, and conversion must not overflow

Very large positive quantities can wrap monetary calculations or base unit counts. Use bounded types, checking both results and exact arithmetic when needed:

```java
long baseUnits = Math.multiplyExact(packageCount, serverUnitsPerPackage);
long lineGross = Math.multiplyExact(serverUnitPriceMinor, baseUnits);
long orderGross = Math.addExact(previousGross, lineGross);
```

Validate operands first and handle overflow by aborting the operation; do not substitute 0 or a default number. Tiered pricing policies must be calculated by the server from the exact `Demand`, not from a quantity submitted by the client in another quote request.

## 9. Cancellations, returns, and fulfillment must not re-trust client quantities

### 9.1. Full reservation cancellation uses the stored quantity

Suppose a reservation actually holds 2 units. A client calling cancel with `quantity = 200` must not cause the system to return 200 units to stock.

A full cancellation action should take the quantity from the authoritative reservation. In the same transaction, transition the reservation from active to released and update inventory once accordingly.

If the cancel message is redelivered, state/version or deduplication prevents releasing again. Do not merely check that the reservation ID exists and add resources back every time the command arrives.

### 9.2. Partial adjustments or cancellations have distinct invariants

If partial cancellation/return is supported, the proposed quantity remains positive in a dedicated action and must not exceed the remaining eligible quantity. Cumulative cancelled, shipped, returned, or in-flight quantities must be checked under concurrency.

Do not use negative quantities on a purchase endpoint as a shortcut for returns. Permissions, states, pricing sources, and monetary/inventory effects differ across these actions.

### 9.3. Preserving the quantity conservation equation

In a simple no-backorder model, for all quantities tracked in the same unit before considering returns:

```text
ordered_quantity
    = open_reserved_quantity
      + shipped_quantity
      + cancelled_quantity.

Components are non-negative;
one unit cannot simultaneously be both shipped and cancelled.
```

If backorders, partial fulfillment, or returns exist, add corresponding states/ledgers. Returns must not erase the historical fact that goods were previously shipped; separate returned quantities and resource effects are needed.

Warehouse events must originate from committed orders/allocations. Quantities on shipping labels or callbacks do not automatically have authority to alter ordered quantities; discrepancies must be verified and handled via a defined workflow.

## 10. Replays, idempotency, and stale quotes

### 10.1. Three distinct kinds of repetition

| Repetition type | Protection needed |
| --- | --- |
| Resending the same command after lost response | Idempotency key with fingerprint and durable result |
| Sending a new command/new key targeting the same cart | State/version and one-order-per-cart constraint per model |
| Broker redelivering reserve/cancel/ship events | Consumer idempotency and conditional order/reservation transitions |

Absolute `SetQuantity` reduces cumulative risk compared to a delta command when resent, yet can still create extra versions, audits, or repricing if handled as a new command. An explicit replay contract is required, rather than relying solely on the HTTP method name.

### 10.2. Same key with a changed quantity must be detected

The fingerprint must include quantity or equivalent content binding, cart/line, version, and relevant business fields. A key already used for quantity 1 must not be reused for quantity 10 and receive an ambiguous result.

Idempotency namespaces must preserve appropriate tenant, principal, and action scopes. Do not return another cart's or person's receipt just because the key matches.

### 10.3. Signatures do not replace current state and permissions

A validly signed quote may have expired, belong to another cart, use a different quantity, or already have been consumed under policy. Integrity checks are necessary when using protected tokens/quotes, yet they do not by themselves handle replays or state transitions.

After a quantity change, an old quote must no longer be usable for checkout if it does not match current contents. Do not let a client-sent `reuse_quote = true` field bypass this check.

## 11. Detection, logging, and context-aware responses

Signals worth monitoring include out-of-range quantities, duplicate fields, multiple duplicate lines attempting to exceed caps, multiple carts/keys targeting the same quota, modifying quantity after quoting, or cancel requests exceeding reserved amounts.

A failed request may stem from an outdated client or incompatible operation, not conclusive proof of an attack. Combine frequency, actor, resource, and behavior sequences to evaluate.

Logs may record action, verified principal/tenant, cart/line/SKU, version, prior quantity and proposed quantity within safe limits, normalized quantity, reason code, and policy version. Do not log massive number strings or payloads verbatim and trigger secondary resource exhaustion.

Expose only limits, stock, or quotas the caller is permitted to know. Someone without permissions on a SKU or tenant should not receive error messages revealing detailed inventory just because quantity policy ran before authorization.

Rejected requests must not create orders, deduct/restore stock, or emit fulfillment events. Attempt audits may be stored per a separate design. Success audits must reflect committed state and quantities, not merely client-received inputs.

## 12. Testing from payload to final side effects

### 12.1. Establish a baseline then vary each assumption

Start with a valid cart, clear server prices, known stock/quota, and a reconcilable checkout. Then vary quantities or representations and compare responses, persisted data, reservations, orders, and background jobs.

OWASP WSTG emphasizes testing data that looks syntactically valid yet is invalid for business rules, including signs, ranges, and direct alterations outside what the frontend normally sends. [OWASP WSTG: Business Logic Data Validation](https://wstg.owasp.org/latest/14-Business_Logic/01-Business_Logic_Data_Validation/).

### 12.2. Scenario matrix

| Scenario | Outcome to observe |
| --- | --- |
| Quantity `-1`, minimum negative value of type | Does not create negative totals or increase resources |
| Quantity `0` on model's `SetQuantity` | Rejected; does not silently remove or grant promotions |
| Quantity `1`, `1000`, and beyond bounds | Honors hard range while still checking lower contextual caps |
| Decimals, numeric strings, exponents when contract disallows | Not coerced/truncated into altered meanings |
| Type overflow, overly long numbers, or huge arrays | Blocked with no side effects or unbounded cost |
| Query/form with repeated quantity, reversed order | No parser differential permitting bypass |
| JSON duplicate keys or conflicting query/body | Handled under one clear contract |
| Box-sold product with self-asserted pack size | Does not change server unit to misbill/misship |
| Two lines same SKU each under cap, total exceeds | Rejected by total demand |
| Multiple variants sharing quota group | Does not bypass group quota via overly narrow keys |
| Multiple lines same SKU created concurrently | Does not bypass uniqueness/aggregation policy |
| Line ID from another cart or tenant | No read/write outside permissions |
| `SetQuantity` misinterpreted as `AddQuantity` | Result matches published absolute semantics |
| Two tabs edit with same expected version | Detects stale/conflict per policy; no overwriting newer context |
| Quantity modified after quote or approval | Old quote/approval cannot be used for mismatched contents |
| Billed for 1 while trying to request ship/reserve 10 | Single authoritative `Demand` governs all effects |
| Two checkouts race for remaining inventory | Total committed reservations do not exceed on-hand |
| Two keys/carts race for buyer quota | Total effects do not exceed quota |
| Retry `SetQuantity`/checkout with same key | Returns old result; does not add quantity or create new order |
| Same key but different quantity | Conflict rejected |
| Error after reserving first SKU, subsequent SKU fails | Rolls back checkout atomically along with reserved portions |
| Cancel reservation of 2 while client claims 200 | Uses only authoritative reservation quantity |
| Cancel/ship message redelivered | Does not restore or consume the same quantity twice |
| Concurrent partial cancel/return | Cumulative quantity does not exceed remaining eligible amount |
| Fulfillment job receives raw payload differing from order | Does not use unverified payload to override committed quantity |

### 12.3. Properties that catch broader defects

Within the chosen model, verify:

- Splitting/merging the same SKU does not change total-SKU cap decisions.
- All quantities across order, reservation, and fulfillment share the same defined unit.
- `0 <= reserved_units <= on_hand_units` always holds for committed state.
- Valid quantity changes render old-content quotes unacceptable.
- A rejected request does not change totals, state, reservations, or business outbox.
- Resending the same command produces at most one business effect.

For race conditions, use two real connections/transactions contending over cart, quota, or inventory. Read committed results via another connection and reconcile across tables; sequential calls or checking a mocked validator do not prove concurrency invariants.

Java skeletons, DDL, and scenarios in this lesson are design illustrations; they have not been executed as a complete application.

## 13. Applied exercise

A cart has a cap of 100 for SKU P and uses a quote for quantity 1. The client submits two lines of P, 60 each; an adapter also receives `billing_quantity = 1` and `fulfillment_quantity = 120`. After a checkout timeout, the client retries using a new key. Upon cancellation, the client claims quantity 200 even though the actual reservation is smaller.

Design:

1. Which fields are allowed as input and which must be fetched/calculated by the server?
2. Which keys, quantities, and units must a normalized `Demand` contain?
3. How are `SetQuantity` and `AddQuantity` paths distinguished, versioned, and deduplicated?
4. What data must the quote bind so it cannot be reused for a different quantity?
5. Under what protocol are stock/quota, reservation, order, and outbox committed or rolled back?
6. Which authoritative quantity and state do cancellations or partial returns use to avoid over-refunding or duplication?
7. What reconciliations and tests prove quantity is used consistently through fulfillment?

Defending against quantity tampering requires protecting both the input value and its meaning across business steps. A system is secure only when verified quantities, object permissions, price/approval snapshots, reservations, and final effects adhere to one consistent model, even under duplicate requests or concurrent processing.

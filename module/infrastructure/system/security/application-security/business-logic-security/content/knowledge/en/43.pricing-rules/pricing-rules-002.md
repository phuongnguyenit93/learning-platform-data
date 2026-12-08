# Price snapshot: locking prices consistently and protecting transaction content

## 1. The problem: one order, a different price at every step

A user views a cart with a total payable of 303,000 VND. Before payment, the product price changes. The payment backend reads the new price list, while the order still stores the old total. A webhook is later reconciled against yet another value because a discount campaign just updated.

Without clear price-locking rules, the system struggles to answer: how much did the customer agree to pay, how much was the payment gateway asked to collect, and what amount must be refunded upon cancellation?

An attacker can also deliberately exploit the gap: holding onto an old quote, swapping products after approval, using someone else's snapshot, replaying the order-creation request, or modifying the total amount in the payload.

A *price snapshot* is an immutable record of a pricing calculation result and the facts needed to explain that result at a defined business point in time. Snapshots enable subsequent steps to use the same financial content rather than continuously recalculating from changing data.

In business logic security, a snapshot protects the link between **what was priced, what was accepted, and the amount executed**. It must be combined with object-level authorization, state machines, transactions, concurrency control, and idempotency.

## 2. Distinguishing snapshot, quote, reservation, and order

The following concepts may be linked but do not replace one another:

| Concept | Responsibility |
|---|---|
| Current price data | Prices currently active in the catalog, price list, or pricing system |
| Price snapshot | Immutable pricing calculation result along with explanatory facts |
| Quote | Right to use a pricing result within a defined scope, conditions, and expiration |
| Resource reservation | Holding inventory, promotional budget, or service capacity |
| Order | Created business commitment with a status and finalized financial content |
| Payment instruction | Request to collect funds based on the order's financial content |

The existence of a snapshot does not mean it can still be used to create an order. An expired quote does not mean the historical snapshot should be deleted. A valid price quote also does not prove that inventory or discount budget has been reserved.

A useful model is:

```text
Versioned catalog and policies
        -> calculate price
        -> immutable snapshot
        -> scoped and time-bounded quote
        -> accept quote in transaction
        -> order holds snapshot reference
        -> payment and refund follow finalized data
```

These components can be stored in fewer tables, provided the distinction between immutable price data and the usage status of the quote is preserved.

## 3. Invariants to define

Suppose the system creates a single-use quote for one buyer within one tenant. The key invariants are:

1. Snapshots are created from authoritative backend data; client-submitted totals are never taken as the finalized result.
2. Snapshots are bound to the right tenant, buyer, cart content, and pricing context.
3. Financial data of a snapshot is not modified after creation; recalculating creates a new snapshot.
4. A quote is accepted only with proper authorization, matching content, no invalidation, and while still valid per policy.
5. A single-use quote does not create multiple orders due to concurrent requests or changing the idempotency key.
6. Order and payment instruction amounts match the accepted snapshot.
7. Refunds and adjustments reference recorded data, rather than pulling current prices to rewrite history.
8. Quote acceptance, order creation, and updates to shared entitlements must have an appropriate consistency mechanism.

Invariants have different scopes. A snapshot preserves the price but does not by itself prove the caller is allowed to buy for that account. A unique constraint prevents creating two orders from one quote, but does not prevent using a price in the wrong currency if relationship design lacks checks.

## 4. What does a snapshot need to store?

### 4.1. Do not store only a single total number

A total of `303000` is not enough to explain an order. A snapshot should store or reference immutable data sufficient to reconstruct the pricing decision:

| Category | Typical data |
|---|---|
| Identity and scope | Snapshot ID, tenant, buyer, related order or cart |
| Line content | Stable line items, product, variant, seller, quantity, and price-affecting attributes |
| Monetary components | Unit price, line amounts, discounts, fees, taxes, final total, and required allocations |
| Units | Currency, smallest unit, and unit-rule version if needed |
| Context | Price list, verified price tier, delivery zone, shipping method, and related conditions |
| Policies | Versions of pricing calculation, promotions, taxes, fees, and rounding |
| Provenance | Price data version or quote code from the pricing service |
| Timing | Calculation time, recording time; usage expiration is managed on the quote |

It is not necessary to copy all catalog data into the snapshot. Display names and images may have separate history requirements; facts affecting money must be stable enough to explain the result.

Keeping only an ID pointing to a policy that can be overwritten makes the snapshot insufficiently self-explanatory. Reference immutable versions or store the actual parameters applied.

### 4.2. Concrete example

Suppose an order uses VND with whole units per product configuration. There are two lines, a 10% merchandise discount, and a 15,000 VND shipping fee. Tax in the example is configured as 0 to focus on price relationships; this is not a tax rule for all transactions.

| Component | Value |
|---|---:|
| Product A: 2 × 120,000 | 240,000 VND |
| Product B: 1 × 80,000 | 80,000 VND |
| Merchandise total | 320,000 VND |
| Discount | 32,000 VND |
| Shipping fee | 15,000 VND |
| Tax per example configuration | 0 VND |
| Total payable | 303,000 VND |

The illustrative snapshot below represents money as integer strings so parties do not convert through floating-point numbers. Identifiers are shortened for readability.

```json
{
  "snapshot_id": "PS-003",
  "schema_version": 1,
  "tenant_id": "TENANT-A",
  "buyer_id": "BUYER-17",
  "cart_id": "CART-81",
  "cart_version": 6,
  "currency": "VND",
  "minor_unit_scale": 0,
  "pricing_policy_version": "retail-v8",
  "promotion_policy_version": "loyalty-10-v2",
  "catalog_revision": "catalog-r417",
  "lines": [
    {
      "line_id": "L1",
      "product_id": "PRODUCT-A",
      "variant_id": "VARIANT-A1",
      "quantity": 2,
      "unit_price_minor": "120000",
      "gross_minor": "240000",
      "discount_minor": "24000",
      "net_merchandise_minor": "216000"
    },
    {
      "line_id": "L2",
      "product_id": "PRODUCT-B",
      "variant_id": "VARIANT-B1",
      "quantity": 1,
      "unit_price_minor": "80000",
      "gross_minor": "80000",
      "discount_minor": "8000",
      "net_merchandise_minor": "72000"
    }
  ],
  "totals": {
    "merchandise_minor": "320000",
    "discount_minor": "32000",
    "shipping_minor": "15000",
    "tax_minor": "0",
    "payable_minor": "303000"
  },
  "created_at": "2026-11-22T03:00:00Z"
}
```

The example omits shipping context and detailed policy evidence. A real system must store or link facts that affect the result. Do not double-count taxes or fees at both the line level and order level if they are simply two representations of the same component.

### 4.3. Arithmetic conditions to verify

In the example's model:

```text
gross_i = quantity_i × unit_price_i

net_merchandise_i = gross_i - discount_i

merchandise_total = Σ gross_i
discount_total   = Σ discount_i

payable = merchandise_total - discount_total + shipping + tax
```

Formulas must change if the product has a different pricing structure such as tiered pricing, bundle pricing, or tax-inclusive pricing. Do not force every business case into `quantity × unit_price` when unit price is merely a display figure derived from a bundle.

Keep monetary arithmetic exact, check for overflow, and store the corresponding rounding and allocation rules. Snapshotting a wrong calculation only preserves the wrong result more consistently.

## 5. Creating a snapshot from a consistent pricing result

### 5.1. Never trust totals from the client

The client may send products, variants, quantities, promo codes, or shipping methods. The backend must verify choices and calculate or fetch prices from an authoritative source.

Never create a snapshot by directly copying JSON containing `unit_price`, `discount_total`, and `payable` sent by the browser. Signing or saving that JSON does not make the data source trustworthy.

If the client sends the displayed total, it can be used to detect that the UI is stale and return a prompt to confirm the new price. It must never decide the amount collected.

### 5.2. Avoid mixing data from incompatible points in time

A single calculation might read price A at an old version, promotions at a new version, and shipping fees in a different context. A snapshot must represent a valid calculation result, not an arbitrary collection of values gathered into one record.

Within a single database, transactions and appropriate isolation levels can be used to read consistent data. If policy requires versions to match, they still must be checked; isolation levels do not by themselves prove that every configuration combination is business-valid.

Across multiple services, local transactions do not turn external sources into a global snapshot. One can use a pricing service returning versioned results, immutable datasets, version tokens, or a mechanism to detect source changes and recalculate.

Define the guarantee boundary: which source commits the price, for how long, and which conditions can revoke the result.

### 5.3. Create new instead of mutating old

When the cart or policy requires a change, create a new snapshot, such as `PS-004`. Keep `PS-003` to explain quotes or orders that used it.

Do not change the lines of an old snapshot while keeping the same ID. Doing so causes one ID to no longer represent a single financial content and may cause an old approval to apply to new values.

The relationship from quote to snapshot must also remain stable. Do not silently swap the snapshot referenced by an old quote and still treat it as the content the user accepted.

## 6. Explicitly choose price commitment and lock timing

### 6.1. Two common policies

| Policy | Behavior when catalog price changes |
|---|---|
| Quote commits price within expiration | If the quote remains valid under defined conditions, use the old snapshot even if current prices change |
| Price is indicative prior to confirmation | Upon confirmation, recalculate or verify version; if different, create a new quote and handle acceptance per product flow |

Do not mix the two policies. If price retention was committed, do not silently switch the total to a new price at payment simply because the catalog changed. If the price was not committed, do not present the snapshot as an indefinite right to buy at the old price.

Some conditions may need re-verification, such as access permissions or unreserved resources. Which conditions invalidate a quote must be explicitly modeled; a snapshot does not freeze all external facts.

### 6.2. Time-bounded price lock example

Suppose quote Q-003 points to PS-003, valid until `03:10:00Z` under a price-lock policy. At `03:03:00Z`, unit price A increases from 120,000 to 150,000 VND. With the same discount and shipping of the example, a newly calculated snapshot would total 357,000 VND.

If the buyer accepts Q-003 at `03:04:00Z` and other conditions remain valid, the price-lock policy must allow the order to use 303,000 VND. The fact that the new price is 357,000 VND does not alter PS-003.

If Q-003 expires before acceptance, the backend rejects it and may provide a new quote. Do not silently switch to 357,000 VND and collect funds if the flow requires the user to confirm the new amount.

### 6.3. Quote expiration differs from order payment expiration

A quote may be accepted before expiration to create an order awaiting payment. Thereafter, order processing follows the order's payment deadline and state machine.

Quote expiration after it has been accepted does not cause the order total to change. Conversely, if the order is canceled or past its payment deadline, a late success callback requires a separate process, such as verifying and refunding or handling the exception per policy.

Do not handle that situation by reading the current catalog price to alter the amount of an external transaction that already occurred.

## 7. Binding snapshots to buyers and content

### 7.1. Having an ID does not mean having permission to use it

An attacker may substitute `quote_id` or `snapshot_id` with an ID from another session, account, or tenant. The backend must check authorization on the referenced object, even when IDs are hard-to-guess UUIDs.

Tenant and buyer context must be verified from identity, account relationships, and permission policies. If a user buys on behalf of an organization, representation rights must be checked; never simply treat a `buyer_id` field in JSON as the true identity.

A quote should bind facts that affect the price's meaning, such as:

- Tenant, buyer, and priced cart.
- Cart version and item contents, variants, and quantities.
- Currency, price list, or verified price group.
- Promotional codes and related scope conditions.
- Shipping method and location facts affecting fees or taxes.

It is not necessary to store the entire personal address in a fingerprint; use only necessary facts per policy and manage sensitive data appropriately.

### 7.2. Content fingerprint is not a client-sent total

Cart version or a canonical fingerprint can be used to verify that content has not changed. Canonicalization rules need a schema version, stable line ordering, and clear numeric units.

The backend must generate or verify the fingerprint from authoritative data. If the client sends a hash of a modified cart and the backend merely compares it against another client hash, there is no real protection.

For example, switching from a lower-priced variant A1 to a higher-priced variant A2 after snapshotting must break content matching. Checking only total quantity or total amount fails to detect item substitution.

### 7.3. Snapshots do not freeze authorization

Someone formerly permitted to use an internal price list may have their permission revoked. Define the policy for already-issued quotes: honor the commitment within its window or invalidate upon permission change.

Whichever is chosen, the snapshot itself does not enforce revocation. If invalidation is required, the quote needs a status or permission-check mechanism updated and synchronized with the acceptance step.

Similarly, unauthorized use of another customer's code does not become valid simply because the discount appeared in a snapshot.

## 8. Accepting a quote once via transaction

### 8.1. Separating immutable content from usage state

Suppose the model has:

- `price_snapshots`: immutable price data with tenant and buyer.
- `checkout_quotes`: binds snapshot, cart, version, fingerprint, expiration, and state.
- `orders`: holds the accepted quote and snapshot along with financial content.

The quote state machine can be represented as:

```text
OPEN -> CONSUMED
OPEN -> VOID
OPEN -> EXPIRED
```

`EXPIRED` can be represented as a state or derived from `expires_at`. If a job has not updated the state yet, a row still marked `OPEN` must still be rejected once past expiration.

In the example, quotes are single-use. Products intentionally allowing multi-use quotes need different quotas and state machines; do not drop the single-use condition without an alternative model.

### 8.2. Checking conditions and consuming the quote in the same operation

The illustrative SQL uses PostgreSQL and named parameters. Assume the corresponding columns exist, `context_fingerprint` is computed or verified by the backend, and the actor's authority over the buyer has been checked. With JDBC, use bind parameters; never concatenate input strings.

```sql
BEGIN;

UPDATE checkout_quotes
SET state = 'CONSUMED',
    consumed_at = statement_timestamp(),
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND buyer_id = :verified_buyer_id
  AND id = :requested_quote_id
  AND cart_id = :verified_cart_id
  AND cart_version = :verified_cart_version
  AND context_fingerprint = :verified_context_fingerprint
  AND version = :expected_quote_version
  AND state = 'OPEN'
  AND expires_at > statement_timestamp()
RETURNING snapshot_id;

-- Backend must receive exactly one row.
-- Zero rows: ROLLBACK and stop, do not proceed to create order.

INSERT INTO orders (
    tenant_id,
    id,
    buyer_id,
    quote_id,
    price_snapshot_id,
    currency,
    total_minor,
    status
)
SELECT
    s.tenant_id,
    :new_order_id,
    s.buyer_id,
    :requested_quote_id,
    s.id,
    s.currency,
    s.total_minor,
    'PAYMENT_PENDING'
FROM price_snapshots AS s
WHERE s.tenant_id = :verified_tenant_id
  AND s.buyer_id = :verified_buyer_id
  AND s.id = :snapshot_id_returned_above;

-- Backend must check INSERT created exactly one order.
-- Write mandatory data, audit, and outbox before COMMIT.

COMMIT;
```

Stopping control after each statement belongs to the application; a SQL script does not automatically halt just because `UPDATE RETURNING` or `INSERT SELECT` returns zero rows.

The example shows consuming the quote and pulling prices from the snapshot. It does not yet include reserving inventory, promotional budgets, checking all permission sources, or full schema constraints; those parts must be coordinated according to the system's consistency boundaries.

### 8.3. Precisely defining the expiration check point

The example uses `statement_timestamp()` to evaluate the quote at the start of the quote-consumption statement. In PostgreSQL, `CURRENT_TIMESTAMP` reflects the transaction start time, which may be inappropriate if a transaction remains open long before the acceptance step.

The policy here allows a quote to be accepted at that step, with the transaction completing afterward. It does not claim the quote must remain valid at every subsequent point or at commit time.

If the product requires a different timing condition, the checkpoint and lock-wait handling must be redesigned accordingly. Use a trusted server/database clock; never use a client-declared timestamp to extend validity.

### 8.4. Constraints and rollback

There should be a unique constraint such as `UNIQUE (tenant_id, quote_id)` on orders in the single-use quote model. Foreign keys and composite keys must protect that the order, quote, and snapshot share the same tenant, buyer, and defined references.

For example, composite foreign keys can ensure the quote/snapshot pair on an order is the exact pair issued together, rather than merely proving both IDs exist independently. Actor permissions must still be checked separately.

If order creation or mandatory data writes fail, rolling back the entire transaction must revert quote consumption to its prior state. Never commit a consumed quote and then create the order in a separate transaction without a recovery mechanism.

After a successful commit, do not automatically revert a quote to `OPEN` simply because payment is not yet complete. When retry or cancellation is needed, follow the order state machine and associated reservations.

### 8.5. Idempotency and single-use quotes complement each other

An idempotency key identifies a retry of the same order-creation action. A single-use quote prevents different actions from reusing a quote meant for only one order.

A complete flow must recognize idempotency before treating a consumed quote as an error. If the first request committed but the response was lost, a retry with the exact key and content must resolve to the already-created order, after checking permission to read the result.

The same key with a different quote or business content must be rejected per contract. Changing keys must not create a second order from an already-used quote. The idempotency record, order, and quote consumption need a consistent write mechanism.

## 9. Payment and refunds follow finalized amounts

### 9.1. Payment instructions pull from the order

After creating an order, the payment worker or API must retrieve currency and amount from the order's finalized financial content. Never re-read current product prices to compute the amount sent to the payment gateway.

In the example, the payment instruction for the order from PS-003 is 303,000 VND, even if the catalog has changed. The instruction needs a stable business code and a deduplication mechanism suitable for the provider.

If the client-side API sends an `amount` when initiating payment, the backend must ignore its price-determining role or match it as a condition to detect a stale UI. This field must never overwrite the order total.

For a valid order with a zero total, use a dedicated completion flow per policy while still checking permissions, promotions, inventory, state, and idempotency. Do not assume a payment gateway accepts a zero-amount charge.

### 9.2. Reconcile callbacks against finalized content

Webhooks or query results must have their source verified and be linked to the right transaction, provider account, and order. Match amount and currency using the exact units of the provider's API.

Do not mark an order as paid simply because a callback has the same `order_id`. Underpayments, different currencies, or incorrect references must go through a discrepancy-handling workflow.

Duplicate webhooks or late-arriving events must not record financial effects twice or regress state illegally. A stable snapshot provides the reference amount to reconcile against, but does not by itself deduplicate messages.

### 9.3. Refunds require actual collected amounts and original allocations

Snapshots help identify prices, discounts, and allocations at the time the order was finalized. However, the refundable amount also depends on what was actually collected, previous refunds, current status, and refund policy.

Do not calculate refunds using the current price of the product. If post-discount amounts were allocated to lines, use that historical data per policy instead of recalculating percentages and rounding independently.

Ensure that total successful refunds plus pending holds never exceed the refundable limit, even under concurrent requests. Snapshot immutability does not by itself prevent refunding the same amount twice.

### 9.4. Adjustments create new records

If the price must change after an order is finalized, use an adjustment workflow, versioned order amendment, surcharge, or refund appropriate for the product. Record links to the original snapshot and financial effect.

Never edit PS-003 to a new total while keeping all payment references intact. History would no longer explain the collected amount and accepted content.

## 10. Protecting snapshots from tampering and replay

### 10.1. Server-stored snapshots

For snapshots in the database, restrict updates or deletions of financial content via runtime accounts. All write paths such as imports, background jobs, and admin tools must follow the create-new-version rule.

A hash column can help detect unexpected data changes when a trusted verification anchor exists. If an attacker can modify both the content and the hash, the hash does not independently provide tamper protection.

Separate administrative privileges, monitor adjustments, and keep sufficient audit trails to link snapshots to requesters, policies, quotes, orders, and monetary transactions.

### 10.2. Client-carried snapshots or quotes

If the system returns a token containing quote data for the client to bring back, the token must have its integrity and issuer verified using a designed protocol, such as an appropriate signature or MAC.

The payload must bind the proper scope: buyer, tenant, cart content, currency, policy, expiration, intended purpose, and replay-protection identifiers per the model. Canonicalize signed data and manage versions and verification keys.

A signature does not automatically guarantee:

- The current caller is authorized to use that token.
- The quote has not been revoked or consumed.
- Inventory or budget has been reserved.
- A token is not replayed concurrently to create two orders.
- Data inside is kept confidential.

A token with a valid signature can still be expired, belong to the wrong user, or be already used. If a quote is single-use, a state or consumption-tracking mechanism with consistency is required; verifying the signature on each request is insufficient.

### 10.3. Do not use snapshots as a store of secrets

A snapshot may contain internal prices, customer segments, or sensitive commercial terms. Return only fields the user is permitted to view; internal records and displayed views may differ.

Do not place access tokens, secret payment details, or full personal data into snapshots merely for tracing convenience. Reference data and store evidence strictly according to need, access permissions, and retention policies.

## 11. Meaningful error handling and auditing

When a quote cannot be used, the backend should internally distinguish causes such as expiration, content change, prior consumption, invalidation, or wrong authorization. Client responses must follow a policy that avoids leaking out-of-scope resources.

Example of a generic response for a quote requiring recalculation:

```json
{
  "code": "QUOTE_NOT_USABLE",
  "message": "The quote is no longer valid. Please confirm a new quote."
}
```

Do not return a new quote containing another buyer's data simply because the client knew a quote ID. Retries of a request that successfully created an order must return a valid idempotency result rather than always turning into an "already used" error.

Audits should record distinct events such as snapshot creation, quote issuance, quote acceptance, rejection due to content change, and payment instruction creation. Never log `PAYMENT_SUCCEEDED` when only locking the price.

Useful facts include snapshot ID, quote ID, order, tenant, actor, cart version, policy version, canonical amounts, and state-transition reasons. Write mandatory success evidence with the same consistency mechanism as the business action; if the transaction rolls back, do not describe it as accepted.

Monitor suspicious patterns such as probing multiple quote IDs, repeatedly using expired quotes, or changing contents after receiving a promotional price. Auditing aids detection, while authorization and invariants must block the effect right at the write step.

## 12. Testing based on logic attack scenarios

### 12.1. Matrix of authorization, content, and price

| Scenario | Result to prove |
|---|---|
| Modify `payable` or `unit_price` in request | Does not alter the authoritative price on the backend |
| Use another buyer's snapshot or quote | Caught by permission and scope checks |
| Use a quote in another tenant | Does not create a cross-tenant order |
| Change variant, product, or quantity after pricing | Rejected as not matching old content |
| Change delivery zone or price-affecting method | Checked via binding and policy |
| Match the total while swapping items | Still detected as different content |
| Catalog changes while a price-lock quote is valid | Order uses snapshot per commitment, does not alter total |
| Catalog changes for indicative prices | Recalculated or verified, handles new price acceptance per policy |
| Quote expired but row still says `OPEN` | Blocked by time condition |
| Change policy or edit historical price list | Old orders remain explainable via immutable data |
| Tampered token or wrong purpose | Not verified or applied as a valid quote |
| Validly signed token already used | Cannot create an additional order in single-use model |

### 12.2. Race condition and retry testing

Key scenarios include:

1. Two requests with different keys consuming the same quote: at most one order created.
2. Two requests with the same key and same content: resolve to the same business effect.
3. First request commits but response is lost: retry retrieves the exact old order without consuming benefits again.
4. Order creation or mandatory audit step fails after consumption: rollback does not leave the quote partially consumed.
5. Quote invalidated concurrently with acceptance: outcome respects locking, versioning, and chosen permission timing protocol.
6. Cart modified concurrently: old snapshot is never paired with new line items.
7. Two orders competing for inventory or promo budget: valid quotes do not exceed unreserved resources.
8. Quote expires near acceptance step: outcome matches expiration-check timing definition, even after waiting on locks.

Use two connections and synchronization points to control execution schedules rather than merely adding sleep timers. Verify final post-commit data as well as associated reservations, idempotency records, and outbox entries.

### 12.3. Testing downstream financial flows

- Payment instruction uses the exact finalized amount and currency, even if catalog changes.
- Webhook with wrong amount or currency is not accepted as valid payment merely due to matching order ID.
- Duplicate webhooks do not create duplicate financial effects.
- Late payment for an expired order is handled by a dedicated state machine.
- Partial refunds use historical data and limits, not current prices.
- Zero-total orders still enforce authorization, promo limits, inventory, and deduplication.

### 12.4. Properties verifiable across datasets

```text
Accepted order -> referenced snapshot exists and is in scope.

Same immutable snapshot -> same finalized financial content.

Catalog price changes -> do not alter old snapshot data.

Single-use quote -> no two orders commit from the same quote.

Payment request amount = finalized order amount, in exact units.

Every post-finalization adjustment -> has a linked record and separate evidence.
```

Properties must reflect actual policy. Never assert that "a snapshot is always usable" or "a quote always reserves inventory", as those exceed the price record's responsibility.

## 13. Decisions to finalize before implementation

- From which price source is the snapshot created, and is the result version-consistent?
- Does the quote lock the price or is it merely indicative, and what conditions can invalidate it?
- At which step is the price finalized, and at what point is quote expiration evaluated?
- How is the snapshot bound to the buyer, cart content, and fee/tax context?
- Are quote consumption, order creation, and entitlement reservation safe under concurrency?
- Does a retry return the same order while still checking permissions properly?
- Do payments, refunds, and audits all reference the same finalized data?
- Do adjustments create new versions and effects rather than overwriting history?

A price snapshot holds security value when it serves as stable evidence of determined financial content while being used inside a workflow with authorization and state controls. When that holds, price changes, payload tampering, or retries can no longer arbitrarily turn accepted content into a different financial transaction.

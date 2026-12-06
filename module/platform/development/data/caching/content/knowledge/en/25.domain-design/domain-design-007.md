# Handling Freshness for Prices, Promotions, and Inventory

## 1. Why Does “Valid Cache” in E-Commerce Not Equal “Unexpired TTL”?

A product page may display:

```text
SKU: LAPTOP-42
List price:        25,000,000 VND
Promotional price: 22,500,000 VND
Displayed stock:   7 items
```

When a user views the page, these values may come from Caffeine L1, Redis L2, or a CDN. Yet seconds later:

- Operations lowers the price from 25 million to 24 million VND.
- A 10% discount campaign expires right at 00:00.
- Two other shoppers place orders for 6 items combined, dropping sellable stock sharply.

If the API keeps serving stale prices or quantities because the cache entry still has 60 seconds of TTL left, the following can occur:

1. **Wrong display:** users see expired prices or promotions.
2. **Wrong decisions:** the app computes checkout totals from stale cached prices instead of checking active rules.
3. **Overselling commitments:** the system accepts orders exceeding stock based on cached quantities.
4. **Entitlement drift:** already-redeemed, over-budget, or revoked coupons get applied anyway.

**Cache is a read-optimization copy, never the source of truth for money and inventory commitments.** For decisions carrying financial impact or fulfillment obligations, explicitly define commitment timing, revisions, price-lock policies, and transactional operations at the authoritative source.

This lesson belongs to the **Business Design** chapter of the **DATA_CACHING** module. The module’s objective is reducing latency and data source load while controlling correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede prevention, and distributed caching; and applying Caffeine, Redis, and Spring Cache to measure operational effectiveness. Here, cache design is driven by the **business invariants of pricing, promotions, and inventory**, rather than starting by picking a single blanket TTL.

After this lesson, you will be able to:

1. Distinguish **display/reference prices**, **customer quotes**, **order-committed prices**, and price-adjustment policies.
2. Distinguish **displayed promotions** from **actual eligibility and remaining budgets/redemption limits**.
3. Distinguish **observed inventory**, **available-to-promise**, **reservations**, and **fulfillment commitments**.
4. Define **freshness budgets** per data class and business decision point.
5. Design cache keys carrying tenant, market, currency, price list, customer segment, campaign revision, and warehouse/stock scope.
6. Combine TTLs, post-commit invalidation, outboxes, revision/generation guards, and bounded fallbacks.
7. Use Caffeine/Redis/Spring Cache in their proper roles without letting caches cause overselling.
8. Test price-update races, exact promotion boundaries, concurrent checkout contention, duplicate/lost events, and cache outages.

## 2. Three Distinct Domains Sharing One Product Page

| Data | Business question | Change rate | Consequence if stale | Decision boundary |
| --- | --- | --- | --- | --- |
| **Price** | How much must the customer pay, per price list/currency? | Price lists, taxes, contracts, flash sales | Wrong display; wrong checkout totals | Pricing/quote/checkout |
| **Promotion** | Who qualifies, what discount applies, is budget/usage left? | Schedules, users, coupon usage, quotas | Applying expired promos or exceeding budgets | Promotion eligibility/redemption |
| **Inventory** | How much can be promised in this warehouse/channel? | Every order, receipt/dispatch, hold, cancel, return | Overselling, forced order cancellations | Inventory reservation/commit |

**Never bundle all fields into a single cache record without understanding their separate lifecycles.** Prices update via price-list revisions, promotions expire by clock boundaries, and inventory shifts on every order. A `ProductDetailDTO` carrying all three must accept **per-part policies**, or serve strictly as a point-in-time snapshot with explicit usage limits.

### 2.1. Three kinds of “correct”

- **Syntactically valid:** response carries properly typed fields and parses cleanly as JSON.
- **Version-valid:** data belongs to the revision/generation or validity window required by the reader.
- **Business-decision-valid:** prices are verified at checkout, coupons are checked and redeemed within limits, and inventory is reserved atomically.

A 99.9% cache hit rate does not guarantee all three. Returning stale stock fast and accepting an invalid order only lets the system **fail faster**.

## 3. Read Path and Transaction Commitment Model

```mermaid
flowchart TD
    U["User opens product page"] --> P["Product-page aggregation"]
    P --> L1["Caffeine L1 (display data)"]
    L1 -->|Miss| L2["Redis L2 (snapshot/version)"]
    L2 -->|Miss| S["Pricing / Promotion / Inventory read APIs"]
    S --> DB["Authoritative data sources"]
    P --> D["Display price, offers, estimated availability"]
    D --> C["User confirms order placement"]
    C --> Q["Pricing quote / current policy validation"]
    Q --> E["Promotion eligibility + redemption guard"]
    E --> R["Inventory atomic reservation"]
    R --> T["Order commit / payment workflow"]
    T --> O["Transactional outbox / invalidation events"]
    O -. "Bump revision, evict/update copies" .-> L2
    O -. "Notify or version guard" .-> L1
```

**Display paths** optimize latency and bounded availability, serving policy-labeled stale data when permitted. **Transaction commit paths** must re-verify business invariants at authoritative sources; never turn cached browser prices or stock counts straight into committed writes.

### 3.1. Contract boundaries across services

Shape outputs with explicit business meaning instead of returning a bare `long quantity` or `BigDecimal price`:

```json
{
  "sku": "LAPTOP-42",
  "currency": "VND",
  "displayPrice": "25000000",
  "priceListId": "retail-vn",
  "priceRevision": 73,
  "promotionRevision": 18,
  "inventoryRevision": 291,
  "observedAt": "2026-12-05T03:00:00Z",
  "availabilityLabel": "LOW_STOCK",
  "displayOnly": true
}
```

This is an **illustrative display response**, not a universal mandatory schema. `observedAt` states when the data was observed/verified per contract—it does not guarantee stock remains available at checkout. Each `revision` should come from the authoritative source, never derived from Redis write timestamps.

## 4. Define Freshness Budgets per Action

Before setting TTLs, ask:

1. Does the cache read serve **display**, **recommendations**, **quoting**, or **order commits**?
2. If information is N seconds stale, who absorbs the loss and what may the system do?
3. Are there **hard validity boundaries**, like a coupon ending at 00:00 or a quote expiring after 5 minutes?
4. Is there reliable post-commit invalidation, or only TTL?
5. When Redis/origin fails, may stale data be served or must the decision be rejected?

A **discussion table**, not production figures:

| Use case | Desired freshness | Stale allowed on error? | Where is it re-verified? |
| --- | --- | --- | --- |
| Category page, indicative price | Tens of seconds to minutes if business permits | Possibly within clear limits and labeled | Pricing/checkout |
| Checkout price confirmation | Per active pricing policy or valid issued quote | Never commit prices from unverified cache | Pricing quote/transaction |
| Public promo banner | Until campaign end boundary | Brief stale display if accepted, never apply invalid offer | Promotion eligibility |
| Personal coupon, remaining quota | Current eligibility and usage count | Never redeem coupons from stale cache | Atomic redemption check |
| “In stock” badge | Small staleness, purely indicative | Possible if UI labels clearly, per policy | Inventory reservation |
| Cart hold | Valid unexpired reservation token | Never use stale to extend holds | Inventory reservation ledger |
| Order commit and stock deduction | Atomic consistency per SKU/warehouse/channel | Never allow overselling due to cache errors | Transaction/atomic reservation |

### 4.1. Stale budgets are not necessarily a single TTL

A policy may separate:

```text
freshUntil: deadline until which data may be served as fresh
displayStaleUntil: final deadline for showing old snapshot during source outages
businessValidUntil: domain validity deadline for using the price/promotion
storageExpireAt: deadline when cache provider may physically purge entry
```

These timestamps can differ. **Retaining a Redis entry for 10 minutes does not make that price valid for 10 minutes.** Physical TTL governs copy storage, not commercial promises.

### 4.2. Common bug: refreshing freshness on cache hits

Never reset `observedAt` or `loadedAt` to current time whenever serving a cached copy. Doing so disguises unverified stale data as “fresh” forever and hides origin outages.

## 5. List Price, Quoted Price, Committed Price, and Price-Lock Policies

“Product price” is rarely one concept. It can include:

- **List/display price:** indicative price on the product page.
- **Price-list price:** scoped by market, tenant, channel, tier, or contract.
- **Promotional effective price:** after applying current discount eligibility rules.
- **Quoted price:** price quoted to a specific basket/customer, carrying an ID and expiry.
- **Committed order price:** price locked per transaction terms and persisted on the order.

A `PriceView` in Redis works well for display. Yet **never charge customers from a display cache** when policy requires reading current price lists or validating an active quote.

### 5.1. Price snapshot for display

```json
{
  "sku": "LAPTOP-42",
  "market": "VN",
  "currency": "VND",
  "priceListId": "retail-2026",
  "basePrice": "25000000",
  "priceRevision": 73,
  "effectiveFrom": "2026-12-01T00:00:00Z",
  "effectiveUntil": "2026-12-07T17:00:00Z",
  "loadedAt": "2026-12-05T03:00:00Z"
}
```

Monetary amounts should use **explicit currencies** with `BigDecimal` (or integer minor units with clear rules). Avoid binary floating point for prices; align rounding, tax-inclusive/exclusive rules, and currency scale.

### 5.2. Quotes are a different contract from cached prices

Example:

```json
{
  "quoteId": "Q-83417",
  "customerScope": "account-17",
  "basketHash": "hash-of-validated-basket",
  "currency": "VND",
  "items": [
    {"sku": "LAPTOP-42", "quantity": 1, "unitPrice": "22500000"}
  ],
  "pricingRevision": 73,
  "promotionRevision": 18,
  "validUntil": "2026-12-05T03:05:00Z",
  "status": "ISSUED"
}
```

A quote can be stored durably or cached per contract, yet **a quote ID is not automatic payment authorization**. At checkout:

1. Verify quote ownership, basket, quantities, currency, and expiry.
2. Apply business policy: **honor the quoted price within validity** or **reprice at checkout**.
3. Validate promotions/coupons under the quote’s terms.
4. Reserve inventory and create the order via the proper transaction/saga.
5. Ensure retries with the same `idempotencyKey` never duplicate orders or discounts.

**Never silently jump the price from 22.5M to 24M at payment** if terms promised a price lock; conversely, never honor expired quotes if policy forbids it. Make the policy explicit in API and UX.

### 5.3. When prices change, revisions matter more than TTLs

```text
t0: priceRevision=73, price 25,000,000
t1: DB COMMITs revision=74, price 24,000,000
t2: Redis may still retain revision 73
t3: Checkout request requires minPricingRevision=74
```

At `t3`, cached revision 73 must not be accepted merely because 30s of TTL remain. Readers must fetch a sufficiently new revision, or fail/pause checkout if authoritative sources are unavailable. If business rules **honor quote revision 73**, the system must validate that explicit quote rather than inferring validity from a lingering cache key.

## 6. Promotions: Scheduled, Conditional, and Budgeted Freshness

A promotion campaign spans multiple layers:

```text
Campaign definition:
  promoId, startAt, endAt, discount rule, eligible SKUs/segments

Eligibility:
  tenant, customer, membership tier, geographic region, basket

Budget/quotas:
  maxRedemptions, perCustomerLimit, remainingBudget, redeemedCount

Redemption:
  consume coupon/slot, bind to order, idempotent commit/rollback
```

**Never cache a single `isEligible=true` by `promoId` across all customers.** Eligibility depends on user, basket, membership status, and prior redemptions.

### 6.1. Accuracy at scheduled transition boundaries

Example campaign:

```text
Start: 2026-12-05 10:00 Asia/Ho_Chi_Minh
End:   2026-12-05 10:30 Asia/Ho_Chi_Minh
Time rule: [startAt, endAt) = inclusive start, exclusive end
```

If a campaign ends at 10:30 and a banner or rule was cached at 10:20 with a 30-minute TTL, it must not keep advertising “on sale” until 10:50. **Effective max TTL must respect the campaign deadline**, e.g.:

```text
effectiveCacheTtl = min(configuredTtl, endAt - now, nextKnownRuleBoundary - now)
```

Also implement invalidation/recalculation for unscheduled edits, such as an admin cancelling the campaign early at 10:15. Shortening TTL to the scheduled end does not handle early cancellations.

### 6.2. Eligibility snapshots differ from atomic redemption

An “eligible to participate” check may be cached briefly to render an “Apply” button if policy permits. Yet a coupon limited to **one use per user** must be redeemed via an atomic conditional check or equivalent mechanism. Two devices might both see `eligible=true` from cache; only one redemption may commit if the limit is 1.

### 6.3. Stacking promotions require ruleset revisions

If policy flips from “non-stackable” to “stackable” in a deployment, cached results carrying only `promoId` without **rule-set revision/stacking policy** become wrong even when base prices never changed.

Keys or envelopes typically need:

```text
market | tenant | customerSegment | basketSignature
| priceListRevision | promotionRuleRevision | effectiveTimeWindow
```

Keep raw tokens, emails, sensitive data, and per-request IDs out of keys. For per-customer promotions, check permissions per request and consider skipping caching for sensitive outputs.

## 7. Inventory: “Displayed” Differs from “Available-to-Promise”

Key concepts:

- **On-hand:** physical quantity recorded on warehouse books.
- **Allocated/reserved:** stock committed to orders, in-flight checkouts, or warehouse transfers.
- **Safety stock:** buffer kept off-market.
- **Available-to-promise (ATP):** sellable quantity computed under a business-approved formula.
- **Available-to-sell (ATS):** term sometimes used in retail; define contract clearly if it differs from ATP.

A simplified model:

```text
available = max(0, onHand - reserved - safetyStock)
```

Production reality also involves incoming stock, preorders, backorders, channels, warehouse routing, damaged goods, pack sizes, and reservation expiry. **Never treat that formula as universal across every system.**

### 7.1. Why caching integer stock counts is unsafe for committing orders

```mermaid
sequenceDiagram
    participant A as Customer A
    participant B as Customer B
    participant C as Redis cache (available=1)
    participant I as Inventory DB
    A->>C: GET available(SKU)=1
    B->>C: GET available(SKU)=1
    A->>I: Place order for 1 item
    B->>I: Place order for 1 item
    Note over I: Without an atomic guard, both may be accepted
```

Overselling cannot be prevented by setting TTL=1s or running `SETNX` on an inventory cache key. You need **atomic conditional writes** in the inventory source/ledger, or a reservation service proven invariant-safe across retries, failovers, and multiple nodes.

### 7.2. Display UIs should avoid overpromising labels

For example:

```text
“In stock” / “Low stock” / “Availability check required”
“Stock status updated at 10:02”
“Items in cart are not reserved until order placement”
```

When stock turns over rapidly, status labels with timestamps make far more sense than claiming “exactly 7 left” from an aging snapshot.

## 8. Invariants to Protect During Checkout

Common invariants:

| Invariant | Verification source | Why cache reads are insufficient? |
| --- | --- | --- |
| Never sell past warehouse/channel available | Inventory transaction/atomic reservation | Concurrent reads all observe stale counts |
| Single-use coupons never redeemed twice | Promotion redemption ledger | Cached eligibility is not atomic consumption |
| Never exceed campaign budget | Budget reservation/ledger with atomic check | Parallel checkouts both see remaining budget |
| Order total matches valid quote/policy | Pricing quote validation + order snapshot | Displayed prices may already be expired |
| Payment retries never create duplicate orders | Idempotency/unique constraints | Cache keys alone do not resolve retries |
| Never complete orders if mandatory step fails | Transaction/saga + compensation | Redis/cache puts do not commit with DB |

**Separate indicative status from legally/financially binding state.** Product pages can tolerate async updates, whereas checkout must enforce clear failure contracts if authoritative sources go down.

## 9. Cache Keys Must Preserve Business Context per Data Type

A key carrying only `sku` can wrongly serve:

- Tenant A’s prices to Tenant B;
- VND prices to a customer browsing in USD;
- B2B contract pricing to retail shoppers;
- Hanoi warehouse stock to a customer fulfilled from HCMC;
- VIP-tier promotions to ineligible users.

### 9.1. Three contract-driven key schemas

```text
PriceDisplayV4:
  tenantId / market / channel / priceListId / sku / currency
  + segment (if it affects price)
  + priceRuleRevision or matching namespace generation

PromotionDisplayV3:
  campaignId / ruleRevision / market / channel / eligibilitySegment
  + effectiveWindow (if needed)

InventoryAvailabilityV2:
  sku / fulfillmentRegion / warehousePool / salesChannel
  + inventoryRevision or generation floor per policy
```

These are **mental templates**, not mandates to force every field into every key. Adding `segment` when pricing is segment-independent only fragments caches; if inventory pools across all warehouses omnichannel, keys must match actual fulfillment scope.

### 9.2. Stable key encoding to avoid collisions

Raw concatenation:

```text
tenant + ":" + sku
```

collides when inputs contain `:`. Use strict validation, canonical encoding, length-prefixing, or immutable composite keys with clean serializers. When Redis serves multiple services, prefix keys by app/environment/schema/region. **Never put raw passwords, access tokens, cookies, or PII in Redis keys**; they surface in logs and ops tooling.

### 9.3. Keys do not replace authorization checks

Client-passed `tenantId` must be checked against the verified principal, not merely folded into cache keys. Cache hits are safe only within verified access scopes. For per-user promotions, separate shared public campaign metadata from user-specific eligibility/limit checks.

## 10. Event- and Deadline-Driven TTLs, Not Just Constants

Suppose:

```text
configuredTtl     = 120s
campaign.endAt    = t + 25s
priceList.validTo = t + 90s
```

For a view depending on both pricing and promotions, the **fresh window** must be capped by the earliest known boundary. Model:

```text
freshUntil = min(
  loadedAt + configuredFreshness,
  nextPriceBoundary,
  nextPromotionBoundary,
  nextInventoryPolicyBoundary
)
```

Note that this still **does not handle unscheduled edits** (admin pauses promo, emergency price change, warehouse cycle count). Those require post-commit invalidation/version notifications.

### 10.1. Soft TTL vs. hard validity

Cache envelope example:

```json
{
  "schemaVersion": 4,
  "sourceRevision": 74,
  "loadedAt": "2026-12-05T03:00:00Z",
  "freshUntil": "2026-12-05T03:00:30Z",
  "displayStaleUntil": "2026-12-05T03:02:00Z",
  "businessValidUntil": "2026-12-05T03:01:00Z",
  "payload": {"sku": "LAPTOP-42", "displayPrice": "24000000"}
}
```

If policy allows displaying prices only before `businessValidUntil`, an entry still sitting in Redis past `businessValidUntil` must not be served as current. `displayStaleUntil` also cannot override pricing contract limits. For inventory, **hard validity for selling is the atomic reservation at checkout**, not a cached snapshot timestamp.

### 10.2. Retention longer than freshness

To retain stale public entries for upstream outage fallbacks, physical Redis TTL must outlive the fallback window; readers still check soft TTLs and hard stale limits. Using `SET key value EX 30` purges the key at 30s, leaving no body for fallback afterward.

**Allow stale serving only where business rules tolerate it.** Never use “stale-if-error” to complete orders using revoked coupons or exhausted stock.

### 10.3. Jitter and promotion expiration boundaries

To stop entries from expiring together, add key-scoped deterministic/random jitter to cache lifecycles. Yet if a campaign ends at 10:30, **jitter must never push validity to 10:31**. Spread refreshes by ending earlier than hard deadlines, never extending past them.

## 11. Display Prices in Spring Cache: Store Only Versioned Snapshots

Simple region example for display prices:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record DisplayPrice(
    String tenantId,
    String sku,
    String priceListId,
    String currency,
    BigDecimal amount,
    long priceRevision,
    Instant effectiveFrom,
    Instant effectiveUntil,
    Instant observedAt
) {}
```

Service:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class DisplayPriceReader {
    private final PriceSource priceSource;

    public DisplayPriceReader(PriceSource priceSource) {
        this.priceSource = priceSource;
    }

    @Cacheable(
        cacheNames = "displayPriceV4",
        keyGenerator = "displayPriceKeyGenerator",
        unless = "#result == null"
    )
    public DisplayPrice view(
            String tenantId,
            String sku,
            String priceListId,
            String currency) {
        return priceSource.loadDisplayPrice(
            tenantId, sku, priceListId, currency);
    }
}
```

`PriceSource` and `displayPriceKeyGenerator` are application-supplied components. A `KeyGenerator` should output canonical keys with tenant, SKU, price list, and currency, avoiding delimiter collisions. **Annotations do not automatically compare `priceRevision`, verify `effectiveUntil`, or invalidate after DB commits.**

### 11.1. Provider TTL configuration is a separate step

Caffeine uses write/access expiration; `RedisCacheManager` uses `RedisCacheConfiguration.entryTtl(...)` per region. When freshness depends on per-entry `effectiveUntil`, region-wide fixed TTLs fall short: readers must inspect business validity or use provider-supported per-entry expiry.

Example:

```java
// Display-path check pseudocode:
DisplayPrice price = displayPriceReader.view(...);
if (!now.isBefore(price.effectiveUntil())) {
    // Do not serve as currently effective price.
    // Reload source or show UI notice that current price is pending.
}
```

In Spring proxy mode, calling `this.view(...)` inside the same bean bypasses `@Cacheable` interceptors. Place pre/post cache validation on an explicit service facade, never assuming annotations fire on internal calls.

### 11.2. Never share mutable cached DTOs across requests

Price DTOs should be immutable snapshots. With Caffeine, caches return shared Java references; if a caller mutates fields/segment lists on a cached object, subsequent requests observe corrupted state. With Redis, deserialization allocates fresh copies per read yet does not cure stale schemas/revisions.

## 12. Checkout: Finalizing Quotes, Promos, and Reservations in a Verified Flow

```mermaid
sequenceDiagram
    participant U as Client
    participant O as Checkout/Order Service
    participant P as Pricing
    participant M as Promotion
    participant I as Inventory
    participant DB as Order DB
    U->>O: POST /checkout with basket + idempotencyKey
    O->>O: Authenticate customer and check retries
    O->>P: Validate quote or compute price per policy
    P-->>O: Price/tax/currency + pricingRevision
    O->>M: Validate rules and reserve/consume coupon quota
    M-->>O: Promotion hold / redemption id
    O->>I: Reserve SKU/quantity per warehouse
    I-->>O: reservationToken + expiresAt or OUT_OF_STOCK
    O->>DB: Commit order snapshot and state
    DB-->>O: Order id + total
    O-->>U: Order result / payment prompt
```

The diagram shows **business steps**, not a claim that three services share one database transaction. Across separate microservices, use **sagas/state machines**, TTL-bounded reservations, idempotency, compensation, and uncertain-payment handling. Reserve order (coupon vs. stock) depends on strategy; failures must release holds or let them expire cleanly per contract.

### 12.1. Never trust client-submitted totals

A client can send:

```json
{
  "sku": "LAPTOP-42",
  "quantity": 2,
  "clientUnitPrice": "1",
  "couponCode": "SALE10"
}
```

`clientUnitPrice` is purely informational, **never a billing input**. Order services must pull validated prices from scoped quotes or recompute server-side from authoritative sources/policies, including taxes and fees.

### 12.2. “Price lock” does not mean “inventory hold”

A 5-minute price quote does not necessarily hold inventory for 5 minutes. Conversely, a 3-minute stock reservation might not hold a promotion past its end unless terms say so. Maintain **independent tokens/lifetimes** and surface clear statuses in API/UX.

## 13. Inventory Reservation: Atomic Conditional Decrement

Suppose a table tracks sellable count:

```sql
CREATE TABLE inventory_available (
  warehouse_id VARCHAR(64) NOT NULL,
  sku VARCHAR(128) NOT NULL,
  available BIGINT NOT NULL,
  revision BIGINT NOT NULL,
  PRIMARY KEY (warehouse_id, sku),
  CHECK (available >= 0)
);
```

This is a **minimal teaching schema**, omitting on-hand/reserved ledgers, receiving, returns, multiple UOMs, and distributed warehouses.

One way to prevent overselling is an atomic conditional DB update:

```sql
UPDATE inventory_available
SET available = available - :qty,
    revision = revision + 1
WHERE warehouse_id = :warehouse
  AND sku = :sku
  AND available >= :qty;
```

Success criterion: **affected row count must equal 1**. If 0, either stock is insufficient or the key does not exist; treat as “unable to reserve”, never silently accepting the order.

### 13.1. Why share a transaction with the reservation record?

When deducting available stock and issuing a reservation token, both operations must stay consistent:

```text
BEGIN
  check idempotency key / existing reservation
  UPDATE available WHERE available >= qty
  INSERT reservation(id, sku, warehouse, qty, expiresAt, status='HELD')
  INSERT outbox(stockReserved, revision)
COMMIT
```

In a supporting transactional DB, keep these inside **one transaction** so crashes cannot deduct stock without creating a reservation. Across separate DBs/services, use sagas/compensation and duplicate-message guards.

### 13.2. Validate inputs and integer overflow

Reject `qty <= 0`; enforce positive integers within item, UOM, and max-order bounds. For large quantities or unit conversions, guard against overflow and rounding errors. A `CHECK (available >= 0)` constraint does not replace API business validation.

### 13.3. Atomic Redis `DECRBY` does not make Redis the source of truth

`DECRBY` on one Redis key is atomic on the handling node, yet **does not form a durable transaction** across inventory ledgers, order DBs, events, and payments, nor prevent losing acknowledged writes on async failovers. Redis can serve as an inventory authority only with dedicated durability/replication, idempotency, reconciliation, and oversell analysis. A safer default for this lesson is **caching availability for display, reserving via transactional source**.

## 14. Reservation Expiry and Returning Stock

A hold may expire after 3 minutes:

```text
HELD -> CONFIRMED   (order completed per policy)
HELD -> EXPIRED     (deadline passed unconfirmed)
HELD -> RELEASED    (customer cancelled or checkout failed)
```

On release/expiry, available stock must increment **exactly once**. Concurrent expiry workers, retries, and payment callbacks must never restock twice.

### 14.1. Conditional state transition

```sql
UPDATE inventory_reservation
SET status = 'RELEASED'
WHERE reservation_id = :reservationId
  AND status = 'HELD';
```

Only when transitioning `HELD` to `RELEASED` updates exactly one row may inventory/ledger balances be credited back **inside the same transaction or an idempotent workflow**. Never split the two writes unprotected.

### 14.2. Never rely solely on Redis TTL to restock

An expired Redis reservation key does not mean an event was durably processed and stock restored. Keyspace expiration notifications are not a reliable replayable transaction queue. Maintain persistent reservation records/ledgers and an idempotent expiry scanner/transition job on `expiresAt` with retries and reconciliation.

### 14.3. Risk of over-holding stock

If the expiry worker stalls, inventory remains locked indefinitely; if it runs late, customers may get “expired” messages right as delayed payment callbacks arrive. Explicitly define **confirmation cut-off points**, late-payment handling, and refund policies instead of treating TTL as absolute truth.

## 15. Quota-Limited Promotions: Atomic Redemption and Idempotency

Suppose campaign `SALE10` allows 100 redemptions. Two concurrent checkouts read Redis:

```text
remainingUses = 1
Checkout A: sees 1 -> intends to apply
Checkout B: sees 1 -> intends to apply
```

If both commit orders from cached counts, the budget overflows. Enforce atomic quota checks and consumption, e.g.:

```sql
UPDATE promotion_budget
SET remaining_uses = remaining_uses - 1,
    revision = revision + 1
WHERE promotion_id = :promoId
  AND remaining_uses >= 1
  AND starts_at <= :authoritativeNow
  AND ends_at > :authoritativeNow;
```

**Verify affected row count = 1** and insert the redemption with a unique `orderId`/`idempotencyKey` in the same transaction when sharing a DB. In production, authoritative timestamps come from DB/server clocks per policy, never client clocks. For single-use per-user coupons, enforce a unique constraint or equivalent to prevent parallel orders by one user redeeming twice.

### 15.1. Discount formulas require versions and rounding

For 10% off capped at 2 million:

```text
base=25,000,000 VND
10% of base = 2,500,000
cap=2,000,000
discount=2,000,000
final=23,000,000 (pre/post-tax per contract)
```

Never cache just `discountPercent=10` and let services apply discounts, taxes, and rounding inconsistently. Version `PromotionRuleRevision` and emit auditable breakdown quotes.

### 15.2. Quota exhausted while banner still shows?

The UI may briefly display a cached banner within acceptable staleness, yet applying the code must cleanly handle `NOT_ELIGIBLE`/`LIMIT_REACHED`. If terms forbid advertising exhausted offers, invalidate quickly or switch to an out-of-quota message.

## 16. Partition Cache Regions by Volatility and Ownership

A product detail API aggregates multiple sources:

```text
ProductInfo (name, images, specs)  -> catalog service
DisplayPrice                       -> pricing service
PromotionBadge                     -> promotion service
AvailabilityView                   -> inventory service
```

Instead of caching one `ProductDetailDTO` under a single TTL, maintain **independent cache regions**:

| Region | Logical key | Example freshness | Invalidation owner |
| --- | --- | --- | --- |
| `productInfoV5` | tenant/sku/locale | 10 minutes | Catalog |
| `displayPriceV4` | tenant/sku/priceList/currency | 30 seconds | Pricing |
| `promoBadgeV3` | campaign/sku/market/segment/ruleset | Until deadline or max 20 seconds | Promotion |
| `availabilityViewV2` | sku/warehousePool/channel | 2–5 seconds if domain permits | Inventory |

**TTLs are discussion examples, not universal best practices.** For volatile stock models, showing exact counts may require near-real-time read-through or switching to “estimated” labels.

### 16.1. Aggregation does not guarantee an atomic snapshot

Reading sequentially:

```text
priceRevision=74 at t0
promotionRevision=18 at t0+30ms
inventoryRevision=291 at t0+60ms
```

yields **a composite state observed across three timestamps**, not a cross-service transactional snapshot. On **product pages**, eventual consistency works well. On **order totals**, use quoting/validation to lock a coherent rule set.

### 16.2. Avoid unnecessary cascade invalidation

A 1-unit stock update should not invalidate `productInfoV5` and `displayPriceV4`. Caching a monolithic `ProductDetailDTO` forces purging large payloads whenever availability badges flip. Splitting regions cuts write amplification and stampedes, at the cost of extra reads/assembly and explainable mixed revisions.

### 16.3. When should composite responses still be cached?

High-traffic public pages can use very brief edge caching of **rendered responses** to protect origins, provided:

- Hard stale budgets are verified for every embedded field.
- Personalized/contract pricing never leaks into public CDNs.
- `ETag`s account for price/promo revisions, not just catalog info.
- Critical field updates trigger edge purges/refreshes or accept explicit display lag.

## 17. Post-Commit Update Path: Transactional Outbox and Cache Copies

Updating price to revision 75:

```mermaid
sequenceDiagram
    participant A as Pricing Admin
    participant DB as Pricing DB
    participant OB as Outbox
    participant W as Event Dispatcher
    participant C as Redis/Caffeine
    participant R as Price Reader
    A->>DB: BEGIN; update price revision 75
    DB->>OB: INSERT PriceChanged key+revision=75 (same transaction)
    DB-->>A: COMMIT success
    W->>OB: Poll undispatched events
    OB-->>W: PriceChanged revision 75
    W->>C: Invalidate / advance revision floor
    C-->>W: Ack
    W->>OB: Mark dispatched / retry on failure
    R->>C: GET snapshot
    C-->>R: MISS or revision meets floor
    R->>DB: Load current price if needed
```

**Core principles:**

1. **DB transaction** updates the price alongside the outbox row, preventing commits that crash before emitting events.
2. **At-least-once dispatchers** can duplicate events; consumers must be idempotent.
3. **Event ordering** can invert across partitions/retries; track monotonically increasing per-scope revisions so stale events never lower current revision.
4. **Cache invalidation can fail** after DB commit; enforce retries, lag alerts, and TTLs as an upper staleness bound.
5. **Never claim instant system-wide strong consistency** merely from using an outbox: delivery always lags, so use read watermarks or source reads for read-your-writes.

### 17.1. Minimal event payload

```json
{
  "eventId": "evt-5d7d",
  "type": "PriceChanged",
  "tenantId": "tenant-A",
  "sku": "LAPTOP-42",
  "priceListId": "retail-vn",
  "currency": "VND",
  "dataRevision": 75,
  "schemaVersion": 2,
  "occurredAt": "2026-12-05T03:01:20Z"
}
```

Events should carry **identifiers/versions sufficient for invalidation** without unnecessary sensitive data. If events push full cache payloads directly, tighten schemas, permissions, and ordering guarantees.

### 17.2. SKU-based invalidation may span multiple variants

When a price list changes, events must accurately target affected variants:

```text
tenant-A / LAPTOP-42 / retail-vn / VND
tenant-A / LAPTOP-42 / retail-vn / USD (if converted from VND)
tenant-A / LAPTOP-42 / vip-vn / VND (only if policy links them)
```

Do not wipe every tenant/currency/region for one price list, yet do not delete only VND when USD derives from it. Use **dependency graphs, versioned namespaces, indexed key variants**, or separate cached base data from derived views.

## 18. Preventing “Stale Fill”: Old Loaders Overwriting New Data

Scenario:

```mermaid
sequenceDiagram
    participant L as Loader A
    participant DB as Price DB
    participant W as Writer
    participant R as Redis L2
    L->>DB: SELECT price revision 74
    DB-->>L: Price revision 74
    Note over L: Loader stalled before PUT
    W->>DB: COMMIT new price revision 75
    W->>R: Invalidate K / publish minRevision=75
    L->>R: PUT revision 74 (late)
    Note over R: If PUT is unconditional, cache resurrects stale price
```

Short TTLs do not stop immediate post-write corruption. Properly timed `@CacheEvict` can still be overwritten by a late loader.

### 18.1. Version-aware publication

Cache envelopes should carry:

```text
keyVersion/schemaVersion
dataRevision (monotonic within logical key scope)
generation/epoch for bulk cutovers
loadedAt
freshUntil / businessValidUntil
payload
```

Accept publishes only when:

```text
incoming.schema is expected
incoming.generation >= activeGeneration
incoming.dataRevision >= knownRevisionFloor
incoming.dataRevision >= currentlyCachedRevision (if present)
```

**Never conflate** `schemaVersion`, `dataRevision`, and `generation`: schema tracks payload format, revision orders record updates, and generation coordinates bulk cache transitions.

### 18.2. Redis compare-and-put must be atomic

Use Redis Lua/CAS to compare revisions/generations at write time and reject older ones. Never do:

```text
GET currentRevision
if incomingRevision >= currentRevision:
    SET cacheValue
```

as two separate round trips under concurrent writers; races still happen. On Redis Cluster, keys touched in one Lua script must share the right hash slot. Revision floors also have their own **lifecycle**: if a floor expires before a slow loader finishes—or vanishes on failover—fencing breaks. Design recovery/fallback aligned with consistency requirements.

### 18.3. Caffeine L1 also needs regression protection

Inside a JVM, a loader can run before invalidation arrives and then call `cache.put` with revision 74. `ConcurrentMap.compute`/atomic revision-checked updates or **read-path `minRevision` guards** block local regression. Yet if a pod misses events offline, local comparisons alone fail; fetch updated floors/generations upon reconnect.

## 19. Read-Your-Writes: Watermarks Immediately After Writes

An admin updates a price and receives commit confirmation at revision 75. If the next read hits another pod, a lagging Redis replica, or un-invalidated Caffeine L1, they can see revision 74.

**Read-your-writes contracts** can pass:

```http
GET /pricing/tenant-A/LAPTOP-42
X-Min-Price-Revision: 75
```

This header illustrates the interface; typically `minRevision` should live in trusted session/response context or authenticated tokens—**never trust client values to bypass authorization**.

Reader behavior:

1. Check cached `dataRevision >= minRevision`.
2. If unmet, bypass cache and query a source guaranteed to see that commit, or wait within deadline for replicas to catch up.
3. If the deadline expires, return “fresh data currently unavailable” instead of silently returning 74 as 75.
4. When publishing 75, reject late 74 loaders if contracts demand monotonicity.

For inventory, `minRevision` helps **display freshness**, yet **reservation still demands atomic source operations**. Cache revision 100 never proves stock did not drop at revision 101 a millisecond later.

## 20. Caffeine L1 + Redis L2: More Tiers, More Ways Stale Data Revives

```mermaid
flowchart LR
    R["Product page request"] --> L1["Caffeine L1: snapshot + revision"]
    L1 -->|Miss / version too low| L2["Redis L2: shared snapshot + revision"]
    L2 -->|Miss / too old| O["Pricing/Promotion/Inventory API"]
    O --> DB["Authoritative storage"]
    DB --> O
    O --> L2
    L2 --> L1
```

Caffeine L1 usually holds object references per JVM. Redis L2 serializes/deserializes; sharing L2 **does not keep L1 caches synchronized across pods**.

### 20.1. Never combine two TTLs while forgetting the freshness policy

Example:

```text
Caffeine L1 TTL = 20s
Redis L2 TTL = 60s
Inventory changed at t0 + 1s
No invalidation event reached pod B
```

Pod B can keep serving stale snapshots until policy forces a reload. Making L1 shorter than L2 **reduces local retention**, yet does not guarantee fresh inventory. Product pages tolerate brief lag; checkout must never commit from L1/L2 values.

### 20.2. Configure TTL per cache region

`RedisCacheManager` supports per-region `RedisCacheConfiguration`; `CaffeineCacheManager` can register caches with tailored expiration and max sizes. Never let `availabilityViewV2` inherit `productInfoV5`’s 30-minute TTL via a typo or dynamic region creation.

### 20.3. Invalidation reaches L2 yet not L1

A `PriceChanged` deletion on Redis L2 does not clear Caffeine L1 on Pod B. Options:

- Fast event pub/sub to evict L1 paired with durable catch-up/generation checks on reconnect.
- Check or fetch `minRevision`/generation on an appropriate cadence.
- Keep L1 TTL short if business rules accept the residual eventual window.
- Skip L1 for ultra-sensitive fields when coherence costs exceed latency savings.

Never rely on **non-durable** Redis pub/sub as the sole path for invalidations that must survive pod restarts.

## 21. Spring Cache and Defining Clean Boundaries

Read-only service:

```java
@Cacheable(
    cacheNames = "availabilityViewV2",
    keyGenerator = "availabilityKeyGenerator",
    unless = "#result == null"
)
public AvailabilitySnapshot view(
        String sku, String warehousePool, String salesChannel) {
    return inventoryReadSource.loadView(
        sku, warehousePool, salesChannel);
}
```

Command service:

```java
@Transactional
public ReservationToken reserve(
        String sku, String warehouse, long quantity,
        String idempotencyKey) {
    // Validate quantity, ownership, uniqueness.
    // Atomically test-and-decrement inventory at source.
    // Create reservation record and outbox event in same transaction.
    // Return the committed reservation token.
}
```

**Never place `@Cacheable` on `reserve(...)`.** This command has side effects and must follow idempotency/transactional rules—never skipping execution just because an earlier call shared inputs. To deduplicate retried commands, use an **idempotency ledger** (unique constraints + saved outcomes), not method result caching.

### 21.1. `@CachePut` and `@CacheEvict` do not commit atomically with DB

Even when a write method carries `@Transactional`, Redis and DB operations do not share one transaction. A transaction-aware cache manager can defer operations until after commit, yet still **provides no durable exactly-once outbox**.

For prices/promotions/inventory, persist events/outboxes inside the owner’s DB transaction and process invalidations idempotently. Use plain `@CacheEvict` only when missed-invalidation risk is acceptable or backed by secondary safeguards.

### 21.2. Self-invocation and cache interception

Under standard Spring AOP proxy mode, calling `this.view(...)` from the same bean bypasses the `@Cacheable` interceptor. Verify calls pass through the Spring proxy when measuring freshness/performance; unit tests using `new Service(...)` do not test annotations.

## 22. Error Handling: Cache Outages Differ from Business Errors

| Scenario | Display page | Checkout / redemption / reservation |
| --- | --- | --- |
| Redis L2 timeout, DB healthy | Bypass cache and load source under quota | Call authoritative source directly; keep transactions intact |
| Pricing DB timeout | Show old price **labeled** if policy and hard stale budget allow | Never commit old price; validate active quote or return error/degraded |
| Promotion engine unavailable | Hide badge / show unconfirmed status | Never redeem coupons from stale eligibility cache |
| Inventory read API timeout | Show “checking availability” | Reservation source must succeed or return “unable to reserve” |
| Campaign just revoked | Invalidate/hide banner per policy | Reject new redemptions regardless of lingering cache entries |
| Price revision mismatch | Do not display as current price | Re-read/re-quote or surface conflict prior to payment |
| Inventory reserve updates 0 rows | Refresh UI post-response | Controlled rejection, zero overselling |
| Cache schema deserialization error | Never cast/coerce to price 0 | Reject corrupted data; query authority or return error |

### 22.1. Fail-open vs. fail-closed depends on action

**Fail-open on display reads** makes sense when caches fail yet sources stay healthy, provided admission controls protect the source. **Fail-closed on coupon redemption/stock holds** is right whenever invariants cannot be verified. Never install a blanket `CacheErrorHandler` that swallows all errors and assumes both paths remain safe.

### 22.2. Never turn timeouts into “out of stock”

`404/NOT_FOUND`, `OUT_OF_STOCK`, `NOT_ELIGIBLE`, and `UPSTREAM_TIMEOUT` are distinct states. An inventory API timeout does not prove `available = 0`. Display “unconfirmed” rather than fabricating zero stock.

### 22.3. Negative cache lifetimes differ from positive caches

Confirmed missing SKUs can use brief negative caching against read spam. Yet newly created products need invalidation, and network failures must never cache as confirmed missing. Similarly, newly starting campaigns can fail to appear on time if `NOT_STARTED` stays cached too long.

## 23. Timestamps, Timezones, and Scheduled Events

A campaign with `startsAt` and `endsAt` needs an explicit time contract:

- Store effective instants in UTC/`Instant` for cross-node comparison.
- Use `ZoneId` explicitly when converting business-defined local schedules.
- For “end of day Vietnam time”, specify the exact timezone and conversion to `Instant`.
- Use half-open intervals `[startAt, endAt)` to prevent double-validity at boundary seconds.
- Checkout verifications must read synchronized authoritative clocks.
- Never assume scheduled evictions run at the exact millisecond boundary; read paths must still check hard expiry.

### 23.1. Java: checking effective time windows

```java
import java.time.Instant;

static boolean isEffective(
        Instant now, Instant startsAt, Instant endsAt) {
    return !now.isBefore(startsAt) && now.isBefore(endsAt);
}
```

If `endsAt <= startsAt`, campaign config is invalid; reject on publish. Evaluate active status against an **injected `Clock`** so boundary tests are deterministic rather than flaky from scattered `Instant.now()` calls.

### 23.2. Schedulers and cache TTLs complement each other

Scheduled workers can preload and invalidate precisely at price/promotion cutovers. If a worker crashes, caches still refuse values past `businessValidUntil`. Conversely, TTL alone cannot react promptly to unscheduled changes.

## 24. Asynchronous Data: Ensuring Source Quality and Detecting Lag

Price updates may flow over message buses; stock updates come from POS, warehouse scanners, or order services. No single instant exists when every cache agrees across channels with differing latencies.

Distinguish:

| Time metric | Source | Meaning |
| --- | --- | --- |
| `sourceCommittedAt` | DB transaction or authoritative ledger | When source truth actually committed |
| `eventOccurredAt` | Producer/domain event | Business timestamp of event |
| `eventPublishedAt` | Outbox dispatcher | When event left source |
| `eventConsumedAt` | Consumer | When subscriber processed event |
| `cachePublishedAt` | Cache writer | When snapshot entered cache |
| `responseServedAt` | API/edge | When user received response |

**Cache age** from `cachePublishedAt` can look tiny even while **data lag** from `sourceCommittedAt` is minutes behind. Never judge freshness purely by Redis TTL.

### 24.1. Out-of-order event delivery

```text
Event priceRevision=75 arrives first
Event priceRevision=74 arrives later due to retry
```

Consumers must never overwrite cached `75` backward with `74`. Enforce monotonic per-entity revisions with conditional comparisons. `occurredAt` alone cannot order events across skewed producer clocks.

### 24.2. Lost events and recovery

Non-durable pub/sub reduces invalidation latency yet cannot replay missed events to offline pods. For critical prices/promos, combine outboxes with durable queues/logs, monitor consumer offsets, and run periodic **reconciliation** between sources and caches/read models.

### 24.3. Inventory reconciliation

Inventory snapshots can drift if reservation expiry events arrive late. Reconcile `available` against reservation ledgers and physical/on-hand books per scope, flag negative/duplicate adjustments, and emit a new revision to refresh caches. Never treat cache increments/decrements as a transaction ledger lacking durable audits.

## 25. Testing Pricing and Quotes: Revisions, Currencies, and Deadlines

### 25.1. Unit tests for expiration boundaries

Example price value object (core fields):

```java
import java.math.BigDecimal;
import java.time.Instant;

record PriceQuote(
    String quoteId,
    String customerId,
    String basketHash,
    String currency,
    BigDecimal total,
    long pricingRevision,
    Instant expiresAt
) {
    boolean isUsableBy(
            String customer,
            String currentBasketHash,
            String requestedCurrency,
            Instant now) {
        return customerId.equals(customer)
            && basketHash.equals(currentBasketHash)
            && currency.equals(requestedCurrency)
            && now.isBefore(expiresAt);
    }
}
```

This checks only **part** of quote validity, omitting redeemed/cancelled status, signatures, taxes, promotion budgets, stock, and authorization. Checkout must still verify those in the transactional path.

JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class PriceQuoteTest {
    private final Instant deadline =
        Instant.parse("2026-12-05T03:05:00Z");

    private final PriceQuote quote = new PriceQuote(
        "Q-83417", "account-17", "basket-hash-1", "VND",
        new BigDecimal("22500000"), 73L, deadline);

    @Test
    void quoteIsUsableBeforeExpiryForSameCustomerAndBasket() {
        assertTrue(quote.isUsableBy(
            "account-17", "basket-hash-1", "VND",
            deadline.minusNanos(1)));
    }

    @Test
    void quoteExpiresAtExactDeadline() {
        assertFalse(quote.isUsableBy(
            "account-17", "basket-hash-1", "VND", deadline));
    }

    @Test
    void quoteCannotBeReusedWithDifferentCustomerOrBasket() {
        assertFalse(quote.isUsableBy(
            "account-18", "basket-hash-1", "VND",
            deadline.minusSeconds(1)));
        assertFalse(quote.isUsableBy(
            "account-17", "basket-hash-2", "VND",
            deadline.minusSeconds(1)));
    }
}
```

**Note:** Quote deadlines matter only when policy commits to honoring quoted prices until expiry; if checkout always reprices, tests must verify quotes do not bypass fresh pricing rules. Never infer `quote.isUsableBy()==true` means promo quota or stock still exists.

### 25.2. Testing rounding and coupon stacking

Cases to cover:

```text
Prices in currency minor units;
Percentage discount + cap;
Per-line discounts pre/post-tax per contract;
Stackable vs. mutually exclusive coupons;
Does coupon application order change total?
Tax rates with effective dates and jurisdictions;
Partial refunds after price/campaign changes;
BigDecimal compareTo/scale and rounding modes;
Never use floating-point types for money assertions.
```

A new `PromotionRuleRevision` must update keys or trigger invalidation; also test cases where **totals match yet discount explanations change** if UI/audits depend on explanations.

## 26. Testing Promotion Windows with `Clock`

Checking active campaign state:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class CampaignWindow {
    private final Instant startsAt;
    private final Instant endsAt;
    private final Clock clock;

    public CampaignWindow(
            Instant startsAt, Instant endsAt, Clock clock) {
        this.startsAt = Objects.requireNonNull(startsAt);
        this.endsAt = Objects.requireNonNull(endsAt);
        this.clock = Objects.requireNonNull(clock);
        if (!endsAt.isAfter(startsAt)) {
            throw new IllegalArgumentException("Invalid campaign window");
        }
    }

    public boolean isActive() {
        Instant now = clock.instant();
        return !now.isBefore(startsAt) && now.isBefore(endsAt);
    }
}
```

Test with `Clock.fixed(...)` before, at, and after boundaries:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class CampaignWindowTest {
    private final Instant start =
        Instant.parse("2026-12-05T03:00:00Z");
    private final Instant end =
        Instant.parse("2026-12-05T03:30:00Z");

    private CampaignWindow at(Instant instant) {
        return new CampaignWindow(start, end,
            Clock.fixed(instant, ZoneOffset.UTC));
    }

    @Test
    void respectsInclusiveStartExclusiveEnd() {
        assertFalse(at(start.minusNanos(1)).isActive());
        assertTrue(at(start).isActive());
        assertTrue(at(end.minusNanos(1)).isActive());
        assertFalse(at(end).isActive());
        assertFalse(at(end.plusNanos(1)).isActive());
    }
}
```

This verifies **time-window domain logic**, not distributed cache invalidation at cutovers. Add Redis/Caffeine/CDN integration tests confirming `freshUntil` stops at `end` and stale snapshots never apply coupons at `now == end` even if Redis keys remain.

### 26.1. Unscheduled campaign cancellations

```text
Given:
  Campaign active until 10:30, promoRevision=18;
  Redis badge cache holds revision 18.

When:
  Admin cancels campaign at 10:12, DB commits revision 19;
  Outbox emits CampaignCancelled(revision=19).

Then:
  Redemptions after 10:12 must be rejected.
  UI may lag within approved public bounds,
  yet never prolong display past policy bans.
  Late revision-18 loaders must not overwrite revision 19.
```

### 26.2. Concurrent quota and single-use coupons

Run 100 concurrent checkout requests against a campaign with 1 remaining slot:

```text
Given: remainingUses=1, perCustomerLimit=1.
When: 100 concurrent checkouts for same promotionId.
Then:
  Successful redemptions <= 1.
  Budget never negative; duplicate idempotency rejected properly.
  Requests failing quota receive proper error statuses.
  Redis eligibility cache never decides redemption success.
```

Tests must hit real DB transactions with realistic isolation/connection pooling; single-threaded mock repositories **never** prove atomicity.

## 27. Testing Oversell Prevention Across Two Transactions and Hundreds of Requests

### 27.1. Minimal test scenario

```text
Authoritative inventory:
  warehouse=W1, sku=LAPTOP-42, available=1, revision=291

Client A reads cache: available=1
Client B reads cache: available=1

Both send reserve with quantity=1.

Expected outcome:
  One conditional UPDATE succeeds (1 row);
  The other sees 0 rows and returns OUT_OF_STOCK.
  Final inventory available = 0, never negative.
  Exactly one valid HELD reservation exists.
```

If both succeed, the business invariant failed **even with a high cache hit rate**.

### 27.2. Idempotency durability test

```text
Client sends reserve(requestId=K), loses response.
Client retries reserve(requestId=K) 5 times.

Expected:
  Available is not deducted 5 times.
  Returns identical reservation outcome or safe retry status.
  Does not mint 5 reservation tokens.
```

Never rely solely on `Cache.get(K)` for idempotency if entries can be evicted and retries re-execute commands. Keep unique constraints/ledgers lasting at least as long as the retry window.

### 27.3. Release/confirm race test

A hold nears expiration right as the payment callback confirms:

```text
Worker A: EXPIRE reservation
Worker B: CONFIRM reservation

Expected:
  Only one state transition commits.
  Never both confirm the order and restock inventory.
  Duplicate events never restock or deduct twice.
```

Across services/sagas, verify compensation and final reconciliation protocols rather than relying only on optimistic locking on one row in one service.

### 27.4. Transfers and multi-channel tests

When the same SKU sells on web and POS, channels may draw from overlapping pools. A single `available:SKU` key fails if stock varies by warehouse/fulfillment channel. Test simultaneous purchases across channels and verify ledgers never double-allocate one physical unit without explicit allocation rules.

## 28. Integration Tests for Post-Commit Caching and Loading Races

A suite using Spring, a real test DB, and real Redis/Caffeine managers should verify:

```text
Scenario A — Price update after commit
  Seed priceRevision=73.
  Load cache revision 73.
  Commit revision 74.
  Verify invalidation arrives/replays.
  Next read with minRevision=74 never accepts 73.

Scenario B — DB rollback
  Begin update to revision 74.
  Rollback transaction.
  No valid cache update to revision 74 may be published.
  Original committed state remains authoritative.

Scenario C — Late fill
  Loader A reads revision 73, pauses before cache PUT.
  Writer commits revision 74 and advances floor.
  Resume A.
  Assert cache does NOT regress from 74 to 73.

Scenario D — Duplicate event
  Deliver PriceChanged(74) twice.
  Assert idempotent handling, no harmful repeated updates.

Scenario E — Out-of-order event
  Deliver PriceChanged(75), then PriceChanged(74).
  Assert known revision/generation never decreases.

Scenario F — Missed event
  Pod B offline, updates reach 76, reconnect.
  Assert bounded reconciliation/generation check catches mismatch.

Scenario G — Redis failover
  Simulate cache key/floor lost or reverted (in test setup).
  Assert read paths still honor correctness-critical minRevision.

Scenario H — Key collision/security
  Tenants A and B share SKU with distinct prices/promos;
  Assert snapshots/permissions are never reused across tenants.
```

### 28.1. Never rely on mock-only tests to claim consistency

Mocking `RedisTemplate`, repositories, and event buses tests unit logic yet cannot prove:

- DB row-level conditional updates are atomic;
- Transaction rollbacks and outbox inserts share the exact same commit;
- Redis Lua/CAS atomicity holds under concurrency;
- Replica lag/failover and TTL lifecycles;
- Broker message ordering/replays;
- Spring `@Cacheable` interception through `ApplicationContext` beans.

For unbreakable invariants, run **integration/fault tests** against representative test infrastructure in isolated namespaces—never against production.

### 28.2. Assert invariants, not just HTTP 200s

A 100-concurrent-checkout load test must inspect **reservation tables, available ledgers, promotion budgets, outbox counts, idempotency keys, and order states**. One hundred HTTP `200`s do not prove zero overselling or zero budget overruns.

## 29. Measuring Freshness: Redis Entry Age Is Not Data Lag

Separate metrics cleanly:

| Suggested metric/SLI | Meaning |
| --- | --- |
| `price_data_lag_seconds` | Time from source commit/revision to served snapshot |
| `promotion_rule_lag_seconds` | Application lag of campaign revisions/rules |
| `inventory_observation_age_seconds` | Age of returned available snapshot |
| `cache_fresh_hit_total` | Hits meeting freshness/revision criteria |
| `cache_stale_display_total` | Stale copies served for display per policy |
| `cache_rejected_stale_total` | Entries rejected for exceeding budget or version mismatch |
| `cache_version_regression_rejected_total` | Late fills/lower-revision events blocked |
| `outbox_publish_lag_seconds` | DB commit to event dispatch |
| `invalidation_consumer_lag_seconds` | Event dispatch to L1/L2 invalidation |
| `price_quote_expired_total` | Quotes failing checkout validity |
| `promotion_redemption_conflict_total` | Quota/per-user rejections |
| `inventory_reservation_conflict_total` | Atomic reserves failing insufficient stock |
| `inventory_reconciliation_drift` | Ledger/source discrepancies needing investigation |
| `origin_price_qps`, `origin_inventory_qps` | Source load from misses/stampedes |

Names are **design suggestions**, not built-in Spring/Redis/Micrometer defaults. Break SLIs down by tenant tier/channel/region where helpful, while **excluding raw SKUs, user IDs, emails, coupon codes, and cache keys from metric labels** due to cardinality and privacy.

### 29.1. Measure end-to-end freshness using revisions

`cache_age_seconds=2` can look healthy while the message bus lags 15 minutes or a Redis entry just refreshed from a **lagging read replica** at `revision=73` while DB primary sits at `revision=75`.

To judge true freshness, compare:

```text
servedRevision vs knownCommittedRevision
observedAt vs sourceCommittedAt
lastEventApplied vs authoritativeEventOffset
```

Readers cannot always inspect `knownCommittedRevision` cheaply on every read. Combine sampling, event watermarks, source health metrics, and `minRevision` contracts for critical paths. **Never make stronger freshness promises than your telemetry can verify.**

### 29.2. High hit rates can hide severe damage

For example:

```text
Product detail:
  hit rate = 99%
  p99 latency dropped from 120ms to 25ms

Yet:
  some checkout totals charged stale cached prices
  or a coupon redeemed twice.
```

That is a **correctness failure**, not a performance win. Track business SLIs on dashboards: checkout price-change prompts, post-acceptance out-of-stock cancellations, budget overruns, expired quotes, delayed invalidations, and stale breaches.

### 29.3. A/B comparing TTL policy versions

Lowering `displayPriceV4` TTL from 60s to 15s may increase price-source QPS. Compare:

- Product page p50/p95/p99;
- Redis/Caffeine hits/misses;
- Price-source QPS/CPU and DB p99;
- Stale rates/data lag before vs. after;
- Checkout price revision mismatches;
- Cache memory/evictions;
- Load spike when 1,000 keys expire simultaneously.

Never lengthen TTL past freshness budgets solely to lower CPU. To achieve both speed and freshness, improve invalidation/outboxes, precompute hot keys, or adjust display APIs instead of weakening data contracts.

## 30. Runbook: Wrong Prices, Misapplied Promotions, or Inventory Drift

### 30.1. Wrong display price reported

1. Record canonical `tenant/sku/priceList/currency`; avoid collecting unnecessary tokens/PII.
2. Compare snapshot `priceRevision` and `sourceCommittedAt` against the DB source.
3. Check whether readers hit CDN, Caffeine, Redis, or DB; verify `@Cacheable` proxy interception.
4. Confirm `PriceChanged` outbox events dispatched and updated all dependent variants.
5. Check cache keys for missing tenant, channel, currency, or price list dimensions.
6. If checkout was affected, **disable any cache-backed checkout pricing immediately** and switch to authoritative quoting/validation.
7. Invalidate scoped logical namespaces; never clear entire regions before sizing miss reload capacity.
8. Monitor propagation of the new revision, DB load, and residual stale responses.

### 30.2. Cancelled campaign still accepting coupons

1. Verify `campaignRevision` and `endAt/cancelledAt` at the source.
2. Stop **new redemptions** at the transaction boundary first, not merely by hiding banners.
3. Check which consumers still serve stale eligibility caches or which requests use expired quotes.
4. Audit per-user redemption counts and budget ledgers for overspend.
5. Identify committed orders and apply customer compensation/support policies—never delete order ledger rows.
6. Fix invalidation/revision guards and test retries/out-of-order events before restoring.

### 30.3. Display shows stock yet checkout fails

This can be **expected behavior** when UIs allow slightly stale display hints and another buyer just reserved the last unit. Excessive failure rates, however, merit investigating:

- Snapshot age and event lag;
- Warehouse scope/fulfillment routing mismatches;
- Delayed reservation expiry/release workers;
- Whether oversell-preventing atomic UPDATEs work properly;
- Flash-sale pod surges exceeding capacity;
- Whether the UI clarifies “indicative availability”.

If **committed orders** exceed actual stock, the issue is no longer stale UI: investigate **reservation ledgers/idempotency/transaction isolation** and run remediation.

### 30.4. Outbox consumer lag or Redis outage

```text
Situation:
  DB primary keeps committing changes.
  Redis or event consumers lag/go unavailable.

Display pages:
  May serve stale within approved limits with telemetry,
  or display updating status.

Checkout:
  Always commit via authoritative source/quote/reservation;
  never depend on caches having received invalidations.

Recovery:
  Replay outbox by offset/eventId;
  reject older-revision events;
  reconcile hot SKUs and coupon budgets;
  throttle preloads, cap DB QPS;
  watch lag until back under threshold.
```

**Redis reconnecting does not close the incident.** Verify served prices/promos/inventory carry proper revisions, reservation ledgers balance, and event backlogs drained or reconciled.

## 31. Synthesis Scenario: Multi-Warehouse Flash Sale

### 31.1. Requirements

An e-commerce marketplace runs a flash sale:

```text
SKU: LAPTOP-42
Original price: 25,000,000 VND
Flash sale: 10% off capped at 2,000,000
Campaign window: 10:00–10:30 Vietnam time
Campaign quota: 500 redemptions
Inventory: HCMC warehouse 300, HN warehouse 250
Web + mobile share the same campaign quota
Web/API peak: 20,000 reads/s, 1,000 checkout attempts/s
```

Numbers are **hypothetical framing** for architecture and test analysis, not real benchmarks or hardware capacities for Caffeine/Redis/DB.

### 31.2. Proposed business boundaries

```mermaid
flowchart TD
    A["Catalog/Product Page"] --> B["PriceDisplay cache"]
    A --> C["PromoBadge cache"]
    A --> D["InventoryAvailability cache"]
    B --> UI["Product view: indicative + observedAt"]
    C --> UI
    D --> UI
    UI --> CH["Checkout command"]
    CH --> Q["Validate price quote/revision"]
    Q --> PR["Atomic promo quota reservation"]
    PR --> IR["Atomic inventory reservation W1/W2"]
    IR --> ORD["Order state machine + ledger"]
    ORD --> OUT["Commit outbox events"]
    OUT --> IC["Invalidate/advance cache generation"]
    IC --> B
    IC --> C
    IC --> D
```

There is no single global transaction across Pricing, Promotion, Inventory, and Order if each owns its own DB/service. The diagram models a **saga** requiring idempotent holds, releases, and compensations.

### 31.3. Illustrative cache policies

| Data | Region/key | Illustrative policy |
| --- | --- | --- |
| Price display | tenant/sku/currency/priceList | 20s fresh, revision-based invalidation |
| Promo banner | campaign/market/segment/ruleset | Fresh never past 10:30 or quota visibility rules |
| Availability badge | sku/warehouse pool/channel | 2s fresh or switch to `LOW_STOCK` under high contention |
| Price quote | quoteId + customer/basket scope | 3-minute validity per policy, audited outcome |
| Promotion quota | authoritative budget ledger | Atomic decrement/unique redemption; **never commit from cached remaining** |
| Inventory reservations | authoritative inventory ledger | Atomic conditional reserve per warehouse/sku |

At 1,000 checkout attempts/s hitting one SKU and campaign quota, **command paths must be engineered for real contention**. Read caching never removes contention at quota/stock decrement; queueing, sharding, tokenization, or dedicated reservation engines may be needed while preserving invariants.

### 31.4. Race to simulate

```text
10:29:59.900  Customer A receives quote valid until 10:31.
10:30:00.000  Campaign expires per [start,end).
10:30:00.050  Customer A clicks checkout.
```

Outcome **depends on contract**:

- If quotes lock promotional discounts until 10:31 and quota was already reserved validly, policy may accept it.
- If campaign rules dictate all redemptions finish before 10:30, checkout must reject or reprice the quote transparently.

Neither Redis TTL nor `endAt` alone decides this; business rules must define **when promotional eligibility locks vs. redeems**.

### 31.5. Capacity and cold-cache handling

At t=10:00, price/promo/availability caches may flip versions or expire simultaneously. If 20,000 reads/s miss at once, origins collapse. Mitigations:

- Prewarm hot flash-sale SKUs/variants before launch, never the whole catalog.
- Per-key single-flight plus **global loader limits** and source QPS throttling.
- Controlled TTL jitter that never crosses hard campaign boundaries.
- Separate price/promo/availability regions so catalog metadata stays warm.
- Admission caps on long-tail keys; degrade UI to “updating” instead of spawning unbounded refreshes.
- Monitor DB/Redis p99 and checkout success/quota/stock rejections, not just HTTP 200s.

### 31.6. Acceptance criteria

1. Zero overselling across HCMC/HN warehouses under concurrent checkout load.
2. Never exceed 500 redemptions or allow duplicate per-user coupon usage.
3. Order totals match valid quotes/policies and rounding rules.
4. Zero stale price/promo serves violating tenant, currency, or deadline rules.
5. Stale caches caught via revisions/ages; zero late-fill regressions.
6. Redis failures never cause command paths to skip quota/stock checks.
7. Origin QPS and p95/p99 meet targets under peak load and cold-cache tests.

## 32. Cache Decision Matrix by Operation Type

| Operation | Trust cache? | Stale allowed? | Mandatory correctness condition |
| --- | --- | --- | --- |
| Render product name/images | Yes, if non-sensitive and policy permits | Usually yes | Correct version/locale/tenant |
| Display indicative price | Yes, within freshness budget | Bounded + labeled | Correct price list/currency/market |
| Display promo banner | Yes, within valid window | Bounded; never past hard deadline | Correct campaign/segment/ruleset |
| Display availability badge | Yes, if clearly indicative | Very brief | Correct warehouse pool/channel |
| Create/validate quote | Optimize lookups, never skip business checks | Per quote contract | Correct customer/basket/version/tax |
| Redeem coupon quota | Never commit from cache read | Never use stale data to commit | Atomic budget + idempotency |
| Reserve stock | Never commit from cache read | No | Atomic conditional reservation |
| Confirm order/payment | Never rely solely on cache | No | Transaction/saga/order ledger |
| Admin reads just-edited price | Cache must satisfy `minRevision` or bypass | No when read-your-writes required | Known committed revision |
| Revenue statistics reports | Yes, cache snapshots | Per report policy | Clear `as-of` timestamp |

## 33. Common Mistakes

| Mistake | Consequence | Redesign |
| --- | --- | --- |
| Blanket 5-minute TTL for info, price, promo, and stock | Simple code yet stale critical fields | Per-domain cache regions and freshness |
| Key contains only SKU | Wrong tenant, market, warehouse prices/stock | Full dimensions and authorization |
| Treat Redis TTL as quote validity | Commits expired quote prices | Quote `validUntil` + state + server validation |
| Stale-if-error on checkout | Accepts invalid prices/coupons/stock | Restrict stale serving to approved display reads |
| Read cached available then unconditional `UPDATE` | Oversells under concurrency | Conditional atomic update/ledger |
| Redis `DECRBY` without order DB/ledger | Breaks across failover, retries, audits | Durable reservations + reconciliation |
| Let Redis TTL expiry restock inventory | Dropped/replayed expirations drift counts | Authoritative idempotent expiry transitions |
| Cache `eligible=true` globally by `promoId` | Leaks/misapplies eligibility and quota | Scoped eligibility + atomic redemption |
| Promo ended while cache TTL still runs | Applies expired offers | Hard time bounds + invalidation |
| Use client clock to validate coupons | Clients can spoof time | Authoritative server/DB clocks |
| Evict only VND variant on price update | Other currencies/segments stay stale | Dependency/version strategy |
| Evict cache before DB commit | Readers cache uncommitted/old state | Post-commit events/outbox |
| Old loader writes lower revision after invalidate | Stale fill resurrects old values | Conditional publish/version fencing |
| Event revision 74 processed after 75 | Price rolls backward | Ignore older revisions |
| Redis pub/sub as sole invalidation channel | Offline pods miss events | Durable replay/generation reconciliation |
| Measure only Redis hit rate | Hides data lag, over-redemption, oversell | Business SLIs + revision metrics |
| Turn source timeout into `NOT_FOUND` | False out-of-stock errors | Distinct domain errors and degraded UI |
| Self-invoked `@Cacheable` assumed working | Unexpected perf/freshness | Test through Spring proxy |
| `@Cacheable` on reserve commands | Skips side effects on hits | Idempotency ledger + transactions |
| Clear all regions whenever stock updates | Cold-cache stampede | Isolate regions/scope invalidations |
| Inconsistent rounding/conversion per service | Wrong prices/taxes and failed audits | Centralized pricing rules and snapshots |
| Accept orders out of stock without policy | Breaks fulfillment promises | Explicit preorder/backorder policy if allowed |

## 34. Self-Check Questions

**Q1.** Why is an unexpired `displayPrice` TTL insufficient to confirm checkout totals?

**Q2.** Distinguish `priceListPrice`, `quotedPrice`, and `committedOrderPrice`.

**Q3.** If a quote stays valid for 5 minutes while a campaign ends in 1 minute, can the customer redeem the discount at minute 4?

**Q4.** Product details include name, price, promotion, and inventory. Why is one shared TTL often inappropriate?

**Q5.** Two requests both see Redis `available=1`. What must hold during reservation?

**Q6.** Why is atomic Redis `DECRBY` insufficient to replace an inventory reservation ledger?

**Q7.** Should negative caching for `NOT_FOUND` store an inventory API timeout as “out of stock”?

**Q8.** With `perCustomerLimit=1` and `remainingUses=1`, can cached `eligible=true` let two checkouts succeed?

**Q9.** Name at least four cache key dimensions critical for pricing.

**Q10.** For promotion `[startAt, endAt)`, is it still active at `now == endAt`?

**Q11.** Why must TTL jitter never push a campaign’s expiration into the future?

**Q12.** Explain the difference between `loadedAt`, `sourceCommittedAt`, and `businessValidUntil`.

**Q13.** Writer commits price revision 75; a loader carrying revision 74 arrives at Redis afterward. How do you block stale fill?

**Q14.** Why must `PriceChanged(74)` arriving after `PriceChanged(75)` never lower the revision?

**Q15.** Why does deleting Redis L2 not guarantee all pods’ Caffeine L1 drop stale copies?

**Q16.** Cache events lag 30s yet an admin API needs immediate read-your-writes after editing a price. What design handles this?

**Q17.** Does `@Cacheable` fit side-effecting `reserveStock`?

**Q18.** How should a retry with the same idempotency key after a client timeout return its reservation outcome?

**Q19.** An expiry worker expires a `HELD` reservation simultaneously with a confirming payment callback. What invariant must hold?

**Q20.** If Redis fails while the pricing DB stays healthy, should all price-display requests return 503? What if the DB also fails?

**Q21.** Why can measuring only `cache_age_seconds` miss source event lag?

**Q22.** When a promotion quota has 500 slots and 1,000 concurrent checkouts arrive, what guarantees the quota is never exceeded?

**Q23.** Promotion is 10% off capped at 2,000,000 VND on a 25,000,000 base price. What is the pre-tax/fee discounted price under this rule?

**Q24.** Why does single-threaded Mockito concurrency testing fail to prove zero overselling?

**Q25.** When a one-shot pub/sub event drops because a pod was offline, what mechanisms recover invalidation?

**Q26.** Why can Caffeine/Redis caches serve eventual consistency on product pages while command paths must fail closed?

**Q27.** If the same SKU ships from Hanoi and HCMC warehouses, is key `availability:SKU` sufficient?

**Q28.** Why should you never simply sum CDN, Caffeine, and Redis TTLs as “maximum staleness” without checking revisions?

### Suggested Answers

1. TTL only says an entry sits in cache; checkout totals need valid quotes/policies, right currency, discounts/taxes, and current revisions.
2. Price-list price follows catalog/rule conditions; quoted price is a time-bound offer for a customer/basket; order price is the committed snapshot on the order.
3. **Depends on the quote/campaign contract.** If the quote locked the offer and held valid quota, possibly yes; if all redemptions must finish before `endAt`, no.
4. They differ in change rates, key scopes, invalidations, and stale consequences; separate regions or enforce hard validity per critical field.
5. At most one transaction may reserve when true `available` is 1; enforce atomic conditional updates/ledgers and check affected row count.
6. It does not synchronize order DBs, reservation records, payments, retries/failovers, or audits; durable ledgers and reconciliation are needed.
7. **No.** Timeouts do not prove non-existence or zero stock; use explicit error/unconfirmed states.
8. Only if the command path lacks atomic guards; enforce budget ledgers and unique constraints/idempotency.
9. Tenant, market, channel, price list, currency, SKU, segment/tier, and revision per policy.
10. No; `endAt` is an exclusive boundary.
11. Cache TTLs must never keep expired campaigns alive past hard business deadlines.
12. `loadedAt` is when the copy was cached; `sourceCommittedAt` is when the source committed; `businessValidUntil` is the domain usage deadline.
13. Conditional publish gated atomically on revision floors/generations and cached revisions under concurrency.
14. Retries/out-of-order events can arrive late; consumers apply only newer revisions idempotently.
15. Each JVM holds its own Caffeine map; use notifications, version guards, TTLs, and reconciliation/catch-up.
16. Pass commit `minRevision`/watermarks, cache version guards, and read primary/caught-up replicas when stale.
17. No; `@Cacheable` skips method bodies on hits, breaking state-mutating commands. Use idempotency ledgers/transactions.
18. Never reserve/deduct twice; return the committed outcome or safe in-progress retry state.
19. Exactly one transition commits—never both confirming and restocking or releasing twice.
20. With a healthy DB, bypass cache under source quotas. If DB also fails, serve allowed bounded stale on display or degraded error; checkout always requires valid sources/quotes.
21. Fresh cache entries can be loaded from replicas/consumers lagging minutes behind; track source commit revisions and event lag.
22. Atomic conditional slot decrement/claim, per-customer unique constraints/idempotency, and proper transactions/sagas.
23. 10% is 2.5M yet capped at 2M; discounted price is **23,000,000 VND** before any extra taxes/fees.
24. Mocks do not exercise DB transaction isolation, row locks, unique constraints, or multi-connection races.
25. Transactional outboxes/durable queue replays, consumer offsets, generation reconciliation, and revision guards.
26. UIs can show labeled indicative data; quotas/stock/checkout prices are invariants that must never commit from unverified copies.
27. Insufficient if stock/fulfillment varies by warehouse pool/channel; keys must encode scope or APIs must aggregate consistently.
28. Tiers can re-publish stale entries with fresh TTLs; only revisions/source timestamps and full invalidation paths measure true data age.

## 35. Pre-Production Deployment Checklist

- [ ] Clear **data owners** assigned for Price, Promotion, and Inventory; never let two services silently claim authority over one field.
- [ ] **Display data** separated from **committed prices/offers/stock**; checkout never commits from ordinary cache hits.
- [ ] Approved normal freshness budgets, degraded stale budgets, and business hard validity defined per use case.
- [ ] Cache regions separated by lifecycle; product info, prices, promos, and stock never lumped under one TTL/expiry.
- [ ] Cache keys include tenant, market, channel, currency, price list, segment, SKU, warehouse pool, and campaign/ruleset when output depends on them.
- [ ] Canonical key encoding prevents delimiter collisions; no raw tokens/PII in keys/logs/metrics.
- [ ] Tenant/customer authorization and basket/quote validation run before serving responses or committing orders.
- [ ] Prices use `BigDecimal` or exact minor units with explicit tax/rounding/stacking rules and auditable revisions.
- [ ] Quotes carry IDs, customer/basket scopes, `validUntil`, status/idempotency, and explicit lock vs. reprice rules.
- [ ] Campaigns specify `startsAt/endsAt`, authoritative timezone/clock, `[startAt,endAt)` bounds, ruleset revisions, and early cancellation.
- [ ] Coupon eligibility never substitutes for atomic redemption; quotas/per-user limits enforced at transaction boundaries.
- [ ] Inventory distinguishes on-hand/reserved/safety/available per warehouse/channel, never just a Redis integer.
- [ ] Reservations verify and decrement available **atomically**, record ledgers/outboxes, enforce `HELD/CONFIRMED/RELEASED/EXPIRED`, and release idempotently.
- [ ] Retries, payment timeouts, late callbacks, and hold expirations never double-charge, double-reserve, or double-release.
- [ ] Side-effecting commands never wrapped in `@Cacheable`; use idempotency ledgers/unique constraints.
- [ ] Price/Promo/Inventory mutations emit post-commit events via outboxes when invalidations cannot be dropped.
- [ ] Consumers handle duplicates/out-of-order events without regressing revisions, with DLQs/replays and lag monitoring.
- [ ] Cache envelopes carry `schemaVersion`/`dataRevision`/`generation`/`loadedAt`/hard validity.
- [ ] Old loaders cannot stale-fill after invalidation; Redis/Caffeine publishes enforce fencing.
- [ ] Read-your-writes uses `minRevision`/authoritative reads where needed, never just TTL.
- [ ] Caffeine L1 + Redis L2 maintain invalidation/catch-up contracts; non-durable pub/sub is never the sole channel.
- [ ] Cache outages allow quota-bounded fail-open display reads while preserving quota/stock/quote checks on commands.
- [ ] Timeouts never turn into `NOT_FOUND`/`OUT_OF_STOCK`/`NOT_ELIGIBLE`; domain and infrastructure failures stay distinct.
- [ ] Unit tests verify `endAt` and `validUntil` boundaries with fake `Clock`s, never `Thread.sleep`.
- [ ] Integration tests cover atomic reservations, promotion budgets, per-customer limits, rollbacks, outboxes, duplicate events, and late fills.
- [ ] Fault tests cover Redis outages/failover, source/replica lag, offline pods, multi-warehouse, and cold starts.
- [ ] Flash-sale load tests cover real contention, source quotas, single-flight, queue depth, and p95/p99.
- [ ] Dashboards track **source revision lag, stale rejections, quote conflicts, promo budget/redeem conflicts, and inventory oversell/reconciliation drift**, not just cache hits.
- [ ] Runbooks cover blocking unsafe commands, replaying events, reconciling ledgers, and scoped cache cleanup without `FLUSHALL`.
- [ ] Periodic reconciliation and incident owners handle post-incident drift.
- [ ] Schema/key version rollback and bounded warm-up plans exist for new releases.

## 36. Conclusion: Caches Govern Read Speed, Domains Govern Validity

Managing freshness across **prices, promotions, and inventory** requires viewing them as **three distinct business state flows**:

- **Prices:** caches speed up display; quotes/policies decide locked checkout prices and committed order prices.
- **Promotions:** caches speed up rules/banner rendering; effective windows, eligibility, per-user limits, and budgets must be verified at redemption.
- **Inventory:** caches estimate availability; inventory reservations/ledgers with atomic conditional updates decide sellable commitments.

```mermaid
flowchart LR
    A["Cached copy: fast, possibly stale"] --> B["Indicative display"]
    B --> C["Customer confirms transaction"]
    C --> D["Price quote/policy validation"]
    D --> E["Promotion quota + eligibility commit"]
    E --> F["Atomic inventory reservation"]
    F --> G["Order transaction/saga"]
    G --> H["Outbox + revision invalidation"]
    H -. "Refresh without regression" .-> A
```

**Core conclusion:** TTLs are not commercial validity terms, cache hits are not stock guarantees, and bare invalidations do not stop stale fills. In **DATA_CACHING**, solid designs pair **context-complete cache keys**, **deadline/staleness-aligned TTLs**, **transactions/outboxes/invalidation**, **revision/generation fencing**, **miss-load protection**, and **authoritative transaction invariants**. Only when tested under real contention, timeouts, and schedule/price changes will systems cut latency and source load without mispricing, over-redeeming, or overselling.

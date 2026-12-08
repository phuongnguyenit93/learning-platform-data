# Order item integrity — Preserving line item integrity

An order can belong to the right user, be authenticated, and still be unpaid, yet remain exploitable if the server accepts prices, quantities, attributes, or line-item relationships decided by the browser. A buyer does not need to compromise an admin account: they only need to modify a JSON field, call an update API directly, or send two valid requests concurrently to create an order that violates business rules.

In the **Order Security** chapter, line item integrity means that each line item always represents the exact product the customer is allowed to buy, with valid configuration, quantity, price, and commercial terms; any modification must keep the entire order consistent. This is part of business logic security: protecting invariants with object-level authorization, controlled state transitions, transactions, idempotency, and testing how attackers compose operations.

## 1. Objectives and scope

After this lesson, you should be able to:

- Identify which line-item data represents customer intent and which must be established by the server.
- Write invariants for order–line-item relationships, variants, quantities, prices, and totals.
- Design add, update, and delete line-item flows with authorization and state checks.
- Explain how concurrent updates, repeated requests, and payment flows can break a seemingly correct design.
- Build test cases proving invariants still hold after abnormal operations.

The running example is a store selling physical goods in integer units using a currency with configured decimal places. For goods sold by weight, time-based services, or credit-enabled contracts, units and rules must be redefined accordingly; do not copy the example's constraints verbatim to every business model.

## 2. An attack starts at the line item

Suppose the UI sends the following request after the customer selects a blue shirt, size M:

```http
POST /orders/ord_701/items
Content-Type: application/json

{
  "variantId": "shirt-blue-m",
  "quantity": 2,
  "unitPriceMinor": 500,
  "lineTotalMinor": 1000,
  "currency": "VND",
  "discountPercent": 99,
  "approved": true
}
```

The actual selling price is 250,000 VND each. If the backend maps the entire JSON into the entity and saves it, the buyer can purchase two shirts for 1,000 VND. Valid data types on fields do not make a request valid in business logic.

A more appropriate command DTO for this action contains only the intent the customer is allowed to state:

```json
{
  "variantId": "shirt-blue-m",
  "quantity": 2
}
```

The server independently determines the order, acting subject, tenant, sellable variant, pricing policy, currency, promotions, and final amounts. Sensitive fields outside the API contract should be explicitly rejected to make misintegration or tampering attempts easy to detect; the essential requirement is that they never affect authoritative data.

Price tampering is only one possibility. Common attack paths also include:

| Attacker action | Discrepancy that can be created |
| --- | --- |
| Sending an `itemId` from another order | Modifying another user's item or shifting value between orders |
| Using a cheap variant with the description or fulfillment SKU of an expensive variant | Charging for one product while shipping another |
| Sending a negative or excessively large quantity | Reducing the total, triggering wrongful refunds, or causing integer overflow |
| Splitting the same purchase choice across multiple lines | Exceeding quantity limits or claiming promotions multiple times |
| Editing a gift line into a normal purchase line or vice versa | Receiving free goods outside campaign conditions |
| Editing the order after approval or during payment | Fulfilled value differs from approved or captured value |
| Resending an add-item command due to retry or intent | Increasing quantity, consuming promotions, or reserving inventory multiple times |

## 3. Trust boundaries and authoritative data

### 3.1. Distinguishing purchase intent from commercial facts

A field sent from the frontend remains untrusted data even if the UI disables editing. Mobile apps, partner apps, admin portals, and background jobs must also pass through corresponding rules.

| Data group | Examples | Authoritative source |
| --- | --- | --- |
| Purchase intent | `variantId`, desired quantity, engraving choice | Customer may propose; server validates and normalizes |
| Identity and scope | Buyer, tenant, order owner | Authentication context and order data |
| Fulfilled item identity | SKU, variant, option set, selling unit | Product catalog and configuration rules |
| Commercial terms | Unit price, price list, discount amount, currency | Server-controlled pricing and promotion policies |
| Derived values | Line total, tax, payable amount | System calculation engine |
| State and approval | Editability, approved version | State machine and subject permissions |
| Payment and reservation references | Payment attempt, reservation | Verified internal services and records |

Users can submit a coupon code or quote code to request commercial terms. The server must verify scope, expiration, eligibility, and actual conditions; possessing a code does not prove entitlement to the terms.

### 3.2. Current price and committed price are two different concepts

"Server-determined price" does not mean replacing the price with the current catalog price on every order read. An accepted order may need to keep its committed price even if the catalog changes afterward.

A clear policy must be defined:

- Draft orders can use provisional prices and be repriced at confirmation.
- Time-limited quotes can lock prices during their validity window for a specific usage scope.
- Paid or committed orders typically store a snapshot for reconciliation, fulfillment, and historical returns.

The snapshot must suffice to explain the result: variant and configuration identity, selling unit, currency, unit price, pricing rule or version, allocated discount, and relevant tax calculation data. Which fields are preserved and which must be recalculated when quantity changes is a business decision that must be codified.

If signed quotes are used, the signature only protects the integrity of the signed data. The system must still verify the authorized user or order, item configuration, quantity, currency, expiration, usage limit, and revocation status. A valid quote does not become a license for infinite replay.

## 4. Invariants to maintain

An invariant must hold in every committed state, not only when a request arrives through the primary controller.

### 4.1. Object relationships and scope

1. Each line item belongs to exactly one order; users cannot change `orderId` or `tenantId` via an update payload.
2. The subject is allowed to operate on the order, and the modified line actually belongs to that order.
3. Modification permissions may depend on role, state, region, limits, or specific fields; permission to read an order does not imply permission to change prices.
4. Support staff adjusting orders must have separate permissions and an audit trail explaining the action.

The URL path `/orders/{orderId}/items/{itemId}` does not guarantee this relationship by itself. The backend must verify both identifiers against stored data.

### 4.2. Product identity and configuration

1. The variant must belong to a sellable product and allowed option set.
2. Pricing, fulfillment data, and inventory must refer to the exact same variant and normalized configuration.
3. Attributes customers cannot choose themselves, such as a "system gift" flag, must not be taken from the request.
4. Product bundles must keep all required components and quantities per valid definitions.

If selling a "three-item bundle for 300,000 VND," users must not be allowed to delete two component lines while keeping the full bundle discount. Component changes must be rejected or converted and repriced under policy.

### 4.3. Quantities and limits

For the per-unit sales example:

```text
quantity is an integer
1 <= quantity <= per-line limit
Sum of quantity for the same purchase selection <= order-level limit
Sum of quantity across customer/campaign scope <= published limit
```

The `quantity = 0` convention must be consistent: this lesson uses a dedicated delete command and rejects quantity 0 in quantity-setting commands. Do not let one endpoint interpret 0 as delete while another treats it as an existing free line.

Limits must be checked after normalization and across the appropriate total. Two lines of the same variant with quantities 3 and 3 still exceed a limit of 5 if both belong to the same purchase selection under policy. If a limit spans multiple orders, checking only the current order is insufficient; a shared entitlement-tracking mechanism with concurrency control is required.

### 4.4. Currency and monetary amounts

In the illustrative tax-exclusive pricing model:

```text
gross_i = unit_price_minor_i * quantity_i
net_i   = gross_i - allocated_discount_minor_i
payable_i = net_i + tax_minor_i

order_payable = sum(payable_i) + shipping_payable + fee_payable
```

Accompanying conditions:

- All amounts participating in addition must share the same currency and smallest-unit convention.
- Prices and quantities must stay within the system's permitted range.
- A line's allocated discount must be between 0 and `gross_i` in this model.
- Taxes and fees must be determined by server-side rules.
- Multiplication, addition, and subtraction must never silently overflow numeric types.
- The sum of allocated discounts must match the order-level discount permitted under defined rounding rules.

The formula above is not universal for every tax system. If prices are tax-inclusive, tax must not be added a second time. The order of applying promotions, fees, taxes, and rounding rules must be consistent throughout the entire flow.

### 4.5. Lifecycle and versioning

1. Only states defined as editable accept standard line-item modification commands.
2. Approval and payment outcomes must be bound to the exact order version.
3. Configuration edits affecting price must invalidate or update pricing, approval, and reservation data under policy.
4. Shipped or captured lines must not be edited directly to "adjust history"; use audited amend, cancel, return, or refund workflows.

## 5. Data model supporting invariants

A conceptual model might include:

```text
Order
  id, tenant_id, customer_id, status, currency, version
  pricing_revision, approved_version, payable_minor

OrderItem
  id, order_id, variant_id, configuration_key
  line_kind, quantity, unit_price_minor
  allocated_discount_minor, tax_minor, payable_minor
  price_snapshot_id, version

OrderRevision or PaymentSnapshot
  order_id, order_version, items_snapshot, payable_minor, currency
```

`configuration_key` is a server-generated configuration identifier derived from normalized data, not an arbitrary client-sent string. `line_kind` can distinguish purchased lines, gifts, and bundle components.

Not every system should place `UNIQUE(order_id, variant_id)`: the same variant can appear on two lines with different engraving text or belong to two different bundles. Before merging lines or adding a unique constraint, define the business equivalence key, for example:

```text
(order_id, variant_id, normalized_configuration, line_kind, bundle_instance)
```

A unique constraint on the equivalence key helps prevent duplicate lines from race conditions. If the key contains nullable fields, carefully check how the DBMS handles uniqueness with `NULL`; do not assume all duplicate lines are automatically blocked.

### 5.1. Database prevention of structural discrepancies

The SQL below illustrates two important constraints, not a complete schema:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    UNIQUE (tenant_id, id)
);

CREATE TABLE order_items (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 1000),
    unit_price_minor BIGINT NOT NULL CHECK (unit_price_minor >= 0),
    allocated_discount_minor BIGINT NOT NULL
        CHECK (allocated_discount_minor >= 0),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES orders (tenant_id, id)
);
```

The composite foreign key prevents a line bearing tenant A from pointing to an order belonging to tenant B. If the design only stores tenant on the parent table, duplicating this column is unnecessary; choose the appropriate model and ensure every query scopes properly.

A `CHECK` on quantity does not replace order-wide limit checks. Foreign keys also do not prove the API caller has permission to modify the data. Database constraints are a structural defense layer, while cross-line rules, access permissions, and state rules must be enforced in the appropriate business flow.

## 6. Designing APIs around business commands

Avoid exposing storage entities directly in update contracts. Instead of allowing `PATCH` on every line-item field, use commands with clear intent:

```http
POST   /orders/{orderId}/items
PATCH  /orders/{orderId}/items/{itemId}/quantity
DELETE /orders/{orderId}/items/{itemId}
POST   /orders/{orderId}/reprice
```

Example set-quantity command:

```http
PATCH /orders/701/items/9001/quantity
If-Match: "order-701-v12"
Idempotency-Key: qty-c74919
Content-Type: application/json

{ "quantity": 3 }
```

`If-Match` expresses the condition "modify only if the order is still at the version I observed." Using standard HTTP conditional ETag semantics, a failed precondition maps to `412 Precondition Failed`. An API using `expectedVersion` in the body may define a version-conflict error per its contract, typically `409 Conflict`.

Distinguish two semantics:

- `setQuantity(3)` sets the desired final state to 3; re-invoking when data is unchanged yields the same quantity state.
- `increaseQuantity(1)` adds one unit; re-invoking keeps incrementing unless deduplication is present.

Even a set-quantity command can trigger side effects such as events, promotion recalculation, or inventory holds. Thus, set-value semantics alone do not guarantee all side effects are retry-safe.

## 7. Safe update flow inside a transaction

A relatively easy-to-reason-about implementation locks the parent order record first for any operation changing order contents. Conceptual flow:

```text
1. Authenticate subject and validate request format.
2. Start transaction.
3. Read and lock order within permitted tenant/permission scope.
4. Check or claim idempotency handling for the command.
   - If command already completed with same contents: return stored result.
   - If same key with different contents: reject.
5. For a new command: check version, operation permission, and order state.
6. Load line item by both order_id and item_id; verify relationship.
7. Normalize configuration; check quantity and post-update limits.
8. Fetch pricing or retain snapshot per policy; recalculate entire order.
9. Update line item, totals, version, and related data.
10. Write idempotency result and outbox events if needed.
11. Commit; return result with new order version.
```

Returning the result of an already-completed command must happen before treating the retry's old version as a conflicting new command. However, returning a stored result must still check that the current caller has permission to receive that information; an idempotency key is not an authentication mechanism.

### 7.1. Queries must express exact scope

```sql
SELECT id, status, version, currency
FROM orders
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND customer_id = :customer_id
FOR UPDATE;

SELECT id, quantity, variant_id
FROM order_items
WHERE id = :item_id
  AND order_id = :order_id
  AND tenant_id = :tenant_id;
```

This is an example of buyer authorization. Customer support or admin flows require corresponding authorization policies; do not arbitrarily drop scope conditions to share a single query.

Do not load a line item solely by `itemId` and trust that the `orderId` in the URL is correct. An unpredictable UUID only reduces identifier guessing; it does not replace object-level authorization.

### 7.2. Why recalculate from the current set of lines?

Suppose an order has three lines and a discount code applies only when the pre-discount subtotal reaches 1,000,000 VND. When the customer deletes one line, the subtotal may drop below the threshold. Simply subtracting the deleted line's total while keeping the discount leaves the remaining order with an invalid promotion.

Recalculation under policy must consider the post-change line set, cross-line promotions, gifts, shipping fees, taxes, and rounding rules. Do not derive a new order total via a local addition or subtraction unless the model is proven free of cross-line dependencies.

### 7.3. Locking the parent order only works if all write paths comply

Two requests editing two different lines can concurrently read the old total and overwrite each other's totals. Locking individual lines does not protect the total on the parent order.

A parent-locking strategy requires every operation modifying contents, totals, or related state to acquire the same lock in a consistent order: add, update, delete, apply coupon, confirm payment, and admin tools. A background job bypassing this protocol can break the guarantee.

An alternative is optimistic locking using a `version` column:

```sql
UPDATE orders
SET payable_minor = :new_payable,
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND version = :expected_version
  AND status = 'DRAFT';
```

The affected row count must be checked. If zero, the transaction containing earlier line changes must roll back. Never commit new lines and only report a conflict on the order record. When retrying, re-read fresh data and recompute all required decisions; never blindly replay a total computed from stale data.

Locking a single order does not protect limits shared across multiple orders, such as "one item per customer in this campaign." Such limits require locking, unique recording, or conditional updates on the corresponding shared resource.

## 8. Java example: checking quantities and amounts in the domain

The snippet below illustrates a small part of the domain using basic Java types. It excludes access control, transactions, price lookup, and promotion allocation.

Assumptions: goods sold in integer units, tax-exclusive pricing, all amounts as integers in the configured smallest currency unit, and input discount and tax already computed by the server. For example, with VND in a zero-decimal configuration, `250_000` represents 250,000 VND; do not assume every currency multiplies by 100.

```java
public final class OrderItemRules {
    private static final int MAX_QUANTITY = 1_000;
    // Illustrative product/system limit; must be finalized per business rules.
    private static final long MAX_UNIT_PRICE_MINOR = 1_000_000_000L;
    private static final long MAX_LINE_PAYABLE_MINOR = 2_000_000_000_000L;

    public record LineAmounts(
            long grossMinor,
            long discountMinor,
            long taxMinor,
            long payableMinor) {}

    public static int requireQuantity(long requested) {
        // Validate before casting to prevent silent truncation/data loss.
        if (requested < 1 || requested > MAX_QUANTITY) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        return Math.toIntExact(requested);
    }

    public static LineAmounts calculate(
            long trustedUnitPriceMinor,
            long requestedQuantity,
            long trustedDiscountMinor,
            long trustedTaxMinor) {

        int quantity = requireQuantity(requestedQuantity);
        if (trustedUnitPriceMinor < 0
                || trustedUnitPriceMinor > MAX_UNIT_PRICE_MINOR) {
            throw new IllegalArgumentException("Invalid unit price");
        }
        if (trustedDiscountMinor < 0 || trustedTaxMinor < 0) {
            throw new IllegalArgumentException("Invalid adjustment");
        }

        long gross = Math.multiplyExact(trustedUnitPriceMinor, quantity);
        if (trustedDiscountMinor > gross) {
            throw new IllegalArgumentException("Discount exceeds gross");
        }

        long net = Math.subtractExact(gross, trustedDiscountMinor);
        long payable = Math.addExact(net, trustedTaxMinor);
        if (payable > MAX_LINE_PAYABLE_MINOR) {
            throw new IllegalArgumentException("Line limit exceeded");
        }

        return new LineAmounts(
                gross, trustedDiscountMinor, trustedTaxMinor, payable);
    }

    private OrderItemRules() {}
}
```

The `trusted...` names merely express the function's contract. Renaming variables does not create trust: the calling service must actually obtain prices, discounts, and taxes from authoritative sources.

When aggregating multiple lines, addition must also check for overflow and order total caps. `Math.*Exact` detects `long` range overflow, but does not replace much lower business ceilings. The API layer must map domain or arithmetic errors to controlled responses and roll back when needed, rather than letting them turn into unhandled server errors.

Do not use `float` or `double` as the authoritative representation for money. When percentages must be computed with decimals, specify precision, rounding point, rounding mode, and remainder allocation. Two individual calculations that each "round properly" can still produce differing totals without a consistent allocation rule.

## 9. Duplicate lines, bundles, and cross-line promotions

### 9.1. Normalize before enforcing limits

Suppose a campaign allows buying at most 5 units of a variant. A payload might try splitting into:

```json
[
  { "variantId": "shirt-blue-m", "quantity": 3 },
  { "variantId": "shirt-blue-m", "quantity": 3 }
]
```

If the system only checks `quantity <= 5` per element, the request slips through. The system must sum within the constrained scope, including lines already in the order. If there are multiple variants, bundles, or different configurations, the limit scope may be the parent product rather than a single line or SKU.

Do not trust `configurationKey` from the client to separate groups. Options must be normalized and the key derived server-side; otherwise two equivalent representations can be treated as two independent configurations.

### 9.2. Promotions must not be detached from the conditions that created them

In a "buy two get one free" promotion, the gift line must be linked to the server-calculated entitlement. When the purchased line's quantity decreases, the entitled gift must be recalculated. Users must not be able to keep the gift line by calling an independent line-edit endpoint.

Similarly, a line discounted by a coupon must not carry that discount over to another product after changing `variantId`. Design options include forbidding direct product replacement on a line (requiring delete-then-add) or treating the change as a new command that triggers full revalidation and repricing.

### 9.3. Changing quantity can change unit price

With tiered pricing, increasing from 9 to 10 items can change the price of the entire line. Decreasing back to 1 can forfeit wholesale pricing. Therefore, "only change quantity and keep everything else intact" is not a safe default rule.

If a quote actually commits a unit price independent of quantity within a range, store and enforce that range. Policy must distinguish committed prices from provisional prices to prevent both abuse and unintentionally breaking commitments to customers.

## 10. Idempotency for line-item mutation commands

Clients can resend a request after a timeout without knowing whether the previous request committed. If "add one item" executes twice, the system could reserve stock, consume coupons, or increment quantity twice.

An idempotency record should bind the key to the authenticated scope and command fingerprint:

```text
scope = tenant + actor + order + command_type
key = client-sent key for an operational intent
fingerprint = stable representation of command + payload + version precondition
result = resulting version/outcome and completed response
```

The fingerprint is server-generated from normalized data; do not simply hash raw JSON strings while ignoring semantic equivalence or field ordering. Information affecting command meaning must be covered.

| Scenario | Expected behavior |
| --- | --- |
| Same scope, key, and contents; command completed | Return stored result without re-running mutation |
| Same key, different quantity or target line | Report key-usage conflict |
| Two requests with same key arrive concurrently | Only one request claims execution; the other receives the result or in-progress status per contract |
| Previous request failed before commit | Retries allowed per policy; no false "completed" state |
| Key belongs to another user or order | Do not leak data; verify scope and permissions |

Within the same database, a unique constraint on scope and key is needed, along with a single transaction for the order change and idempotency result. A "read missing key, mutate order, then insert key" pattern can apply the mutation twice when two requests race.

Record retention duration is also part of the contract. If a key is purged and a customer replays an increment-quantity command, the system could treat it as a new command. Operations that must execute only once in business terms require a durable identifier or constraint for the operation itself, rather than relying solely on an expiring deduplication cache.

## 11. Preserving integrity through payment and fulfillment

### 11.1. Never let payment see one version while fulfillment sees another

A classic failure flow:

```text
A. Payment service reads order version 12, total 500,000 VND.
B. Customer edits line item to version 13, total 5,000,000 VND.
C. Payment of 500,000 VND succeeds.
D. System marks current order as paid and fulfills version 13.
```

A design can transition the order from `DRAFT` to `PAYMENT_PENDING` and create a payment snapshot in the same concurrency-protected transaction. From that point on, standard line-edit commands are blocked. The payment attempt binds to `orderId`, version or revision, currency, and exact amount.

Upon receiving a payment result, reconcile it against the corresponding attempt and revision, and verify the notification source per the integration mechanism. Do not take only `orderId` from a callback and mark whatever the current version happens to be as paid.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> DRAFT: Add, edit, delete, and increment version
    DRAFT --> PAYMENT_PENDING: Lock revision and create payment attempt
    PAYMENT_PENDING --> PAID: Confirm matching attempt and revision
    PAYMENT_PENDING --> DRAFT: Attempt safely terminated, reopen editing
    PAID --> FULFILLING: Fulfill per committed revision
    FULFILLING --> COMPLETED
```

The diagram is simplified to focus on line items. "Attempt safely terminated" does not mean merely setting an internal timeout flag: a policy is needed for late-arriving transactions or payments that can still succeed. If editing was reopened and an old result arrives later, do not automatically apply that result to the new revision; reconcile it via a defined process.

### 11.2. Inventory and out-of-transaction services

If inventory and orders share the same database, updates can be coordinated inside a transaction with appropriate availability checks. If they reside in separate services, the order transaction does not automatically cover remote stock reservations.

In distributed setups, explicit reservation states, stable operation identifiers, idempotent retries, and release or compensation workflows are required. An outbox can record event-publishing intent in the order transaction; consumers still need duplicate handling. An order must not be considered eligible for shipment merely because an event was written to the outbox.

Fulfillment data must originate from the accepted revision, including both variants and configurations; never read the current product name from the catalog to infer what to ship after the catalog has changed.

## 12. Business logic attack testing

The goal is to prove invariants after operations, including failed, concurrent, or replayed requests. Do not check only HTTP status codes; inspect committed data and side effects.

| Test scenario | Outcome and invariants to verify |
| --- | --- |
| Add `unitPrice`, `approved`, `tenantId` fields to request | Fields are not written per client wishes; prices and scope do not change illegitimately |
| Edit another user's line using own `orderId` | Rejected per contract; no lines or totals modified |
| Send valid `itemId` of another order in same tenant | Order–line relationship checked; wrong line is not updated |
| Send variant from another product or invalid option set | No line created with mismatched price and fulfillment item |
| Negative, zero, fractional, numeric-overflow, or over-limit quantity | Rejected at appropriate layer; no silent truncation or casting |
| Split one variant across multiple lines to bypass limit | Limit across normalized scope still holds |
| Increase quantity to wholesale tier then reduce to one | Unit price and promotions obey policy after change |
| Delete line breaking coupon threshold or gift condition | Entire order recalculated; invalid entitlements removed |
| Replay same add-item command with same idempotency key | Only one mutation and one valid set of side effects |
| Reuse same key with different payload | Conflict; neither payload silently wins |
| Two new commands editing concurrently near total quantity limit | At most valid quantity committed; check-before-write does not exceed limit |
| Two requests editing two different lines simultaneously | Order total matches final line set; no lost updates |
| Edit line concurrently with payment finalization | Either edit belongs to finalized revision or is rejected; no hybrid revision |
| Stale payment callback arrives after order changed revision | New revision is not marked paid by old attempt |
| Failure occurs after editing line but before updating total | Transaction rolls back; no partially saved state exists |
| Admin tools or background jobs edit same order | Invariants, versions, and shared locking protocol still hold |

For meaningful concurrency tests, synchronize two threads right as both prepare to check or write, instead of merely sending two requests close together and hoping they collide. Afterward, verify totals, quantities, version, idempotency record counts, and corresponding reservation or event effects.

Example domain-level invariant assertions:

```text
For every valid line in the tax-exclusive pricing model:
  gross = unitPrice * quantity
  0 <= discount <= gross
  payable = gross - discount + tax
  payable >= 0

For every accepted command sequence:
  every line still belongs to the exact order
  order total equals calculator output on current line set
  order content changes increment version per contract
  locked revision is not altered by draft-editing commands
```

Random add–edit–delete–retry command sequences can be generated to find combinations rarely covered by single-endpoint tests. Invariants must match the chosen model, especially if prices are tax-inclusive, or involve refunds or fractional-unit quantities.

## 13. Observability, auditing, and discrepancy handling

Useful audit trails for a line-item change include:

- Subject, tenant, order, and line item involved.
- Command type, correlation ID, and idempotency identifier logged per security policy.
- Order version before and after, and state at processing time.
- Quantity, configuration, price changes, and authoritative adjustment reason.
- Pricing rule version or snapshot used to produce the result.
- Acceptance result or rejection reason category.

Do not log raw authentication tokens, payment data, or unnecessary personal information. Logs are not a dumping ground for every payload "just in case." Audit records for committed changes should be consistent with the transaction or emitted via a reliable mechanism, avoiding logging success for operations that subsequently rolled back.

Signals worth investigating include repeated attempts to send forbidden price fields, probing lines belonging to other orders, unusual spikes in version conflicts, or reusing an idempotency key with different payloads. However, retries and conflicts can also stem from poor connectivity or multiple open tabs; correlate context before drawing conclusions.

Reconciliation may detect an order total differing from the recomputed total, or a reservation diverging from the revision. When encountering discrepancies on a paid order, do not automatically reprice against the current catalog and overwrite history. Preserve evidence, halt downstream steps if policy requires, and use a traceable correction workflow.

## 14. Practices that create false security

| Practice | Why it is insufficient | How to complete it |
| --- | --- | --- |
| Locking price inputs in the UI | Clients can still tamper with requests | Server establishes prices and protects via command contracts |
| Checking authentication only | Authenticated users can still target other lines | Check order permissions and line relationships |
| Using unpredictable UUIDs | Identifiers can leak through many channels | Never rely on unpredictability as a substitute for access control |
| Adding only `@Min(1)` on quantity | Does not check total quantity, price tiers, or overflow | Domain invariants and commit-time controls |
| Wrapping everything in a transaction | Two transactions can still read the same stale state | Use locking or appropriate version control |
| Repricing from catalog when reading old orders | Can break snapshots and formed commitments | Distinguish provisional pricing from revision-bound pricing |
| Signing price data sent to the client | Does not prevent scope misuse or replay | Check scope, expiration, conditions, and usage rights |
| Deduplicating only on the frontend | Multiple tabs, network retries, and other clients still send duplicates | Server-side idempotency with constraints |
| Updating item then total in two transactions | Leaves an inconsistent committed window | Write atomically in one transaction or an explicitly designed consistent state model |

## 15. Pre-implementation design self-check

A design protecting line items must be able to answer these specific questions:

1. Which fields is the customer allowed to propose, and from which authoritative source is each sensitive field derived?
2. What evidence proves the target line belongs to the target order and the caller is permitted to perform that exact type of change?
3. Are quantities checked at the line, configuration, product, or customer level; do those checks still hold when two requests run concurrently?
4. When adding, editing, or deleting a line, which prices, promotions, taxes, fees, and gifts must be recalculated?
5. What is the line equivalence key; can different configuration representations bypass limits or create duplicates?
6. Which orders remain editable; which version are approvals and payments referencing?
7. If a request committed but the response was lost, what result does a retry receive and do side effects repeat?
8. If inventory or payment services process slowly, by what mechanism does the system prevent the wrong revision from advancing?
9. Which tests inspect committed state to prove the answers above?

Line item integrity is formed by rules working together: the right object, right configuration, right quantity, right commercial terms, and right revision. When every write path upholds these invariants, modifying payloads, reordering API calls, or sending duplicate requests cannot produce an order the business never permitted.

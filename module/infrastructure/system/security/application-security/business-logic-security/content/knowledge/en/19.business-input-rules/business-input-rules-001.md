# Domain Input Validation: Validating Input Against Business Rules

## 1. Valid Format Does Not Mean Allowed to Execute

An order placement API receives `quantity = -3`, `unitPrice = 1`, and `discount = 1000000`. All values are syntactically valid numbers. If the application only parses them successfully and computes the total, the caller can make the total amount negative, apply an arbitrary discount, or increase inventory via a purchase command with a negative quantity.

Another request contains a `quoteId` that exists but belongs to a different customer. Having the right identifier type and an existing record still does not make it valid input for the order being processed.

**Domain input validation** is the process of checking whether input data carries valid meaning within the business model, satisfies the proper relationships, matches the allowed state, and meets all applicable conditions.

In business logic protection, the goal does not stop at rejecting unexpected characters. The system must prevent callers from using seemingly normal data to alter prices, swap target objects, bypass approval steps, exceed limits, or redeem the same entitlement multiple times.

A useful distinction:

```text
Syntactic validation:
    Can the data be parsed according to the contract?

Domain validation:
    Does that data have valid meaning in this situation?

Authorization:
    Is this principal allowed to perform this action on this object?

Concurrency control:
    Do the required conditions remain true until the action is recorded?
```

These four groups complement one another. None of them replaces all the others on its own.

## 2. Defining Trust Boundaries for Each Field

Before writing a validator, classify data by authority.

| Data category | Examples | How to handle |
|---|---|---|
| User-supplied intent | Product to purchase, quantity, notes | Validate structure, value range, and usage permission |
| Server-determined values | Effective price, tax, discount level, target state | Compute or load from an authoritative source |
| References requiring verification | Quote, recipient account, contract, basis | Verify object, tenant, relationship, and validity |
| Current conditions | Inventory, remaining limit, membership, usage count | Verify with an appropriate consistency mechanism |
| Finalized historical data | Approved content, committed price, occurred outcome | Preserve the exact snapshot and reuse rules |

### 2.1. Do Not Use the Request Body as the Source for Privileged Values

The following fields should generally not be applied directly from an ordinary request:

```text
approvedBy
isApproved
isVip
effectiveUnitPrice
serverCalculatedTax
aggregate's tenantId
privileged ownerId
internal state
```

There may be special commands allowed to adjust prices or transfer ownership, but those are contracts with separate authorization and audit. Do not turn every update endpoint into a write path for these fields.

### 2.2. Data Previously Received from the Server Still Needs Verification

A client may resend a previously displayed price or an outdated quote. The system must determine whether that is a proposal requiring recalculation or a reference to a snapshot committed within a validity period.

Do not default to always using the new price or always keeping the client-sent price. The quote policy must clearly state the source, expiration window, invalidating data, and lock-in point.

A `quoteId` only supports looking up a stored quote. It does not by itself prove usage permission or that the quote matches the current cart.

## 3. Validation Layers and Responsibilities

| Layer | Typical conditions | What should NOT be assumed it has already done? |
|---|---|---|
| Parser / data contract | Type, required fields, size, depth, structure | Checked permissions or business meaning |
| Value object | Quantity, unit, money range, typed identifier | Checked relationships with other objects |
| Aggregate / domain command | Source state, cross-field relationships, mutation rules | Protected all data outside the aggregate |
| Application service | Loading authoritative data, authorization, transaction coordination | Transaction automatically eliminates all races |
| Database | Not null, foreign keys, uniqueness, persistence conditions | Enforced all complex policies |

### 3.1. Validation at the Controller Is Not Enough

Imports, workers, internal APIs, or admin tools may bypass the web controller. Invariant rules need to live in a layer that all domain creation/mutation paths obey.

A DTO validated with `quantity > 0` does not protect against another constructor or import function still creating a domain object with a negative quantity.

This does not mean duplicating every rule in every layer. Each layer keeps clear responsibilities; additional safeguards need a reason, such as a constraint protecting data when alternative write paths exist.

### 3.2. Already-Stored Data Can Also Lose Absolute Trustworthiness

Legacy data, bad imports, or a buggy write path can create an invalid state. When detected, execution must not continue as if validation had passed just because the record is in the DB.

The operation requiring valid data must stop, and the data error must be handled through an appropriate process. Do not silently alter amounts, owners, or states just to let a command keep running without authority.

## 4. Validating Value Ranges, Units, and Resource Limits

### 4.1. Quantity Must Fit the Action Type

For a purchase command of items counted by unit, you can specify integer quantities from 1 up to a limit. For goods weighed by mass, different units and precision are needed.

Do not apply a single `quantity > 0` rule to every quantity-named attribute without understanding the domain. However, also do not use negative numbers in a purchase command just to represent returns unless the model intentionally permits it.

A clear design can use a separate return command with a positive return quantity, reconciled against purchased/returned quantities; the accounting sign is determined by the server based on the business operation type.

### 4.2. Value Objects Hold Local Conditions

The Java example below is for items counted by unit. The limit is an illustrative policy, not a universal number for all products.

```java
record ItemQuantity(int value) {
    public ItemQuantity {
        if (value < 1 || value > 10_000) {
            throw new DomainInputException("INVALID_ITEM_QUANTITY");
        }
    }
}

record RequestedLine(UUID productId, ItemQuantity quantity) {
    public RequestedLine {
        Objects.requireNonNull(productId, "productId");
        Objects.requireNonNull(quantity, "quantity");
    }
}
```

This object prevents locally invalid quantities. It does not yet prove that the product exists, the buyer is allowed to use it, inventory is sufficient, or the total quantity per product in the cart stays within the limit.

### 4.3. Aggregate Limits, Not Just Per-Element Limits

If each line may buy at most 10 items, a caller can split the same product into 20 lines. You must define whether limits apply per line, per product, per order, per customer, or per time window.

Before checking per-product limits, lines for the same product can be aggregated according to a defined rule. Do not allow splitting or reordering lines to bypass business conditions.

You also need to limit line counts, string sizes, element counts, structural depth, and nested data. A semantically valid value can still exhaust resources if size is unbounded.

### 4.4. Protecting Intermediate Arithmetic

Per-line quantities may fit in the data type while their sum or product overflows. Validate input bounds and use types/operations with controlled overflow behavior.

For example, with integers in Java, `Math.addExact` or `Math.multiplyExact` can help detect overflow where appropriate. That does not replace business limits or choosing the right unit.

Do not only check the final total after an operation has already overflowed into a small or negative number.

## 5. Monetary Amounts, Currencies, and Cross-Field Formulas

### 5.1. Do Not Compute Money Assuming Binary Floating-Point Has Decimal Precision

You can use integers in the smallest currency unit or controlled decimal representations. With `BigDecimal`, construct from an appropriate decimal string rather than from a `double` that already carries rounding error.

```java
BigDecimal requestedAmount = new BigDecimal("1250.50");
```

You must define precision, magnitude limits, scale, and rounding rules for each kind of monetary value. Do not assume every currency has two fractional digits.

If comparing numeric values with `BigDecimal`, distinguish value comparison from representation comparison. For example, scale differences can make `equals` return false while `compareTo` treats numeric values as equal; the policy must choose the appropriate semantics.

### 5.2. Do Not Implicitly Round to Accept Non-Conforming Input

If a field only allows two fractional digits, decide whether to reject excess precision or round according to the contract. Do not let a library choose a behavior that silently changes the client's intent.

Input validation and tax/total rounding are two rules that may differ. For inputs requiring exact representation, use checks that disallow rounding; for business calculations, use a defined, consistent rule.

### 5.3. Limit Representations Before Expensive Operations

A very long numeric string or a huge exponent can cause excessive memory or CPU consumption. Validate length, representation format, digit count, and necessary bounds before conversions or heavy arithmetic.

If the contract only accepts ordinary decimal notation, do not allow scientific exponents just because the parser can read them. If allowed, corresponding limits must be defined.

With parsers or numeric types that can accept non-finite values, business fields that forbid them must reject them explicitly.

### 5.4. Validating Relationships Between Values

An order total might be defined in the form:

```text
final total = sum of line totals after line discounts
            + shipping fee + tax
            - order-level discount
```

The exact formula, rounding order, and tax basis must be defined by the domain. Do not mix values of different currencies or units.

For example, verify that discounts do not exceed the discountable portion, refunds do not exceed the remaining refundable amount, and end timestamps are not before start timestamps. Fields that are individually within range can still form a nonsensical combination.

A total sent by the client may be used to detect intent confirmation discrepancies, but it is not an authoritative source for calculating the total.

## 6. Validating References, Permissions, and State

### 6.1. Existence Is Not Enough

For every reference, you need to know whether it is permitted in this command:

- Same tenant or a valid sharing relationship according to the model.
- Belongs to the right case, customer, cart, or processing cycle.
- Correct type and effective status.
- Principal has permission to use it for the action.
- Attributes such as currency, product, and amount are compatible.

A `paymentMethodId` that exists but is not permitted for this transaction is still invalid input in context. A recipient account in a transfer transaction may be allowed to belong to an external party; what must be checked is whether the relationship is accepted by the transaction type, rather than assuming all parties must belong to the caller.

### 6.2. Authorize Before Returning Errors That Leak Objects

Maliciously malformed structures or oversized requests can be rejected before loading data. However, messages revealing balances, approval status, owner names, or contract prices must respect disclosure permissions.

Do not use the validator as an oracle API to probe whether someone else's ID exists or what state their data is in.

### 6.3. Source State Determines Which Fields Can Change

A value valid in `DRAFT` might not be editable in `APPROVED` or `PAID`. Validation must be tied to the command and state machine.

Do not let the client pick the target state or set an approval flag and merely validate that it is a valid enum value. `APPROVED` is a valid enum value, but it is not a valid input value for an ordinary draft-editing endpoint.

### 6.4. Changing the Basis Requires Handling Dependent Decisions

Modifying the amount, recipient, or currency can invalidate an existing approval, quote, or confirmation evidence. You must increment the revision and invalidate/re-approve the affected dependencies according to policy.

Do not treat a request as valid merely because each field passes a validator while the system retains an approval for the old content.

## 7. Data Normalization and PATCH Contracts

### 7.1. Normalize According to Field Meaning

Whitespace, letter casing, Unicode, and numeric representation can affect comparisons, uniqueness, and idempotency fingerprints.

Choose rules suitable for each field, then apply them consistently across validation, storage, and comparison. Do not arbitrarily lowercase all identifiers or strip Vietnamese diacritics in data where they carry distinguishing meaning.

For numeric strings under a strict contract, reject whitespace or unsupported forms rather than silently fixing them. For free-form notes, whitespace may be valid content.

### 7.2. Avoid Two Layers Interpreting the Same Payload Differently

Duplicate keys in JSON, field name variations, or repeated parameters can be handled differently by the parser, validator, and mapping layer. For sensitive data, reject ambiguous representations or define a single consistent behavior and test it.

Do not let the validator read the first value while the domain persists the last value of the same field.

If the protocol includes a signature over raw data, verify it strictly according to the protocol's rules. Do not normalize a payload in a way that alters the signed bytes and assume the signature still proves the same content.

### 7.3. Absent, Null, Empty, and Zero Have Different Meanings

In PATCH:

```text
absent field  → keep unchanged or use default?
field = null  → clear, reject, or unsupported?
field = ""    → is an empty value valid?
field = 0     → real value or produced by coercion/default?
```

A clear contract is required. Do not use defaults like `0`, `false`, or empty lists in a way that accidentally wipes out limits, drops approval requirements, or alters business structure.

Command-specific DTOs and models that explicitly represent field presence provide better control than an arbitrary entity-update map.

### 7.4. Validation Does Not Replace Context-Specific Defenses

Business checks do not replace parameterized queries or context-appropriate output encoding. Do not broadly forbid apostrophes or Vietnamese characters as a substitute for those mechanisms.

Similarly, a string matching a pattern does not by itself prove an external identifier belongs to the right person or that a document reflects reality.

## 8. Checking Conditions That Can Change Inside a Transaction

### 8.1. Read-Then-Check Is Insufficient for Inventory and Limits

Two requests that both observe 1 unit in stock and each order 1 can both pass the validator. If the update is unprotected, the system oversells.

A conditional update for a server-confirmed quantity might look like:

```sql
UPDATE stock
SET available = available - :quantity,
    reserved = reserved + :quantity,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND product_id = :checked_product_id
  AND :quantity > 0
  AND available >= :quantity
  AND version = :expected_stock_version;
```

The affected row count must be checked. This condition illustrates part of inventory control; data types, arithmetic bounds, and constraints must match the schema.

Do not use quantities that have not passed domain validation, and do not treat `0` updated rows as a successful order placement.

### 8.2. Uniqueness Conditions Must Be Enforced at the Appropriate Layer

Single-use promotions, ensuring a refund does not exceed collected funds, or preventing duplicate reservations may each require appropriate locks, versions, constraints, or ledgers.

Checking `exists` before inserting does not prevent two transactions from both inserting. If using constraints, the unique key scope must accurately reflect tenant, principal, campaign, and applicable period according to the business rules.

### 8.3. Atomicity and External System Boundaries

If a command reserves stock across multiple products, rollback or workflow rules are needed when one part is insufficient. Do not commit partially and report as if the entire operation never occurred if the contract forbids it.

A local transaction does not freeze entitlements, prices, or payments in external systems. Across those boundaries, use snapshots/conditional authorizations, reservations, reconciliation, or appropriate workflows; do not call `validate` once and declare every source protected until commit.

### 8.4. Retries Must Not Accept New Data on Behalf of the User

If a quote or basis changes, automatically reading the new version and proceeding can cause the user to accept a price or recipient they never saw. You may need to return a conflict and require re-confirmation.

Idempotency helps identify the same intent; it does not allow bypassing validation for a new command or using a key to bypass permissions.

## 9. Java Example: Placing an Order from an Authoritative Quote

The example below uses a quote stored on the server, bound to a specific cart and revision. `PLACED` in the example means the order placement and reservation are recorded per contract, not necessarily that payment has completed.

The dependencies are application components. The idempotency branch has already determined this is a new command.

```java
record PlaceOrderCommand(
        UUID quoteId,
        long expectedOrderVersion,
        long expectedQuoteVersion) {}

OrderReceipt placeOrder(
        UUID tenantId,
        UUID orderId,
        PlaceOrderCommand command) {

    ActorContext actor = identity.requireTenantActor(tenantId);
    validateShape(command);

    return transactions.required(() -> {
        OrderDraft order = orders
                .lockByTenantAndId(actor.tenantId(), orderId)
                .orElseThrow(NotFound::new);

        orderPolicy.requireCanPlace(actor, order);
        order.requireState(OrderState.DRAFT);
        order.requireVersion(command.expectedOrderVersion());

        Quote quote = quotes
                .lockByTenantAndId(actor.tenantId(), command.quoteId())
                .orElseThrow(QuoteNotAvailable::new);

        quoteRules.requireUsableFor(
                actor, order, quote,
                command.expectedQuoteVersion(), clock.instant());

        ValidatedOrderBasis basis = orderRules.validateAndBuildBasis(
                order, quote);

        inventory.reserveAllInCurrentTransaction(
                actor.tenantId(), order.id(), basis.quantitiesByProduct());

        int changed = orders.markPlaced(
                actor.tenantId(), order.id(), order.version(), basis);
        if (changed != 1) {
            throw new Conflict("CONCURRENT_MODIFICATION");
        }

        OrderReceipt result = OrderReceipt.from(order, basis);
        audit.appendOrderPlaced(actor, order, basis, result);
        outbox.appendOrderPlaced(actor.tenantId(), order, basis);
        return result;
    });
}
```

Key contracts:

- `requireUsableFor` verifies that the quote belongs to the authorized target/customer, matches the cart revision, version, and expiration according to policy.
- `validateAndBuildBasis` uses authoritative values and checks formulas, currency, and aggregate quantities; it does not merely copy a client total.
- `quantitiesByProduct` reflects quantities to reserve with proper units and limits, preventing line splitting from bypassing checks.
- The example assumes inventory and order can participate in the same transaction. If inventory is an external service, a different contract/workflow must be used rather than keeping the same method name and assuming atomicity.
- `markPlaced` enforces state and version; check the update result.
- Mandatory writes must commit or roll back together by design.
- Do not call a payment gateway and expect a database rollback to undo transferred funds.

Creating a `ValidatedOrderBasis` type helps maintain boundaries in code, but that type is only meaningful when constructed through proper checks and never deserialized directly from a request body as trusted data.

## 10. Validation Errors and Safe Responses

| Issue category | Typical response | Notes |
|---|---|---|
| Syntax / type / structural error | `400` | Do not let the parser accept ambiguities outside the contract |
| Data fails business rules | `400` or `422` per API | Clear error code; field details only within permitted scope |
| Missing authorization | `403`, or `404` to hide existence | Do not disguise as a format error and leak the object |
| Version or state conflict | `409` | May require re-reading and re-confirming |
| Required source unavailable | Appropriate service error | Do not treat inability to check as valid |

An error example might indicate that `quantity` is out of bounds or that the quote needs refreshing. Do not return stack traces, queries, balances, or another principal's data in the message.

### 10.1. Do Not Silently Accept Partially

If a field is invalid, do not drop that field and report the entire command as successful unless the contract intentionally permits it and clearly reflects the outcome.

If an API allows partial batch processing, per-item outcomes and appropriate idempotency are required. If atomicity is required, do not let earlier items commit and then return an error as if nothing had taken effect.

### 10.2. Recording a Rejection Is Not Business Acceptance

The system may store audit records or failed check results by design. What must be prevented is an accepted state, reservation, approval, or side effect that violates mandatory conditions.

Do not log raw sensitive payloads solely for validation diagnostics. Use rule codes, references, correlation IDs, and minimal necessary data.

### 10.3. Rule Changes Require Versioning and Migration Paths

When limits or calculations change, determine how they apply to new commands, existing drafts, committed quotes, and finalized decisions. Do not apply a new rule by retroactively rewriting completed history.

Conversely, old data is not automatically exempt from all current checks when starting a new action. A clear transition policy is needed.

## 11. Boundary and Abuse-Case Testing

### 11.1. Minimum Test Matrix

| Scenario | Expected behavior |
|---|---|
| Quantity is 0, negative, over limit, or overflows type | Handled per command rules without invalid side effects |
| Same product split across multiple lines | Per-product / per-customer limits are not exceeded |
| Very long numeric string, excessive scale, or huge exponent | Blocked before unnecessary expensive calculations |
| Different currencies or mismatched units | Never summed or compared as the same unit |
| Client alters price, total, discount, or privilege flags | Does not override authoritative sources |
| Discount or refund exceeds allowed portion | Never produces totals/ledgers violating invariants |
| Reference exists but belongs to another object/tenant | Not used merely because lookup succeeded |
| Quote expired or wrong revision | Not applied outside contract; requires appropriate re-processing |
| Modifying basis after approval | Does not preserve approval validity for new content against policy |
| PATCH absent, null, empty, or zero | Properly distinguished per published semantics |
| Payload with ambiguous duplicate keys/parameters | Parser, validator, and write layer do not interpret differently |
| Two requests racing for stock/limit/promotion | Cannot jointly consume beyond allowed amount |
| Partial reservation or mandatory write fails | Rolls back / recovers per contract, no false success |
| Import/worker bypassing controller | Domain invariants remain protected |
| Valid data at permitted boundaries | Succeeds without over-blocking |

### 11.2. Property and Transformation Testing

Properties to test include never overselling inventory under the chosen model, never refunding more than the remaining refundable amount, and never accepting totals from untrusted data.

Splitting a product across multiple lines must not exceed a limit that applies to the product total. Changing to an equivalent representation of a value should preserve the same result only if the contract considers them equivalent; do not bypass signature or format rules based on that assumption.

When line order carries no meaning in the rule under test, reordering lines must not bypass the corresponding check. If fee/discount policies genuinely depend on order, model and test according to that policy.

### 11.3. Verifying Side Effects After Failure

Do not only assert that an error occurred. Verify that state/basis, inventory, coupons, approvals, operations, and outbox were not altered in violation of the contract.

Rejection audits may legitimately be written. Compare the business projections that must be protected rather than demanding zero writes anywhere in the system.

Concurrency tests should control read/write timing using synchronization primitives rather than relying on random sleeps. Verify locks, transactions, and constraints on the actual database engine deployed when needed; unit tests cannot prove all of that behavior.

### 11.4. Tests Must Not Duplicate the Implementation as an Oracle

Expected results should come from agreed formulas, rule tables, and invariants. If a test calls the same total-calculation function under test to generate the expected total, both can be wrong together.

Combine independently calculated examples, boundary values, property-based generated inputs, and regressions for real bypass paths. Do not merely verify that a function named `validate` was called.

## 12. Domain Input Validation Self-Review

Before accepting a command, answer:

1. Which fields are user intent, and which must be server-determined?
2. How are types, units, value ranges, precision, and sizes constrained?
3. Are rules across multiple fields, lines, and objects expressed?
4. Do references match the permitted tenant, principal, relationship, and state?
5. Is validation bound to the action and state machine rather than arbitrary entity updates?
6. Do normalization, PATCH, and fingerprints share the same understanding of data meaning?
7. How are mutable conditions like stock, limits, and promotions protected until write time?
8. Do all domain creation/mutation paths, including imports and workers, preserve the same invariants?
9. Do errors halt invalid side effects and disclose only permitted data?
10. Do tests prove both that valid values are accepted and that abuse paths are blocked?

Domain-valid input is data that carries valid meaning in the current business context, is verified against authoritative sources, and is protected against necessary concurrent changes. Parsing successfully or passing a few annotations is not enough to conclude an action is safe.

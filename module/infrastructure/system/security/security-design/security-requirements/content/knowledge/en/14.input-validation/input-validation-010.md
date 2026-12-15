# Business input validation

## 1. Right data type does not mean valid operation

A refund request may be valid JSON, contain the right string and number types, and stay within size limits, yet still ask to refund more than the remaining refundable amount. An order request may send a valid product ID yet supply a price lower than the server's active price. These inputs are well-formed yet violate system rules.

Business input validation verifies input against business-domain conditions: cross-field relationships, resource state, authoritative data, time bounds, quotas, and invariants that must hold during state transitions.

In security requirements design, business checks prevent using legitimate functionality in ways that produce unauthorized outcomes. Attackers do not necessarily send SQL or exotic strings; they can send ordinary numbers, replay requests, or exploit the window between checking and updating.

A good requirement must specify:

- Which rule must hold and the risk if it is broken.
- Which data informs the decision and from which source.
- Check timing and business-effect timing.
- Handling of concurrent changes, duplicate requests, and indeterminate states.
- Error responses, test evidence, and rule owner.

For instance, "validate refund amount" is still too vague. A clearer requirement is: "Before placing a refund reservation, the system must verify the amount is greater than 0, represented accurately in the transaction's currency, and does not exceed the remaining refundable amount at the time of the atomic update."

## 2. Placing business validation correctly in the control set

| Control | Question to answer | Example |
|---|---|---|
| Syntax and type checks | Can data be read and does it match structure? | `amount` parsed into the agreed currency type |
| Format checks | Does the value match required grammar? | Order ID follows the API format |
| Local business checks | Are values within a command valid together? | Amount positive; reason fits operation type |
| Stateful business checks | Is the command valid against current state? | Amount does not exceed remaining refundable balance |
| Authorization | Does the subject have permission to act on this resource? | Staff member authorized to request refunds for orders in the right tenant |
| Sink protection | Is data used safely at the consumer? | Queries parameterized, HTML context-encoded |

These conditions relate to one another yet do not substitute for one another. Someone authorized to issue refunds still cannot refund past the allowed amount. A command with a valid amount must still be rejected if the caller lacks permission for that order.

Never call authorization a format check, or assume "input validated" means every field can be trusted. Designs must explicitly list control gates and ensure every side-effecting execution path traverses the required gates.

Client-side checks give early feedback yet are not a security boundary. APIs, message broker consumers, file imports, and admin tools must obey the system's shared invariants despite differing ingestion mechanisms.

## 3. Start from invariants rather than a list of annotations

An invariant is a condition that must always hold within the scope committed by the design. For example:

- The sum of succeeded refunds and pending refund reservations never exceeds the refundable collected amount.
- Allocated inventory never exceeds allocatable stock per warehouse policy.
- A promo code cannot be used beyond allowed count for the defined subject and time window.
- A state transition occurs only from permitted source states.
- A transaction never changes tenant, owner, or privilege level via a caller-declared field.

Annotations such as checking positive numbers enforce part of a requirement. They do not inspect refund history, payment status, or two concurrent requests.

Rules can be structured using the table below:

| Specification component | Refund example |
|---|---|
| Risk | Over-refunding by tampering with amounts or sending concurrent requests |
| Invariant | Refunded plus reserved amounts never exceed the transaction's refund budget |
| Permitted input data | Order ID, requested amount, currency, reason, idempotency key |
| Authoritative data | Collected transaction, current refund budget, active reservations, tenant policy |
| Enforcement point | Refund reservation creation step inside the atomic update mechanism |
| Violation reaction | Reject command; create no reservation or provider request |
| Evidence | Boundary tests and contention scenarios sharing the same budget |

Writing rules only for normal cases misses critical states: incomplete transactions, prior pending operations, mutated state, or providers not yet returning a final outcome.

## 4. Distinguish client-declared data from server-determined data

Suppose an API receives the following command. Values are illustrative only:

```json
{
  "orderId": "ord-example-031",
  "amount": "125.00",
  "currency": "USD",
  "reason": "CUSTOMER_REQUEST"
}
```

At this endpoint, the amount is passed as a decimal string per contract to preserve exact representation. Syntax and type layers parse it into a valid monetary value before business checks. Another API may choose a different representation if meaning and precision are preserved.

Do not trust every accompanying property sent by the client just because the command carries an `orderId`. Classify them:

| Data | Source used for decision |
|---|---|
| Requested refund amount | Client proposal; must be validated |
| Collected amount and remaining refundable amount | Authoritative state managed by the system |
| Transaction currency | Transaction record; match against proposal if API accepts this field |
| Operation tenant | Authentication context and access rules, never trust body field blindly |
| Refund permissions and approval requirements | Active policy and authenticated identity |
| Transaction owner | Server data used in authorization checks |
| Applied discount or exchange rate | Approved source and effective timestamp per policy |
| Processing timestamp | Designed clock or time source, never trust client timestamps blindly |

A command should express a **permitted requested intent**, not a whole database object. If the client adds `alreadyRefunded`, `approved`, `ownerId`, or `role`, the system must never let them override authoritative data.

Use operation-specific command models and map allowed fields explicitly. Binding requests directly to entities holding administrative attributes increases the risk of over-privileged updates, even when every field has the right type.

## 5. Checking cross-field relationships

A field can be individually valid yet invalid when combined with another field:

- `startAt` and `endAt` are both valid times, yet `endAt` must follow `startAt`.
- If delivery is chosen, an address is required; if store pickup is chosen, a valid store per contract is required.
- A monetary amount must have a currency compatible with the transaction, not just belong to the supported currency list.
- If the operation is classified as a full refund, the amount must match the full-refundable balance per business definition.
- A discount code cannot be combined with another promotion if policy forbids stacking.

Never resolve conflicts by silently ignoring one field or auto-picking a default branch. For instance, sending both payment methods while the server silently picks the first creates divergent behavior across components.

For partial-update APIs, distinguish omitted fields, `null` fields, and populated fields. Cross-field rules must apply to the resulting post-update state, not solely to the newly sent fields. If the client updates only `startAt`, still validate it against the stored `endAt`.

Requirements should specify whether rules run before or after approved normalization steps. Never auto-correct values in ways that alter business intent, such as rounding money or shifting an end date so a request looks valid.

## 6. Money, quotas, and time need exact contracts

### 6.1. Money is more than a positive number

For refund amounts, define:

- Unit and currency used in comparisons.
- Permitted precision and fractional rules.
- How refunded, reserved, and adjustment amounts are calculated.
- Conditions requiring approval prior to execution.
- Policy when a value cannot be represented accurately in the supported unit.

Never compare `125 USD` with `125 JPY` merely because numeric parts match. Never assume all currencies have two decimal places. If business logic requires currency conversion, define separate rate, timing, and rounding rules; never hide conversion inside a "validate" function.

When the contract disallows rounding, values with unsupported fractional digits must be rejected. Never truncate fractions and then check a different value from what the client requested.

### 6.2. Quotas are conditions on cumulative state

Per-request limits differ from cumulative limits per account, tenant, or time window. A single request below its cap can still push the total over the limit.

Specifications must define counting units, subject, time window, and which states count toward the total. For refunds, counting only succeeded refunds while ignoring active reservations lets concurrent requests exceed the cap together.

Rate limiting caps frequency yet does not replace financial invariants. Two requests valid under rate limits can still exceed the remaining balance.

### 6.3. Time-based conditions need an evaluation point

"Refundable within 30 days" is not clear enough. Business teams must pick the start anchor, calendar-day versus duration semantics, timezone if any, and boundary conditions.

Rules must also specify the decision point: when the user opens the form, when the API receives the request, when the reservation is created, or when executed at the provider. An approval or quote can expire between steps; define handling rather than keeping stale check results valid indefinitely.

Time windows and monetary thresholds in real systems must match actual risks, contracts, and policies. Examples in this lesson do not set a universal threshold for every product.

## 7. State can change after checking

An error-prone implementation pattern is:

```text
1. Read remaining refundable amount: 50.
2. Confirm request to refund 40 is valid.
3. Send refund command for 40.
4. Update refunded total.
```

If two requests both read `50`, each passes step 2 yet total demand is `80`. The validator was not wrong on its snapshot; the flaw is that the design did not preserve the invariant when mutating state.

Requirements must bind checking to updating with a provable mechanism. Options include:

- Transactions with locks on the budget record or corresponding resource scope.
- Conditional updates succeeding only if remaining balance covers the new amount.
- Optimistic concurrency with versioning and proper conflict handling.
- A per-resource serialization mechanism with appropriate durability and enforcement boundaries.

Adding a transaction annotation alone does not automatically prevent all races. Effectiveness depends on isolation level, queries, locked objects, and whether all related write paths follow the same protocol.

With optimistic concurrency, on conflict re-read and re-evaluate state-dependent conditions. Never retry using stale check results. If using in-memory locks inside one instance while the system runs multiple instances, those locks do not protect the whole update flow.

Database constraints can support local conditions and uniqueness. Rules spanning multiple records or external systems still need appropriate coordination; never claim a single constraint protects all business logic.

## 8. Java example: checking conditions before needing the database

This example uses Java 17 and assumes the receiving layer has already checked required fields, types, basic formats, and size limits. `TypedRefund` represents data after that step; required fields are non-`null`.

The snippet checks only local command rules and normalizes monetary representation per chosen policy. It does not verify permissions, order status, or remaining refundable balance.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Map;

public final class RefundLocalRules {

    // Illustrative set of supported currencies for the example only.
    private static final Map<String, Integer> MINOR_UNITS = Map.of(
        "USD", 2,
        "JPY", 0
    );

    private RefundLocalRules() {
    }

    public enum Reason {
        CUSTOMER_REQUEST,
        DUPLICATE_CHARGE
    }

    public record TypedRefund(
        String orderId,
        BigDecimal amount,
        String currency,
        Reason reason
    ) {
    }

    public record NormalizedRefund(
        String orderId,
        BigDecimal amount,
        String currency,
        Reason reason
    ) {
    }

    public static NormalizedRefund check(TypedRefund input) {
        Integer minorUnits = MINOR_UNITS.get(input.currency());
        if (minorUnits == null) {
            throw violation("UNSUPPORTED_CURRENCY");
        }

        if (input.amount().signum() <= 0) {
            throw violation("AMOUNT_MUST_BE_POSITIVE");
        }

        BigDecimal normalizedAmount;
        try {
            normalizedAmount = input.amount().setScale(
                minorUnits,
                RoundingMode.UNNECESSARY
            );
        } catch (ArithmeticException exception) {
            throw violation("AMOUNT_PRECISION_NOT_SUPPORTED");
        }

        return new NormalizedRefund(
            input.orderId(),
            normalizedAmount,
            input.currency(),
            input.reason()
        );
    }

    private static IllegalArgumentException violation(String code) {
        return new IllegalArgumentException(code);
    }
}
```

Under the example's policy, `125`, `125.0`, and `125.00` USD normalize to the same value and scale without rounding. `125.001` USD is rejected. Adding or stripping insignificant trailing fractional zeros is an explicitly declared representation choice, not permission for arbitrary rounding.

Currency lists and minor-unit mappings in real systems need proper governance. If that policy changes, track which version decided the command under processing.

When comparing `BigDecimal` values, distinguish numeric value comparison from representation comparison. For instance, checking that an amount fits within budget must compare unit-aligned monetary values rather than accidentally rejecting equal values due to differing scales.

`NormalizedRefund` does not mean the transaction is approved. The refund-execution service must still enforce stateful conditions and authorization. Calling `check` and sending immediately to a payment provider can still over-refund or refund the wrong resource.

`DUPLICATE_CHARGE` in the command merely states the caller's proposed reason. It is not proof that a duplicate charge occurred or that the refund bypasses approval. Those decisions must rely on authoritative data and policies.

## 9. Tying state checks to invariant-preserving mechanisms

In the illustrative model, each transaction has a refund budget tracked by:

```text
C = total refundable budget permitted by policy
S = sum of succeeded refunds
P = sum of active reservations not yet finalized

Remaining reservable = C - S - P
Invariant to maintain: S + P <= C
```

`C` does not necessarily equal the full collected amount in every business domain; fees or adjustments may apply. The system must define the budget clearly and never double-count an amount in both `S` and `P` during state transitions.

A design flow might be:

```text
Receive command and authenticated context
  -> Check structure, types, and local rules
  -> Start atomic update scope
       -> Resolve resource within right access scope
       -> Check permissions on resource and related policy
       -> Handle idempotency key per defined scope
       -> Read state and budget using concurrency protection
       -> Check refundable state and currency
       -> Check requested amount <= C - S - P
       -> Create reservation and increment P accordingly
       -> Durably record outbound payment request work
     Commit
  -> Work processor calls provider
  -> Reconcile outcome and transition state using atomic rules
```

This is a responsibility model, not copy-paste code. Concrete designs must pick locking mechanisms, uniqueness constraints, isolation levels, and error handling matching the database.

Using an outbox in the same transaction as the reservation prevents committing a reservation while forgetting to record the work item. However, an outbox does not automatically make the external call execute once. Workers can retry; downstream processing and provider protocols still need idempotency and reconciliation.

Never hold a database transaction open long while waiting on network I/O if doing so causes prolonged locks and exhausts resources. Whatever approach is chosen, model the gap between database and external system explicitly with states rather than assuming implicit atomicity.

On success, the corresponding amount moves from reserved to succeeded. On confirmed terminal failure, release the reservation per workflow. **A timeout does not prove the provider has not executed the refund.** When outcomes are indeterminate, keep a reconciliation-pending state or equivalent safeguard; immediately releasing and allowing further refunds can breach the budget.

Every budget-mutation path—including callbacks, admin tools, and reconciliation jobs—must obey the same invariant. A properly locked endpoint cannot protect data if an internal tool updates directly under different rules.

## 10. Duplicate requests are also a business input

Double clicks, client retries after timeout, or redelivered messages can surface the same intent multiple times. The system must define when two requests represent one operation versus two distinct operations.

For idempotency keys, the contract must state:

- Key scope, such as per tenant, operation type, and subject or integration identity.
- Which fields form the command content compared against the same key.
- Approved normalization prior to comparison.
- Response when the same key arrives with different content.
- Key and outcome retention duration matching realistic retry windows.
- Handling when two requests with the same key arrive concurrently.

Same key and same command must resolve to the same operation per contract without creating another reservation. Same key with a changed amount or order must be treated as a conflict rather than a valid new request.

Never just check "key does not exist yet" and insert without concurrency protection. Unique constraints in durable storage may be required; when two requests race on the same key, the losing transaction must roll back its effects before reading the existing operation's result. Exact behavior must be verified against the specific transaction mechanism.

Authorization checks still apply when returning prior results. Never let someone who guesses a key read data from an operation outside their permission scope.

Key expiration does not invalidate business invariants. If the contract allows key reuse after a window, the design must still protect rules such as not exceeding the refund budget. When a durable unique business identifier exists, define its role independently of the idempotency cache.

## 11. Specifying requirements with IDs and evidence

The IDs below illustrate a requirement set for refund functionality. Other systems must build rules matching their own threat models and domains.

| ID | Requirement | Acceptance evidence |
|---|---|---|
| BIZ-01 | Each command accepts only fields expressing permitted intent; never use client fields to establish privileges or authoritative state | Command schema, field mapping, and attempts to send admin attributes |
| BIZ-02 | Cross-field rules apply to the expected post-change state, including partial updates | Single-field edit scenarios and conflicting combinations |
| BIZ-03 | Amounts must be positive, match currency, and follow exact representation policy | Negative, zero, unsupported fractions, and mismatched-currency tests |
| BIZ-04 | Decisions rely on authoritative data and policy at the defined evaluation time | Data source trace, policy version, and state-changed tests |
| BIZ-05 | Refund budget invariant is protected at update time via concurrency control | Two or more concurrent requests totaling above remaining balance |
| BIZ-06 | State transitions originate only from permitted source states | State transition matrix and tests of every forbidden transition |
| BIZ-07 | Retries with the same intent create no extra effects; altered content reusing a key never runs as a new operation | Sequential, concurrent, and post-timeout retry scenarios |
| BIZ-08 | Indeterminate external outcomes are never treated as certain failure to release budget | Timeout drills and reconciliation with late-arriving results |
| BIZ-09 | Rejected commands produce no business side effects beyond designed rejection behavior | Inspect database, outbox, and outbound calls |
| BIZ-10 | All ingestion channels capable of mutating the same resource uphold the same invariant | Inventory APIs, consumers, imports, and admin tools; test each channel |
| BIZ-11 | Errors and audits suffice to explain decisions without leaking sensitive data beyond permissions | Inspect responses, logs, and audit records across failure branches |
| BIZ-12 | Rule changes have an owner, version, and handling for in-flight operations | Change records and command scenarios crossing policy updates |

Requirements need assigned owners: business owners confirm invariants and exceptions; application teams implement; data/platform teams verify concurrency controls; QA teams supply evidence. "Another service will check it" has value only when ownership, protocols, and error behavior are explicit.

Exceptions must also be part of policy. If an admin group may adjust budgets, define a dedicated operation, permissions, audit trail, and conditions; never add a `skipValidation` field to an ordinary command and trust client-sent values.

## 12. Risk-driven acceptance matrix

The scenarios below guide test design; they do not report that a real application was tested in this lesson.

| Scenario | Observable outcome required |
|---|---|
| Amount zero or negative | Rejected before creating reservation or sending payment request |
| Amount with unsupported fractional digits | Not auto-rounded; returns error per contract |
| Currency differs from transaction | Rejected; currency not auto-converted or compared numerically only |
| Amount equals remaining balance | Accepted if all other conditions pass |
| Amount exceeds remaining balance by one minor unit | Rejected; budget unchanged |
| Transaction in non-refundable state | State transition rejected |
| Client sends `approved` or `alreadyRefunded` | Never used as authoritative data or unauthorized update |
| Cross-field rule broken via small PATCH | Post-update state still fully validated |
| Two concurrent requests each asking 40 when 50 remains | Total reserved never exceeds 50; clear per-request outcomes |
| Two requests with same key and same content | Only one operation and one reservation per contract |
| Same key with altered amount | Returns conflict, creates no new effect |
| Timeout after provider may have received instruction | Not assumed unrefunded; state reconciled safely |
| Replayed outcome callback or message | Never double-credits refunded total or double-releases reservation |
| Permissions or policy change mid-processing | Applies policy at specified timing; stale decisions not used out of scope |

Concurrency tests must achieve real overlap at the critical point rather than sending two spaced-apart requests and calling them concurrent. Evidence must inspect the invariant after transactions and async work settle, not just initial HTTP status codes.

For total budget `C`, verify `S + P <= C` on actual data post-drill. Also verify valid effects are not lost and no records hang outside the state model. A system that rejects every request preserves the invariant yet fails functional requirements.

For time conditions, test just before, right at, and just after boundaries per chosen definition. For cumulative quotas, test across distinct accounts, tenants, and time windows to verify scoping rather than exceeding a threshold once.

If compensation or rollback exists, distinguish database rollback from compensating an effect already executed at an external system. A Java exception cannot implicitly recall a payment call already completed by a provider.

## 13. Error responses, auditing, and operations

Error responses should express the violated rule at the detail level the caller is permitted to know. For instance, after verifying resource access, the API might return `REFUND_AMOUNT_EXCEEDS_AVAILABLE` without exposing full payment history in the response.

Before revealing resource state, apply appropriate access control and anti-enumeration policies. Never let an unauthorized party infer whether an order exists, how much was paid, or who is processing it via distinct business errors.

For HTTP, standardize status codes for invalid-condition commands, state conflicts, and dependency failures in the API contract. For messages, specify when to retry, when to dead-letter, and when to mark terminal rejection. Never retry endlessly a command permanently invalid due to a negative amount.

Audits may need to record subject, resource, operation type, rule ID, before/after state within necessary scope, policy version, and correlation ID. Storing amounts or customer data must follow system classification, read permissions, and retention schedules. Never dump credentials or whole payloads into logs to "explain why validation failed."

When required data sources are unavailable, never assume conditions passed. The system may reject temporarily or hold the command pending per design; never execute refunds merely because the current budget could not be read.

If business rules allow degraded mode, document which cached data may be used, validity limits, and which operations remain permitted. A financial decision using stale state still needs an invariant-preserving mechanism, not just an arbitrary cache TTL.

## 14. Implementations that create false confidence

| Practice | What is missing |
|---|---|
| Only positive-number annotations | Does not check currency, state, or current budget |
| Only UI validation | APIs and other entry paths can still be called directly |
| Trust client-sent totals | Fails to resolve authoritative prices, discounts, and components |
| Check then update in an unprotected step | Race window invalidates earlier check results |
| Add transaction without inspecting queries and isolation | Unproven that two requests cannot pass the same state together |
| Single-instance in-memory idempotency cache | Fails across cluster or after process restarts |
| Release reservation on timeout | May release even though provider executed the action |
| Skip validation for internal tools | Another write path can still break the same invariant |
| Auto-adjust input to pass rules | Alters intent without contract and can mask abuse |

No single `BusinessValidator` class solves all of these alone. Some conditions are pure functions on commands; some belong at the update point; some are asynchronous state-handling policies. Design must place each condition where sufficient data and commitment enforcement reside.

## 15. Exercise: turning vague requirements into contracts

A sales system receives `productId`, `quantity`, `unitPrice`, `couponCode`, and `deliveryDate`. Staff can also import the same orders via files. Stock changes continuously; promo codes are limited to once per customer; clients may retry when payment times out.

Develop:

1. Lists of client-proposed data versus server-determined data.
2. Cross-field and stateful rules to check before confirming an order.
3. At least two invariants to uphold under concurrent requests.
4. Idempotency policies for order creation and payment operations.
5. How to apply the same invariants across API and file import.
6. An acceptance matrix covering validly typed but business-invalid data, resource contention, and indeterminate payment outcomes.

Deliverables must identify owners, data sources, enforcement points, and evidence. A statement like "price must be valid" is insufficient without knowing where price comes from, when it takes effect, and what happens if price changes between quote and confirmation.

Business input validation delivers security value when rules become explicit conditions and invariants hold at the point of impact. Input is not only request fields; it also includes ordering, submission count, timing, and the state onto which a command applies.

# Amount approval threshold

## 1. What does an amount approval threshold protect?

In the **Approval Limits** chapter, an amount approval threshold determines which review tier a request must pass through before producing a business effect. For example, small payout orders are accepted under an automatic policy, larger orders require a manager, and even larger orders require two independent authorized approvers.

A threshold is effective only when the server ensures that **the exact amount, exact target object, and exact content that were approved are what actually get executed**. Checking a single expression such as `amount <= limit` is not enough.

Common abuse scenarios include:

- Submitting a small amount to get approved, then modifying it to a large amount before execution.
- Sending `approvalRequired=false` or `status=APPROVED` directly in the request.
- Splitting a single disbursement obligation into multiple requests below the threshold to avoid a higher approval tier.
- Excluding fees, taxes, or some line items from the amount used for classification.
- Changing currency, exchange rate, or unit to make the amount appear smaller.
- Using an approver with the right role but the wrong tenant, wrong scope, or insufficient monetary authority.
- Sending multiple concurrent requests to exceed a cumulative limit or execute multiple times.

This lesson focuses on invariant design, money representation, state machines, and transaction boundaries so that amount approval thresholds remain effective against these scenarios.

## 2. Distinguishing types of limits

| Concept | Question answered | Illustrative example |
|---|---|---|
| Approval routing threshold | Which approval workflow does the request require? | Above 100 million requires two senior approvers |
| Single-approver authority | Up to what value can this person approve requests? | Can approve up to 80 million for branch A |
| Cumulative limit | Within a scope and time window, how much more can be committed? | Total committed and reserved amounts do not exceed the daily budget |
| Available budget | Are there sufficient resources to execute? | Disbursement account still has enough balance or allocated budget |
| Business invariant | What must always hold regardless of who approved? | Refunded amount does not exceed the remaining refundable amount |

A request that passes the right approval tier can still be rejected because the approver lacks permission on the object, budget is insufficient, or a business rule is violated.

Conversely, having funds in the account does not prove approval has been granted. A strong login session or an additional authentication step also does not automatically raise a user's monetary authority.

Do not sum authority arbitrarily: two people who each have authority up to 50 million cannot implicitly approve a 100 million order together. This is only allowed if the policy explicitly defines such a split-responsibility mechanism.

## 3. Defining the amount to be reviewed

### 3.1. Choosing a business-meaningful quantity

Let `approvalExposure` be the value used for threshold comparison. It does not necessarily match a single `amount` field in the request body.

| Business flow | Quantity that may need evaluation | Authoritative sources to check |
|---|---|---|
| Supplier disbursement | Total disbursement obligation, potentially including payer-borne fees | Invoices, contracts, fee schedules, and server-computed data |
| Purchasing | Committed value of the order or related obligation group | Line items, quantities, applicable prices, taxes, and discounts |
| Refund | Requested refund amount, while checking remaining refundable amount | Original transaction, already refunded amounts, and amounts reserved for pending requests |
| Credit adjustment | Increase in risk or additional credit limit granted | Before/after limits and product rules |
| Foreign-currency order | Value in the policy currency, alongside the original amount | Server-trusted FX quote and pricing rules |

It must be specified explicitly whether fees and taxes are already included in the evaluated amount, which discounts are accepted, and how post-approval increases are handled. There is no single total-amount formula that fits every business domain.

The example in this lesson chooses **the total disbursement obligation validly computed on the server**. If an order has a principal amount of 99 million and a payer-borne fee of 2 million, `approvalExposure` is 101 million under this policy, so it must not be treated as a 99 million order.

Users may still enter the amount they want refunded or the quantity they want to buy. That is an **intent to be verified**, not an authoritative valuation result. The server must verify that intent against source records and applicable rules.

### 3.2. Do not let negative numbers mask the obligation requiring approval

Suppose a batch contains a 150 million disbursement item and a -140 million adjustment item. The net total is 10 million, yet the 150 million disbursement obligation may still require a high approval tier.

The policy must define whether evaluation uses the net value, gross positive disbursements, individual sub-orders, or another risk metric. Do not use net summation simply because it is convenient to implement.

Negative items require their own business type, provenance, and valid authorization. Do not let clients add arbitrary negative line items to drag the total below the threshold.

### 3.3. Currency and unit are part of the value

The two numbers `1000 VND` and `1000 USD` cannot be compared directly. Nor should major currency units be mixed up with the smallest minor units of an API contract.

For each supported currency, specify:

- Allowed currency code.
- Unit transmitted over the API and stored in the database.
- Accepted number of decimal places.
- Minimum value, maximum value, and rounding rules.
- How amounts are summed, converted, and compared against policy.

If using integer minor units, prevent integer overflow during addition or multiplication. If using decimal numbers, do not pass through `float` or `double` before converting to a monetary type.

In Java, `BigDecimal` supports decimal numbers and explicit rounding modes. `compareTo` compares numerical values; `equals` also checks scale representation, so do not substitute one for the other when checking monetary boundaries. [Java BigDecimal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html)

## 4. Threshold policies must have no gaps

### 4.1. Illustrative matrix

Suppose the system evaluates only VND, positive integer amounts, and the following configuration has been approved. The numbers are hypothetical for learning design, not a universal standard:

| Value `A` used for review | Required workflow |
|---|---|
| `0 < A <= 10.000.000 VND` | Automatic policy, if all other eligibility conditions are satisfied |
| `10.000.000 < A <= 100.000.000 VND` | One user with role `MANAGER` and monetary authority covering all of `A` |
| `100.000.000 < A <= 1.000.000.000 VND` | Two independent `SENIOR_APPROVER` principals, each with authority covering all of `A` |
| `A > 1.000.000.000 VND` | Route to exception workflow; do not execute automatically |

In this example, the requester must not be counted as an approver in the two rows requiring humans. The two senior approvers must be two independent principals under the organization's identity model, not merely two separate accounts.

"Automatic policy" is still a server-side decision. It may require a verified supplier, an allowed transaction type, complete data, sufficient budget, and the absence of conditions mandating manual review.

### 4.2. Explicit boundary verification

| `A` | Route under the matrix |
|---|---|
| 10.000.000 | Automatic policy |
| 10.000.001 | One `MANAGER` |
| 100.000.000 | One `MANAGER` |
| 100.000.001 | Two `SENIOR_APPROVER`s |
| 1.000.000.000 | Two `SENIOR_APPROVER`s |
| 1.000.000.001 | Exception |
| 0, negative number, wrong currency, or outside supported value domain | Invalid input or configuration |

Use non-overlapping, gap-free intervals. When loading configuration, validate that thresholds are strictly increasing, units and currencies are consistent, and there is no default route that downgrades the approval tier on error.

If no policy can be found, the amount cannot be determined, or no authorized approver exists, the request must enter an appropriate pending/blocked state. Never turn a configuration error into "no approval required".

## 5. Java illustration: exact amount classification

The Java 17+ snippet below illustrates only the routing classification for the matrix above. It does not replace authorization checks, source-data verification, or transaction control.

The string input convention in this example is an integer VND amount without separators or exponent notation. A length limit is enforced before constructing the number to avoid accepting unnecessarily huge numeric representations.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

final class AmountApprovalPolicy {
    enum Route {
        AUTOMATIC_POLICY,
        ONE_MANAGER,
        TWO_SENIOR_APPROVERS,
        EXCEPTION_REQUIRED
    }

    private static final BigDecimal AUTO_MAX =
            new BigDecimal("10000000");
    private static final BigDecimal MANAGER_MAX =
            new BigDecimal("100000000");
    private static final BigDecimal SENIOR_MAX =
            new BigDecimal("1000000000");
    private static final BigDecimal SUPPORTED_MAX =
            new BigDecimal("1000000000000");

    static BigDecimal parseVnd(String raw) {
        if (raw == null || !raw.matches("[0-9]{1,13}")) {
            throw new IllegalArgumentException("Invalid VND representation");
        }
        return validateExposure(new BigDecimal(raw));
    }

    static Route route(String currency, BigDecimal serverExposure) {
        if (!"VND".equals(currency)) {
            throw new IllegalArgumentException("Unsupported policy currency");
        }

        BigDecimal amount = validateExposure(serverExposure);

        if (amount.compareTo(AUTO_MAX) <= 0) {
            return Route.AUTOMATIC_POLICY;
        }
        if (amount.compareTo(MANAGER_MAX) <= 0) {
            return Route.ONE_MANAGER;
        }
        if (amount.compareTo(SENIOR_MAX) <= 0) {
            return Route.TWO_SENIOR_APPROVERS;
        }
        return Route.EXCEPTION_REQUIRED;
    }

    private static BigDecimal validateExposure(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0
                || amount.compareTo(SUPPORTED_MAX) > 0) {
            throw new IllegalArgumentException("Amount outside supported range");
        }

        return amount.setScale(0, RoundingMode.UNNECESSARY);
    }
}
~~~

`serverExposure` must be an amount computed and verified on the server. Taking a client-submitted total and merely passing it through `route` is not sufficient control.

Storage value-domain limits must apply to summed line items, fees, and conversions as well, not only to individual input numbers. Range-overflow errors must be handled explicitly, without truncation or sign wraparound.

Real-world policies may store thresholds in versioned configuration rather than constants. In that case, validity and authority to modify configuration must be checked before using it to make decisions.

## 6. Checking the right approver on the right object

### 6.1. Role is only part of the decision

A valid approval decision in this example must simultaneously satisfy:

~~~text
Approver is authenticated
AND permitted to view and approve the specific object
AND matches the tenant, business unit, operation type, and assigned scope
AND holds a role matching the required route
AND monetary authority >= entire amount under review
AND does not violate separation of duties
AND is approving the exact request version
AND delegation, if any, is active and within scope
~~~

OWASP recommends enforcing authorization checks on every request and denying by default when no explicit permission exists. Having a role in a token is not enough to conclude that the user may approve every object. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

A `MANAGER` with an 80 million ceiling cannot approve a 90 million order, even though a 90 million order falls under the "one `MANAGER`" route. The route specifies the type of evidence required; the authority profile determines which individual is eligible to provide that evidence.

### 6.2. Separation between maker and approver

"The same person" must be defined in the business model:

- Are two accounts belonging to the same employee considered independent?
- Is a delegate acting on behalf of the maker themselves?
- Is a service account acting on behalf of the requester?
- Can one person holding multiple roles be counted as multiple signatures?

In this example, one principal may be counted at most once for the same request and version. Two accounts belonging to the same principal do not produce two independent approvals.

Separation of duties reduces single-actor abuse risk but does not eliminate all collusion possibilities. High-risk transactions still require monitoring and appropriate controls.

### 6.3. Delegation and authority changes

Delegation requires a grantor, grantee, scope, monetary ceiling, validity period, and revocation history. Do not allow a delegate to raise their own ceiling or build delegation chains that exceed the original authority.

The impact when an approver's authority is revoked before execution must be defined. The example in this lesson requires the execution-order creation gate to verify that approvers still satisfy current authority-validity rules; stale evidence does not automatically override an effective revocation decision.

If the organization chooses a different policy for already-committed transactions, it must clearly document the commitment boundary and cancellation procedure. Behavior must not depend on whether a service happened to read a stale or fresh permission cache.

## 7. Preventing transaction splitting to evade thresholds

### 7.1. Per-order thresholds do not automatically prevent splitting

With a 100 million threshold, a 180 million obligation can be split into two 90 million requests. If the policy only evaluates each order in isolation, both enter the lower route.

To treat this as a policy breach, a **business aggregation scope** must be defined. You cannot simply write "splitting is prohibited" without the data relationships needed to enforce it.

Possible scopes include:

| Scope | Usage example |
|---|---|
| Same contract or purchase order | Multiple payout installments of the same purchasing obligation |
| Same original transaction | Multiple related refund requests |
| Same payment batch | Multiple sub-orders within one batch |
| Same defined obligation group | Splitting invoice lines or requisition forms |
| Policy-defined aggregation window | Detecting or reviewing multiple related items within a period |

Do not automatically sum all transactions in a day if the policy only defines a per-order threshold. Cumulative thresholds and per-order thresholds must be explicitly defined as separate conditions.

### 7.2. Server manages group relationships

Clients must not be allowed to choose a new `approvalGroupId` to reset into a lower threshold. The server must verify or establish the link to the contract, original transaction, or authoritative obligation group.

In the anti-splitting example by purchase order:

~~~text
Value used for group classification
    = accepted related obligations
    + currently reserved obligations
    + incremental amount of the new request
~~~

The specific formula must avoid double-counting an order that transitions from "reserved" to "accepted". When the group total exceeds the threshold, policy must specify which portion requires re-approval or that the remaining portion must be approved by a higher tier before execution.

If earlier installments have already been executed, a new approval cannot retroactively make them "unspent". The next portion of the obligation must be blocked or escalated according to the defined rules.

Data grouping does not always catch deliberate creation of multiple distinct records for the same purpose. Therefore, reconciliation across suppliers, beneficiaries, supporting documents, and repetition signals may be needed to route for manual review. Do not assume a single group key solves collusion or misdeclared business relationships.

### 7.3. Aggregation must be concurrency-safe

Two 60 million requests can both read a group total of 0 and both take the sub-100-million route. Wrapping the total read and new write in a transaction does not automatically prevent this race.

One design approach is to lock a record representing the obligation group, recompute the relevant total, and update the reserved amount before releasing the lock. Other approaches include conditional updates or an appropriate isolation level with retry handling.

In PostgreSQL, Read Committed uses statement-level snapshots and does not automatically eliminate all anomalies when concurrent transactions make decisions together. An orchestration mechanism matching the invariant to be preserved must be chosen. [PostgreSQL Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)

If a new group must be created, initialization races must also be handled; locking a non-existent row does not automatically protect concurrent creations.

## 8. Binding approvals to immutable content

### 8.1. What is the approver approving?

An approval should bind to an explainable snapshot, for example:

~~~text
requestId + requestVersion
tenant and obligated entity
amount, currency, and approvalExposure
beneficiary, receiving account, and funding source
line items, fees, taxes, or pricing basis that affect the amount
obligation group used for aggregation
policyVersion and approval route
FX conversion details if applicable
approval timestamp and evidence expiration
~~~

OWASP recommends making critical transaction data visible to the user, enforcing confirmation on the server, and verifying before the transaction is executed. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)

Do not use an unbound `approved=true` flag. Nor may a valid approval ID be applied to a different request.

### 8.2. Modifying data must invalidate related evidence

Scenario:

~~~text
Version 7: 9 million, beneficiary A -> accepted under automatic policy.
Later: modified to 90 million or beneficiary changed to B.
Bug: keeps the approved status of version 7.
~~~

In this lesson's example, modifying significant data creates a new version and requires re-evaluation. This applies even when decreasing the amount while changing the beneficiary or altering the transaction's meaning.

If the business allows a tolerance margin or certain fields to be edited without re-approval, that list must be explicit and must not increase risk beyond what was consented to.

A hash of a canonical representation can be used to detect snapshot mismatches. A hash does not replace authorization checks, signatures, or data-store integrity protection. If an attacker can modify both the data and the hash, storing the hash alongside the data does not provide tamper-evident proof.

### 8.3. Reference state machine

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingApproval: submit and lock snapshot
    PendingApproval --> Approved: sufficient valid evidence for version
    PendingApproval --> Rejected: rejected
    PendingApproval --> Draft: edit content and increment version
    Approved --> Draft: edit significant content
    Approved --> ExecutionQueued: final check and record execution order
    Approved --> Expired: evidence expired
    ExecutionQueued --> Executed: confirm result
    ExecutionQueued --> ReconciliationRequired: external outcome unclear
~~~

For the automatic route, the server can record policy-decision evidence to reach `Approved`, rather than recording a fake user approval.

Error and cancellation branches are omitted to clarify the main path. Clients must not transition states by sending an arbitrary `status` value; the server provides business commands and enforces transition guards.

## 9. Foreign currency transactions and value changes

### 9.1. Sourced and versioned conversion

If thresholds are denominated in a base currency, store both:

- Original amount and original currency.
- Server-side source and identifier of the FX quote or rate.
- Effective time and validity window.
- Conversion direction, precision, and rounding rules.
- Converted value used for review and policy version.

Do not accept `exchangeRate` from the client as authoritative data. Do not allow clients to pick a more favorable rate source merely to lower the approval tier.

It must be specified whether the rate is locked at submission or re-evaluated prior to execution. If re-evaluation pushes the obligation above the approved authority, the order must be held for additional approval or follow an approved tolerance rule. Do not silently proceed using the old approval flag.

### 9.2. Do not round down to slip under a threshold

If the true converted value exceeds the threshold slightly but is rounded down below the threshold, the approval route may be wrongly downgraded.

Comparison can be done at a policy-selected precision or using conservative rounding for the review value. Do not assume that settlement rounding rules are always suitable for authority evaluation.

Missing valid quotes, mismatched currencies, or unresolvable precision must result in a clear pending/error state. Never substitute a rate of 1 or a value of 0.

## 10. Transactions, cumulative limits, and the final execution gate

### 10.1. Reference approval flow

~~~text
BEGIN
  1. Identify the actor from the authenticated context.
  2. Read and coordinate access to the request, version, and relevant scope.
  3. Check object-level permissions and PendingApproval state.
  4. Read the snapshot, policy route, and approver authority validity.
  5. Check monetary authority, separation of duties, and delegation.
  6. Record one piece of approval evidence for the principal and version.
  7. Recompute the set of valid evidence.
  8. If conditions are met, transition that exact version to Approved.
  9. Record idempotency result and appropriate audit data.
COMMIT
~~~

A constraint such as `UNIQUE(requestId, requestVersion, approverPrincipalId)` helps prevent counting the same principal multiple times. It does not replace checking whether the principals are genuinely independent and authorized.

If the endpoint accepts `expectedVersion`, compare it against the actual version. A mismatched version or changed data must return a conflict error rather than recording an approval against a newer version the user has not seen.

### 10.2. Approved is not a blank check to execute anything

Before recording an execution order, the server must re-verify:

1. The request is in an allowed state and no execution order has been created previously.
2. The current content matches the approved snapshot.
3. Sufficient still-valid evidence exists for the exact route and amount.
4. The locked policy is still permitted to be used under change-management rules.
5. No effective hold, cancellation, or revocation exists prior to this gate.
6. Invariants on balance, remaining refundable amount, obligation group, and budget still hold.
7. Required budget or obligation reservations are safely recorded.

In this example, this step creates an immutable execution order and an outbox record in the same transaction. External workers use the locked content of the order rather than re-reading a mutable body and sending a different amount.

If policy requires authority to remain valid up to the exact moment of dispatch to a partner, the worker must perform a corresponding check. Cancellation boundaries for committed orders must be stated; an internal transaction cannot be assumed to encompass side effects in external payment systems.

### 10.3. Budget and cumulative limit reservations

An example condition:

~~~text
consumed + reserved + newExposure <= cumulativeLimit
~~~

Where `reserved` is the obligation already held for orders not yet confirmed as completed. Counting only `consumed` allows multiple pending orders to exceed the limit later.

Checking and incrementing the reservation must be concurrency-safe. A locked limit record or a conditional update with the exact amount can be used. If multiple scopes must be updated, define lock ordering and conflict handling.

Clearly define currency, scope, time cycle, and evaluation point. Personal limits, tenant budgets, and a contract's total obligation are separate ledgers; do not use a single counter to substitute for all rules.

For refunds, an additional invariant may be:

~~~text
already refunded + currently reserved for new refunds <= total eligible refundable amount of original transaction
~~~

A senior approver's approval does not automatically permit breaking this invariant.

## 11. Idempotency and external side effects

Retrying an approval must not add a second approval vote. Retrying an execution must not create an additional disbursement.

Design should distinguish layers:

| Layer | Protection mechanism |
|---|---|
| Same API call intent | Idempotency key scoped by principal and operation, with payload verification |
| Same approver and version | Unique constraint on approval evidence |
| Same request creating an execution order | Unique constraint or conditional state transition |
| Resending order to payment provider | Stable business identifier and partner idempotency mechanism if available |
| Unknown outcome after timeout | Query, reconcile, or wait for confirmation instead of creating a new intent |

When returning a stored result, still verify the caller's read permission. The same key with a different payload must produce a conflict error per the contract.

An outbox binds the order record to event delivery, but by itself does not guarantee an external side effect happens only once. Workers must handle duplicate events and coordinate with the partner's mechanism.

Do not release a reserved amount solely because a call timed out. The external transaction may already have occurred. Release only upon a confirmed final outcome or an authorized reconciliation workflow.

## 12. API contract and audit evidence

### 12.1. Client submits approval intent

An illustrative request:

~~~json
{
  "requestId": "payment-request-example",
  "expectedVersion": 7,
  "decision": "APPROVE",
  "comment": "Supporting documents verified."
}
~~~

Approver identity comes from the authenticated context. Client-sent fields such as `approverId`, `role`, `approvalLimit`, `requiredApprovalCount`, `approvedAmount`, or `status` must never determine authority.

The UI should display the amount, currency, beneficiary, and critical content of the exact version being approved. Session protection, CSRF protection where applicable for the authentication mechanism, and risk-based step-up authentication remain necessary, but do not replace server-side amount and authorization checks.

### 12.2. Explainable audit trail

Evidence should make it possible to answer:

- Who acted, and whether they acted on behalf of or under delegation from someone else?
- Which request and version were approved?
- What were the original amount, evaluation amount, and currency?
- Which policy, route, and authority profile were used?
- Which set of independent evidence made the request eligible?
- Were there any subsequent edits, rejections, revocations, or overrides?
- Which execution order was created and how was its outcome confirmed?

Protect read and write access to audit records. Do not write secret tokens or full sensitive account details into uncontrolled logs.

Do not expose an "override all thresholds" endpoint based solely on a broad admin role. If exceptions exist, they require an explicit scope, accountable owner, reason, evidence, and validity limits.

## 13. Testing logic attack scenarios

The table below lists scenarios to verify when implementing a system; it is not test results from a specific system.

| Scenario | Required invariant/outcome |
|---|---|
| Amount exactly at threshold and one unit above threshold | Route matches the published intervals |
| Negative value, zero, huge number, disallowed decimals | Does not slip into a lower route or cause overflow |
| Change VND to another currency while keeping the same digits | Not compared against the wrong currency's policy |
| Omit fees or add arbitrary negative lines | Does not unlawfully reduce exposure |
| Client modifies `approvalRequired`, `role`, or `status` | Does not alter authoritative decision |
| User has the right role but wrong tenant/branch | Cannot approve outside scope |
| `MANAGER` with 80M ceiling approves a 90M order | Blocked even though the route requires only one `MANAGER` |
| Two people each have ceilings lower than the full order | Authority is not summed outside policy |
| Maker uses a secondary account or delegated account | Not counted as an independent approver |
| Amount or beneficiary edited after approval | Stale evidence does not apply to the new version |
| Approving an old version after the request incremented version | Conflict error; does not approve the wrong version |
| Splitting one obligation into multiple sub-threshold items | Aggregated or routed for review per group policy |
| Two concurrent items push group total over threshold | Not both admitted under the stale total decision |
| Stale FX rate or expired quote | Cannot downgrade approval tier with invalid data |
| Authority revoked or hold placed before execution gate | Old evidence cannot bypass an effective decision |
| Retrying approval with the same intent | Does not increase approver count |
| Retrying payout order or receiving duplicate events | Does not create duplicate side effects |
| Payment provider timeout | Does not release funds or create a new order while outcome is unclear |
| Missing policy or invalid threshold configuration | Does not fall back to "no approval required" |
| Admin, batch, import, or worker paths | No execution path bypasses common invariants |

Concurrency tests must inspect committed records, reserved funds, approval evidence, and side effects. Seeing one rejected HTTP response alone does not prove the system did not create additional obligations.

## 14. Core invariants

An effective amount approval threshold design must preserve:

- Evaluation amount is computed from verified data, with explicit currency and unit.
- Every valid amount enters exactly one policy route.
- Approvers have object-level permission, sufficient monetary authority, and satisfy separation of duties.
- Approvals are bound to specific content and version.
- Splitting, concurrent submission, or channel switching does not bypass defined aggregation rules.
- Execution verifies evidence and invariants before creating impacts that cannot easily be undone.
- Retries neither increase approval counts nor create extra transactions.

Monetary thresholds are a way to tier decisions. Safety comes from maintaining the full link among amount, policy, approver, target object, and the content actually executed.

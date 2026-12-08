# Security versus functional correctness

A system can calculate order totals accurately, persist orders cleanly, and return the right HTTP status codes for its designed flows, yet still allow a user to buy items at a self-modified price, self-approve their own requests, or receive a refund twice. Individual functions may run correctly against the specification the team wrote; that specification may still omit business-protection conditions.

In the **Business Logic Foundations** chapter, this lesson distinguishes **functional correctness** from **security**—specifically business logic security. The goal is to know how to state what must always be true, specify who may perform which action on which object, and verify those conditions when a user actively alters data, reorders steps, retries, or sends concurrent requests.

The focus is on protecting rules around pricing, approval, object-level permissions, and financial impact. Techniques like state machines, transactions, and idempotency are placed in their proper role: they help uphold concrete rules, whereas merely using them does not by itself prove the system is secure.

## 1. What does functional correctness actually mean?

A program is functionally correct when its behavior matches its specification under the conditions that the specification defines. A specification may cover return values, data changes, errors, validity windows, and behavior under concurrent requests.

For example, for order creation, a specification might state:

- Each line item's quantity must be a positive integer.
- The total equals the sum of line subtotals after applying the agreed discount and rounding policy.
- If saving the order fails, no orphaned line items may remain.
- The user must see the order ID of the newly created order.

Good functional testing can include boundary cases, invalid input, system errors, and concurrency. Therefore, functional testing should not be equated with only checking the happy path.

However, the quality of a "correct" conclusion depends on the scope of the specification. If the specification only states "persist the submitted total," then accurately saving `total=1000` satisfies that sentence, even if the order should cost 1,000,000 VND. The flaw here lies in identifying who has authority to determine prices and in enforcing business rules.

Once a specification explicitly states "only authorized users may approve," letting an unauthorized user approve is both a functional bug against the specification and a security flaw. The two concepts overlap significantly.

> A useful distinction lies in perspective and coverage: does the system meet the described requirements, and do those requirements retain their intended meaning when an actor actively seeks to abuse them?

## 2. What additional questions does business security ask?

Business security examines the system's ability to protect assets and rules against behaviors the implementers did not intend, even when those behaviors use valid APIs and well-formed data.

Assets here are not limited to confidential data. They can also be money, quotas, inventory, promotion eligibility, approved prices, processing state, and the trustworthiness of approval decisions.

| Aspect | Functional correctness view | Business security view |
| --- | --- | --- |
| Specification | Do outcomes and states match the contract? | Does the contract protect assets under active abuse? |
| Subject | Which user executes the function? | Which authenticated principal has permission on this exact object? |
| Data | Are types, value ranges, and formulas right? | Who has authority to decide values, and can data change after checks? |
| Sequence | Do workflow steps work properly? | Can later steps be called directly, earlier steps revisited, or old results reused? |
| Repetition | Does resending return the expected response? | Does resending generate extra money, benefits, or unauthorized state changes? |
| Concurrency | Are parallel operations consistent? | Can the gap between check and update be exploited to exceed limits? |
| Observable outcome | Are responses and output data accurate? | Do unauthorized effects occur even if the response errors or is lost? |

Not every functional bug is a security vulnerability. A misdisplayed label might only be a UI defect; if that label misleads an approver about the amount being approved, the impact can differ. Assessment should be based on exploitability, preconditions, and affected rules or assets.

Conversely, a security flaw does not necessarily require exotic syntax or complex payloads. Swapping `orderId` for someone else's order ID, calling an endpoint earlier than expected, or sending two valid requests concurrently can be enough to expose a logic flaw.

## 3. Running example: an order requiring approval before payment

Suppose an enterprise sales platform has the following workflow:

1. A buyer creates an order within their organization.
2. The server calculates the total from system-managed price data and policies.
3. The buyer submits the order for approval.
4. A user with approval permission in the same organization approves the specific content of the order.
5. A user with payment permission proceeds to pay the approved order.

In this example, the organization enforces a policy that the order creator may not self-approve their own order. This is a scenario-specific policy, not a mandatory rule for all systems.

A normal flow can be completely accurate:

```text
Buyer creates order for 1,000,000 VND
→ appropriate approver approves
→ appropriate payer pays 1,000,000 VND
→ order is recorded as paid
```

Yet we must also examine the following action sequences:

```text
Sequence A: Create order → call payment API directly before approval.
Sequence B: Submit order → use creator's account to self-approve.
Sequence C: Get approved → change product or quantity → reuse old approval.
Sequence D: Payment succeeds → response lost → resend the same operation.
Sequence E: Two requests both see unpaid order → both trigger payment capture.
Sequence F: User from organization A → uses order ID from organization B to call API.
```

Every request in those sequences can be valid JSON, use the right HTTP method, and come from a logged-in account. What needs protection lies in the relationships among user, object, content, state, and operation history.

## 4. Write business invariants before choosing defensive controls

A **business invariant** is a business condition that must hold at defined observation times or boundaries. For update operations, the boundary is usually transaction commit; for systems with asynchronous processing, you must explicitly specify which intermediate states are allowed to exist and for how long.

A statement like "must not pay wrongly" is too broad to implement or test. Break it into concrete conditions.

| Code | Invariant in example | Violation symptom |
| --- | --- | --- |
| I1 | Price and total used for approval and capture must be determined by the server per order policy | Client sends a lower price and the system uses it directly to charge |
| I2 | Each operation must be authorized for the specific order and organization involved | User has a matching role but acts on an out-of-scope order |
| I3 | Approver must be authorized and must not be the order creator under the chosen policy | Creator self-approves via API even though UI hides the button |
| I4 | Approval is bound to the exact content version of the order | Quantity changed after approval yet paid under the old approval |
| I5 | Only permitted state transitions may be committed | Draft order jumps directly to paid |
| I6 | In a model with one full-payment obligation per order, that obligation is recorded paid successfully at most once | Resending or changing request keys generates two charges for the same obligation |
| I7 | Quotas and aggregate limits hold even when multiple operations run concurrently | Two requests each pass individual checks and together exceed the limit |

I6 deliberately states the model. If the system supports installments, partial payments, or multiple payment attempts, you must distinguish the payment obligation, attempt, and actual capture. You cannot mechanically enforce "at most one payment record per order."

### 4.1. Valid states are not enough; transitions must also be valid

Suppose the database only allows status values from the set:

```text
DRAFT, PENDING_APPROVAL, APPROVED, PAYMENT_PENDING, PAID
```

That constraint prevents values like `UNKNOWN`, yet could still allow transitioning directly from `DRAFT` to `PAID`. Each value has the right type and belongs to the list; the sequence of actions is still wrong.

A valid transition can be expressed as:

```text
Transition allowed
= valid source state
  + valid action
  + authorized subject and object scope
  + matching data version
  + remaining business conditions satisfied.
```

This is a conjunction of conditions that must all hold, not a scoring formula that lets one condition substitute for another.

### 4.2. Some properties are only visible across multiple requests

"Non-negative total" can be checked on one record. "Do not refund more than captured" requires examining multiple transactions. "Approved before payment" requires linking approval time, approved content, and the payment attempt.

Therefore, checking each request in isolation is often insufficient for business security. The unit of analysis may be an entire sequence of operations, or even multiple sequences running concurrently.

## 5. State machines: protecting the meaning of the workflow

For the example under consideration, part of the state machine can be depicted as:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit current content
    PENDING_APPROVAL --> APPROVED: Authorized user approves matching version
    PENDING_APPROVAL --> DRAFT: Edit content or withdraw request
    APPROVED --> DRAFT: Edit content and invalidate approval
    APPROVED --> PAYMENT_PENDING: Initiate valid payment
    PAYMENT_PENDING --> PAID: Confirm valid capture
```

The diagram only illustrates the portion of the workflow needed for this lesson. Rejection, cancellation, expiration, and payment reconciliation branches are not modeled here; during implementation, define them according to real business needs.

Each arrow needs a server-side **guard**. For example:

| Action | Some required guards |
| --- | --- |
| Submit for approval | Actor permitted to edit order; order is in `DRAFT`; content and pricing are valid |
| Approve | Order is pending approval; approver is within permitted scope; no self-approval; amount within limit; version matches |
| Initiate payment | Subject has permission; order is approved; current content matches approved version; obligation not already paid or being duplicated |
| Record paid | Confirmation comes from trusted source; transaction matches right order, amount, and currency; processing does not apply effect twice |

Hiding the payment button only helps the UI guide users. Users can call the API directly, use an older app version, or replay saved requests. Checks with protective value must sit on the server-side execution path.

Clients should also not be allowed to freely update the `status` field through a generic object-update endpoint. Meaningful commands like `submitForApproval`, `approve`, and `startPayment` clarify the action and required checks. Separate endpoint names do not guarantee security on their own; conditions must still be enforced.

## 6. Object-level permissions: login and roles are not enough

Authentication answers who the subject is. Role checks answer which general permission group the subject holds. Object-level permission must still answer whether the subject may perform this action on **this specific order**, in **this current context**.

An authorization condition can depend simultaneously on:

```text
authorize(subject, action, object, context)
```

In the approval example:

- The subject has permission to approve orders in the organization under consideration.
- The order belongs to the organization or department the subject oversees.
- The subject is not the order creator under the separation-of-duties policy.
- The amount does not exceed the subject's approval limit.
- The order's state and content remain eligible for approval.

An account with the `APPROVER` role is not sufficient grounds to approve every order. Similarly, unpredictable UUIDs make ID guessing harder but do not replace permission checks.

### 6.1. Do not take authoritative identity from the request body

If a request contains `approvedBy`, `tenantId`, or `ownerId`, the server must treat those as client-supplied data. Those fields do not prove the caller's identity or permissions.

The approver's identity should come from the server-verified authentication context. If the application lets users choose an active organization, that selection must still be checked against the scope the account is allowed to access.

### 6.2. Permission checks must cover every write path

A thoroughly checked approval endpoint is insufficient if a bulk update API, admin tool, or background task can modify the same data while bypassing business rules.

Internal tasks may use a service principal instead of an end user, yet they still need clear permission scopes and rules. An "internal" label does not automatically make input data or state changes valid.

## 7. Valid values differ from values from a trusted source

Suppose an order-creation request has the payload:

```json
{
  "productId": "SKU-001",
  "quantity": 1,
  "unitPrice": 1000,
  "total": 1000
}
```

Both `unitPrice` and `total` are positive numbers. The formula `quantity × unitPrice = total` also holds. Yet if the applicable selling price is 1,000,000 VND, the request still violates the rule on pricing authority.

Three layers of checks must be distinguished:

1. **Format:** quantity is an integer, product code has a valid structure.
2. **Business relationships:** product is sold in this scope, quantity meets limits, coupon is eligible.
3. **Data authority:** price, discount rate, and chargeable amount must come from data or decisions the server trusts per policy.

Depending on business rules, the system may recalculate prices at submission or lock prices to a time-limited quote. There is no universal rule that the latest price is always used. What must be clear is which price version is effective, who has authority to decide prices, and what happens when prices change.

| Data | Client may propose | Decision that must occur on the server |
| --- | --- | --- |
| Product, quantity | Yes | Product availability, quantity limits, and purchase scope |
| Coupon code | Yes | Eligibility conditions, expiration, usage count, and discount amount |
| Unit price, total | May send for display or mismatch detection | Select effective price and determine authoritative amount |
| Approver | May suggest in workflows that allow it | Determine actual actor and verify permissions |
| Payment status | May send query or action request | Verify using authoritative records and trusted payment source |
| Expected content version | Yes | Compare with current version; client value does not grant authority |

For money, computing with `BigDecimal` in Java and explicit rounding and currency rules avoids precision errors. However, using exact numeric types still does not prevent reading from the wrong price source or letting the wrong party alter prices.

## 8. Valid checks can still fail when data changes

A common implementation pattern is:

```text
Read order and confirm it is pending approval
→ verify caller is authorized to approve
→ update to approved.
```

A problem arises if content is modified between the check and the update:

```text
T1: Approver reads content version 7, total 1,000,000 VND.
T2: Buyer edits quantity, creating content version 8, total 5,000,000 VND.
T1: Approve command does not check version, writes APPROVED status for current version.
```

The approver only reviewed version 7, yet the system may treat version 8 as approved. This is a discrepancy between time of check and time of use, commonly called **TOCTOU**.

There are two distinct issues to handle:

- **Bind decision to content:** the approval command carries the expected version, and approval must link to the corresponding content version.
- **Protect read-check-write operations:** concurrent modifications must not invalidate the conditions just checked.

### 8.1. Java service illustration with transactions and record locking

Below is service-level illustrative code. `Actor` comes from server-side authentication context; the repository must actually execute a locking query inside the transaction; business errors must roll back the transaction per application configuration.

```java
@Transactional
public ApprovalResult approve(
        Actor actor,
        UUID orderId,
        long expectedContentRevision) {

    Order order = orders.findForUpdate(actor.tenantId(), orderId)
            .orElseThrow(OrderNotVisibleException::new);

    policy.requireCanApprove(actor, order);

    if (order.status() != OrderStatus.PENDING_APPROVAL) {
        throw new InvalidOrderTransitionException();
    }
    if (actor.userId().equals(order.createdBy())) {
        throw new SelfApprovalDeniedException();
    }
    if (order.contentRevision() != expectedContentRevision) {
        throw new OrderContentChangedException();
    }

    policy.requireWithinApprovalLimit(actor, order.total());

    order.approveCurrentContent(actor.userId(), clock.instant());
    orders.save(order);
    return ApprovalResult.from(order);
}
```

`approveCurrentContent` must record the approved content version, including the revision and the data determining the meaning of approval. It can reference an immutable revision or store an appropriate snapshot; merely setting `approved=true` usually does not express enough.

Distinguish **content revision** from **technical row version**. Recording approval metadata may increment the row version without necessarily changing the content the approver reviewed. The data model must capture that relationship.

Row locking is only effective when all paths modifying the same order adhere to a compatible coordination mechanism. Any content change must simultaneously increment the revision and either invalidate old approvals or be rejected per policy. Locking an order table also does not automatically protect a shared quota stored in a different table.

If permission or limit conditions can be updated concurrently and the business requires immediate effect, you must also protect the data governing those conditions with appropriate locking, versioning, or protocols.

### 8.2. Transactions do not automatically provide every guarantee

Transactions group data changes into a commit or rollback unit. Preventing limit overruns, duplicate writes, or stale-data updates also depends on isolation levels, lock scope, update conditions, and database constraints.

Common options include:

- Lock relevant records before checking and updating within the same transaction.
- Optimistic locking with versions and explicit conflict handling.
- Conditional updates directly in the write statement while checking affected row counts.
- Unique constraints to block creating two records for the same defined business event.

No single option fits every invariant. For instance, locking individual orders does not stop two different orders from exhausting a shared organizational quota if neither coordinates on the shared quota data.

A local database transaction also cannot roll back funds already captured by an external payment provider. For external side effects, you need intermediate state models, duplicate-processing prevention, unknown-outcome handling, and corresponding reconciliation.

## 9. Idempotency: resending must not multiply side effects

An operation is idempotent when repeating the same operation under the contract produces no additional business effects beyond the existing one. In APIs with `Idempotency-Key`, you must clearly define which operation instance the key identifies and its scope of validity.

Common scenario:

```text
Client sends payment request.
Server processes successfully but response is lost.
Client does not know outcome so resends.
```

This retry behavior can be completely normal. An abuser can also deliberately exploit the same mechanism. A secure design must handle both.

A clear idempotency contract must address:

- **Key scope:** key bound to the organization or authenticated subject and appropriate operation type.
- **Content binding:** same key with a different order, amount, or meaningful parameter must be detected; do not blindly treat it as the same operation.
- **Concurrency handling:** two requests with the same key must not both execute the initial effect; an atomic claim mechanism or equivalent constraint is required.
- **Result:** duplicate requests are linked to the established result or in-progress status per contract.
- **Expiration:** expiration of an idempotency record must not re-enable executing an already-completed business obligation.
- **Access control:** a key does not become a secret replacing authentication; returning stored results must still follow current access policy.

Key-based idempotency only prevents duplicate processing for **the same key within the defined scope**. If an abuser sends the same payment obligation with different keys, business invariants and storage constraints must still prevent duplicate charges.

Similarly, disabling a button after click, rate limiting, or using an HTTP method considered idempotent is insufficient to ensure financial operations are implemented safely. Two requests can still run concurrently, originate from two devices, or follow two different execution paths.

With external payment providers, link your system's operation identifier to the provider's identifier and deduplication mechanism if supported. On timeout, the state may be "unknown outcome"; do not assume no charge occurred and create an independent new charge.

## 10. Turning functional requirements into testable contracts

The sentence "an approver can approve an order" omits many important conditions. It can be rewritten as the contract for the `approve` command as follows.

**Authoritative inputs:** server-verified authenticated identity and organization scope. Client-supplied `orderId` and expected content version are only parameters for lookup and comparison.

**Preconditions:** order exists within visible scope; subject is permitted to approve that order; no violation of self-approval policy; order is pending approval; amount within limit; content version still matches.

**Postconditions on success:** exact content version is marked approved; subject and timestamp are stored; state transitions validly; related invariants hold at commit.

**On failure:** no valid approval or partial business side effects are created. Logging the attempt may still occur under separate policy. Response must stay consistent with resource-disclosure policy and avoid leaking out-of-scope objects.

**On retry or conflict:** the contract must specify whether to return the stored result, reject as already processed, or report conflict. Regardless of response choice, never create a new decision with a different meaning or approve unintended content.

Preconditions should not be framed as assumptions about client honesty. If an API can be reached by an unauthorized caller, "caller is authorized" must be verified by the system at the appropriate trust boundary.

## 11. Adversarial testing: checking post-request side effects too

Start from each invariant and vary one dimension of the scenario at a time: subject, object, data, order, call count, or concurrency level. This generates test cases from specific rules rather than just collecting unusual payloads.

| Test category | Operation | Observable outcome required |
| --- | --- | --- |
| Permitted function | Right user approves right pending order | Succeeds; exact content version approved |
| Missing authentication | Call approve without valid auth context | No approval decision created |
| Wrong role | Buyer without permission calls approve | Rejected; state and approval record unchanged |
| Wrong object | User with approver role uses out-of-scope order ID | Cannot read or update unauthorized data |
| Self-approval | Creator who also has approver role self-approves | Rejected per example policy |
| Price tampering | Send positive total lower than authoritative price | Server rejects or computes from trusted source; fake price never charged |
| Step skipping | Call pay while order is draft or pending approval | No unauthorized payment effect initiated |
| Stale approval | Send approve command for old revision | Conflict or equivalent result; newer content not approved unintentionally |
| Edit after approval | Change product or quantity then pay | Old approval invalidated or edit blocked per policy |
| Duplicate with same key | Resend same request with idempotency key | Single business effect; consistent response per contract |
| Misused key reuse | Same key with changed meaningful parameter | Difference detected; different operation not silently executed |
| Duplicate with different keys | Send multiple requests for same completed obligation | No second charge created for that obligation |
| Concurrency | Two requests contend for same state or limit | Total impact stays within invariant; conflict handled |
| Unknown outcome | Provider processed request but system timed out | Query or reconciliation path exists; no unauthorized new effect created |

### 11.1. HTTP status code is only part of the outcome

A test asserting only `403` or `409` can miss side effects that occurred before returning the error. Depending on the scenario, also verify:

- Final order state and content version.
- Approval record and the content it references.
- Count and total value of captures or refunds.
- Updates to quotas or shared resources.
- Calls to external systems and corresponding operation identifiers.

For instance, a payment endpoint returns an error because writing the response failed, after having already called capture twice. An unsuccessful response does not equate to zero harm.

Specific error codes depend on the API contract and resource-disclosure policy. Some systems return `404` to avoid disclosing out-of-scope orders; others use `403` when disclosing existence is acceptable. Invariants must be verified independently of that status-code choice.

### 11.2. Concurrency tests must create real contention

Calling the same operation twice in sequence only proves sequential behavior. To test race conditions, coordinate two threads so both have a chance to contend on the same condition before either completes its update.

A test scenario might look like:

```text
Setup: an incomplete payment obligation.
Start two requests at nearly the same time using test synchronization.
Wait for both to finish and wait for related tasks per system model.
Assert: successful payment effect count = 1.
Assert: total recorded amount equals the payment obligation.
Assert: states and conflict responses match the contract.
```

Tests for locking, isolation, and unique constraints should run at integration level against the corresponding database. Mock repositories generally cannot reproduce those concurrency guarantees or failures. If there is an external provider, use a simulator or test environment where side-effect counts can be observed.

### 11.3. No single testing layer is sufficient

Unit tests suit formulas, pure authorization rules, and state-transition conditions. Integration tests must verify transactions and storage constraints. API-boundary tests catch discrepancies in identity extraction, input field mapping, and service invocation. Flows with external effects need additional testing for retries, timeouts, and duplicate confirmations.

These layers provide evidence for different properties. A green test suite only proves the tested scenarios under the constructed conditions; it does not prove every possible action sequence is safe.

## 12. Reasoning patterns that often lead to false conclusions

| Reasoning | What is missing |
| --- | --- |
| "The API passes the demo flow so business logic is secure" | Different subjects, different objects, reordering, retries, and concurrency not tested |
| "Having a JWT means the caller is allowed to act" | A valid token does not establish permission on every object and state |
| "Prices are positive and math is right so prices can't be tampered with" | Authority to decide prices not verified |
| "The UI doesn't show the approve button" | The API can still be called directly |
| "`@Transactional` is present so race conditions are impossible" | Lock scope, isolation level, and invariant protection not specified |
| "We have an idempotency key so duplicate charges can't happen" | Different keys, different payloads, expired keys, and external effects not addressed |
| "It returned an error so nothing changed" | Effects may already have committed or occurred outside the local transaction |
| "We have audit logs so abuse is prevented" | Logs aid investigation and detection; alone they do not block violations |
| "We have rate limiting so logic cannot be exploited" | One or two requests can be enough to violate an invariant |
| "Internal features don't need rule checks" | Internal tasks can still receive bad data or act out of scope |

Tools scanning for common technical bugs remain valuable, yet they typically cannot infer custom policies such as "creator cannot self-approve" or "approval is valid only for this revision." Those must be modeled from the business domain and translated into enforcement conditions, evidence records, and targeted tests.

## 13. How to apply this when designing or reviewing a feature

For a sensitive feature, follow this sequence:

1. **Identify assets and harm:** which money, benefits, inventory, access, or decision integrity could be affected?
2. **Write scoped invariants:** what must hold true, for which objects, and at which time boundaries?
3. **Identify authoritative sources:** where do identity, price, state, revision, and limits come from?
4. **Model permitted actions:** who may transition which state, on which object, under what conditions?
5. **Explore context variations:** vary caller, object ID, content, order, call count, and concurrency timing.
6. **Select enforcement mechanisms:** object-level permissions, state machines, transactions, conditional updates, data constraints, and idempotency matched to the invariant.
7. **Define verification evidence:** beyond responses, which records, totals, states, or external effects prove the rule holds?

A useful output of this process is an enforceable, testable contract. For example: "Only an authorized subject in the same organization, different from the creator, and within limit may approve a matching content revision; the decision is recorded atomically and becomes invalid if content changes."

**Functional correctness** evaluates conformity to a specification. **Business security** requires that both the specification and implementation protect assets against abuse, even via sequences of valid requests. Once those protective requirements are fully articulated, they become part of the correctness the system must uphold.

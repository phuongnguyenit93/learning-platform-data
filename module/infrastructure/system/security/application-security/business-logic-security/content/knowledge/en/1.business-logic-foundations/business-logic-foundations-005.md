# Abuse of valid features

## 1. Why can a properly functioning feature still be abused?

Within the **Business Logic Foundations** chapter of the **Business Logic Security** module, we must distinguish two questions: "Is this request technically valid?" and "Is the system allowed to produce this business outcome?" A request can pass authentication, input validation, and basic permission checks, yet still contribute to an outcome the business does not accept.

**Abuse of valid features** is using a legitimate feature, with data or operations accepted by the system, to obtain benefits contrary to business rules, intent, or limits. An actor can repeat an operation, combine multiple features, use multiple accounts, or choose advantageous timing. There does not need to be SQL injection, malware, or malformed data.

For example, a store allows applying discount codes, paying, and returning items partially. All three features are necessary. If the refund service refunds the item's list price rather than the portion allocated to that item after the discount, a buyer can keep items for a net payment lower than policy allows. Each API returns success, yet the overall workflow violates financial rules.

After this lesson, you should be able to:

- Identify abuse of a valid feature across object, operation sequence, quantity, timing, and economic impact.
- Translate descriptions such as "prevent refund fraud" into server-verifiable conditions.
- Distinguish object-level permissions, state machines, transactions, and idempotency within one defense plan.
- Design tests proving that multiple valid operations cannot produce a prohibited business state.

## 2. Valid at which layer?

An API cannot be deemed secure solely from HTTP 200 status codes or the fact that the caller is logged in.

| Check layer | Question to answer | What can still be missed |
| --- | --- | --- |
| Syntax | Is JSON well-structured and amount properly formatted? | Amount is well-formatted yet violates refund policy |
| Authentication | Who is the caller? | Real accounts can still abuse a referral program |
| Function-level permission | Does the caller have a role to create refund requests? | Support staff may have intake permission without self-approval permission |
| Object-level permission | May the caller act on this specific order, tenant, and payment? | The order owner can still submit multiple requests exceeding refundable total |
| Business rules | Does the combined outcome comply with financial limits, counts, deadlines, and workflow? | Rule holds in one request but breaks under concurrent requests |
| Consistent execution | Do conditions hold under retries, parallel execution, and external service calls? | Two workers both execute one approved effect |

These layers complement each other. Object-level permission checks are mandatory, yet legitimate owners must still obey limits and state rules. Similarly, a database transaction does not inherently understand "do not refund more than the remaining refundable amount." Developers must express and enforce that rule.

Not every loss-causing behavior should automatically be equated with a confirmed vulnerability. If policy allows unlimited rewards per person, clarify the policy first. If policy specifies once per person while the system allows multiple claims, that is a gap between rule and enforcement. Risk controls can also be added for behavior not yet explicitly prohibited, with transparent criteria and handling workflows.

## 3. Looking by feature, operation sequence, and impact

A useful analysis begins with the question: **Which available permissions can a user combine to produce an out-of-bounds outcome?**

| Valid feature | How it can be abused | Rule to define |
| --- | --- | --- |
| New-customer discount | Create multiple accounts to reuse the promotion | Which entity defines a "new customer" and how ambiguity is handled? |
| Partial refund | Submit multiple separate requests, each smaller than order value | Sum of refunded and pending-reserved amounts must not exceed refund budget |
| Checkout inventory hold | Repeatedly extend or recreate holds to lock up stock | Expiration, total quantity, and hold budget per subject |
| Report export | Launch many large exports using an authorized account | Data scope and resource budget suited to usage rights |
| Friend referral | Self-refer across related accounts then withdraw rewards | Referee eligibility criteria and when rewards vest/settle |
| Request and approval | Requester uses another role to self-approve own filing | Separation of requester and approver if workflow requires it |
| Cancellation or return | Claim rewards from a transaction then reverse the original transaction | Rewards settle only or are clawed back per original transaction state |

Not every row requires an absolute ban. One customer may legitimately buy in bulk; one company may have many employees sharing an IP address. The goal is defining exact entitlements, costs, scope, and conditions, then picking matching controls.

### 3.1. Abuse does not always require skipping steps

There are at least three distinct patterns:

1. **Skipping or reordering steps:** settling before approval, shipping before payment confirmation.
2. **Following all steps yet combining benefits improperly:** buy, claim reward, return item, keep reward despite policy requiring clawback.
3. **Repeating or scaling up:** each export task is permitted individually, yet aggregate load exhausts shared resources.

State machines are especially effective for the first pattern. The second requires cross-entity relationships and benefit ledgers. The third requires budgets, quotas, and resource controls. A correct state diagram per order is not enough to stop one person from creating too many inventory-hold orders.

### 3.2. Dimensions to vary during analysis

- **Subject:** single account, multiple accounts, staff and customers, different tenants.
- **Object:** single line item, multiple line items, same payment, multiple orders under one promotion.
- **Timing:** before or after payment, before settlement, near expiration, before return processing finishes.
- **Frequency and concurrency:** retries, sequential calls, concurrent requests, multiple workers reprocessing.
- **Value:** money, stock quantity, reward points, compute minutes, exported data volume.

These dimensions uncover missing rules without needing to start from a list of technical attack payloads.

## 4. Running example: returning items after using a discount code

Consider the following illustrative policy:

- An order has two items: A priced at 200,000 VND and B priced at 800,000 VND.
- A discount code deducts 200,000 VND from the whole order, allocated proportionally across eligible items.
- The customer actually paid 800,000 VND; taxes and shipping fees are omitted in this example.
- When returning an item, the customer is refunded the paid portion allocated to that item, minus any prior refunds.
- The example policy does not recalculate promo threshold eligibility upon partial returns. If a real product requires revoking a promo when the threshold is no longer met, that must be an explicitly specified additional rule.

| Line item | List price | Allocated discount | Paid amount |
| --- | ---: | ---: | ---: |
| A | 200,000 | 40,000 | 160,000 |
| B | 800,000 | 160,000 | 640,000 |
| Total | 1,000,000 | 200,000 | 800,000 |

If the customer returns B and the system refunds 800,000 VND based on list price, the customer recovers their entire payment while keeping A. Under the stated policy, the refundable amount for B is only 640,000 VND.

The flaw lies in the relationship among price, discount, payment, and refund. Hiding a price-edit button in the UI does not fix this bug. Rejecting negative numbers does not fix it either because 800,000 is a valid positive number.

### 4.1. Quantities the server must determine

The server must store or deterministically reconstruct:

- Price locked at order placement, quantity, and currency unit.
- Discount allocated per line item and the applied policy version.
- Captured amount per payment and amounts already refunded.
- Eligible returnable quantity, return-in-progress quantity, and already-returned quantity.
- Return approval decision and the authority of the person making it.

Do not recalculate old transaction prices using the current catalog price list. Never treat client-supplied `unitPrice`, `discount`, or `refundableAmount` fields as authoritative. Customers can submit the line items and quantities they want to return; the server determines the corresponding entitlement. If an API lets support staff enter a custom amount, that amount must still be checked against server-side permissions and limits.

When a line has multiple units, discount rounding must be consistent with the currency unit. The sum of allocated shares must match the locked total. Do not use independent rounding divisions that cause the sum of small partial refunds to exceed the original paid amount.

## 5. Turning business intent into invariants

A **business invariant** is a condition that must hold in every accepted business state. The phrase "prevent refund fraud" is too vague to code or test.

For each payment and in the same currency, let:

- `C`: captured amount available as refund budget.
- `S`: refund amount confirmed as succeeded.
- `P`: amount currently reserved for pending refund requests without a final outcome.
- `R`: amount to reserve for the new refund request.

The condition to accept a new request is:

~~~text
R > 0
S >= 0
P >= 0
S + P + R <= C
~~~

This is only the upper bound at the payment level. A request must also satisfy line-item budget, eligible returnable quantity, and locked policy. Remaining payment-level budget does not authorize extra refunds for a line item that has already been fully refunded.

| Scope | Illustrative invariant | Enforcement timing |
| --- | --- | --- |
| Object | Order, line item, return case, and payment belong to the same tenant and valid transaction | On load and before mutating data |
| Quantity | Returned + pending-return + new quantity does not exceed eligible purchased quantity | When accepting return request |
| Value | Refunded + reserved + new request does not exceed corresponding budget | When reserving refund budget |
| State | Only approved return cases may trigger refund execution | On state transition and creating refund command |
| Separation of duties | Requester does not self-approve if policy specifies | During approval operation |
| Uniqueness | A specific refund decision creates at most one financial command | In database and when calling provider |

Each invariant should have a business owner, data source, and enforcement point. Critical constraints must be checked where authoritative data is written, rather than living solely in controllers or UIs.

## 6. Four defense mechanisms and their limits

### 6.1. Object-level permissions and cross-object relationships

Do not verify only that the caller owns `orderId`. Verify that `lineItemId` belongs to that order, `returnCaseId` belongs to that line item, and `paymentId` is the associated payment. Otherwise, someone can mix individually valid identifiers into an unauthorized combination.

Tenant and caller identity must come from a trusted authentication context. Never treat `tenantId` or `userId` in JSON as proof of ownership. For support staff, permissions may also be restricted by branch, monetary limit, case type, and approval state.

When executing a retry, still check permission to access the outcome. An idempotency key must never become a way to read another user's response.

### 6.2. State machines and transition guards

An illustrative flow for a refund case:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Approved with proper permission and eligibility
    REQUESTED --> REJECTED: Reject
    APPROVED --> REFUND_PENDING: Reserve budget and record refund command
    REFUND_PENDING --> REFUNDED: Provider confirms success
    REFUND_PENDING --> REFUND_FAILED: Provider confirms final failure
    REFUND_FAILED --> APPROVED: Release reservation and approve retry per policy
~~~

Every arrow needs concrete conditions. Never let clients send an arbitrary target state and assign it directly to the record. "Approve" and "execute refund" actions must check permissions, source state, budget, and related conditions.

A timeout calling the provider does not prove the refund transaction failed. When the outcome is unknown, keep the pending-verification state and maintain the budget reservation. Releasing budget immediately and creating another command could allow both commands to succeed.

### 6.3. Transactions and contention control

Suppose remaining budget is 640,000 VND. Two concurrent requests, each for 400,000 VND, can both read sufficient funds if check and reservation are separated. Ultimately the system accepts a total of 800,000 VND.

Putting code inside a transaction is not enough if transactions still read the same stale balance without a mechanism to detect or prevent contention. Depending on the DBMS and design, use row locks, conditional updates, optimistic locking with versions, or an appropriate isolation level paired with retry handling.

The following example illustrates a **conditional update in PostgreSQL**, using integers in the smallest unit of the currency being processed:

~~~sql
UPDATE refund_budget
SET pending_minor = pending_minor + :amount_minor
WHERE tenant_id = :tenant_id
  AND payment_id = :payment_id
  AND currency = :currency
  AND :amount_minor > 0
  AND :amount_minor <= captured_minor - refunded_minor - pending_minor;
~~~

Proceed only when updated rows equal 1. A value of 0 may mean insufficient budget or no matching record; the application layer handles it without disclosing unauthorized data. Placeholders here represent bound parameters, not SQL string concatenation.

The budget table needs a unique key by tenant, payment, and currency, along with proper value-range constraints. Reserving budget, reserving line-item entitlements, writing the refund record, and creating the command must all succeed or roll back together in the local transaction. Other flows modifying the same budget must follow the same consistency mechanism.

If using locks, enforce a consistent lock ordering whenever one request touches multiple line items and payments. Deadlocks or version conflicts can happen; bounded retries must preserve operation meaning and avoid adding financial effects.

### 6.4. Idempotency and business uniqueness

**Idempotency** ensures that an operation submitted multiple times still produces only one intended business effect. For example, a browser times out and resends the same refund request with the same key, so the server returns the same already-created request ID.

Key design must specify:

- Key scope includes tenant, authenticated subject, and operation type.
- Key is bound to a fingerprint of normalized business content, such as return case, quantity, and currency.
- Same key, same content: return stored result or report operation in progress per API contract.
- Same key, different content: reject conflict, never silently return the old result for a new request.
- Database unique constraint so two requests with the same key cannot both win.

Idempotency does not replace invariants. A user can create two different keys for two refund requests on the same item. The system must still protect total amount, total quantity, and uniqueness of the refund decision.

Key retention must fit the retry window. Once keys expire, business constraints and transaction ledgers must still prevent granting extra benefits. Storing keys only in short-lived cache is insufficient to protect long-lived financial effects.

## 7. Illustrating Java code organization at the business boundary

The code below is **illustrative skeleton code**, not a standalone runnable application. Repository, authorization, idempotency, and transaction components must be implemented per the contracts described below. The example accepts only approved return cases with server-computed amounts and does not support client-specified refund amounts.

~~~java
record RefundCommand(String returnCaseId, String idempotencyKey) {}

record RefundAccepted(String refundId, String status) {}

public RefundAccepted requestRefund(Actor actor, RefundCommand command) {
    validateCommand(command);

    return transactions.required(() -> {
        var returnCase = returns.lockByTenantAndId(
                actor.tenantId(), command.returnCaseId());
        permissions.requireCanRequestRefund(actor, returnCase);

        var scope = new IdempotencyScope(
                actor.tenantId(), actor.subjectId(), "REQUEST_REFUND");
        var fingerprint = fingerprints.forReturnCase(command.returnCaseId());
        var replay = idempotency.claimOrReplay(
                scope, command.idempotencyKey(), fingerprint);
        if (replay.isPresent()) {
            return replay.get();
        }

        returnCase.requireApprovedAndNotSubmitted();
        var allocation = pricing.approvedRefundAllocation(returnCase);
        allocation.requirePositiveAmountsAndConsistentCurrency();

        // Atomic conditional updates; a failed reservation aborts the transaction.
        refundRights.reserveApprovedQuantities(returnCase, allocation);
        refundBudgets.reserveOrThrow(
                actor.tenantId(), returnCase.paymentId(), allocation);

        var refund = refunds.createPendingUniqueForDecision(
                returnCase.approvalDecisionId(), allocation);
        returns.markRefundPending(returnCase, refund.id());
        outbox.appendRefundRequested(refund.id());

        var result = new RefundAccepted(refund.id(), "REFUND_PENDING");
        idempotency.complete(scope, command.idempotencyKey(), result);
        return result;
    });
}
~~~

Key contracts of this skeleton:

1. `lockByTenantAndId` loads within the right tenant and protects the case from concurrent edits inside the transaction. Permission checks run before returning replay results.
2. `claimOrReplay` uses storage with a unique constraint, distinguishes different content, and handles cases where another request holds the same key. Claiming the key and completing the result must bind to the local transaction. If contention aborts the transaction, the outer layer must terminate that transaction before re-reading or retrying.
3. `approvedRefundAllocation` reads a trusted snapshot or allocation ledger. If policies can change post-approval, explicit versioning or re-approval conditions are needed.
4. Reserving quantities and budget must be atomic on shared records. Locking one return case does not lock other cases sharing the same payment.
5. `createPendingUniqueForDecision` has a unique constraint on the refund decision, so changing idempotency keys cannot create a second command for the same decision. The example policy treats an approval decision as immutable.
6. The transaction includes both the outbox record and accepted result. When any step fails, reservations and related records roll back together.

In Java implementations, money should use integers in smallest currency units with overflow checks, or `BigDecimal` with explicit scale and rounding rules. Never use `double` to decide refund amounts. Never add amounts of different currencies directly.

## 8. External side effects: preventing double refunds on worker retries

Local database transactions do not span calls to external payment providers. Therefore, you cannot assume a database rollback reverses a refund already succeeded externally.

An appropriate execution flow for the example:

1. Local transaction reserves budget, creates `refundId`, moves case to refund-pending, and writes an outbox event.
2. Worker reads the outbox post-commit and sends the command to the provider with a stable key derived from `refundId`, if the provider supports idempotency with matching semantics.
3. The worker may receive the same event again. Each processing attempt reuses the same transaction ID and key, never generating a new key.
4. When success is confirmed, a local transaction moves the reservation from `pending` to `refunded`, posts ledger entries, and marks the outcome exactly once.
5. When final failure is confirmed, a local transaction releases the reservation exactly once and updates state per policy.
6. If the outcome is unknown, keep reconciling via the stable transaction ID. Never release budget merely due to a timeout.

An outbox prevents losing processing intent after commit; it does not by itself guarantee external effects occur once. You must combine business command uniqueness, provider idempotency or transaction-lookup capabilities, and reconciliation. If the external system lacks those capabilities, design unknown-outcome handling; never assume retries are safe.

Webhooks can also be delivered multiple times or arrive out of order. Besides verifying sender origin, handlers must ignore already-applied events and accept only valid state transitions. A late "failed" webhook must never automatically release budget for a command already confirmed succeeded.

## 9. Quotas must bind to the asset being protected

Not every abuse is resolved by money or single-transaction state. For inventory holds and report exports, resource budgets must be defined.

| Asset | Controls to consider | Why simple request limits are insufficient |
| --- | --- | --- |
| Inventory | Limit held units, hold duration, total extension time; consistently reclaim expired holds | A single request can reserve a massive quantity |
| Export CPU and memory | Limit concurrent jobs, data size, query cost, and per-tenant budget | One report can cost more than thousands of small queries |
| Promotions | Limits by eligibility criteria, campaign, and benefit ledger | A new account or new request key is not necessarily a new customer |
| Reward points | Pending-settlement state, link to original transaction, adjustments on transaction reversal | Issuing points successfully does not prove withdrawal rights are vested |

Per-account limits remain useful yet do not equate to per-person limits. Linked-account signals can aid risk evaluation; a shared IP address alone is insufficient to prove the same person. Collect only necessary data and provide handling for false positives.

Rate limiting protects frequency within a specific scope. It does not prove right pricing, right permissions, right budget, or right ordering. CAPTCHA can raise automation cost but likewise cannot replace server-side business rules.

## 10. Testing against prohibited outcomes

Logic testing must start from invariants and construct action sequences capable of breaking them. A valuable test verifies final state, ledgers, and financial effects, rather than merely checking whether the second request returned an error.

| Scenario | Action in test environment | Outcome to prove |
| --- | --- | --- |
| Partial return after discount | Buy A and B per example, return B after approval | Total refund entitlement for B is 640,000 VND |
| Splitting returns | Return units of the same line across multiple cases | Total refunded does not exceed allocation, including rounding |
| Retry same request | Resend same key and same content | Same request ID returned, no extra reservation or refund command |
| Reuse key with wrong content | Use old key for different return case in same scope | Conflict handled, no new side effect created |
| Rotate keys | Send multiple keys for same approved decision | Only one financial command for that decision |
| Budget contention | Synchronize two requests starting together when budget suffices for only one | Total refunded plus pending stays within budget |
| Mismatched objects | Mix return case, line item, or payment not belonging together | No records created and no out-of-scope data disclosed |
| Wrong state or permission | Submit request before approval; try self-approval if banned | No outbox created, no budget reserved |
| Worker re-execution | Replay same outbox event or restart after worker crash | No extra side effect at provider |
| Lost external response | Provider succeeds but response is lost | Reservation stays preserved and outcome is reconciled |
| Duplicate or out-of-order webhooks | Resend already-processed event, then send stale event | Not credited twice, final state never regresses |
| Reverse rewarded transaction | Cancel or return a transaction that issued rewards | Benefits kept, clawed back, or adjusted per policy |

For concurrency tests, use synchronization primitives so requests genuinely contend on the same budget. Sending two sequential requests does not prove safety under parallel execution. Tests must run against a real database or environment with matching locking semantics; mock repositories do not prove transaction behavior.

You can add generative sequence tests exercising approve, refund, retry, webhook delivery, and reconciliation. After each committed transaction, assert that budget is non-negative, no two commands share one decision, and cross-object relationships remain valid. This uncovers interaction bugs that isolated single-case tests easily miss.

## 11. Observability to detect abuse and discrepancies

A system still needs to detect anomalous signals after deployment. Investigative logs should link subject, object, and effect:

- Tenant, actor, order, return case, approval decision, `refundId`, and external transaction ID.
- Before/after state, amount, currency, policy version, and decision reason.
- Correlation ID and appropriate idempotency reference; avoid logging full tokens or payment secrets.
- Rejections due to budget, invalid state, missing permission, or duplicate operations.

Useful signals include post-reward refund rates, multiple keys for one decision, multiple accounts consuming the same promotion, and unusually high expired holds. These are signals to evaluate, not standalone proof of fraud.

Reconciliation must compare internal ledgers with external outcomes. For instance, long-pending commands must be queried or escalated to operators. Alerts do not replace constraints: detecting an over-refund after money has left cannot enforce the invariant at decision time.

## 12. Common fixes that leave gaps

| Fix attempted | What is missing | How to complete it |
| --- | --- | --- |
| Hide refund button or approval step in UI | Users can still call API directly | Check permissions and state on the server |
| Check only that amount does not exceed total order value | Ignores line items, already-refunded, and pending-reserved amounts | Enforce budget at every relevant scope |
| Read total then write request in default transaction | Two transactions can read the same balance | Conditional update or matching contention control |
| Add idempotency key to every request | New keys can still claim the same benefit again | Add per-decision uniqueness and aggregate invariants |
| Store keys in process memory | Multiple instances and restarts bypass it | Use shared authoritative storage and constraints |
| Verify order ownership but trust all child IDs | Unrelated objects can be combined | Check tenant and relationships across all objects |
| Treat timeout as final failure | May release funds while external refund succeeded | Keep unknown-outcome state and reconcile before deciding |
| Only add rate limiting | Individual calls can still grant wrong benefits | Fix rules for value, state, permissions, and uniqueness |

## 13. How to apply when receiving a new feature

Before implementing, write down concrete answers to these questions:

1. Which benefit or asset does the feature grant or consume: money, goods, points, data, or compute resources?
2. Which subject and object own the entitlement? Is the limit per account, transaction, campaign, or another relationship?
3. Can users repeat, split, reorder, or combine this feature with cancellation, return, transfer, or referral?
4. Which conditions must hold before and after the operation? Which data is server-determined?
5. Can two individually valid requests jointly exceed a shared limit?
6. Under retries or lost external responses, how does the system recognize the same business intent?
7. Which tests prove prohibited outcomes never appear, even when every individual step is valid?

If you cannot answer yet, clarify the business model with the feature owner. Claims like "the frontend won't let them click twice" or "normal users wouldn't do that" are not security controls.

## 14. Self-check exercises

### Exercise 1: is a per-request limit enough?

An API allows refunding at most 300,000 VND per request. An order paid 500,000 VND. A customer sends two requests with different keys, each for 300,000 VND.

**Suggested answer:** a per-request limit does not protect total entitlement. You must check the sum of already-refunded, pending-reserved, and newly requested amounts against payment budget, as well as line-item budget. Conditions must be enforced atomically when two requests run in parallel. Different idempotency keys do not make two requests a retry of the same operation.

### Exercise 2: does access permission mean unlimited exports?

An employee has permission to view and export their tenant's data. They continuously trigger many large reports that slow down the system.

**Suggested answer:** data permission and processing budget are two separate conditions. Evaluate data scope, limit concurrent jobs, bound query cost and runtime, and support job cancellation. You do not need to assume viewing the data is unauthorized in order to enforce resource budgets.

### Exercise 3: lost response after refunding

A worker sends a refund command to the provider, then times out. Another worker is about to reprocess the event.

**Suggested answer:** keep the same request ID and key for the financial command, preserve the reservation, check internal state, and query or retry per the provider's contract. Never create a new business command merely because the previous command's response was lost.

## 15. Key takeaways

Valid features become abuse vectors when limits exist only in the designer's head. To protect them, turn intent into object-level permissions, value and quantity invariants, and enforceable state-transition guards.

Transactions protect groups of data changes when paired with proper contention controls. Idempotency handles resending the same intent. Uniqueness constraints and business budgets stop claiming benefits again via a new intent or key. Reconciliation bridges the gap between local data and external side effects.

The single most important testing criterion is: **after a sequence of system-accepted operations, do entitlements and assets still remain within the defined rules?**

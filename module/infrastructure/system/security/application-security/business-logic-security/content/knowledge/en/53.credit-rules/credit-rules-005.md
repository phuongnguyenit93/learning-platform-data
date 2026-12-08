# Credit reversal: Protecting credit reversal workflows

## 1. What is credit reversal?

In the **Credit Rules** chapter, credit reversal is the business operation of creating an offsetting entry to claw back all or part of the value of a previously effective credit posting. For example, the system mistakenly credited 1,000,000 VND to a customer's wallet and needs to claw back 250,000 VND. The original credit record remains intact; a new reversal record references it and explains why the balance decreased.

In this lesson, **credit** refers to a value addition into a wallet or internal account, not a loan-limit grant decision. This is a learning model for business logic security in module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`; the specific rules below are published assumptions for the illustrative wallet system.

An API that checks only whether the caller is logged in and the amount is greater than 0 can still allow reversing someone else's credit, clawing back more than the original credit, bypassing approval, or deducting twice when a request is retried. Business security must protect object relationships, processing order, and conditions at posting time.

After this lesson, you should be able to explain:

- Why transaction reversals must preserve history and link back to the original credit.
- Invariants for full reversals or multiple partial reversals.
- How to coordinate object-level authorization, state machines, transactions, and idempotency.
- How to test abuse across multiple requests, multiple operators, and multiple timestamps.

## 2. Identify the exact business operation before designing the API

The following operations may all change a balance yet carry different meanings:

| Operation | Scenario | Rule to distinguish |
| --- | --- | --- |
| Cancel a pending credit | Credit-addition command not yet posted | Transitions pending state to cancelled; no posted value exists yet to claw back |
| Reverse a posted credit | Need to offset an erroneous credit | Creates opposite entry, links to original credit, enforces reversal limit |
| Refund a buyer | Return funds from a purchase transaction | Follows purchase relationship and refund policy; not automatically equivalent to credit reversal |
| Independent balance adjustment | Separate documented adjustment basis | Requires its own operation type and permissions; never a bypass around reversal checks |

A `PENDING` credit must not enter the same flow as a `POSTED` credit. If every case calls a single `balance -= amount` function, the system loses the ability to explain where the funds came from and why taking them back was permitted.

Running scenario throughout this lesson:

- Account A received credit C worth 1,000,000 VND, already `POSTED`.
- The account has spent 400,000 VND, leaving 600,000 VND available; assume no other holds exist.
- Staff has permission to propose reversing 250,000 VND from C and another person approves it.
- The illustrative wallet policy forbids negative available balances. If funds are insufficient, the request is blocked at posting time and routed to an appropriate business resolution.

After successful posting, C's total reversed amount is 250,000 VND, the remaining reversible portion on the original credit is 750,000 VND, and A's available balance is 350,000 VND. **The remaining reversible portion of the original credit and the recoverable account balance are two distinct quantities.**

## 3. Invariants to protect

Let:

- `C`: value of the original posted credit, in the smallest currency unit supported by the system.
- `R`: sum of amounts of reversals successfully posted and referencing the original credit.
- `x`: positive value of the reversal under consideration.
- `A`: available balance usable for clawback per account policy.

For a direct posting flow without pre-reserving the reversal limit, all of the following must hold simultaneously:

```text
C > 0
x > 0
0 <= R <= C
x <= C - R
x <= A                   # Illustrative wallet policy forbids negative balance
currency(reversal) = currency(original_credit)
account(reversal) = account(original_credit)
tenant(reversal) = tenant(original_credit)
```

In addition to arithmetic conditions, state and traceability invariants apply:

1. The original item is a credit of a reversible type and is `POSTED`.
2. The original credit is never altered in amount, reassigned to another owner, or deleted to conceal the reversal.
3. Each posted reversal has exactly one economic effect in the ledger.
4. Total `R`, reversal entries, updated balance, and reversal status are consistent after every committed transaction.
5. The actor has permission for the exact tenant, account, and credit; and holds valid approval for the exact request contents.
6. Retrying the same business command produces no additional economic effect.

A reversal ledger entry may be represented as a signed `-x`, yet the API should accept a positive `x` and let the server decide the accounting sign. Never accept negative values and infer reversal versus credit from sign, because sign-handling bugs can turn a clawback into a credit addition.

If using double-entry accounting, each reversal transaction must also include balanced offsetting lines per the chosen accounting convention. Decreasing a wallet balance describes only the customer-account impact; it does not replace required offsetting ledger lines.

### 3.1. Multiple partial reversals

With `C = 1,000,000`, if 250,000 and 300,000 have already been reversed:

```text
R = 550,000
Remaining reversible = 450,000
```

A new request for 500,000 must be rejected even though 500,000 itself is smaller than the original credit. Checking `x <= C` blocks only a single oversized reversal, not multiple reversals exceeding the total.

In a model that does not void posted entries, the aggregate status of the original credit can be derived from `R`:

| Condition | Aggregate status |
| --- | --- |
| `R = 0` | Unreversed |
| `0 < R < C` | Partially reversed |
| `R = C` | Fully reversed |

This aggregate status does not replace the `POSTED` status of the original credit. The original credit remains a historical event that occurred.

### 3.2. Reserving reversal allowance while pending

If pre-reserving the reversal amount while awaiting approval or external execution is allowed, introduce `H` as the total allowance held for unfinished requests:

```text
R + H <= C
When holding x more: x <= C - R - H
When posting: move the request's held portion from H to R
When legitimately rejected or cancelled: release the held portion exactly once
```

Holding reversal allowance on the original credit does not automatically hold the account's cash balance. If policy also requires holding funds, that is a separate state change that must be updated atomically with the related checks.

You may also choose not to pre-reserve allowance. In that case, being approved does not guarantee posting will succeed: the system must re-check allowance and balance at execution time. Never skip holding while assuming approval guarantees funds remain sufficient.

## 4. Object-level permissions and approval integrity

Having the `FINANCE_OPERATOR` role is insufficient to reverse any credit found by ID. The server must trace back to the original credit and verify the caller's scope.

| Check dimension | Question to answer |
| --- | --- |
| Tenant | Does the credit belong to an organization the caller is allowed to operate on? |
| Account | Is the caller permitted to handle this account, wallet type, and current account status? |
| Operation type | Is the caller allowed to reverse this credit type or only view history? |
| Value | Is the amount within the caller's request or execution limit? |
| Segregation of duties | Is the requester also the approver where prohibited? |
| Approval conditions | Does approval match the original credit, amount, reason, and current request version? |

Tenant comes from the verified authentication context. Account, currency, and accounting direction come from the original credit. Never let the client send a different `accountId` to pick which account is debited, or send `approvedBy` to self-assert approval.

If policy requires maker and checker to be different individuals, enforce that rule on the server. Hiding the "Approve" button in the UI does not stop direct endpoint calls.

An approval must bind to immutable request contents or a specific version. Approval to reverse 250,000 VND from C is invalid for reversing 750,000 VND from D. If the amount, source, or policy-relevant reason is modified, the request must return to the appropriate approval step.

At posting time, re-verify effective conditions: execution permission, approval version, account status, and business rules. If policies are managed outside the transaction's database, use versioning or appropriate coordination; locking the account row alone does not make permission changes in another service atomic.

## 5. Reversal request state machine

A minimal state machine for an internal processing system might be:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Authorized approver approves
    REQUESTED --> REJECTED: Reject
    REQUESTED --> CANCELLED: Cancel before approval
    APPROVED --> POSTED: Atomic posting with valid conditions
    APPROVED --> CANCELLED: Cancel if policy permits and not yet posted
    POSTED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

There is no direct transition from `REQUESTED` to `POSTED` in this approval-required model. If auto-approval is allowed under certain conditions, that must be a server-evaluated and recorded policy branch, not a client-chosen `skipApproval=true` flag.

`POSTED` is an effective outcome. Do not flip it back to `CANCELLED` to pretend the transaction never happened. If a posted reversal needs correction, design a subsequent offsetting business operation with its own permissions and audit linkage. This lesson does not treat creating a subsequent offsetting entry as automatically reopening the original credit's allowance.

In this model, insufficient funds at execution time leave the request unposted; the system returns a business failure reason and records appropriate evidence. On retry, re-evaluate current permissions, approval, and conditions. Do not assume every failure allows unlimited retries.

If cancellation runs concurrently with execution, lock or compare versions on the same request record. Only one state transition may commit. Checking status at the start of the request and overwriting at the end cannot prevent this race.

## 6. Designing API contracts

Creation, approval, and posting endpoints can be separated. Example contract for the request creation step:

```http
POST /credits/cr_801/reversal-requests
Authorization: Bearer <access-token>
Idempotency-Key: <client-generated-key>
Content-Type: application/json

{
  "amountMinor": "250000",
  "reasonCode": "DUPLICATE_CREDIT",
  "caseReference": "case_412"
}
```

In this lesson's VND example, `250000` represents 250,000 VND. Using an integer string in JSON helps clients avoid floating-point types unsafe for large integers. The server must still validate format and bounds and parse into an exact integer type; never use `double` for money calculations.

The client must never dictate these fields:

```text
tenantId, accountId, currency, originalAmount,
reversedTotal, status, approvedBy, ledgerEntryId
```

If these fields appear, the API must reject them or handle them per an explicit contract, and never use them to override server-authoritative data. A field-restricted DTO prevents mass assignment into storage objects.

The response can return `reversalRequestId`, current status, and normalized amount. Successfully creating a `REQUESTED` request does not mean funds have been clawed back yet. Clients must distinguish request creation, approval, and `POSTED` outcomes.

For a "reverse entire remaining portion" action, the server must compute `C - R` or `C - R - H` per the active model inside the concurrency-protected region. A "remaining" value read earlier by the client may already be stale. If an approver must approve an exact amount, do not automatically raise the approved amount when remaining changes; create or re-approve a request with the concrete value.

## 7. Idempotency: handling retries and duplicates

Reversal requires at least two defense layers serving different purposes.

### 7.1. Preventing duplicate creation on command retries

Clients may retry due to a timeout after the server committed. An idempotency record can contain:

```text
scope = (tenant_id, principal_or_client_id, operation)
key
request_fingerprint
result_resource_id
result_state
```

The unique key is `(scope, key)`. The fingerprint is computed over canonicalized business-meaningful content, including the original credit, amount, and policy-relevant fields—independent of JSON key ordering.

- Same scope, same key, same fingerprint: return the reference or result of the same request without creating a new request.
- Same scope, same key, different fingerprint: return conflict; never use the new payload to alter the old intent.
- Two concurrent requests with the same key: a unique constraint and transaction, or equivalent claiming mechanism, must prevent both from taking effect.

The idempotency record and request creation need a consistent boundary; never let a key record success when the resulting object does not exist. Before returning data for a retry, still authenticate and check read permission on the result. Idempotency does not grant access to someone else's transactions.

### 7.2. Preventing duplicate ledger posting of the same reversal

Two browser tabs or two workers might process the same `reversalRequestId`. Even if each call uses a fresh idempotency key, the request may still generate only one ledger transaction.

```text
UNIQUE(reversal_id) on the ledger transaction representing the reversal
```

If the ledger uses multiple lines per transaction, place the constraint on the transaction header or economic-effect identifier—not `UNIQUE(reversal_id)` on each offsetting line, which would prevent a transaction from having multiple lines.

Locking the request record and checking status are also required so all balance updates, total reversed updates, and outcomes follow the exact same single execution.

### 7.3. Different keys but same business intent

An idempotency key does not prove two requests with different keys are two valid intents. In businesses allowing multiple partial reversals, you cannot simply set `UNIQUE(original_credit_id)` because that would forbid valid second partial reversals.

When an incident is known to permit only one clawback, add an authoritative case identifier and a unique constraint in the appropriate scope. An unverified caller-invented case ID does not prove two intents are distinct. When no such business identifier exists, total allowance limits and the approval workflow must still block abuse; never claim idempotency handles every kind of duplicate submission.

Key retention duration must match the retry and reconciliation window. After caches or idempotency records expire, the uniqueness constraint on `reversal_id`'s ledger effect must remain to protect the ledger.

## 8. Transactions and concurrent contention

### 8.1. Two reversals together exceeding remaining allowance

Suppose C has 400,000 VND remaining reversible. Two distinct requests, each reversing 300,000 VND, both read remaining as 400,000.

```text
T1 reads remaining = 400,000
T2 reads remaining = 400,000
T1 checks 300,000 <= 400,000: passes
T2 checks 300,000 <= 400,000: passes
T1 posts
T2 posts
Total reversed increases by 600,000: invariant violated
```

An ordinary transaction does not automatically prevent this. With row locking on the original credit, T1 locks before reading decision values; T2 waits and re-reads after T1 commits. Another approach is conditional updates or optimistic locking with full retry of all checks on the new version.

Example conditional update for the `reversed_minor` counter:

```sql
UPDATE credit
SET reversed_minor = reversed_minor + :amount,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :credit_id
  AND posting_status = 'POSTED'
  AND :amount > 0
  AND reversed_minor <= amount_minor
  AND :amount <= amount_minor - reversed_minor;
```

Verify exactly one row is updated. This SQL only protects the allowance on the original credit; it must sit in the same transaction as balance checks, business permissions, ledger transaction creation, and reversal status transition. If a later step fails, the counter increment must roll back too.

Never compute `SUM(reversal.amount)` and insert a new record assuming the `SUM` query prevented another transaction from inserting. Use database-appropriate concurrency control: locking a shared coordinator record, appropriate isolation level, or equivalently designed conditional updates.

### 8.2. Reversal contending with spending

An account has 300,000 VND available, while a spend of 200,000 and a reversal of 200,000 arrive concurrently. If each flow checks first and updates later, both can pass and push the balance negative.

Protecting only the original credit is not enough. Every write path reducing balances or altering holds must share the account-protection mechanism: locking the same balance row, conditional balance updates, or an equivalent invariant-preserving mechanism. A correct reversal endpoint can still be broken by a spend endpoint that skips that mechanism.

If `available = posted_balance - active_holds`, the check must read both values consistently. Reading only `posted_balance` ignores funds already held for other commands.

### 8.3. Commit boundary

Within a transactional database, these changes must commit or roll back together:

1. Confirm the request is still executable and approval still matches its contents.
2. Claim update rights on the reversal allowance and affected balance.
3. Write the reversal ledger transaction, including offsetting lines if applicable.
4. Update reversed total, balance, and request status to `POSTED`.
5. Save the pending event in the outbox if asynchronous integration exists.

Locks need consistent ordering across related flows to minimize deadlocks. For instance, the next section uses the order reversal request, original credit, account; real implementations must inspect all code paths touching those resources. On deadlocks or version conflicts, retry the entire transaction with fresh checks—never proceed using previously read values.

## 9. Java pseudocode for the posting step

The following snippet illustrates safe boundaries for a **no-pre-reservation** model with a fixed approved amount where all mutations reside in one database. This is pseudocode, not a complete Java class you can copy and run directly.

```java
@Transactional
public PostedReversal postReversal(Actor actor, UUID reversalId) {
    // tenantId comes from verified auth context, not the request body.
    var reversal = reversals.findForUpdate(actor.tenantId(), reversalId)
        .orElseThrow(NotFound::new);

    access.requireCanExecute(actor, reversal);

    if (reversal.status() == POSTED) {
        // Return the same economic effect when an already-committed command is retried.
        return postedResults.load(reversal.id());
    }

    require(reversal.status() == APPROVED, "INVALID_STATE");

    var credit = credits.findForUpdate(
        actor.tenantId(), reversal.originalCreditId()
    ).orElseThrow(NotFound::new);

    var account = accounts.findForUpdate(
        actor.tenantId(), credit.accountId()
    ).orElseThrow(NotFound::new);

    access.requireCanReverse(actor, credit, account);
    approvals.requireValidForCurrentVersion(reversal);
    policy.requireEligibleNow(credit, account, reversal);

    long amount = reversal.amountMinor();
    require(amount > 0, "INVALID_AMOUNT");
    require(credit.postingStatus() == POSTED, "CREDIT_NOT_POSTED");
    require(reversal.currency().equals(credit.currency()),
            "CURRENCY_MISMATCH");

    long alreadyReversed = credit.reversedMinor();
    require(alreadyReversed >= 0
            && alreadyReversed <= credit.amountMinor(),
            "INCONSISTENT_CREDIT_TOTAL");

    long remaining = Math.subtractExact(
        credit.amountMinor(), alreadyReversed
    );
    require(amount <= remaining, "EXCEEDS_REVERSIBLE_AMOUNT");
    require(amount <= account.availableMinor(), "INSUFFICIENT_FUNDS");

    var tx = ledger.postCreditReversal(
        reversal.id(), credit.id(), account.id(),
        amount, credit.currency()
    ); // UNIQUE on reversalId in the ledger transaction.

    credit.setReversedMinor(Math.addExact(alreadyReversed, amount));
    account.decreasePostedBalanceExact(amount);
    reversal.markPosted(tx.id());
    outbox.appendCreditReversalPosted(reversal.id(), tx.id());

    return PostedReversal.from(reversal, tx);
}
```

Assumptions making this snippet meaningful:

- `findForUpdate` genuinely locks the rows used for decision-making within the same transaction and proper connection.
- Validation helpers throw exceptions causing the whole transaction to roll back when conditions fail.
- All queries and associations enforce tenant scope; tenant filtering does not stop at the first endpoint.
- Spend, reservation, and reversal flows all protect the same account balance state.
- `availableMinor()` already subtracts valid holds. In the example, reversal deducts posted balance and leaves those holds intact.
- `ledger.postCreditReversal` only writes the ledger; it does not deduct the balance a second time. Clearly assign who owns balance updates to prevent double deduction.
- Request contents cannot be edited after approval; version checks confirm the exact approved contents.
- Outbox events are not sent over the network inside the transaction; a separate process reads them after commit.

Database constraints for positive amounts, valid reversed totals, and uniqueness provide defense in depth. A single-row `CHECK` cannot verify aggregate multi-table relationships; do not use it as a substitute for transaction design.

## 10. When balances are insufficient or values are non-fungible

Not every system adopts a reject-on-insufficient-balance policy. Pick the policy fitting the product and turn it into testable rules:

| Policy | Behavior | What to protect |
| --- | --- | --- |
| Block on insufficient balance | Do not post reversal exceeding available balance | Never report `POSTED` or post a partial amount outside approved intent |
| Route to separate handling workflow | Record need for review or alternative recovery | Do not create duplicate recovery requests just because client retries |
| Allow receivable obligation | Record under a designed debt or negative-balance model | Separate permissions, separate limits, accurate accounting and status display |
| Agreed partial reversal | Create or revise request with a concrete amount | Never silently alter the amount of an already-approved request |

Never automatically take `min(requested amount, available balance)` if the contract requires the exact amount. Reporting "success" for less than intended skews reconciliation and prompts callers to resubmit the shortfall.

Also determine whether funds are fungible or tied to a source. The illustrative wallet model checks total available balance without tracing individual currency units. If bonus funds apply only to certain item groups, funds expire, or credits are source-locked, track the corresponding lots or usage rights; a positive total balance does not prove that specific source remains recoverable.

If multiple currencies or value units exist, never reverse by subtracting an equal number across two different units. Foreign exchange, fees, and taxes require dedicated rules for exchange rates, rounding, and entry linkage. This lesson's scope is reversing in the same currency as the original credit.

## 11. External system integration and uncertain outcomes

A local database transaction does not span calls to an external wallet provider or an independent ledger service. If the external party deducted funds before a network timeout occurred, the system is in an uncertain outcome state with no proof that the operation failed.

Asynchronous designs can use dedicated states like `EXECUTION_PENDING`, `OUTCOME_UNKNOWN`, and `POSTED` with corresponding transitions. This extends the internal state machine above and must be designed alongside allowance reservation and execution ownership.

Principles to uphold:

1. Commit execution intent and outbox inside the same local transaction.
2. Use a stable reversal identifier as the reconciliation key or external idempotency key if supported by the external party.
3. On timeout, query or reconcile using the existing identifier; never create a new reversal to "retry".
4. Verify sender source, signature, or callback authentication, and reconcile identifier, amount, currency, account, and expected state.
5. Handle duplicate and out-of-order callbacks without creating new effects or regressing finalized states.
6. Release holds only when backed by evidence that the execution could not have posted successfully; never release merely because an HTTP timeout elapsed.

Outbox ensures local intent persistence and durable event publishing. It does not guarantee single processing at the receiver; the receiver must still deduplicate. If an external party lacks idempotency keys or reliable status lookup, reconcile before automatically replaying any financially impactful operation.

## 12. Logic-attack scenarios and testing

The following tests verify business behavior, not just HTTP status codes. After each case, inspect request status, reversed total, balances, ledger transactions, and related events.

| Scenario | How to test | Result to prove |
| --- | --- | --- |
| Reverse another tenant's credit | Switch `creditId` or `reversalId` to an out-of-scope object | Leaks no unauthorized data; changes no balance or ledger |
| Self-select debited account | Inject `accountId` of another account | Server ignores field for changing posting target |
| Invalid values | Send 0, negative, decimal, or out-of-bounds integer | Creates no economic effect; no sign flip or overflow |
| Reverse unposted credit | Target a `PENDING` or cancelled original credit | Rejects reversal; does not lower balance |
| Multiple reversals exceeding total | Reverse 600,000 then request 500,000 from a 1,000,000 credit | Second is blocked even though 500,000 < original credit |
| Retry with same key | Send same command repeatedly, including concurrently | Same request or outcome; one economic effect |
| Reuse key with different payload | Keep key, change original credit or amount | Conflict; old intent unaltered |
| Change key when re-posting | Call execute on same `reversalId` with new key | Does not generate a second ledger transaction |
| Skip approval step | Call execute while request is still `REQUESTED` | No unauthorized state transition |
| Unauthorized self-approval | Requester calls approval endpoint | Blocked if policy requires two distinct individuals |
| Edit after approval | Alter amount or original credit then execute | Old approval invalid for new content |
| Two competing reversals | 400,000 left, run two 300,000 requests concurrently | At most one request posts in this scenario |
| Competing spend and reversal | 300,000 balance, concurrently spend 200,000 and reverse 200,000 | Combined impact does not push available negative per policy |
| Pre-commit failure | Inject error after writing ledger row, before transaction completes | All business changes roll back, no half-baked state |
| Lost response after commit | Commit then drop connection before HTTP return | Retry finds old outcome, deducts no extra funds |
| Cancel racing execution | Call cancel and execute on the same request | Only one valid outcome wins; never both `CANCELLED` and effective |
| Duplicate or spoofed callback | Replay notification or tamper with amount field | No duplicate posting; invalid notifications do not alter state |

### 12.1. Concurrency tests must create a contention point

Sending two requests sequentially does not prove race-condition safety. In tests, use two independent transactions or connections and a synchronization barrier so both contend on the initial state. Collect final outcomes after all transactions finish.

For the case where C has 400,000 left reversible, two approved requests of 300,000 each, and ample balance:

```text
Count of newly POSTED requests = 1
Total reversed increased by exactly 300,000
Balance decreased by exactly 300,000
Exactly one new reversal ledger transaction exists
Remaining request is not in POSTED status
```

If the implementation automatically retries on conflict, the retry must read the remaining 100,000 and reject the 300,000 request. Never reuse a "sufficient allowance" decision from the earlier read.

### 12.2. Sequence-based testing

Logic abuse frequently emerges from sequences of individually valid operations:

```text
Create request → approve → edit amount → execute
Create request → approve → cancel concurrently with execute
Partial reversal → spend → reverse remaining portion
Execute → timeout → resend with same key
Execute → timeout → retry same reversalId with new key
```

Generate many sequences and verify invariants after every commit: `0 <= R <= C`, non-negative available balance per policy, at most one economic effect per reversal, and every `POSTED` reversal has a matching ledger transaction. This tests the state machine and cross-operation relationships rather than testing each endpoint in isolation.

## 13. Auditing, reconciliation, and abuse signals

Reversal trails must answer: who requested, who approved, which credit was reversed, how much, why it was permitted, and what the final effect was.

Information should link to stable business identifiers:

- Tenant, account, and original credit.
- Reversal request ID, content version, and corresponding ledger transaction.
- Amount, currency, reason code, and authoritative case reference if applicable.
- Requester, approver, and executing user or process with timestamps.
- Policy version used for the decision and key check results.
- Correlation ID or command ID to match retries; never log access tokens or secrets.

In local flows, evidence of successful changes must persist in the same transaction or an equally durable mechanism. For rejected requests whose transactions roll back, use an appropriate security logging channel if retention is needed; audit rows inside a rolled-back transaction will vanish.

Reconciliation can compare summed posted reversals against the `reversed_minor` counter, verify correspondence with ledger transactions, and confirm ledger-derived balances. If discrepancies surface, preserve evidence and resolve via an authorized workflow; never manually tweak the counter and consider the incident closed.

Signals worth monitoring include repeated reversals near the remaining ceiling, one operator acting across unrelated accounts, spikes in rejections for exceeding allowance, payload changes under the same key, and repeated authorization blocks. Alerts aid abuse detection; they do not replace invariants enforced directly at posting time.

## 14. Implementations prone to vulnerabilities

| Practice | Why it is dangerous | Remediation |
| --- | --- | --- |
| Deleting the original credit | Loses history and causality | Keep original credit, create referencing offsetting entry |
| Checking only `amount <= originalAmount` | Multiple partial reversals can exceed total | Enforce `amount <= C - R`, accounting for holds if used |
| Locking only the original credit | Leaves races with spending unprotected | Coordinate allowance and balance controls |
| Deduplicating only in process memory | Fails across multiple instances or restarts | Durable storage and unique constraints |
| Using idempotency instead of permissions | Having a key does not prove authority to reverse or read outcomes | Enforce object-level authorization on every operation |
| Accepting status and approver from body | Enables mass assignment bypassing workflow | Server owns state transitions and approver identity |
| Reporting success when only queued | Client mistakenly assumes funds were recovered | Return accurate status, separate request from posting effect |
| Retrying with a new ID on external timeout | Can claw back twice | Keep identifier and verify uncertain outcome |
| Deducting balance and writing ledger in two separate transactions | One succeeds while the other fails | Commit in same boundary or design distributed workflow |
| Giving every support agent direct adjustment rights | Creates a bypass around reversal flow | Restrict permissions and apply proper controls to adjustments |

## 15. Design self-assessment

Before considering a reversal flow protected against business logic flaws, ask yourself:

1. If an ID is swapped to another tenant's credit, where is unauthorized impact blocked?
2. If two requests are valid individually, what prevents their combined reversals from exceeding the original credit concurrently?
3. If funds are spent after approval, when does the system re-evaluate recoverability?
4. If the server commits and loses the response, which identifier lets a retry locate the prior effect?
5. If keys change, what still stops the same reversal from posting a second time?
6. If the amount is altered after approval, what evidence invalidates the old approval?
7. If an external call times out, how does the system distinguish definite failure from an uncertain outcome?
8. If a posted reversal needs correction, which workflow preserves history instead of erasing traces?

A safe credit reversal flow binds economic effect to the original credit, one authorized content set, and a single ledger posting per reversal. Invariants protect the business only when checked and updated within an appropriate concurrency boundary, including during retries, insufficient balances, multiple operators, or mid-flight failures.

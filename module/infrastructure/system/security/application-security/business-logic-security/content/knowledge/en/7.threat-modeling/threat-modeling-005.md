# Control Selection

## 1. Selecting Controls from the Outcome to Prevent

In the **Threat Modeling** chapter of the **Business Logic Security** module, control selection is the step that turns a threat model into implementable and verifiable mechanisms.

A list such as "add authentication, validation, rate limiting, and logging" does not say what the system will actually prevent. Each control must connect to a specific actor, abuse path, asset, and business invariant.

For example, if two refund requests jointly exceed the budget, stronger authentication does not resolve concurrency. If a customer can select another person's order, an atomic transaction does not establish proper authorization. If a worker resends a financial command, hiding a UI button does not prevent duplicate effects.

**An appropriate control must block, bound, detect, or support recovery for a defined segment of an abuse chain, placed where sufficient authority and data exist.**

After this lesson, you should be able to:

- Translate threats and invariants into verifiable control requirements.
- Distinguish preventive, detective, impact-limiting, and recovery controls.
- Compare alternatives instead of choosing by technology name.
- Place controls at the right data, authorization, and transaction boundaries.
- Define effectiveness evidence, failure behavior, and residual risk.

## 2. Inputs Needed Before Choosing a Solution

You do not need a massive document before starting. However, you must know at least the following facts.

| Input | Question to Answer | Example |
| --- | --- | --- |
| Asset | What can be lost, wrongly created, or used beyond privilege? | Money, inventory, data, approval authority |
| Actor | Who initiates with what privileges and capabilities? | Logged-in customer, staff, service account |
| Valid flow | What are the required steps and decisions? | Submit case, approve, reserve budget, refund |
| Abuse path | What does the actor alter in values, targets, ordering, or count? | Swap payment, skip approval, send concurrently, retry |
| Invariant | Which condition must always hold at accepted checkpoints? | Total refunded and reserved never exceeds budget |
| Trust boundary | Where do facts flow and who holds decision authority? | Browser into API, worker into provider |
| Existing controls | What actually blocks or limits today? | Unique keys, relationship checks, hard budget caps |
| Deployment constraints | What are the architecture and operational conditions? | Multiple instances, queues, shared database, external services |

A proposal to "use a lock" is insufficient without knowing which record to lock, whether any write paths skip locking, and whether contended resources reside in the same database.

A proposal to "use idempotency" is likewise insufficient without knowing how business intent is identified and whether a new key can still claim the same benefit again.

### 2.1. Write Control Requirements Before Technology Names

Instead of starting with:

~~~text
Use Redis.
Add transaction annotations.
Use CAPTCHA.
~~~

Write:

~~~text
Two requests must not jointly consume remaining budget.
One refund decision must produce at most one financial command.
An actor lacking a valid relationship must not act on the case.
The approval decision must match the executed payload.
~~~

Only then select appropriate primitives. One requirement can have multiple implementations; one technology can fail the requirement if placed incorrectly.

### 2.2. Distinguishing Business Unknowns from Technical Unknowns

If it is unclear whether a buyer gets shipping fees refunded, clarify policy. You cannot pick the right calculation before knowing the entitled benefit.

If policy is clear but it is unclear whether the current isolation level upholds the invariant under contention, run technical verification. Do not silently alter business policy to dodge an implementation constraint without the business owner's decision.

## 3. Four Roles of Controls

| Role | Objective | Example |
| --- | --- | --- |
| Preventive | Block paths producing prohibited outcomes | Object-level auth, conditional state transitions, atomic budget reservation |
| Impact-limiting | Reduce scope or loss scale when a part is bypassed | Value caps, tenant scoping, campaign budgets |
| Detective | Recognize signals or discrepancies | Alerts on ledger-balance mismatch, tasks using expired decisions |
| Recovery | Return data and workflows to an explained, properly handled state | Reconciliation, adjusting entries, resolving unknown commands |

One control can serve multiple roles. State the expected effectiveness explicitly rather than assuming every benefit equates to total prevention.

For example:

- Logs can prove who changed an amount, yet they do not stop money from leaving the system.
- Rate limits can slow case creation, yet they do not guarantee monetary totals are correct.
- Manual approval can evaluate business eligibility, yet it does not stop two workers from executing the same decision.
- Reconciliation can detect monetary discrepancies, yet it cannot recall all disclosed data.

### 3.1. A Control Set Must Close the Abuse Chain

The chain can be represented as follows:

~~~text
actor can invoke
  -> selects target or facts
  -> bypasses a condition
  -> system makes wrong decision
  -> decision produces effect
~~~

A control set can cut the chain at multiple points. Still, check alternate paths: legacy APIs, batches, background jobs, admin tools, and direct updates.

If only one controller checks the budget while a worker writes directly, the path still exists. Creating a shared helper function does not prove every caller uses it.

### 3.2. Multiple Layers Add Value Only with Clear Purpose

Do not pile on every conceivable control. Each layer should close a bypass path, bound an impact, or provide needed evidence.

Two functions reading the same stale flag from cache do not form two independent layers. An API check and a data-layer constraint can complement each other if the constraint genuinely upholds a critical property.

Independence must be evaluated by data source, write privileges, and failure modes. If the same `force` parameter disables both layers, bypass resistance is lower than expected.

## 4. Running Scenario: Selecting Controls for Refunds

Consider a hypothetical system:

- A customer in tenant T1 creates a refund return case.
- An approval step confirms the case is eligible under policy.
- Approval does not automatically reserve financial budget; at execution intake, current budget must still be checked.
- Multiple application instances and multiple workers run concurrently.
- Cases, budgets, refund commands, and outbox live in the same transactional database.
- Refund commands are sent to an external provider.

Suppose a payment has:

~~~text
Refundable budget C:          1,000,000 VND
Already succeeded S:            200,000 VND
Reserved for pending P:         300,000 VND
Available for new holds:        500,000 VND
~~~

Two cases passed eligibility evaluation, each requesting execution of 450,000 VND. They must not automatically both win: individual eligibility does not grant authority to exceed the shared budget.

For a new amount R:

~~~text
R > 0
S >= 0
P >= 0
S + P + R <= C
~~~

This is a payment-level invariant; it does not replace limits per line item, quantity, discount allocation, or recipient.

### 4.1. Threats to Distinguish

| ID | Threat | Prohibited Outcome |
| --- | --- | --- |
| T1 | Caller swaps return case or payment | Acting on an out-of-scope target or mismatched relation |
| T2 | Caller sets amount or edits content post-approval | Executing an unauthorized benefit |
| T3 | Invoking execution before sufficient approval | Bypassing authorized workflow |
| T4 | Two requests both see 500,000 left and reserve 450,000 | Total refund rights exceed budget |
| T5 | Retries or worker reprocessing creates a new command | One intent or decision creates multiple financial effects |
| T6 | Timeout treated as definitive failure | Releasing funds while provider may have already refunded |
| T7 | Admin path or job bypasses primary mechanism | Control effective on only one entry path |

A single control rarely covers all seven threats. The goal is to choose a set sufficient to uphold invariants, alongside needed detection and recovery mechanisms.

### 4.2. Identifying Authoritative Sources

| Fact | Source to Use |
| --- | --- |
| Effective actor and tenant | Authenticated context and verified relationships |
| Case, line items, related payment | Server-side data with relationship checks |
| Eligible amount | Settled transactions, allocations, and applicable policy |
| Approved content | Decision or snapshot with explicit binding |
| Remaining budget | Ledger and holds at the authoritative write store |
| External refund outcome | Verified response or reconciliation per contract |
| Evaluation timestamp | Server clock and defined rules |

Never pick a control that checks only caller-supplied facts and treat it as a barrier. For instance, comparing `amount` against `refundableAmount` when both come from the client fails to protect the budget.

## 5. Choosing Enforcement Points Before Comparing Options in Detail

~~~mermaid
flowchart LR
    A[Client or admin tool] --> B[Authentication boundary]
    B --> C[Business service]
    C --> D[Data and consistency constraints]
    D --> E[Outbox and worker]
    E --> F[External provider]
~~~

At each point, the control question differs:

- Authentication boundary establishes caller and context.
- Business service checks actions, relationships, policy, and binding.
- Write store upholds invariants under contention and preserves uniqueness.
- Worker preserves command semantics under duplicates or failures.
- External integration has its own idempotency, query, and reconciliation contracts.

UI validation helps user experience but never replaces these enforcement points.

If an invariant spans multiple records, the control must cover all of them. Locking one return case does not lock another case sharing the same payment budget. If an invariant spans multiple services, a local transaction does not provide end-to-end atomicity.

## 6. Comparing Options Against Mandatory Requirements

Before comparing cost or convenience, eliminate options that fail mandatory requirements. An easy-to-implement option that fails to uphold the invariant does not become acceptable simply because it scores well on other criteria.

### 6.1. Example with Budget Contention Threat T4

| Option | When Can It Uphold the Budget? | Limits or Costs to Examine |
| --- | --- | --- |
| Disable button and prevent double-click | Insufficient against multiple callers | UX aid only |
| Read balance then write in default transaction | Sufficient only if isolation level and contention handling actually guard the condition | Cannot be inferred merely from having a transaction |
| In-memory lock within one process | Coordinates only threads using the exact lock in that process | Insufficient across multiple instances and other write paths |
| Row lock on budget inside transaction | When all relevant flows lock the exact record, check under lock, and write consistently | Lock waits, deadlocks, lock ordering, and long transactions |
| Conditional update | When condition and budget change execute atomically at authoritative store | Must check updated row count and protect related steps |
| Optimistic locking via version | When update detects concurrent change and caller re-evaluates facts | Conflicts, bounded retries, never reuse stale conclusions |
| Appropriate serializable transaction | When all related operations participate in that model and failures retry properly | Cost and behavior depend on DBMS and workload |
| Idempotency key | Blocks resubmitting the same key per contract | Two different keys or two different cases can still race |
| Rate limiting | Reduces request frequency partially | Two requests can still suffice to break the invariant |

Distributed locks must be evaluated with the same rigor: what happens when lock leases expire, processes pause, or a write path bypasses the lock? Having a lock service does not prove data cannot be corrupted.

### 6.2. One Choice for the Illustrative Architecture

Suppose the budget is represented by one record per tenant, payment, and currency. The team selects a **conditional update** to reserve funds, because the condition resides on one row and updated row counts can be checked.

PostgreSQL SQL example:

~~~sql
UPDATE refund_budget
SET pending_minor = pending_minor + :amount_minor
WHERE tenant_id = :tenant_id
  AND payment_id = :payment_id
  AND currency = :currency
  AND :amount_minor > 0
  AND :amount_minor <= refundable_minor - refunded_minor - pending_minor;
~~~

Proceed only when the updated row count equals 1. Placeholders represent bound parameters, not SQL string interpolation.

With the example numbers:

~~~text
C = 1,000,000
S =   200,000
P =   300,000
R =   450,000
~~~

One successful reservation updates P to 750,000, leaving 50,000 for new claims. The competing 450,000 request must be rejected against that same budget.

To conclude this option fits, all of the following are also required:

- Unique key accurately identifies the budget row by tenant, payment, and currency.
- Value domains, numeric bounds, and appropriate constraints are upheld.
- Every path increasing, decreasing, or using budget follows the same model.
- Hold record, refund command, and counter change reside in the same transaction.
- Failure in a subsequent step rolls back local changes.
- Other budgets, such as line-item entitlements, are protected correspondingly.

If the invariant spans multiple records or more complex conditions, row locking or a different transaction design may fit better. Do not force one UPDATE statement onto every case.

### 6.3. Why Not Add Every Concurrency Mechanism at Once?

Row locks, versioning, and conditional updates can work together when each has a clear goal. Yet adding all of them without defining contracts can create multiple error paths, complex lock ordering, and confusing retries.

Pick one primary mechanism to uphold the invariant at the authoritative store, then add constraints or checks offering distinct value. For example, a unique constraint enforcing one command per decision solves uniqueness; it does not duplicate the aggregate budget condition.

## 7. Choosing a Combination Covering Remaining Threats

In the illustrative architecture, the budget update addresses a core part of T4. The other threats require corresponding controls.

| Threat | Selected Control | Enforcement Point |
| --- | --- | --- |
| T1: wrong target | Verify actor, tenant, and case–payment–transaction relations | Business service and scoped queries |
| T2: wrong amount or content | Server-derived amounts; approval bound to snapshot or revision | Decision creation and pre-execution |
| T3: skipped workflow | Conditional state transitions, check decision still valid | Execution-claiming operation |
| T4: exceeded budget | Atomic reservation on shared budget | Authoritative database |
| T5: duplicate effects | Request idempotency, unique per decision, stable external command ID | API, data layer, worker, and integration |
| T6: unknown outcome | Pending state, preserve hold, query and reconcile | External command orchestration |
| T7: bypass paths | Restrict write privileges, share primitives, test all paths | APIs, jobs, batches, and admin tools |

This is one combination for the stated assumptions. Not every system needs the identical component layout, but you must be able to explain which property is upheld where.

### 7.1. Object Authorization and State Machines Answer Different Questions

Object-level authorization answers whether the actor may operate on that case. A state machine answers whether the action is valid at that point and status.

A legitimate case owner still cannot execute before approval. An approved case still cannot be executed or viewed by an arbitrary caller lacking corresponding privileges.

If separation between requester and approver applies, verify identities and relationships per policy—not just a generic role check.

### 7.2. Binding Preserves Decision Meaning

An approval decision should cover tenant, target object, monetary content, and relevant versions. When changing amount, payment, recipient, or line items, define whether re-approval is required under policy.

An `approved=true` flag is insufficient if content can change afterward. Hashing helps only when references are protected and schemas cover the right facts; it does not create approval authority by itself.

### 7.3. Idempotency and Uniqueness Both Need Clear Contracts

An idempotency key requires scoping to actor or caller, tenant, operation type, and payload fingerprint. Same key with different payload must be handled as a conflict.

A unique constraint per decision guards against new request keys. If business rules allow one decision to be used multiple times within a limit, model used and reserved amounts rather than forcing single-use uniqueness.

Request-key retention duration must not be the sole limit on financial effects. Entitlements outliving caches still need corresponding persistent business constraints.

## 8. Java Illustration: Placing Controls at Business Boundaries

The snippet below is **skeleton code**, not a standalone runnable application. Repositories, transactions, and budget primitives must be implemented according to the chosen contracts.

~~~java
record ExecuteRefundCommand(
        String returnCaseId,
        String idempotencyKey) {}

record RefundReceipt(
        String executionId,
        String status) {}

public RefundReceipt executeRefund(
        ActorContext actor,
        ExecuteRefundCommand command) {

    validateCommand(command);

    return transactions.required(() -> {
        var returnCase = returns.lockByTenantAndId(
                actor.tenantId(), command.returnCaseId());

        permissions.requireCurrentRefundCapability(actor, returnCase);

        var scope = operationScopes.forRefund(actor, returnCase);
        var replay = idempotency.claimOrReplay(
                scope,
                command.idempotencyKey(),
                fingerprints.forRefund(command));

        if (replay.isPresent()) {
            return replay.get();
        }

        var approval = approvals.loadFor(returnCase);
        approval.requireValidAndBoundTo(returnCase, serverClock.instant());
        returnCase.requireReadyForExecution();

        var allocation = refundPolicy.resolveApprovedAllocation(
                returnCase, approval);

        refundRights.reserveOrThrow(returnCase, allocation);
        refundBudgets.reserveOrThrow(
                actor.tenantId(), returnCase.paymentId(), allocation);

        var execution = refunds.createUniqueForDecision(
                approval.id(), allocation);

        returns.markExecutionPending(returnCase, execution.id());
        outbox.appendRefundRequested(execution.id());

        var result = new RefundReceipt(
                execution.id(), "REFUND_PENDING");

        idempotency.complete(scope, command.idempotencyKey(), result);
        return result;
    });
}
~~~

Points to prove in implementation:

1. Actor is authenticated and has an appropriate relation to the target; client cannot pass trusted context directly.
2. Amounts come from server facts and finalized entitlements, never accepted as final decisions from the request.
3. Locking the return case keeps binding checks and status transitions consistent. It does not replace the shared budget primitive across other cases.
4. Line/quantity entitlement holds and monetary holds are atomic by design. All related changes roll back if a later step fails.
5. Decision uniqueness and state machine prevent creating extra commands using a new request key.
6. Idempotency uses storage with unique constraints, handling same-key/different-payload conflicts and concurrent requests.
7. If contention aborts the transaction, the outer layer terminates that transaction before re-reading or retrying.
8. Pre-replay permission checks are not conflated with state conditions meant only for creating new effects; valid retries are not rejected just because the first attempt transitioned state.
9. Outbox, refund command, budget hold, and local result commit together.
10. The `REFUND_PENDING` result reflects pending status, without claiming the provider completed the refund.

Method names are not proof of effectiveness. Tests and storage-contract verification are required, especially across multiple instances and write paths.

## 9. Choosing Failure Behavior Is Also Selecting Controls

"Fail closed" must be specified per action, not just throwing errors everywhere.

| Failure Scenario | Behavior to Specify |
| --- | --- |
| Cannot verify required privilege | Do not create new effects by defaulting to allow |
| Cannot load approval | Wait or reject per contract, never treat as approved |
| Budget reservation fails | Create no refund command and leave no partial holds |
| Worker redelivers message | Continue the same command by state, never create a new command |
| External call times out | Keep outcome unknown and reconcile, never auto-release money |
| Consumer updates arrive late | Apply versioning rules or wait per validity requirements |
| Transaction conflicts | Retry within bounds using re-evaluated facts |

Rejecting every operation on error can also cause harm. For example, the system may stop creating new commands while still needing to read statuses and reconcile already dispatched commands.

A manual handling path is valid only with its own authority, facts, history, and bounds. Do not use it as a fallback that skips all checks whenever the primary system fails.

## 10. Outside Transactions Requires a Different Set of Controls

The payment provider does not participate in the local transaction in this example. Therefore, you must guard the gap between stored intent and external effect.

An illustrative flow:

1. Transaction creates the command, reserves budget, and writes the outbox.
2. Worker reads the authoritative command and uses a stable external ID.
3. If the provider supports suitable idempotency, every resend of the same command uses the same key per that contract.
4. Confirmed success transitions the hold to refunded, exactly once in the internal ledger.
5. Confirmed final failure releases the hold per policy.
6. Unknown outcomes continue to be queried or reconciled.

Outbox alone does not create exactly-once effect semantics. If the provider lacks a needed capability, adjust orchestration, verification, or exception handling; do not assume retries are always safe.

Upon success for amount R:

~~~text
P' = P - R
S' = S + R
~~~

Total used and reserved budget remains unchanged at this step. Upon confirmed final failure, reduce the hold exactly once. Duplicate or out-of-order webhooks must not deduct, add, or release the same amount again.

## 11. Comparing Options That Satisfy Invariants

Only after eliminating options failing mandatory requirements do you compare the remaining ones in context.

| Criterion | Practical Question |
| --- | --- |
| Protection scope | Does it cover every path producing the same effect? |
| Assumptions | Which facts, write privileges, or architectural conditions must always hold? |
| Consistency | Does the property hold under concurrency, retries, and partial failures? |
| Performance | Does it cause hot-row contention, long transactions, or excessive retries? |
| UX | Does it block falsely, force unnecessary approvals, or confuse users about status? |
| Operations | Who monitors, handles alerts, reconciles, and resolves exceptions? |
| Rollout | Is it compatible with legacy data and transition phases? |
| Verifiability | Are there tests or strong enough evidence for the property to uphold? |

Do not use a convenient weighted total to trade away a mandatory security condition. A fast, cheap option that still permits over-refunding is not equivalent to one that upholds the invariant.

### 11.1. Comparing Row Locks vs. Conditional Updates

If all budget conditions live on one row, conditional updates often yield an easy-to-test contract: update exactly one row or reserve nothing.

If a decision requires reading and mutating multiple related objects, locking in a deterministic order may express the operation more clearly. In exchange, you must control transaction duration and handle deadlocks.

Optimistic locking can fit when contention is low enough and callers re-evaluate safely. Under heavy contention, retries can create load or poor UX; measure under representative workloads.

There is no default choice for every system. What is mandatory is proving the option upholds the same property, then choosing based on cost and real operational constraints.

### 11.2. Controls Adding Friction Need Justification

An extra confirmation or approval step may fit high-value benefits, changing payout recipients, or policy edits. Applying it indiscriminately to every action increases support burden without blocking concurrency bugs.

Similarly, rate limiting helps when threats include resource consumption or loss velocity. It must not be added as a substitute for a budget primitive.

If a threshold must be set, know the protection goal and calibration data. Arbitrary thresholds easily block legitimate users while still allowing a single severe erroneous effect.

## 12. Recording a Verifiable Control Decision

A short template avoids decisions existing only in verbal discussions.

### 12.1. Budget Control Card Example

~~~text
ID:
  C-BUDGET-01

Threat:
  Multiple individually valid requests jointly exceed refund budget.

Property:
  Never accept a new hold R if S + P + R > C.

Scope:
  All refund execution paths sharing the same payment, tenant, and currency.

Enforcement point:
  Authoritative budget record inside local transaction.

Chosen mechanism:
  Conditional update, checking updated row count,
  in the same transaction as hold and refund command.

On failure:
  Create no new command; roll back related local changes.

Dependencies:
  Proper unique key, valid numeric domains, all write paths follow model.

Evidence:
  Concurrency, rollback, retry, and post-commit ledger tests.

Not covered:
  Object-level authorization, correctness of funding source,
  approvals, and out-of-transaction effects.

Complements:
  Dedicated controls for authorization, binding, uniqueness, and reconciliation.
~~~

Such a card lets reviewers ask the right question: if an admin job can edit `pending` directly outside the model, C-BUDGET-01's assumptions no longer hold.

### 12.2. Record Rejected Options When Helpful for Explanation

No need to recount entire meeting transcripts. Record only alternatives that clarify an important tradeoff.

Example:

~~~text
Did not choose single-process lock:
  Multiple instances and workers write concurrently.

Did not use idempotency as sole budget control:
  Two distinct cases still share the same budget.

Chose conditional update:
  Primary invariant resides on one authoritative row.

Re-evaluation triggers:
  Budget splits across services or gains multi-row conditions.
~~~

Recording re-evaluation triggers prevents a decision from living on forever after architecture has changed.

## 13. Effectiveness Evidence Must Map to Each Threat

| Threat | Tests or Evidence Required | Observed Outcome Required |
| --- | --- | --- |
| T1: wrong target | Different customer, tenant, or relation; mismatched IDs | Neither writes data nor returns unauthorized data |
| T2: altered content | Modify amount, payment, or affecting fields post-approval | Cannot execute using old approval |
| T3: skipped step | Invoke directly from ineligible status | No new financial command or hold |
| T4: concurrency | Synchronize two requests at shared budget reservation | Total accepted claims stay within limit |
| T5: resubmission | Same key, different key, duplicate messages, and two workers | Exact permitted number of commands and business effects |
| T6: unknown outcome | Provider executes but response is lost | Hold remains intact and no unintended new command |
| T7: bypass paths | Call legacy APIs, batches, jobs, and relevant admin tools | Same invariant or a controlled exception workflow |

Additional tests often needed:

- Inject failure after reserving budget but before creating command to verify rollback.
- Inject failure after commit but before sending outbox to verify intent is not lost.
- Deliver duplicate or out-of-order webhooks to verify state transitions.
- Have two distinct cases reference the same payment, rather than retrying only the same case.
- Test numeric boundaries, currencies, quantities, and rounding.
- Test revoked privileges or expired decisions per policy.

For Java, unit tests with mocks can verify certain call branches. They do not prove database locking works or unique constraints hold under contention. Those properties require integration tests against representative storage semantics.

Do not inspect only the response. Inspect commands, holds, statuses, ledger entries, outbox, and effect counts at a simulated provider.

### 13.1. Completion Criteria Should Be Written Upfront

A statement like "added validation" is not a completion criterion for duplicate-spend threats.

You can write:

~~~text
With 500,000 remaining budget and two competing 450,000 requests,
two holds cannot both commit successfully.

If a local step after reservation fails,
no orphaned hold or partial command remains committed.

If the same decision is resent with a new request key,
no additional financial command is created.

If external effect outcome is unknown,
budget is not released to create another command against policy.
~~~

These criteria specify what must be proven without forcing tests to mirror implementation structure.

## 14. Implementing, Observing, and Revisiting Selections

A selected control has not yet reduced risk. Distinguish:

~~~text
selected
  -> implemented
  -> deployed
  -> verified in scope
  -> observed and maintained
~~~

### 14.1. Legacy Data and Transition Phases

Before adding unique constraints or changing budget models, there may already exist:

- Duplicate commands.
- Holds mismatching totals.
- Unknown statuses from providers.
- Records lacking revisions or bindings.
- Legacy write paths still active during rollout.

You need a cleanup and migration plan preserving data meaning. Do not delete financial history or drop constraints just to make a migration pass without explaining discrepancies.

If both old and new paths run together, know where the invariant is upheld during transition. A control active only after every instance updates does not protect partial rollout.

Rollback must also be evaluated: reverting to old code may remove budget guards or fail to understand new data.

### 14.2. Observing the Right Properties

Useful signals for the example:

- Budget reservation rejection counts and reasons.
- Version conflicts, lock waits, deadlocks, and retry counts.
- Commands stuck in unknown outcome too long.
- Holds mismatching pending commands.
- One decision linked to multiple commands outside policy.
- Effects untraceable to a valid approval.
- Admin paths making changes outside chosen primitives.

Never log credentials, full tokens, or unnecessary sensitive data. Use controlled identifiers and references for traceability.

A spike in rejections could indicate abuse, buggy retries, or design causing false positives. Investigate context before concluding.

### 14.3. When Must Controls Be Reselected or Adjusted?

- New assets, benefits, or actors appear.
- Limits or transaction values increase.
- Moving from single instance to multiple instances.
- Splitting data into another service.
- Adding batches, jobs, or admin tools.
- Provider changes idempotency or query capabilities under contract.
- Evidence shows controls are bypassed or causing operational failures.
- Assumptions on the control card no longer hold.

Do not keep a solution merely because it once fit. Nor replace the whole mechanism when new facts affect only a small piece; update the exact scope and re-verify affected properties.

## 15. Choices That Easily Create a False Sense of Protection

| Choice | Why Is It Insufficient? | Follow-up Questions |
| --- | --- | --- |
| Add auth to every endpoint | Valid actors can still abuse | Which object authorization and invariants are upheld? |
| Check only non-negative numbers | Positive values can still break policy | Who determines authoritative values? |
| Add transaction annotation | Does not define contention handling | How are conditions checked and updated atomically? |
| Use idempotency keys | Covers only the same key per contract | What if a new key or another case uses the same benefit? |
| Add rate limits | Does not prove money or state correctness | Is there a hard budget or constraint? |
| Require manual approval everywhere | Does not stop workers executing duplicates | How are decisions bound and consumed? |
| Add logs and alerts | May only detect after the effect | What prevents or limits before then? |
| Lock in JVM | Does not cover multiple instances | Where is shared data protected? |
| Trust internal systems | Jobs and admin tools may use different write paths | Do all effect-producing paths share the same contract? |
| Stack identical layers | May fail together on one fact or bypass flag | Which additional abuse path does each layer cut? |

## 16. Self-Check Exercises

### Exercise 1: One Threat, Multiple Options

Each payment's budget resides on one row. Two requests for different cases can jointly reserve beyond remaining funds. The team suggests adding CAPTCHA or idempotency keys.

**Suggested answer:** those two measures do not directly uphold the aggregate invariant. An atomic primitive on the shared budget is required. Idempotency remains valuable for retries as a complement, not as the sole budget control.

### Exercise 2: Is Locking the Case Enough?

The service locks each return case before processing. Two different cases reference the same payment.

**Suggested answer:** locking two different cases creates no mutual contention on the shared budget. You must reserve or lock the exact payment budget, while maintaining line-item and decision limits if applicable.

### Exercise 3: Does Manual Approval Prevent Double Refunds?

A manager properly approves a case. Due to a lost response, two workers both send commands to the provider using two new IDs.

**Suggested answer:** approval addresses eligibility permission, not execution uniqueness. You need a stable business command, per-decision uniqueness, state preconditions, and deduplication or reconciliation under the external contract.

### Exercise 4: Old Solution After Service Split

Previously budget and commands shared one database. After splitting services, the team kept the description "everything is protected by transactions."

**Suggested answer:** the transaction boundary assumption changed. You must reselect mechanisms for reservation, confirmation, messaging, partial-failure handling, and reconciliation. Local transactions still carry value inside each boundary but do not protect the full chain automatically.

## 17. Key Takeaways

Control selection starts from a prohibited outcome and an invariant to uphold, then identifies actors, authoritative facts, and enforcement points. Technology names or check counts do not prove effectiveness.

A sufficient control set must cover authorization, decision content, state, contention, duplicate effects, and out-of-transaction failures within threat model scope. Each piece must have a failure contract and corresponding test evidence.

The core question is: **Which property does this control uphold, where, under what assumptions, and what evidence proves the abuse path was genuinely blocked or its impact reduced?**

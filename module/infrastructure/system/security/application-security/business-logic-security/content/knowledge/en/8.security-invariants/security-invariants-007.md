# Invariant ownership

## 1. What is invariant ownership?

An **invariant** is a condition that must hold across the observable states defined by a system model. For example, total refunded amount plus the amount currently reserved for refunds must not exceed a payment's valid budget.

**Invariant ownership** defines who is accountable for that condition's meaning, which component holds authority to decide related state changes, and what mechanism forces every write path to preserve the condition.

An invariant lacks full ownership if the orders team assumes the payments team checks it, while the payments team trusts requests from orders were already checked. Both sides may fulfill their imagined contracts while the combined outcome fails.

In the **Security Invariants** chapter, ownership turns business security requirements from descriptive sentences into implementable, testable, and operable responsibilities. This lesson connects ownership to object-level authorization, state machines, transactions, idempotency, and testing bypass paths.

After this lesson, you will be able to:

- Separate policy decision-making, source-of-truth custody, enforcement, and operations responsibilities.
- Choose aggregate or service boundaries matching data that must stay consistent together.
- Determine which write paths must traverse the owner and which may only read projections.
- Design cross-owner contracts when a workflow spans multiple domains.
- Spot missing, split, or unsafely transferred ownership.
- Write specifications and tests proving components cannot grant off-scope mutations.

The running example uses a hypothetical refund flow. Rules are choices for a learning model, not universal financial policy.

## 2. Distinguish different meanings of "owner"

### 2.1. Invariant owner differs from resource owner

A customer may own an order under application authorization. That does not make the customer the authority deciding refund budget formulas or editing settled-refund counters.

Likewise, a team operating a database table may lack the business context to define the rule itself. Distinguish at least:

| Responsibility type | Question to answer | Illustrative example |
| --- | --- | --- |
| Business policy | What must hold, and what are valid scope and exceptions? | Product and finance operations define refund budget rules |
| Technical decision authority | Which component accepts or rejects spending the budget? | Refund Ledger domain controls fund reservation decisions |
| Authoritative data source | Which records serve as grounds and who may write? | Payment ledger and active refund intents |
| Implementation maintenance | Who updates code, schemas, contracts, and tests? | Payments domain engineering team |
| Operations and remediation | Who receives alerts, reconciles, and resolves error states? | Operations team granted matching responsibilities and tools |

One team can cover multiple roles, yet each role must still be identified. Ownership does not necessarily mean one individual does everything; clear decision owners and coordination mechanisms are required when responsibilities split.

### 2.2. Accountability without control is insufficient

If the Refund Ledger team is held accountable for "never over-refunding" while other services can edit the budget table or call providers directly, they do not control the entire condition they are asked to protect.

Conversely, if a component can disburse money without any team accountable for rules, tests, and incidents, technical authority lacks corresponding accountability.

Ownership must connect three elements: **accountability, authority, and verifiable evidence**.

### 2.3. An owner is a logical boundary, not necessarily a single process

A domain can run across multiple instances and shard by tenant or payment. Those instances still belong to the same logical owner if they follow the same write protocol, data source, and decision contract.

Calling a service the owner does not stop two instances from spending the same budget concurrently. Locking, conditional updates, versioning, or appropriate coordination must still guard contention on the exact business key.

## 3. Example: who holds the "no over-refund" condition?

### 3.1. Hypothetical rules and scope

The system includes these domains:

- **Orders:** order contents, accepted values, and progress-display data.
- **Returns:** return cases and eligibility decisions per policy.
- **Refund Ledger:** refund intents, reserved amounts, and confirmed outcomes.
- **Payment Connector:** technical integration with the payment provider.
- **Support:** staff tooling invoking authorized operations.

In this example, one VND payment funds multiple refund requests. Split-tender payments, chargebacks, and other adjustments are excluded. Each approved refund decision has at most one execution intent.

Budget invariant:

```text
For every (tenantId, paymentId, currency):

  confirmedRefund + reservedRefund <= capturedAmount

  confirmedRefund >= 0
  reservedRefund >= 0
```

`reservedRefund` includes intents in flight or with unknown outcomes while still capable of producing effects. It does not count only refunds that already returned success.

### 3.2. Assignment by decision

| Rule or data | Decision owner in model | How other components interact |
| --- | --- | --- |
| Return eligibility, approved refund amount | Returns and relevant business policy | Emit decision with ID, contents, and scope |
| Which payment actually captured funds | Payments domain via source verification | Refund Ledger consumes verified basis |
| Remaining budget reservable for refunds | Refund Ledger | Callers send requests; never decrement counters directly |
| One decision creates only one refund intent | Refund Ledger within chosen scope | Retries reference the same decision |
| Dispatch commands and inspect provider responses | Payment Connector per contract | Report results bound to exact intent; never allocate budget itself |
| Display "refunding" or "refunded" | Orders/Support projections | Read events or APIs; never authorize spending from copies |

The budget owner must not skip verifying decision provenance. The eligibility owner likewise has no authority to disburse beyond captured funds. A workflow can involve multiple decisions, each with its own accountability boundary.

### 3.3. Signs of missing real ownership

Suppose Orders and Support each keep their own `remainingRefund` variable. Both see 1,000,000 VND left and send 800,000 VND refunds. If Payment Connector trusts that callers checked, it may disburse 1,600,000 VND total.

Having two checks does not mean having one consistent decision. The gap is lacking a single coordinator claiming budget against the same source of truth.

## 4. Choosing boundaries sufficient to preserve invariants

### 4.1. Start from data that must participate in the same decision

Reserving refund budget requires knowing captured amount, refunded amount, reserved amount, and existing intents. If each refund request holds its own copy of remaining funds, no request holds sufficient authority to guard the shared total.

Therefore, in this model, the coordination key sits at payment and currency—not merely at refund request ID. Distinct requests spending from one source must meet at the same budget decision.

A helpful question is:

> Which component can read sufficient decision data and persist related changes under a consistent protocol while blocking bypassing writes?

### 4.2. Aggregate roots organize ownership in code

In domain-driven design, an aggregate defines a consistency boundary and the aggregate root serves as the entry point mutating internal state under its rules. This prevents modifying child entities independently and breaking shared conditions. [Source: Microsoft — Design a microservice domain model](https://learn.microsoft.com/dotnet/architecture/microservices/microservice-ddd-cqrs-patterns/microservice-domain-model).

For instance, `RefundBudget` can expose `reserve`, `confirm`, and `releaseAfterVerifiedFailure` operations instead of letting callers directly set `reservedRefund` or `confirmedRefund`.

You do not have to create one microservice per invariant. A module inside a monolith can hold this boundary equally well. What matters is write authority, protocols, and accountability—not service count.

### 4.3. Do not cram every rule into one giant component

Refund Ledger need not judge whether a customer's return meets quality policy if Returns owns that decision. It must verify trustworthy provenance, matching target object, valid amount, and usability conditions.

If an invariant truly spans multiple independent sources, design a coordination contract or revisit boundaries. Never solve it with a `ValidationService` reading every table while lacking control over writes.

### 4.4. Shared validators do not become owners automatically

A shared library helps callers interpret the same rules. Yet callers may run stale versions, stale data, or run concurrently.

Shared validators fit reuse, early feedback, or defense-in-depth. If each caller still decides independently from its own copy, the global invariant lacks a consistency mechanism.

## 5. Every mutation path must meet the same decision mechanism

### 5.1. Map entry paths before declaring an owner

```mermaid
flowchart LR
    UI[Customer API] --> APP[Refund request operation]
    SUPPORT[Staff tooling] --> APP
    BATCH[Batch or integration] --> APP
    APP --> AUTH[Verify actor and source decision]
    AUTH --> OWNER[Refund Ledger owns budget]
    OWNER --> STORE[Transaction and authoritative store]
    STORE --> OUTBOX[Outbox]
    OUTBOX --> CONNECTOR[Payment Connector]
    CONNECTOR --> PROVIDER[Provider]
    CONNECTOR --> RESULT[Verified outcome]
    RESULT --> OWNER
```

The diagram shows logical flow; not every box needs to be a separate deployed service. The outcome path returns to the owner because confirming success or releasing budget also mutates the invariant.

Paths to audit include legacy endpoints, internal APIs, retry jobs, imports, repair tools, callbacks, event replays, and migrations. An owner called only on the happy path leaves the remaining branches unguarded.

OWASP recommends mapping sensitive operations to every entry point that can trigger them. Here, that checks that mutation rights are not left open via a side branch. [Source: OWASP Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

### 5.2. Reading replicas grants no source write authority

Orders can cache `refundStatus` for fast rendering. It must not increment `confirmedRefund` or decrement `reservedRefund` on the primary source merely because a screen needs a status update.

A replica may suffice for reporting while being unfit to authorize spending. Name types, design APIs, and scope data privileges so engineers know which is the decision authority and which is a projection.

### 5.3. Block direct writes at appropriate layers

In code, avoid public setters on counters and do not let other modules invoke the owner's repository arbitrarily. In databases and infrastructure, scope write permissions so other services cannot edit budget tables directly or invoke providers outside authorized intents.

`private` in Java does not stop someone holding database write credentials. On the other hand, not every class inside one process is an adversarial organization. State realistic protection boundaries: accidental calls, unauthorized API paths, compromised service accounts, or underlying admin privileges.

If direct repair tools exist, make them recognized mutation paths with distinct authorization, conditions, and reconciliation. Never let them bypass all rules while claiming invariants hold solely via the domain model.

### 5.4. Multi-layer checks remain valuable

UIs and adapters can validate early for fast feedback. Databases can enforce non-negativity or unique keys. Outcome consumers can verify provenance and scope.

Those layers reinforce the owner. Avoid letting each layer independently grant the same entitlement from differing truths, or letting the owner skip checks on the assumption an earlier layer ran them.

## 6. Orchestration example: owner receives and reserves budget

### 6.1. Operation contract

Caller commands need only reference a policy-accepted refund decision. Amount, original payment, beneficiary, and currency must be fetched or cross-checked from the trusted decision.

The owner must enforce:

- Is the caller authorized to request this action on the target object?
- Is the source decision authentic, consistent in content, and usable for a new request?
- Does an intent already exist for this decision, and does content match?
- Is budget actually sufficient at write time?
- If a persistence step fails, is any partial reservation rolled back?

### 6.2. Java-style pseudocode

The snippet illustrates responsibility placement, not compilable code with full interfaces. `tx`, `decisions`, `budgets`, `access`, `eligibility`, `intents`, and `outbox` represent contract components in the example, not a specific framework API.

```java
RefundReceipt requestRefund(VerifiedCaller caller, RefundCommand command) {
    // Load from verified source; never trust client-supplied amount/payment.
    VerifiedRefundDecision decision =
            decisions.loadTrusted(command.decisionId());

    return tx.required(() -> {
        // Lock on shared funds source, not merely refund request ID.
        RefundBudget budget = budgets.lock(decision.paymentKey());

        access.requireCanRequest(caller, decision, budget.key());

        RefundIntent existing = intents.findByDecision(
                decision.tenantId(), decision.id());

        if (existing != null) {
            existing.requireSameDecision(decision);
            return RefundReceipt.from(existing);
        }

        eligibility.requireUsableForNewIntent(decision, budget);

        // Domain operation preserves budget formula with no bypass flag.
        budget.reserve(decision.amountMinor());

        RefundIntent intent = RefundIntent.prepare(
                decision, caller.actorReference());

        budgets.save(budget);
        intents.insert(intent);
        outbox.append(RefundRequested.from(intent));

        return RefundReceipt.from(intent);
    });
}
```

Component requirements must be explicit:

1. `VerifiedCaller` comes from authenticated context, including service identity and delegated principal if any.
2. `paymentKey()` includes tenant, payment, and currency; object permissions must match that key.
3. `budgets.lock` represents real concurrency synchronization, not just a method name.
4. `reserve` rejects invalid or over-limit amounts regardless of whether the caller is staff or admin.
5. Under a one-decision-one-intent model, `intents.insert` enforces uniqueness on `(tenantId, decisionId)` and required fields.
6. Saving budget, intent, and outbox share the same transaction. Intent insert failures must roll back reserved funds.
7. Receipts for new intents indicate accepted/reserved budget, not that the provider completed the refund.

Never use `ON CONFLICT DO NOTHING` and commit subtracted budget without a matching intent. Never return cached results to unauthorized callers merely because they know a decision ID.

### 6.3. Logical owners still need concurrency protection

With 1,000,000 VND left, two instances can concurrently receive 800,000 VND requests. Sharing a service name or class does not stop races.

Locking, conditional updates, or appropriate versioning/isolation on the shared source are required. Other mutations affecting budget, such as confirmation or release, must obey that same protocol.

If the model adds per-line-item or per-decision budgets, coordinate those limits too. Enforcing total per payment must not permit refunding the same line-item entitlement repeatedly just because other items still have capacity.

## 7. Contracts between owners

### 7.1. Transfer scoped decisions, not an `approved` flag

Returns can issue a decision containing:

```text
decisionId, issuer, and decision version
tenantId, orderId, paymentId
accepted amount, currency, and allocation
policy-defined payout destination
source content revision
requester, approver if required, and policy basis
validity or cancellation conditions
```

Transport/storage contracts must protect provenance and content integrity per architecture. A boolean or self-declared header cannot replace issuer verification and scoping.

Refund Ledger verifies that the decision was issued by the right authority for that purpose. It never lets the issuer arbitrarily alter captured totals or wipe refund history.

### 7.2. Decision cancellation needs clear semantics

Suppose Refund Ledger reads a decision as approved, and immediately afterward Returns revokes it. If both sides only exchange async events, reservations and revocations do not inherently share a single atomic order.

Pick a realistic contract, such as:

- Finalized decisions remain valid for valid admissions; post-admission withdrawals go through dedicated cancellation/remediation flows.
- Or decisions remain revocable up to a defined point, requiring an authority consumption/claim protocol and synchronization so revoked bases are rejected.

The second option may demand stronger boundaries or coordination protocols. Simply calling an "is still valid?" API and writing elsewhere still leaves a gap between check and action.

The pseudocode above holds only if `eligibility` and the source protocol satisfy the chosen validity contract. A check interface does not solve distributed coordination on its own.

### 7.3. Process owners do not automatically own all data

An orchestrator can track Returns → Refund Ledger → Connector steps and coordinate errors. That does not grant it permission to write directly to each domain's ledger or skip object authorization.

Domain owners retain authority to reject commands failing their conditions. When a step fails, the orchestrator must know which steps committed, which remain unknown, and which compensations are genuinely permitted.

## 8. Ownership does not end at event emission

### 8.1. State and outbound intents must stay consistent

If the ledger reserves funds while the execution event is lost, work stalls. If the event publishes while the reservation transaction rolls back, the receiver may execute an unaccepted intent.

The transactional outbox pattern bridges local writes and outbound event intents within the same transaction. Receivers still require proper deduplication because delivery can repeat. [Source: AWS — Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

Connector executes only intents from accepted sources within its scope. It must never treat any message containing a `refundId` field as standing spending authority.

### 8.2. Owner receives outcomes and settles budget

Upon verified success, Refund Ledger shifts reserved amount to confirmed amount, bound to the exact intent and only once. Upon final failure with no chance of late success, the owner releases the reserved amount.

Timeouts show only that one side stopped waiting. Connector must not delete reservations or mint another intent while outcomes remain unknown. The owner retains unknown state and evidence for reconciliation.

External providers have their own idempotency, lookup, and key-retention limits. An internal owner cannot guarantee once-only external effects alone if the receiver's protocol lacks support and recovery paths are missing.

### 8.3. Sagas do not automatically enforce hard limits

A saga can coordinate steps and compensations under a designed model. If two places disburse money beyond the source and compensate afterward, "never exceed" was already broken during that window.

Hard limits require upfront budget claims or allocation protocols preserving the limit. Pattern names do not replace invariant reasoning.

### 8.4. When multiple places must allocate budget

Spending authority can be partitioned into finite slices for processing branches. For example, a 1,000,000 VND source issues at most 1,000,000 VND total in sub-budgets; each branch enforces its local limit under a clear protocol.

Returning unused slices, revocation, and reallocation must never duplicate spending authority. The old branch must lose ability to spend transferred slices. This changes the enforcement mechanism while still requiring ownership and evidence over root and sub-budgets—not each service holding a full copy of the source.

## 9. Policy changes and ownership handovers

### 9.1. Ownership must be documented as part of design

For each invariant, name business owner, enforcement component, maintaining team, and operational owner. Documentation should also identify data sources, write paths, dependencies, and related tests.

A team name on a roster is insufficient without knowing which decisions they own. During team reorganizations, preserve accountability and implementation-change rights, not merely alert routing recipients.

Changes impacting ownership include adding endpoints, splitting services, migrating databases, onboarding providers, changing refund policies, supporting split payments, or introducing operational tools.

### 9.2. Changing formulas changes business contracts

Adding a new budget type or adjustment requires defining semantics, source data, and effects on open intents. Never update formulas in one service while leaving others running old versions without a compatibility plan.

Policy versions explain which rules governed accepted decisions. Never recompute all history with current settings and treat differences as violations by past actors.

Migrations are also state-transition paths. Verify initial data, post-migration state, and continuity of already-committed work.

### 9.3. Transferring ownership must preserve write control and history

A plan moving Refund Ledger to a new component must address at least:

1. Define transfer scope by business key and handover timestamp or version.
2. Choose how to stop/drain legacy write paths or coordinate controlled handover.
3. Migrate confirmed, reserved, unknown states, intents, and needed deduplication history from a consistent snapshot.
4. Reconcile formulas and links to source decisions and external outcomes.
5. Ensure old writers can no longer produce mutations or effects for transferred scopes.
6. Open new write paths and keep processing incoming outcomes by stable identifiers.

Changing routing alone fails if old workers retain write rights or keep calling providers. If using epochs/fencing to identify the active owner, enforce that version where writes and effects are actually controlled—not as an advisory header.

Never initialize `reservedRefund = 0` in the new system merely because intents lack final responses. Never let API key rotation or service swaps reset deduplication history to zero.

### 9.4. Deployment rollbacks must not roll back business effects

Rolling back code may be necessary, yet persisted data and external effects still exist. Maintain schema/contract compatibility and plans to continue accepted intents rather than restoring an old snapshot and re-spending budget.

If you cannot guarantee both sides never hold write authority simultaneously, adjust the handover plan. Controlled pauses on admitting new work beat letting two independent owners make decisions on full copies.

## 10. Operational accountability and evidence

### 10.1. Owners must be able to observe what they own

Useful records include:

```text
invariantId and policy/contract version
logical owner and business lock scope
tenantId, paymentId, currency
source decision, intentId, operationId
initiating actor and executing service identity
captured, confirmed, reserved at observation time
before/after states, outcome, reason code
external outcome references and correlation IDs
```

Keep integration secrets, tokens, and unnecessary personal data out of logs. Protect evidence against unauthorized edits/deletes; staff processing business tasks should not implicitly edit their own history.

Reconciliation must read sufficiently consistent state. Comparing totals on a lagged replica against details on a fresh primary creates false alerts. Yet reporting lag must never be used to dismiss a verified discrepancy on authoritative sources.

### 10.2. Clear alert recipients and matching remediation rights

Operations need to know who decides when reserved funds lack an intent, intents stay unknown too long, multiple outcomes arrive for one operation, or callers bypass the owner.

Runbooks must specify load shedding, freezing affected scopes, preserving evidence, and reconciling. Never tweak counters to make formulas balance before knowing whether money left externally.

When valid adjustments are needed, use authorized, justified, audited actions. Remediation tools must never become license to skip checks or replay unknown-outcome intents as though they never ran.

### 10.3. Owners are also responsible for availability

An overloaded owner can stall dependent flows. Enforce work limits, concurrency capacity, retries, and scoped queues; protect capacity to reconcile and finish older work.

When an owner is unavailable, UIs can display known progress or systems can accept queued requests under an explicit contract. Never report budget allocated when the owner has not accepted, and never let callers allocate from stale copies instead.

An invariant remains technically true when a system rejects everything. Thus, owners need operational SLOs and tests for valid flows—not just counts of blocked requests.

## 11. Testing ownership by attempting to bypass the owner

### 11.1. Test matrix

| Scenario | Outcome to prove |
| --- | --- |
| Two valid callers draw from 1,000,000 VND remaining, each requesting 800,000 VND | Total reserved never exceeds source, even across services/instances |
| Same decision sent from UI then Support with different API keys | One business intent per model; no extra funds reserved |
| Caller supplies decision from another tenant/payment | Owner rejects by scope and decision provenance |
| Caller alters amount or currency in command | Does not override accepted content |
| Same decision ID with different content | Does not return or apply outcome as the same valid decision |
| Legacy endpoint, batch, or job triggers equivalent action | Same invariant and object authorization preserved |
| Another service uses its DB account to edit ledger source | Restricted by write privileges and designed boundaries |
| Orders projection shows leftover balance from event lag | Grants no excess spending authority at Refund Ledger |
| Insert intent or outbox fails after reservation step | Transaction leaves no dangling reserved funds |
| Connector times out after external execution | Neither auto-releases budget nor creates a new execution |
| Duplicate success outcome delivered | Shifts reserved to confirmed only once |
| Source decision revocation races with admission | Outcome matches chosen validity contract and commit point |
| Message self-declaring `approved=true` reaches connector/worker | Fails provenance and intent-scope verification |
| Old writer keeps running post-handover | Produces no new writes or effects for transferred scope |
| Owner handover while `UNKNOWN` intents exist | Reserved budget and external IDs preserved; no reopened spend |
| Request with valid permissions, decision, and budget | Accepted with valid completion/recovery path |

### 11.2. Verify both architecture and behavior

Module dependency checks can catch out-of-domain code accessing internal repositories or entities against design. Database permission checks verify application credentials hold only needed privileges. Those checks supplement business tests; they do not prove formulas hold under concurrency.

Unit tests verify aggregate transitions and domain conditions. Integration tests against real databases verify locks, constraints, transactions, and rollbacks. Contract tests verify cross-domain decisions carry proper provenance, scope, and semantics.

Recovery tests should simulate restarts, timeouts, duplicate events, ownership handovers, and late outcomes. Inspect ledgers, intents, outboxes, and external effect counts rather than asserting only that a service invoked a method name.

These cases are lesson specifications, not reports that a specific implementation ran and passed. If underlying admin privileges sit outside application-level blocking, state those assumptions and corresponding governance controls explicitly.

## 12. Ownership contract template for an invariant

Example profile for the invariant examined here:

| Element | Illustrative content |
| --- | --- |
| ID | `INV-REFUND-BUDGET-001` |
| Statement | Refunded plus reserved does not exceed captured within model scope; amounts non-negative |
| Scope key | `(tenantId, paymentId, currency)` |
| Observation boundary | Committed ledger state; external effects must bind to owner-accepted intents |
| Policy owner | Refund business owners and designated change approvers |
| Logical owner | Refund Ledger domain, operated through `RefundBudget` and domain orchestration |
| Maintaining team | Team assigned code, schemas, contracts, and tests of Refund Ledger |
| Source of truth | Verified capture basis, refund intents, and accepted outcomes |
| Dependencies | Returns supplies decisions; Connector supplies outcome evidence per contract |
| Permitted operations | Reserve, confirm, safe cancel/release, and source adjustments per separate policy |
| Entry points | Identified APIs, Support, batches, outcome workers, ops tools, and migrations |
| Consistency mechanism | Shared-source write protocol, transactions, data constraints, business locks |
| Unknown cases | Retain budget reservation and reconcile on the same intent |
| Verification | Contention, retries, object permissions, rollbacks, bypass paths, and owner handovers |
| Operations | On-call owners, alerts, reconciliation, and evidence-backed remediation rights |

When applying to another feature, answer additionally:

```text
Who can mutate data affecting whether the invariant holds?
Who can cause external effects without editing the source table?
Which component holds final decision authority?
What grounds must callers supply, and what must the owner re-verify?
Which replicas are read-only?
During errors or handovers, who still retains write and spend authority?
```

An answer like "backend is responsible" is too vague. Trace from invariant to policy owner, enforcement operations, data sources, all mutation paths, and test evidence.

Invariant ownership is complete when **the accountable party holds authority to preserve the condition, other parties interact through explicit contracts, and every relevant change is verifiable**. Rules then no longer fall between teams or break along write paths nobody claims to own.

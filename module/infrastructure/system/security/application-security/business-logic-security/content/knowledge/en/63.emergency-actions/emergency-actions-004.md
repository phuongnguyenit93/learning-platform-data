# Emergency action scope — Bounding the scope of emergency actions

> In the **Emergency Actions** chapter, “scope” is the contract defining where, on what, and for how long an emergency measure is allowed to take effect. This lesson belongs to module **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY**, focusing on protecting business rules against abuse, privilege escalation, approval bypass, and duplicate execution.

## 1. Why does an emergency measure also need a business boundary?

Suppose an e-commerce system detects a group of accounts exploiting a refund calculation bug. An on-call operator wants to “stop refunds immediately”. A configuration flag `emergency=true` seems sufficient, yet leaves many questions unanswered:

- Stop refunds for which tenant, in which currency, and through which provider?
- Stop request creation, approval, dispatch to the payment gateway, or every step?
- Is a request already sitting in a queue stopped as well?
- Can a user resending the same request, a worker retrying, or an admin calling another API bypass the pause?
- Does the system continue receiving callbacks and reconciling already-dispatched refunds?
- When the emergency window ends, who decides to resume processing?

Without consistent answers to these questions, the response measure can become a new logic bug: locking out the wrong customers, allowing quota overruns, or resending an already successful refund.

**Emergency action scope** is the effective boundary of a response action. It must describe both the operator's authority and the set of effects the system will enforce. Scope is checked server-side, using authoritative data, at every boundary capable of causing business consequences.

The goal is to contain damage while preserving invariants: not exceeding the refundable amount, not impacting other tenants, not bypassing mandatory approvals, and not creating duplicate monetary effects.

## 2. Separate three kinds of scope

### 2.1. Control authority scope

This answers: **who may create, activate, expand, or lift an emergency measure?**

For example, a responder may hold refunds for an assigned tenant, but must not grant themselves refund privileges or unlock another tenant. A role named `INCIDENT_OPERATOR` does not automatically carry authority over all objects.

This authority belongs to the control plane—policy administration. Checks must cover the action, tenant, resource, measure type, and impact level the person intends to request.

### 2.2. Business effect scope

This answers: **which operations and objects are held or given special handling?**

For example: hold all refund executions in VND via provider `P1` for tenant `shop-a`. The request-creation API might continue accepting filings; dispatching new payouts to the provider must stop. Other tenants continue operating if they fall outside the scope.

This scope is enforced in the data plane—the business execution paths: APIs, workers, scheduled jobs, admin tools, and outbound dispatchers to external systems.

### 2.3. Side-effect and recovery scope

This answers: **what will the measure do to in-flight work, emitted events, and backlogged work after lifting?**

Holding an unsent command, canceling an order, reversing a ledger entry, and clawing back a completed transaction are different actions. They must not be lumped into a single “emergency” operation.

An execution hold command does not automatically cancel filings, release reserved funds, or reverse transferred money. Those changes require separate business rules.

## 3. Modeling scope as explicit data

A useful scope must address the following dimensions:

| Scope dimension | Example | Pitfall to avoid |
|---|---|---|
| Purpose and incident | `INC-204`, prevent incorrect refunds | Emergency command lacking a reason or owner |
| Control subject | Response team for `shop-a` | Treating admin privilege as system-wide authority |
| Tenant | Exactly `shop-a` | Missing tenant interpreted as all tenants |
| Business action | `REFUND_EXECUTE` | Blocking only the public URL while missing workers |
| Resource | Refunds via `P1`, in VND | Relying on attributes self-declared by the client |
| Additional conditions | Defined ID set or amount range | Unclear whether filters combine via AND or OR |
| Measure | `HOLD`, retain prior to external effect | “Disable” interpreted differently across services |
| Effective time | After the policy commits | Assuming clicking a UI button immediately blocks everywhere |
| Expiration | Review deadline after 30 minutes | Expiration automatically unleashing all risky transactions |
| In-flight requests | List dispatches authorized before cutoff | Promising cancellation of commands already at the provider |
| Recovery | Approved lift, gradual ramp, backlog check | Dumping the entire queue immediately upon lifting |
| Evidence | Version, approver, activation trail | A single log line without knowing where it applied |

### 3.1. Do not use empty values to implicitly mean global

Dangerous design:

```text
if scope.tenantId is null:
    applyToEveryTenant()
```

A missing field can turn a local containment action into a platform-wide outage. Instead, model distinct variants such as `TENANT` and `GLOBAL`, with corresponding authorization workflows. Global scope must be requested explicitly; the system never infers it from `null`, an empty string, or an unchecked `*` wildcard.

If the system only supports single-tenant scopes, reject global requests. When multiple tenants must be affected, independent scopes can be created or a separately designed and approved tenant-set type can be used.

### 3.2. Define filter combination and update semantics

The following example uses logical AND:

```text
matched = sameTenant
          AND actionInScope
          AND sameProvider
          AND sameCurrency
```

All four conditions must be true together. Do not switch the combinator to OR merely to “make configuration easier”, because doing so could block every action of the tenant or every VND transaction across the system.

Further distinguish:

- **Fixed object set:** a specific list of refund IDs. New requests do not automatically enter this set.
- **Dynamic object set:** any refund matching the filter at execution time. New requests with the same tenant, provider, and currency are also held.

If an attribute can change, specify which value is evaluated. For example, if the provider is chosen during execution routing, scope must be re-checked after route selection. Never change the route after checking scope without re-evaluating.

A fixed set is convenient for isolating a known group; a dynamic set fits when new malicious requests are still arriving. This choice must reside in the scope contract, not merely in the on-call operator's head.

## 4. Emergency scope contract example

This is illustrative data for an internal design, not a configuration standard of a specific library:

```yaml
id: ea-204-01
incidentId: INC-204
revision: 7
state: ACTIVE
ownerTeam: payment-response
purpose: Hold potentially inflated refunds
selector:
  mode: DYNAMIC
  tenantId: shop-a
  actions:
    - REFUND_EXECUTE
  providerId: P1
  currency: VND
effect: HOLD
requestedAt: 2026-11-22T03:00:00Z
policyCommittedAt: 2026-11-22T03:00:03Z
reviewDeadline: 2026-11-22T03:30:03Z
expiryBehavior: HOLD_UNTIL_REVIEW
inFlightPolicy: RECONCILE_ALREADY_AUTHORIZED_DISPATCHES
releasePolicy: APPROVED_AND_RATE_LIMITED
```

Specific meaning:

1. The scope holds refund execution for `shop-a`, in VND, via `P1`; it grants no new privileges to anyone.
2. The scope does not implicitly lock status reads, evidence recording, or reconciliation of already-sent items.
3. Whether request intake and approval continue is governed by the policies of those steps. This scope selects only `REFUND_EXECUTE`.
4. New requests matching the filter are also held. Not only records existing at activation are affected.
5. At the review deadline, the system requires further evaluation and maintains the hold per the chosen policy. It does not automatically resume payouts.
6. `policyCommittedAt` is an internal enforcement milestone. It does not guarantee that all previously authorized commands stop at the provider.

`reviewDeadline` differs from a promised auto-lift timestamp. A system choosing auto-lift must document that explicitly, along with safety conditions and failure handling when checks fail. Avoid an `expiresAt` field that each service interprets differently.

`revision`, state, effective timestamps, and approval metadata must be managed by the control plane. Clients must not submit those values to assert that a measure is in effect.

## 5. Preserving business invariants

A normal execution authorization decision can be expressed as:

```text
mayExecute = actorAuthorizedForObject
             AND tenantBoundaryValid
             AND businessTransitionAllowed
             AND requiredApprovalsSatisfied
             AND amountWithinRefundableBalance
             AND idempotencyRulesSatisfied
             AND NOT matchingEffectiveHold
```

A hold measure adds a restricting condition. It does not make the preceding conditions optional.

Example refund invariants:

- Total refunded money plus money reserved for unresolved refunds must not exceed the refundable amount.
- The creator does not self-approve a transaction when rules require separation of maker and checker.
- A refund executes only from a valid business state.
- Actors affect only objects within their authorized scope.
- The same business operation does not trigger two payouts due to retries.
- Monetary values, currency, and balances come from authoritative data, never straight from the request.

The following implementation breaks invariants:

```java
if (emergencyMode) {
    return paymentProvider.refund(request.amount());
}
```

This branch can bypass object-level authorization, approvals, amount limits, and idempotency.

### Break-glass also requires its own scope

Break-glass is a mechanism for using special permissions in an emergency. It is not synonymous with a transaction hold scope. If a team needs to manually process a set of filings, define explicitly the users, object set, actions, expiration, and waived conditions.

A shorter waiting-period exception must not implicitly waive tenant checks or refund caps. Each exception must be named and approved. Invariants such as never paying twice must remain intact.

## 6. Enforcing scope at boundaries with business consequences

### 6.1. Map by action, not by URL

Blocking only `POST /refunds/{id}/execute` lets an abuser go through an admin endpoint or wait for a worker to execute automatically. Every path reaching the same effect must map to one business action, such as `REFUND_EXECUTE`.

A minimal inventory should identify:

| Execution path | Scope check point |
|---|---|
| User API | After authentication, authorization check, and loading authoritative data |
| Admin API | Same business boundary as the user API |
| Backlog worker | When claiming work and before authorizing a new dispatch |
| Task retry | Re-evaluate current policy while preserving original operation ID |
| Scheduled job | Use explicit service identity and per-tenant authorization |
| Outbound dispatcher | Check scope before authorizing a single dispatch |
| Data-repair tool | Go through controlled business logic or a dedicated response workflow |

Service identity does not replace the object's tenant. A worker with system-wide execution rights must still enforce `shop-a`'s scope when processing an object belonging to `shop-a`.

### 6.2. Multi-layer checks with one final decision point

Gateway checks provide fast feedback, but are insufficient because data can change or workers can bypass the gateway. The decisive check must live inside the business service and coordinate with state transitions or effect authorization.

For writes within a single database, transactions and appropriate synchronization can serialize scope activation with action authorization. For external system calls, add rules for already-authorized in-flight commands; a database transaction cannot cancel an already-sent HTTP request.

## 7. Java matcher model

The example below illustrates scope matching only. It does not replace authorization checks, database transactions, or policy-version synchronization.

```java
import java.util.Objects;
import java.util.Set;

enum BusinessAction {
    REFUND_EXECUTE,
    REFUND_READ,
    REFUND_RECONCILE
}

enum EmergencyState {
    ACTIVE,
    REVIEW_REQUIRED,
    CLOSED
}

record TrustedOperation(
    String tenantId,
    BusinessAction action,
    String providerId,
    String currency
) {
    TrustedOperation {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(action);
        Objects.requireNonNull(providerId);
        Objects.requireNonNull(currency);
    }
}

record HoldScope(
    String tenantId,
    Set<BusinessAction> actions,
    String providerId,
    String currency,
    EmergencyState state
) {
    HoldScope {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(actions);
        Objects.requireNonNull(providerId);
        Objects.requireNonNull(currency);
        Objects.requireNonNull(state);
        if (tenantId.isBlank() || providerId.isBlank()
                || currency.isBlank() || actions.isEmpty()) {
            throw new IllegalArgumentException("Scope must be explicit");
        }
        actions = Set.copyOf(actions);
    }

    boolean holds(TrustedOperation operation) {
        boolean effective = state == EmergencyState.ACTIVE
            || state == EmergencyState.REVIEW_REQUIRED;

        return effective
            && tenantId.equals(operation.tenantId())
            && actions.contains(operation.action())
            && providerId.equals(operation.providerId())
            && currency.equals(operation.currency());
    }
}
```

Assumptions of the example:

- `TrustedOperation` must be constructed from an authenticated actor, database-loaded resource, and resolved payment route. The type name alone does not guarantee trustworthiness.
- Tenant, provider, and currency codes must be validated and normalized prior to constructing the object. The snippet performs only partial validation to focus on matching.
- `REVIEW_REQUIRED` keeps the hold active because the example selected `HOLD_UNTIL_REVIEW`.
- If multiple hold scopes exist, matching a single active scope must hold the operation. Never let a narrow closed scope disable another active broad scope.
- An empty scope list from a successful read differs from a failure to read policy. Never turn a read failure into “no emergency measures”.

In a real system, if the selector includes monetary amounts, compare amounts using exact representations and matching currencies. Do not compare “100” across two currencies, do not use floating-point numbers for monetary limits, and do not take client-declared amounts as the scope basis.

## 8. Transactions, in-flight requests, and effective cutoffs

### 8.1. Avoiding time-of-check to time-of-use gaps

Dangerous execution schedule:

```text
T1: Worker reads policy revision 6: no hold yet.
T2: Operator activates hold, writes revision 7.
T3: Worker uses stale result to create payout command.
```

Merely adding an `if` check before processing does not close this gap. An authorization point serialized with policy updates must be defined.

One design option for a single database is a per-tenant guard row:

```text
Activate or edit scope:
  BEGIN
  Exclusively lock the tenant's guard row.
  Check permission, approval, and expected revision.
  Save policy and increment revision.
  Write control audit/outbox in the same transaction.
  COMMIT

Authorize a business change:
  BEGIN
  Hold appropriate read/shared lock on the same guard until COMMIT.
  Read latest policy under the chosen read mechanism.
  Lock target object and related balance.
  Check permission, state, approval, and quota.
  If a matching hold exists: save valid held result, do not create dispatch command.
  If permitted: update state and create work/outbox record.
  COMMIT
```

This is an illustrative algorithm, not portable SQL syntax across every DBMS. Lock semantics, snapshot reads, and isolation levels of the chosen system must be verified. All parties must follow the same lock acquisition order to reduce deadlocks; if any write path skips the guard, serialization guarantees are incomplete.

A single shared guard row can become a contention point. It can be sharded by business domain once proven that relevant policies remain properly synchronized; optimizations must not forfeit the ability to block an in-scope action.

### 8.2. Outbox does not mean already sent externally

A command might already have been written to the outbox before a hold took effect, yet not yet sent by the dispatcher. Therefore, the dispatcher must check current policy when authorizing a dispatch.

Even when the dispatcher checks properly, dispatches authorized before the activation cutoff still exist. State the exact guarantee accurately:

- After the policy commit point, synchronized authorization points do not authorize new operations matching the hold.
- Operations authorized prior to this cutoff may still complete. They must be recorded as an in-flight set for tracking and reconciliation.
- If the requirement is that the provider strictly receives no further commands after a cutoff, coordination at the provider boundary is required—such as blocking on their side or draining and confirming all in-flight work has finished. An internal cache cannot substantiate that guarantee.

Holding database locks across network calls does not create an atomic transaction with the provider. It can also hold resources for a long time when the network hangs, so it should not be treated as a default solution.

### 8.3. Do not treat a timeout as no effect

If a refund was sent without receiving a response, the state is **outcome unknown**, not definite failure. A new hold must not automatically reset that record to `NEW`, release reserved funds, or resend under a different operation ID.

Continue querying, receiving callbacks, or reconciling using the original operation identifier. Verified outcomes from the provider can update the existing transaction's state; that is not authorizing a new refund.

If the provider does not support idempotency or reliable outcome lookup, exactly-once execution cannot be promised via the internal database alone. An unknown-outcome handling procedure and appropriate retry limits are required.

## 9. Idempotency and retries during an emergency

A hold policy must not turn a held request into an endlessly retried error. The outcome contract should distinguish at least:

| Business outcome | Meaning | Next behavior |
|---|---|---|
| `HELD_BY_POLICY` | Not yet authorized to execute due to active scope | Retain filing, await release conditions or permitted operation |
| `IN_PROGRESS` | Prior operation authorized, final outcome not yet known | Track same identifier, do not produce new effect |
| `SUCCEEDED` | Operation completed | Return result per access rights |
| `OUTCOME_UNKNOWN` | External effect may have occurred | Reconcile before deciding to resend |
| `BUSINESS_REJECTED` | Business invariants not satisfied | Do not automatically retry like a network error |

These codes are internal design examples, not standard HTTP status codes.

Idempotency rules must specify:

1. Bind keys by tenant, action type, and subject per API contract. Store a fingerprint of key business fields to detect same key with differing content.
2. Keep one stable operation identifier across API, worker, outbox, and provider if supported. Do not generate a new identifier merely because a hold was lifted.
3. Check current authorization before returning an old operation's result; knowing an idempotency key is not proof of permission to view a transaction.
4. For completed operations, return the saved result instead of re-executing. A hold does not turn an old result into a new transaction.
5. For held operations, re-evaluate policy when a permitted resume command runs. Lifting a hold must not turn every duplicate request into an independent execution.
6. Handle concurrency with unique constraints, locks, or appropriate conditional state transitions. Two workers must not both authorize one effect simply because both observed `HELD`.

One can record the operation immediately as held to resume later, or reject before creating an operation. The two approaches have different retry contracts; choose explicitly. In this example, the system stores the operation in a held state and resumes it only under the same identifier.

Information returned to the client must be sufficient for proper handling without exposing abuse-detection filters or internal incident details.

## 10. Scope lifecycle and modification limits

A simple lifecycle for a hold policy:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> ACTIVE: Check authority and approve
    ACTIVE --> REVIEW_REQUIRED: Review deadline reached
    ACTIVE --> RELEASE_PENDING: Lift proposed
    REVIEW_REQUIRED --> ACTIVE: Extension approved
    REVIEW_REQUIRED --> RELEASE_PENDING: Lift proposed
    RELEASE_PENDING --> CLOSED: Conditions met and approved
    RELEASE_PENDING --> ACTIVE: Lift proposal cancelled
    CLOSED --> [*]
```

In this model, `ACTIVE`, `REVIEW_REQUIRED`, and `RELEASE_PENDING` all continue holding in-scope actions. The Java matcher above shows only the minimal subset of states; implementing this full lifecycle requires adding `RELEASE_PENDING` to the active states.

A `CLOSED` record should not be edited directly to “turn it back on”. A new revision or new activation command can be created with re-checked evidence and scope. Whichever approach is chosen, history must clearly show every change.

### 10.1. Separate scope expansion and extension

Changing from one tenant to multiple tenants, adding `TRANSFER_EXECUTE`, or extending duration all alter the impact level. They must undergo authorization and approval checks matching the corresponding control commands.

Narrowing scope can also release blocked transactions, so it is not inherently low-risk. For instance, removing `P1` from the selector could allow a large backlog of refunds to resume running.

Use expected revisions to detect concurrent updates. If two people edit revision 7 simultaneously, the system must not silently overwrite one change with another. Even after closing and reactivating, revisions must continue increasing so stale nodes do not mistake an old configuration for current.

### 10.2. Authorization and independent approval

For high-impact changes, the workflow may require maker and checker to be different people. If an organization permits immediate activation to stop damage, that exception must be predefined: who can use it, maximum impact, duration, alerting, and follow-up check step.

Do not allow someone holding transaction execution privileges to self-edit scope, fabricate approval evidence, and lift the hold themselves. Nor allow emergency config updates that bypass all control-plane protections.

## 11. Policy propagation and handling missing information

A service reporting “activated” does not mean every worker has loaded the new policy. If scopes are cached or propagated via events, track the applied revision at each relevant enforcement point.

Each application acknowledgment should state the component, revision, timestamp, and handling status of in-flight work. A worker confirming it loaded revision 7 does not prove no commands authorized under revision 6 remain.

Design questions requiring answers:

- Which policy source does the final authorization point use, and how is freshness guaranteed?
- May a disconnected node continue authorizing payouts?
- Must a restarting worker load policy before claiming work?
- Are out-of-order events rejected using revision numbers?
- Is there a way to prove every execution path of the action is covered?

For damage-increasing actions, when unable to confirm whether a policy is active, a sound choice is to hold new executions and alert operations. This must be a per-action-type decision. Do not over-generalize to blocking everything, since status reads, evidence gathering, and reconciliation may need to continue to contain the incident.

Nor assume every callback is safe. Callbacks must be authenticated, deduplicated, and matched to an existing transaction. If callback handling has a branch that creates a new monetary effect, that branch must still pass through the corresponding authorization policy.

## 12. Measuring impact before activation and recording evidence

### 12.1. Previews catch misconfigured scopes

Before activation, if time permits, compute a preview:

- Estimated count and total value of objects to be held, split by currency.
- Affected tenants, providers, and execution paths.
- Counts of unsent, in-flight, and unknown-outcome tasks.
- Potential backlog buildup and estimated processing time after lifting.

A preview is a snapshot for operator evaluation, not a guarantee that the object set stays static. For dynamic scopes, results can change immediately afterward. At activation, authority, revision, and selector validity must still be re-checked.

An unexpectedly huge number is a signal to pause and review the configuration. Do not automatically “helpfully broaden” the scope merely because a filter matched zero objects.

### 12.2. Audit must bind to actual changes

Store at minimum:

- Incident ID, scope ID, before and after revisions, and control command type.
- Actor, authorized tenant, approver, and basis of authority used.
- Selector, measure, review deadline, and in-flight handling policy.
- Timestamps of request, commit, application confirmations, and lift.
- Command outcome and references to held or authorized objects.

Writing the policy and a durable audit or outbox record in the same transaction prevents situations where the policy changed yet the logging event was lost due to a process crash. If exporting audit to another system, use deduplicated redelivery and reconciliation.

Permission to edit policy should not carry permission to delete that policy's audit trail. Logs should minimize sensitive data and payment secrets; use reference identifiers where sufficient for investigation.

If durable trail writing fails, the system must have a predefined behavior for the control command rather than silently treating the operation as successful. A fallback response channel, if any, also needs bounded scope and dedicated evidence.

## 13. Lifting a scope is a business change

Lifting a hold can release thousands of tasks, including requests created by an attacker during the incident. Never treat every `HELD` task as eligible to execute solely because the scope closed.

Before and during reopening:

1. Confirm the root cause of abuse is resolved or mitigated by alternative controls.
2. Reconcile authorized operations and unknown outcomes; keep deduplication identifiers intact.
3. Re-check authority, object state, approvals, amounts, balances, and current policy for each task being resumed.
4. Identify expired data or approvals. An old approval may no longer apply after transaction values changed.
5. Lift within the approved scope and rate-limit backlog draining; monitor errors, transaction values, and signs of renewed abuse.
6. Retain the ability to re-hold under a new revision if adverse conditions return.

Closing one scope must not disable another active scope. The final decision always rests on all relevant active policies at the time resumption is authorized.

## 14. End-to-end scenario: holding refunds of a single tenant

### Context

`shop-a` has a bug allowing refund requests with incorrect values. The goal is to block new refund commands via `P1` in VND, while continuing status reads and verifying already-sent items.

### Containment and execution

1. The response team creates a dynamic scope selecting exact tenant, `REFUND_EXECUTE`, `P1`, and VND. An authorized person approves the scope.
2. The system commits revision 7 and records the internal authorization cutoff. Execution points load or check policy according to the designed guarantees.
3. A request from `shop-b` does not match the scope and passes through normal business checks.
4. A new request from `shop-a` matching the scope is saved as held, generating no new payout command.
5. A worker picking up an old task of `shop-a` must evaluate the current revision. Prior creation of the task does not exempt it from scope checks.
6. A dispatch authorized before the cutoff may complete; valid callbacks update that transaction. It must not create a second refund.
7. At the review deadline, the scope transitions to review-required and keeps holding per the selected policy.
8. After fixing the bug, the response team reconciles unknown outcomes, approves lifting, and drains the backlog at a limited rate. Every task is re-evaluated.

### What this scope does not solve by itself

The scope does not fix the pricing/calculation bug, recover over-refunded funds, or prove the in-flight set has drained to zero. Those are separate work items in the incident response process.

If abuse is observed shifting to provider `P2`, a scope-expansion decision checked for authority and impact is needed. The system does not automatically widen the selector based on a worker's guess.

## 15. Scope testing matrix and attack scenarios

The following scenarios are suggested tests when applying this design, not a report of tests executed in this lesson.

| Scenario | Verification outcome |
|---|---|
| Actor changes tenant in request | Use resource's tenant and verified permissions; no cross-tenant impact |
| Actor modifies provider or currency to evade hold | Evaluated from authoritative data and actual execution route |
| Call admin endpoint instead of public API | Same business action remains subject to the hold |
| Worker or scheduled job executes | Does not bypass hold due to using service identity |
| Two workers concurrently resume one operation | Only one effect authorized; deduplication identifier preserved |
| Retry with same key but altered amount | Content conflict detected per idempotency contract |
| Request completed before hold is resent | Returns old result after authorization check; does not pay again |
| Activation races with business authorization | Outcome matches published serialization order |
| Dispatcher authorized before cutoff | Identified as in-flight; no false guarantee of cancellation |
| Provider times out then sends success callback | Does not release reservation and blindly resend |
| Worker receives stale revision after newer revision | Policy version does not downgrade |
| Cannot read policy at dispatch point | Applies that action's missing-info behavior; does not treat as empty list |
| Missing tenant or out-of-contract wildcard | Reject configuration; do not infer global scope |
| Review deadline reached | Executes declared expiration policy accurately |
| Two scopes match, one is lifted | Remaining active scope continues holding the action |
| Lift hold with large backlog | Load throttling, invariant re-checks, and renewed-abuse monitoring |
| Unauthorized scope narrowing or extension | Blocked at control plane, with appropriate trail |
| Actor role changes before reading old result | Check current permission; no data leakage via idempotency key |

Race tests must actively control execution order: pause the worker right after reading policy, activate the hold, then let the worker continue. Running sequentially (“flip flag then call API”) does not verify the gap between check and execution.

## 16. Self-assessment questions

1. Which business actions does your policy affect? Are there API paths, workers, or admin tools reaching the same effect that remain uncovered?
2. Where do tenant, amount, and payment route attributes used for scope matching come from? Can an actor alter them between check and execution?
3. Does the “effective” milestone mean policy commit, halting new authorizations, or the provider stopping intake? What is the evidence for each milestone?
4. How is an already-dispatched operation with an unknown outcome reserved and reconciled?
5. Who may expand, narrow, extend, and lift a scope? Does lifting re-check waiting tasks?
6. When the review deadline arrives or connectivity to the policy store is lost, how does the system handle each action type?

A good scope lets you answer these questions with concrete data, states, and enforcement points. That is the foundation for acting rapidly during an incident while keeping essential business rules intact.

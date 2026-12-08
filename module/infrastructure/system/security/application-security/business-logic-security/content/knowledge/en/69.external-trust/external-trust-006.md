# External disagreement handling

A webhook reports that a transaction succeeded, a lookup API still returns processing, and the internal order has received a cancellation request. If the application picks the last-arriving message and releases fulfillment, an attacker can exploit latency, replays, or misbinding to bypass business rules.

**External disagreement handling** is identifying, classifying, and resolving inconsistent information between internal systems and external sources, or among multiple external sources. The goal is to make grounded decisions while preserving business invariants, even when a final outcome cannot yet be determined.

This lesson belongs to the **External Trust** chapter of module **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY**. The scope focuses on application logic: authority of each source, state machines, object-level authorization, transactions, idempotency, and abuse-case testing.

After this lesson, learners can:

- Distinguish delayed information, out-of-scope data, and genuine business conflicts.
- Determine the authoritative source for each event or attribute.
- Design bounded hold states and reconciliation workflows.
- Apply reconciliation results safely alongside cancellations, retries, or concurrent workers.
- Avoid altering data, fulfilling orders, or executing compensations based on insufficient evidence.

## 1. Disagreement is not just "two different statuses"

Suppose an order requires payment confirmation and inventory reservation before fulfillment is allowed. The platform receives information from the customer's browser, payment provider, warehouse, and risk assessment system.

The following situations need different handling:

| Observation | What might the issue be? |
|---|---|
| Client reports success, server has no confirmation | Assertion from an unauthoritative source |
| Webhook reports success, API read is still pending | Synchronization lag or different observation timestamps |
| Two payloads share an event ID but differ in amount | Integrity conflict or integration bug |
| Provider reports success but merchant account mismatches | Wrong scope or object binding |
| Provider reports captured funds, risk system requests review | Two facts from different domains, not necessarily contradictory |
| Transaction captured funds, followed later by a refund | Two events at different lifecycle stages |
| Request timed out yet provider executed | Unknown outcome at the caller |
| Two providers share identical IDs | Different namespaces, not the same object |

The first question to ask is:

> Do the two pieces of information refer to the same entity, same operation, same scope, same point in time, and same business meaning?

Comparing the strings `SUCCESS` and `FAILED` before answering that question often leads to wrong decisions.

## 2. Separate external facts from internal decision authority

### 2.1. Authoritative sources by domain

No single source implicitly holds authority to decide every field of an order.

| Fact or decision | Responsible source in the example |
|---|---|
| Whether order price terms were approved | Platform, bound to the order version |
| Whether a specific transaction was executed by a provider | That transaction's provider, per API contract |
| Which order currently holds inventory | Inventory reservation system |
| Whether the order has a cancellation request or active hold | Internal order state machine |
| Whether risk approval conditions are met | Platform's risk policies and approval workflow |
| Whether fulfillment may be dispatched | Business decision combining all conditions above |

A provider reporting capture must not automatically overwrite `risk_review_status` or erase an order cancellation request. Conversely, the internal system must not erase the fact that a transaction occurred merely because the order is being cancelled.

This is the distinction between **recording an event** and **authorizing a subsequent action**.

### 2.2. Represent multiple dimensions instead of one aggregate status

An error-prone model:

~~~text
order.status = SUCCESS
~~~

A clearer model:

~~~text
order.lifecycle_state
payment_attempt.capture_state
payment_attempt.refund_state
inventory_reservation.state
risk_review.state
order.active_holds
external_reconciliation.state
~~~

For example, `capture_state = CONFIRMED` and `refund_state = CONFIRMED` can both be true simultaneously. They should not be forced onto a linear list where a "higher" state always wins.

Likewise, a cancelled order does not prove a transaction was refunded; an appropriate workflow must handle external effects.

## 3. Running example: may fulfillment be dispatched?

Order `ORDER-42` belonging to tenant T1 has:

~~~text
approved_order_amount      = 250000
currency                   = VND
payment_attempt            = ATTEMPT-7
provider_account           = ACCOUNT-A
provider_transaction       = TX-91
payment_binding_generation = 3
inventory_reservation      = RESERVATION-8
order_version              = 12
~~~

Status names in this lesson are a normalized illustrative model, not mandatory enums of any specific provider.

Fulfillment dispatch rule:

~~~text
can_dispatch =
  order_allows_dispatch
  AND verified_payment_satisfies_approved_terms
  AND inventory_reservation_is_valid
  AND risk_approval_is_valid
  AND no_relevant_unresolved_hold
  AND current_binding_and_decision_generation
~~~

Key invariants:

| Code | Invariant |
|---|---|
| INV-01 | Use only verified evidence accurately mapped to tenant, account, transaction, and payment attempt |
| INV-02 | Clients or unauthoritative sources must not elevate state to "eligible for fulfillment" |
| INV-03 | Late-arriving data must not overwrite a newer decision without checking version and semantics |
| INV-04 | Disagreements involving mandatory conditions must block hard-to-reverse effects until sufficient basis exists |
| INV-05 | Timeouts must not be interpreted on their own as the operation not having occurred |
| INV-06 | Retries or multiple workers must not produce duplicate business effects |
| INV-07 | Reconciliation outcomes must apply to a still-valid context and binding generation |
| INV-08 | Resolving one case must not automatically clear holds from risk, cancellation, or other cases |
| INV-09 | Manual intervention must not replace evidence with an uncontrolled "force success" flag |

The system can continue showing order status or history while holding fulfillment dispatch rights. Not every feature needs to freeze just because one attribute is undetermined.

## 4. Verify and normalize before comparing

### 4.1. Authenticating the source does not prove the right object

For webhooks or API responses, check appropriately for the channel:

- Source and credentials verified per integration mechanism.
- Provider account, test/live environment, and tenant mapped from trusted configuration.
- Transaction ID belongs to the right namespace and links to a server-created attempt.
- Amount, currency, operation type, and business references match the context under inspection.
- Payload conforms to supported schema and API version.
- Permissions of the integration and reconciliation worker remain valid for the task.

A webhook with a valid signature belonging to another account must not resolve this order. Do not automatically change bindings merely because a payload contains a plausible-looking `orderId`.

For active lookups, endpoints and accounts must be chosen server-side from configuration. Do not call an arbitrary URL provided by a webhook or client to "verify," as that can turn reconciliation into unintended access to other systems.

### 4.2. Normalize to accurate business semantics

An adapter should construct a structured observation rather than returning raw status strings:

~~~text
source
source_account
environment
external_resource_id
local_attempt_binding
binding_generation
observation_kind
normalized_fact
amount_in_contract_units
currency
source_revision, if present
source_occurred_at, if present
received_at
verification_result
evidence_reference
~~~

Statuses such as "authorized," "captured," "settled," or "refunded" must not be collapsed into one success value if fulfillment rules need to distinguish them.

Amounts must be interpreted in the API contract's units and corresponding currency. Do not use binary floating-point numbers or assume every currency shares the same decimal places. A missing field must not automatically default to 0 and be compared as valid data.

If multiple captures or partial refunds exist, policy must verify individual effects and valid totals. A single `paid=true` flag may be insufficient.

### 4.3. Store evidence and projections separately

Maintain:

- Raw observations in a bounded evidence store with appropriate access controls.
- Normalized observations with provenance and references.
- Current projections used for decisions.
- Reconciliation cases and decision history.

Do not delete prior observations just because an API returns a different value. If information is invalid, flag or quarantine it; do not feed it into projections authorized to trigger effects.

Storing raw payloads does not mean writing tokens, secret keys, or sensitive data into general logs.

## 5. Classify disagreements before choosing resolution

### 5.1. Insufficient evidence

Example: only a browser redirect reporting `success=true`.

Handling: record the intent or signal, hold in a waiting state, and obtain server-to-server confirmation per design. Do not treat these as two equal-authority sources for voting.

### 5.2. Discrepancy due to lag

Example: a webhook reflects a newer change than the internal projection, or the API is reading a lagging replica.

Handling: check consistency contracts, revisions, and ability to read current state. Set reconciliation deadlines, hold sensitive actions while conditions remain unclear, and avoid unbounded retries.

A "just-called" lookup is recent only in observation time; it does not automatically guarantee source data is newer than every webhook.

### 5.3. Out-of-order or replayed events

An old pending event arriving after a confirmation event must not automatically revert the object to pending.

Stripe is a real-world example: webhook documentation states event delivery order is not guaranteed and an event can be delivered multiple times. This is a channel characteristic to handle, not proof that every status difference is fraud. [Stripe — Event delivery behaviors](https://docs.stripe.com/webhooks#event-delivery-behaviors).

If reliable revisions exist, compare revisions only within the same domain and binding. Do not compare a payment sequence against a warehouse sequence.

If a source provides no verifiable ordering, state machine rules or contract-backed additional lookups are required. Do not treat sender-declared timestamps as the sole ordering criterion.

### 5.4. Semantic or data conflicts

Example: transaction has the right ID but insufficient amount for order terms; currency differs; or two messages with the same revision carry different values.

Handling: open a case, hold related conditions, investigate source and mappings. Do not round amounts, convert currencies, or alter order values so both sides "match" without authorized business workflows.

### 5.5. Wrong scope or forgery indicators

Example: account A's ID used for account B's order; test payload appearing in a live flow; invalid signature or source.

Handling: do not apply the data; quarantine and log a security signal. Check whether the integration suffered credential exposure or misrouting. Do not continue bulk-querying external IDs from unauthorized data.

### 5.6. Unknown operation outcome

Example: a capture or inventory-release request timed out.

Handling: retain `UNKNOWN` at the operation-outcome level, query by operation reference, or retry using the exact committed idempotency mechanism. Do not create a new operation just to see if the source answers differently.

A timeout can occur after the target system already executed. Amazon Builders' Library analyzes this exact retry risk of duplicate side effects and the role of request identifiers in expressing the same intent. [Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).

## 6. Choose policies by authority, not vote count

### 6.1. Do not use "last-arriving source always wins"

Receipt time depends on networks, queues, and retries. An attacker can replay an old message to make it the last one arriving.

"Take the latest" is meaningful only once what counts as newer is defined in that specific resource's contract.

### 6.2. Do not treat majority count as proof

Two dashboards may read from the same cache. An email, a webhook, and a partner-provided screen are not necessarily three independent sources.

For authorization decisions or business effects, know which source holds authority over the fact being confirmed. A statistical trust score cannot substitute for a mandatory condition such as exact merchant account or exact currency.

### 6.3. Lookup APIs do not automatically beat webhooks

Current-status lookups may take precedence if the provider contract guarantees appropriate semantics and consistency. If the API reads a lagging replica or data cannot be ordered, preserve the disagreement and continue handling per policy.

An HTTP 200 response only shows the call was processed at the protocol layer. Read the exact status, object, and business conditions inside.

### 6.4. Do not grant fallback sources higher authority than designed

If the primary provider stops responding, do not fall back to trusting `paid=true` from the browser to preserve order completion rates.

Degraded modes can be offered: displaying "verifying," queueing requests, holding reservations for a limited window, or allowing authorized manual review. Such modes must be designed per effect, not by dropping invariants when systems slow down.

## 7. Decision matrix for the order example

| Verified situation | Recommended handling in example |
|---|---|
| Client reports success, no evidence from authoritative source | Wait for confirmation; do not dispatch fulfillment |
| Valid new observation matches terms and binding, no relevant hold remains | Update projection and re-evaluate fulfillment conditions |
| Old webhook identifiable via revision or source rules | Store evidence; do not downgrade state from old observation |
| API and webhook differ, ordering undetermined | Temporarily hold related condition; reconcile with bounds |
| Funds captured but amount or currency mismatches | Open case; do not alter terms to make it match |
| Provider confirms capture, order already has cancel request | Record the fact, continue cancellation and related handling; do not auto-fulfill |
| Transaction belongs to another account or environment | Do not apply; quarantine and investigate binding |
| Same event ID but different fingerprint | Reject conflict, keep trail, do not apply a second time |
| External operation outcome undetermined | Reconcile the old operation; do not create an arbitrary replacement |
| Unresolved before deadline | Route to defined escalation path; do not default to success |
| Case resolved yet valid new evidence arrives | Open a new evaluation round; do not silently alter historical decisions |

Re-evaluating fulfillment conditions does not mean always fulfilling. Inventory, risk, cancellation, and permission conditions must still hold simultaneously.

## 8. State machine for reconciliation cases

The reconciliation state machine should be separated from the order state machine:

~~~mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> CHECKING: Worker claims job
    CHECKING --> WAITING_EXTERNAL: Missing evidence or temporary source error
    WAITING_EXTERNAL --> CHECKING: Scheduled and budget remains
    CHECKING --> RESOLVED: Valid basis and decision applied
    CHECKING --> MANUAL_REVIEW: Insufficient basis to decide automatically
    WAITING_EXTERNAL --> MANUAL_REVIEW: Deadline or budget exhausted
    MANUAL_REVIEW --> CHECKING: New evidence arrives
    MANUAL_REVIEW --> RESOLVED: Valid decision
    MANUAL_REVIEW --> ESCALATED: Needs another handling tier
    ESCALATED --> MANUAL_REVIEW: Tier accepts case
    RESOLVED --> [*]
~~~

`RESOLVED` means the case reached a conclusion under policy with stored evidence. The conclusion may be "ineligible for fulfillment" or "previous mapping invalid," not only "payment succeeded."

If new evidence arrives after resolution, create a new case or a new case generation linked to prior history. Concrete rules are needed to prevent duplicate webhooks from endlessly reopening the same issue.

A case should contain:

~~~text
case_id
tenant_id
order_id
payment_attempt_id
binding_generation
disagreement_type
state
case_version
lease_fence
lease_until
first_detected_at
next_check_at
deadline_at
attempt_count
policy_version
evidence_references
resolution_code
resolution_actor
~~~

Separate `lease_fence` from `binding_generation`:

- Lease fence prevents an old worker from applying results after losing its job lease.
- Binding generation prevents results for an old resource binding from writing onto the current binding.
- Order version prevents a plan computed on old state from applying after a concurrent change.

A worker whose lease expired may still be running. Setting an expiration timestamp without checking the fence at write time does not stop that worker.

## 9. Active reconciliation workflow

A reconciliation pass should proceed in order:

1. Read the server-managed case and binding; confirm the worker is authorized for this scope.
2. Acquire a fenced lease in a short transaction.
3. Select adapter, account, and endpoint from trusted configuration.
4. Query or collect evidence outside any transaction locking the order.
5. Verify and normalize results; classify insufficient or invalid info accurately.
6. In a short transaction, recheck lease, binding, versions, and current business conditions.
7. Persist observations and apply the policy-permitted plan; write audit and outbox alongside changes.
8. If further processing is needed, schedule within bounds or escalate appropriately.

Do not hold database locks while waiting on external APIs. Slow calls hold resources too long, create bottlenecks, and block cancellations or permission revocations.

### 9.1. Retries with deadlines and budgets

Define:

- Per-call timeout and total processing time limit.
- Backoff with jitter when compatible with the source contract.
- Query attempt count or budget per case.
- Quotas per tenant and source.
- Case deadline and routing upon expiration.
- Continuation strategy after crash, maintenance, or lease expiration.

Exhausting retries does not mean the external operation failed or never ran. It means the system could not conclude automatically within its allocated budget.

Circuit breakers curb calls to failing sources; they do not turn stale data or lower-authority sources into valid evidence.

### 9.2. Managing old observations and revisionless sources

When a source has revisions, check the revision domain and contract before using them to ignore old observations.

When a source lacks comparable revisions, you may have to rely on identified business events, appropriately guaranteed queries, or hold the case for review. Do not invent "certain" ordering from `received_at`.

If using cached data, record cache age and permitted policy. For each action type, know how old evidence may be and what can invalidate it right before execution.

## 10. Java illustration: read outside transaction, apply with rechecks

The code below illustrates structure, not a standalone program. Classes, repositories, and adapters must be implemented per real source contracts.

### 10.1. Orchestrating one reconciliation pass

~~~java
public ReconcileResult reconcile(
        InternalWorkerPrincipal worker,
        UUID tenantId,
        UUID caseId
) {
    // Short transaction: confirm scope, issue new lease and fence.
    ReconcileTicket ticket = claimService.claim(
            worker, tenantId, caseId
    );

    // Configuration never takes arbitrary URL or account from payload.
    ProviderRoute route = routes.resolveTrustedRoute(
            ticket.integrationId(),
            ticket.providerAccountId()
    );

    // Network call stays outside business-locking transaction.
    ProviderReadResult readResult = providerClient.fetchStatus(
            route, ticket.externalTransactionId()
    );

    VerifiedObservation observation =
            evidenceVerifier.verifyAndNormalize(
                    ticket, route, readResult
            );

    // Separate bean so application transaction mechanism takes effect.
    return applyService.apply(worker, ticket, observation);
}
~~~

`VerifiedObservation` is an internal data type constructed by the verification component, not a DTO clients can construct themselves. This record only indicates declared verification checks passed; freshness and case resolution capability remain evaluated by policy.

Timeouts or unverifiable responses must never be coerced into a `VerifiedObservation` with success status. Handling paths for those outcomes must reschedule, retain `UNKNOWN`, or escalate per policy.

### 10.2. Applying against current context

~~~java
@Transactional
public ReconcileResult apply(
        InternalWorkerPrincipal worker,
        ReconcileTicket ticket,
        VerifiedObservation observation
) {
    // Related paths share an agreed lock ordering.
    ReconcileAggregate aggregate =
            repository.lockAggregate(
                    ticket.tenantId(),
                    ticket.orderId(),
                    ticket.caseId()
            );

    policy.requireReconcileAuthority(worker, aggregate);

    // Storing evidence does not imply accepting all conclusions from it.
    observations.append(observation);

    if (!aggregate.caseState().hasCurrentLease(
            ticket.leaseFence(), clock.instant())) {
        audit.recordLateWorkerIgnored(ticket, observation);
        return ReconcileResult.STALE_WORKER;
    }

    boolean contextChanged =
            aggregate.bindingGeneration()
                    != ticket.bindingGeneration()
            || aggregate.orderVersion()
                    != ticket.expectedOrderVersion();

    if (contextChanged) {
        aggregate.requestReevaluation("CONTEXT_CHANGED");
        repository.saveCaseState(aggregate.caseState());
        audit.recordReevaluationRequired(ticket, observation);
        return ReconcileResult.CONTEXT_CHANGED;
    }

    ResolutionPlan plan = resolutionPolicy.evaluate(
            aggregate.currentFacts(),
            observation,
            aggregate.activeHolds()
    );

    // Modify only facts and holds this plan is authorized to manage.
    plan.applyTo(aggregate);

    repository.saveWithExpectedVersions(aggregate);
    audit.appendResolution(ticket, observation, plan);
    outbox.appendResolution(ticket.caseId(), plan);

    return plan.result();
}
~~~

Conditions for the example:

- `lockAggregate` locks the exact resources within the tenant along with rows able to alter the case's decision authority; all concurrent write paths follow the corresponding locking protocol.
- `observations.append` has deduplication or stable evidence references. Re-calling with the same observation does not produce a second effect.
- `hasCurrentLease` checks both the fence and lease expiration according to the system's timing design.
- `saveWithExpectedVersions` must not ignore a zero-row update count; conflicts must roll back or be explicitly handled.
- Decision audit and outbox persist inside the same applying transaction.
- `requestReevaluation` creates a pending recheck state backed by polling or durable scheduling. Do not merely invoke an in-memory callback and consider it scheduled.

`ResolutionPlan` must not arbitrarily set the order to `READY_TO_SHIP` or clear all holds. It updates only the facts and holds owned by the case, then requests re-evaluating downstream conditions.

If the order moved to another payment attempt, retain and reconcile events for the old attempt under appropriate historical links. Do not move old outcomes onto the current attempt, nor ignore an effect that occurred simply because the UI no longer shows that attempt.

## 11. Prevent races with order cancellation and fulfillment dispatch

### 11.1. A valid API result can still be applied at the wrong time

Scenario:

~~~text
t1: Worker reads order version 12, no cancellation request.
t2: Worker calls provider.
t3: Cancellation request updates order to version 13.
t4: Worker receives evidence transaction succeeded.
t5: Worker uses version 12 context to allow fulfillment.
~~~

The flaw does not necessarily lie with the provider. It lies in using an old plan to override a new decision.

The worker must record the transaction evidence, recheck the current order, and proceed through the appropriate cancellation workflow. It must not restore fulfillment eligibility solely because payment was confirmed.

### 11.2. Holds need distinct provenance

Example:

~~~text
hold-1: EXTERNAL_DISAGREEMENT, owner_case = CASE-8
hold-2: RISK_REVIEW, owner_case = RISK-3
hold-3: CANCELLATION_PENDING, owner_operation = CANCEL-5
~~~

Resolving CASE-8 may release only hold-1 if policy permits. Do not use `order.onHold = false` to wipe out all three.

When a hold blocks an action, the decision point must read current hold state within an appropriate consistency boundary. Stale cache must not grant dispatch authority.

### 11.3. Fulfillment dispatch also needs idempotency

A unique constraint can protect dispatch intents:

~~~sql
CREATE TABLE fulfillment_intent (
    intent_id             UUID PRIMARY KEY,
    tenant_id             UUID NOT NULL,
    order_id              UUID NOT NULL,
    action                VARCHAR(40) NOT NULL,
    action_generation     BIGINT NOT NULL,
    decision_epoch        BIGINT NOT NULL,
    state                 VARCHAR(24) NOT NULL,
    UNIQUE (
        tenant_id, order_id, action, action_generation
    )
);
~~~

`action_generation` must be server-managed according to the definition of one valid execution. Do not let clients increment generation to evade unique constraints.

This constraint prevents two transactions from creating the same local intent. It does not guarantee an external warehouse executes only once. When communicating externally, stable command identifiers and corresponding idempotency mechanisms are needed.

Between enqueueing to outbox and warehouse execution, conditions may change. Clearly define the cutoff where cancellation remains accepted and how consumers verify `decision_epoch` or execution permissions before hard-to-reverse steps. A database lock in the order service does not lock actions in the warehouse service.

## 12. Operation retries and compensating effects

### 12.1. Preserve intent across retries

If an external request times out, retain and reuse the operation identifier or idempotency key of that exact intent. Do not generate a new key on every try.

Idempotency has its own contract per provider and API version. For example, Stripe documents differences between API v1 and v2; in API v1, saved outcomes can include 500 errors and reusing a key with different parameters is checked. Do not assume all APIs behave alike. [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests).

Before retrying, know:

- Which operations support idempotency.
- The uniqueness scope of the key.
- How long keys are retained.
- Which parameters must stay identical.
- How to query an existing operation or outcome.
- What happens when a retry arrives late after the resource changed.

Once key retention expires, do not assume retrying remains safe. Durable evidence or business-identifier reconciliation may be necessary.

### 12.2. Do not treat compensation as a database rollback

If funds were captured yet the order cannot complete, handling may require a refund or other workflow per product policy. That is a new operation with its own permissions, preconditions, identifier, and state.

Do not compensate solely because the original operation's response was unseen. If it is unknown whether the original operation happened, unconditional compensation can create further divergence.

A compensation flow needs:

- Link to the identified original effect.
- Verification of remaining allowable quantity or amount to compensate.
- Deduplication and concurrency management.
- A waiting state when compensation outcome is unknown.
- Audit trail and escalation paths when compensation fails.

A successful compensation call also does not erase history of the initial effect.

## 13. Manual decisions must still preserve invariants

When automated reconciliation lacks sufficient basis, operators need an interface with evidence and bounded actions rather than a generic "mark paid" button.

Information to display:

- Order, tenant, account, payment attempt, and generation.
- Observations along with source, timestamps, and verification outcomes.
- Discrepancies in amount, currency, status, or binding.
- Known, pending, and undetermined effects.
- Active policy and actions currently permitted.

A manual decision may be:

- Confirming misbinding and routing to investigation.
- Accepting valid evidence from an authoritative source.
- Continuing to hold or concluding the next step is disallowed.
- Initiating a compensating workflow with its own preconditions.

If policy requires additional approval or separation of duties, bind the approval to the exact evidence and case version. Cases changing after approval must be rechecked before application.

Do not allow handlers to directly edit the approved order amount to match a response. Amending terms is a separate business workflow and may require separate approval.

Permission to handle cases in T1 does not extend to T2. Internal accounts still require object-level authorization and audit trails.

## 14. Auditing and operating disagreement workflows

Each decision should capture:

~~~text
case_id and case_generation
tenant_id, order_id, payment_attempt_id
provider and provider_account_reference
binding_generation
evidence_references
classification and reason_code
policy_version
previous_case_state and new_case_state
order_version_before and order_version_after, if any
worker_identity or manual_actor
lease_fence
decision and holds added or removed
operation_id and effect_reference, if an effect occurred
~~~

Do not log tokens, webhook signing secrets, or full sensitive data merely for reconciliation convenience. Evidence references must have access controls.

Metrics to monitor:

| Metric | Meaning |
|---|---|
| Open cases and oldest case age | Backlog and risk of missing resolution deadlines |
| Cases by disagreement type and source | Where schema, account, or contract bugs concentrate |
| Manual review escalation rate | Extent to which automated workflows are insufficient |
| Results discarded due to stale fence or binding | Contention, lease, or scheduling issues |
| Retries, timeouts, and remaining query budgets | Risk of load amplification or prolonged unknown states |
| Operations with UNKNOWN outcomes | Need for reconciling real-world effects |
| Blocked duplicate intents or effects | Operation of deduplication mechanisms |
| Manual decisions and policy changes | Detecting bypasses or overly broad configurations |

Alerts and deadlines must have responsible owners or escalation paths. A dead-letter queue without review mechanisms only moves backlog around without resolving disagreements.

Do not log "resolved" again on every duplicate webhook arrival. Distinguish a re-delivered transport event from a new case conclusion.

## 15. Quick fixes that easily introduce vulnerabilities

| Practice | Problem | Better design |
|---|---|---|
| Take last-arriving response | Replays and lag flip decisions | Check authority, scope, revision, and state machine |
| Take source majority | Sources may not be independent or authoritative | Assign responsibility per fact to verify |
| Trust client on errors | Creates bypass around server confirmation | Keep waiting state or defined degraded mode |
| Mark timeout as unexecuted | Can re-execute an effect that already happened | UNKNOWN, operation lookup, and idempotency |
| Provider success sets order success | Skips cancellation, inventory, risk, and amount | Record fact separately; re-evaluate all conditions |
| Clear all holds when one case ends | Bypasses independent business blocks | Holds have distinct provenance and release rights |
| Call provider in long transaction | Holds locks, blocks cancellations, causes contention | Read outside transaction; recheck on write |
| Worker acquiring lease is enough | Worker losing lease can still write | Fence verified at application point |
| Retry with new key | Creates new operation | Keep identifier for same intent |
| Force success to close case | Masks disagreement and breaks invariants | Bounded decisions, evidence, and proper approvals |
| Edit history so both sides match | Loses provenance and root cause | Store observations, projections, and decisions separately |

## 16. Logic attack scenario test matrix

This is a specification of cases to build during implementation, not test results of a specific system.

| Scenario | Mandatory outcome |
|---|---|
| Client self-declares success | Does not confirm payment condition on its own |
| Valid webhook but wrong account | Not bound to order; out-of-scope trace recorded |
| Test webhook into live flow | Does not apply live effect |
| Transaction right ID but wrong amount or currency | Opens case and holds relevant condition; does not edit order value |
| Old pending arrives after new confirmed with verifiable order | Does not downgrade projection from old observation |
| Two events same ID but different payload | Not applied second time; conflict logged |
| Just-queried API returns stale data | Arrival time not treated as absolute proof of newer state |
| No comparable revisions | Trusted order not fabricated from client timestamps |
| External confirms yet order requested cancellation | Fact recorded; fulfillment not auto-allowed |
| Resolve payment case while risk hold remains | Releases only that case's hold; fulfillment stays blocked |
| Worker loses lease then returns result | Old fence cannot apply decision changes |
| Two workers process same case | No duplicate intents or duplicate effects produced |
| Binding moves to another payment attempt mid-API call | Old result not written to new attempt; old event still stored and handled in scope |
| Decision-writing transaction fails | No partial projection, success audit, or outbox left behind |
| Commit succeeded yet response lost | Retry creates no new effect |
| Provider times out after executing | Not marked definitely failed and no arbitrary replacement operation created |
| Retry arrives after key retention expired | Follows reconciliation policy and additional business protections |
| Retry budget exhausted | Escalates explicitly; does not auto-resolve as success |
| Response has unsupported new status | Does not default to success; held as unknown or quarantined per policy |
| Payload contains arbitrary verification URL | Does not call URLs outside trusted configuration |
| Manual handler accesses another tenant's case | Rejected |
| Evidence changes after manual approval | Old approval not applied to new content |
| Compensation retried or initiated by two workers | Does not exceed allowable quantity or value to compensate |
| One source floods conflicting events continuously | Rate limits and load controls apply; mandatory blocks stay intact |

Concurrency tests need at least two real transactions with execution order controlled via barriers or latches. In particular, test order cancellation committing between snapshot read and result application.

Use stubs or provider sandboxes to simulate delayed responses, duplicates, post-effect timeouts, and unsupported schemas. Check final data, intents, outboxes, holds, and audits; a right HTTP status is not enough.

## 17. Decisions to finalize before implementation

1. For each fact, which source is responsible and what conditions make evidence valid?
2. Do the compared pieces of information refer to the same object, account, attempt, and generation?
3. What does the source contract guarantee regarding ordering, consistency, and idempotency?
4. Which effects must wait when evidence is insufficient, and which features may continue?
5. What deadlines, query budgets, and escalation paths apply to cases?
6. How are results read outside transactions rechecked via version, binding, and fence?
7. Which holds may a given decision add or remove?
8. Who may handle cases manually, which evidence must be retained, and which version do approvals bind to?
9. After timeouts or crashes, by which identifier does the system reconcile already-occurred effects?

In the order example, confirmation from the provider resolves only the truth of the exact bound transaction. Authority to dispatch fulfillment remains a platform decision based on current state, complete preconditions, and no unresolved relevant disagreements.

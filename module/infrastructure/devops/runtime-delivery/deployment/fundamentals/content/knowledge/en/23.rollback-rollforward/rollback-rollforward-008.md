# Recovering External Side Effects with Appropriate Compensating Actions

A release or business workflow can impact many systems outside the application: payment gateways, inventory warehouses, email/SMS providers, message brokers, shipping partners, or accounting systems. When a subsequent step fails, reverting code to a previous version does not automatically undo impacts already executed in those systems. A captured payment, a generated shipping label, or a sent email persists even after the application rolls back.

To recover properly, distinguish technical rollback from business compensating actions. Rollback restores the application's version or configuration. A compensating action creates a new operation to bring business state to an acceptable outcome after an earlier impact occurred. Compensation does not necessarily erase history or physically undo everything; it must obey the rules of the data-owning system and the business domain.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this lesson prepares deployment teams to recover external application side effects. When a rollout, migration, or multi-service workflow fails, teams must know which impacts can be undone, which must be compensated, which are irreversible, and how to verify final state.

## 1. Rollback and Compensation Solve Two Different Problems

**Rollback** typically returns the application, configuration, or deployment resources to a previous version or state—for example, restoring an earlier image digest, reverting a config commit, or routing traffic back to a stable version.

**Compensation** is a new business action to handle effects that already occurred—for example, refunding a captured charge, releasing reserved inventory, or sending a correction notice after an erroneous notification.

The two actions may need coordination:

1. Halt the rollout to stop the new version from creating more impacts.
2. Restore code/config if the new version is buggy.
3. Reconcile side effects that already occurred.
4. Execute compensation appropriate to each system owning the effect.
5. Verify final state and record results.

Application rollback does not replace compensation. Conversely, compensation does not always require rolling back code. A workflow can continue running the new version after compensating a business step, or roll forward to repair data while keeping the current application version.

## 2. Identifying External Side Effects

A side effect is an observable change outside the internal processing scope of a single request or local transaction. Common impacts:

| System | Side Effect | Possible Compensating Action |
|---|---|---|
| Payment provider | Authorize or capture funds | Void authorization or refund based on transaction state |
| Inventory service | Reserve or decrement stock | Release reservation or create inventory adjustment |
| Shipping provider | Create shipment/label | Cancel shipment if still allowed; otherwise return workflow |
| Email/SMS provider | Send notification | Send correction notice; cannot recall delivered messages |
| Message broker | Publish event | Publish compensating event or state-repair event |
| Partner API | Create request in partner system | Call cancel/modify API per partner contract |
| Accounting system | Post ledger entry | Post reversing/adjusting entry per accounting rules |
| Access management | Grant permission or credential | Revoke permission or credential, audit active sessions |

Not every side effect is reversible. A sent email cannot be "deleted from an inbox" via rollback. A parcel that left the warehouse may require a return workflow rather than cancelling a shipment. Compensation must specify the desired business outcome rather than blindly calling an API named `cancel`.

### Mapping Side Effects

For each step with side effects, document:

- System owning the state.
- Operation ID or business ID.
- Request timestamp and confirmation timestamp.
- Before/after states if provided.
- Reversibility and time limits.
- Supported compensating actions.
- Conditions forbidding automatic compensation.
- Person or team responsible if compensation fails.

Prepare this map before deploying or operating critical workflows. During an incident, on-call responders should never have to guess which systems received requests.

## 3. Compensation in Multi-Service Workflows

In distributed systems, a business workflow may span multiple local transactions across distinct services. No single database transaction covers the payment provider, inventory service, and shipping provider together.

A common pattern is the **Saga**. A Saga splits a workflow into local steps, each potentially paired with a compensating action. If one step fails, the workflow runs compensations in a designed order to bring business state to an acceptable state.

Order placement example:

1. Create order in `Pending` state.
2. Reserve inventory.
3. Authorize payment.
4. Create shipment.
5. Confirm order.

If shipment creation fails after inventory reservation and payment authorization succeeded, the system can release the reservation and void the authorization. The order transitions to `Cancelled` or `CompensationPending` depending on outcomes. Undoing is not simply deleting the order record.

~~~mermaid
flowchart TD
    A["Create order Pending"] --> B["Reserve inventory"]
    B --> C["Authorize payment"]
    C --> D["Create shipment"]
    D --> E["Confirm order"]
    D -. "Failed" .-> F["Start compensation"]
    F --> G["Void payment authorization"]
    G --> H["Release inventory reservation"]
    H --> I["Mark order Cancelled"]
    I --> J["Reconcile and log audit"]
~~~

Compensation order usually runs in reverse of completed steps, though it is not always just reversing a list. Business rules, dependencies, and each system's live state determine safe ordering.

## 4. Orchestration vs. Choreography

Sagas can be coordinated in two primary ways:

**Orchestration:** a central coordinator tracks workflow state, calls each service, and decides the next step or compensation. This offers clear visibility into progress, timeouts, and overall state. The coordinator must persist state durably and recover cleanly from crashes.

**Choreography:** services publish and react to events, each executing its own responsibility. This reduces dependence on a central coordinator but can make tracking full progress and compensation order harder when many events interact.

| Aspect | Orchestration | Choreography |
|---|---|---|
| Flow control | Coordinator decides next step | Services react to events |
| Progress visibility | Centralized in workflow state | Requires event correlation and aggregation |
| Coupling | Participants depend on coordinator contracts | Participants depend on event contracts |
| Compensation handling | Coordinator sequences order | Each participant needs compensating event rules |
| Best suited for | Multi-step flows with explicit branching and rules | Simple event flows with loosely coupled participants |

Neither choice fits every system. Multi-step financial or order flows often need strict state traceability. Regardless of pattern, define the saga owner, correlation ID, terminal states, and recovery handling for delayed or duplicate events.

## 5. Designing Business Compensating Actions

A compensating action requires an explicit contract:

- **Original operation:** which impact is being compensated.
- **Preconditions:** which states permit executing compensation.
- **Desired outcome:** business state after compensation.
- **Scope:** exact account, order, reservation, or transaction.
- **Safe repeatability:** how duplicate compensation requests are detected.
- **Time limits:** deadline within which compensation can occur.
- **Intermediate outcomes:** `Pending`, `Accepted`, `Rejected`, `Completed`, or `ManualReview`.
- **Evidence:** transaction IDs, provider responses, and audit events.
- **Exceptions:** cases where automation cannot compensate or human approval is needed.

Do not design compensation as a generic data-delete command. Financial systems normally retain original transaction records and append reversal/refund entries. Inventory systems must reference exact reservation IDs so they do not accidentally release stock already allocated to another order.

### Compensation Is Not Always a Mathematical Inverse

A compensating action may not restore exact original physical state:

- A refund does not delete a capture; it creates a new refund transaction.
- Cancelling a shipment before pickup differs from returning goods after delivery.
- Sending a correction notice does not erase the first email.
- Releasing a reservation is valid only if stock was not reallocated to another order.
- Revoking permissions does not guarantee previously accessed data is clawed back.

Define an "acceptable state" by business semantics rather than assuming compensation turns back time.

## 6. Distinguishing Authorize, Capture, Void, and Refund

Payments clearly illustrate state-dependent compensation:

- **Authorize:** provider confirms funds can be held; funds are not yet captured.
- **Capture:** requests actual settlement against an authorization.
- **Void:** cancels an authorization before capture or while the provider still allows it.
- **Refund:** returns already-captured funds per provider policy and state.

If a step after `authorize` fails, `void` is generally appropriate rather than `refund`. Once captured, the system typically needs `refund` instead of `void`. Some providers enforce intermediate states or time windows, so read authoritative transaction state before choosing an operation.

Never call `refund` simply because a client timed out after `capture`. The provider may have processed the transaction while the response dropped; query by transaction ID or idempotency key to reconcile before sending another request.

## 7. Idempotency for Original and Compensating Actions

Networks can drop responses even after the target system executed the request. Blind retries can trigger duplicate side effects—such as double-capturing funds or releasing inventory twice.

Every operation should carry stable identifiers:

- Saga ID: identifies the full business workflow.
- Step ID: identifies the step within the saga.
- Operation ID: identifies the effect at the target system.
- Idempotency key: key enabling providers to recognize duplicate calls.
- Correlation ID: links logs, traces, and events across services.

Example:

~~~text
Saga-ID: order-saga-9032
Operation-ID: order-9032-payment-authorize
Idempotency-Key: order-9032-payment-authorize-v1
Correlation-ID: trace-7a81d2
~~~

Compensation also needs its own idempotency key tied to the original operation:

~~~text
Idempotency-Key: order-9032-payment-void-v1
Compensates-Operation: order-9032-payment-authorize
~~~

Servers or providers must store outcomes keyed by idempotency key and define deduplication retention windows. Clients must reuse the exact same key when retrying an operation, never generating a new key after a timeout. If a provider lacks idempotency support, query state before retrying and add reconciliation.

## 8. Handling Timeouts and Unknown Outcomes

A timeout only indicates the caller did not receive a reply within the limit; it does not prove the target system failed to execute the operation.

For example, a payment provider authorized a charge, but the response was lost. If the saga immediately sends a new `authorize` request with a fresh key, two authorizations may occur. Proper handling:

1. Record the operation as `OutcomeUnknown`.
2. Query the provider using the operation ID or idempotency key.
3. If the provider confirms authorization succeeded, record success and continue the workflow.
4. If the provider confirms it never received or executed it, retry with the same key per contract.
5. If the provider cannot determine status, hold the workflow for reconciliation or escalate to human review.

Never initiate compensation for an operation whose execution is unknown. Determine actual state first, then choose the appropriate action.

## 9. Compensation Order and Dependencies

Compensations usually run in reverse order of completed steps to unwind dependencies. However, business rules govern exact ordering.

Examples:

- Do not release inventory if the shipment was handed to the carrier and goods left the warehouse.
- Do not void payment if the transaction was captured; issue a refund instead.
- Do not delete an order before downstream services have recorded the cancellation.
- Do not emit `OrderCancelled` before confirming the order truly cannot proceed.

Independent compensations can run in parallel. Dependent steps must wait for preceding steps to reach valid states. Workflows must persist an explicit dependency graph or ordering rather than firing all compensating requests concurrently.

### Partial Compensation

One compensation can succeed while another fails—for example, payment voided while inventory release timed out. In that case, the saga is not finished compensating. Retain a `PartialCompensation` or `CompensationPending` status, continue reconciling, and retry the remaining step.

Never mark an order fully `Cancelled` while reservations or transactions remain in an unknown state that business rules require resolving.

## 10. State Machine for Compensation

Each compensating action should track its own state to prevent ambiguity:

| State | Meaning |
|---|---|
| `NotRequired` | No compensation needed because effect never occurred or business rules exempt it |
| `Pending` | Planned but request not yet sent |
| `Requested` | Compensation request sent |
| `Accepted` | Target system received and accepted for processing |
| `InProgress` | Provider actively processing |
| `Succeeded` | Compensation outcome verified |
| `Failed` | Provider returned deterministic error or rejected operation |
| `OutcomeUnknown` | Unknown whether target system executed the operation |
| `ManualReview` | Requires authorized human decision |

Transition to `Succeeded` only upon evidence from the state-owning system. HTTP 202 or an "accepted" response typically confirms receipt, not that funds were refunded or inventory released.

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Requested
    Requested --> Accepted
    Accepted --> InProgress
    InProgress --> Succeeded
    Requested --> OutcomeUnknown
    InProgress --> OutcomeUnknown
    OutcomeUnknown --> InProgress: Reconcile confirms pending
    OutcomeUnknown --> Succeeded: Reconcile confirms completed
    OutcomeUnknown --> ManualReview
    Requested --> Failed
    InProgress --> Failed
    Failed --> Pending: Retry allowed
    Failed --> ManualReview
    Succeeded --> [*]
    ManualReview --> Pending: Approved retry
    ManualReview --> [*]: Resolved externally
~~~

Overall saga state should reflect remaining compensating steps—such as `Compensating`, `PartiallyCompensated`, `Compensated`, or `ManualInterventionRequired`. Do not collapse everything into `Cancelled` while side effects remain unresolved.

## 11. Retries, Backoff, and Dead-Letter Handling

Compensations can fail transiently due to rate limits, network blips, provider outages, or unavailable services. Retries should:

- Classify transient vs. permanent errors.
- Cap retry counts and total duration.
- Apply exponential backoff and jitter.
- Reuse the exact same idempotency key per operation.
- Respect provider rate limits and `Retry-After` headers.
- Avoid retrying business errors, such as a transaction already ineligible for void.
- Route unprocessable operations to a queue or `ManualReview` state.

Upon exhausting retries, store the full operation ID, provider, redacted request metadata, response/error, attempt history, and final status. Dead-letter queues (DLQs) or reconciliation queues must have owners and alerts; never let failed compensations sit silently unattended.

## 12. Compensating Events and Event Ordering

In event-driven architectures, side effects propagate via events. To correct state, systems typically emit new events rather than deleting old ones.

Examples:

- `OrderCreated`
- `InventoryReserved`
- `PaymentAuthorized`
- `OrderCancelled`
- `InventoryReservationReleased`
- `PaymentAuthorizationVoided`

Consumers may receive duplicate or out-of-order events. Therefore:

- Every event has a unique event ID.
- Carry an aggregate ID or saga ID.
- Include sequence/version or causation IDs when needed.
- Consumers process idempotently and record processed event IDs.
- Consumers verify current state before applying stale events.
- Compensating events reference the original operation they adjust.

Never delete original events from history to pretend an effect never happened. Compensating events append new facts and preserve full auditability.

## 13. Maintaining Consistency Between Applications and External Systems

Applications can commit local state yet fail before publishing events or calling providers. The **transactional outbox** pattern saves business changes and outgoing events in the same local database transaction; a separate publisher forwards events afterward.

Outboxes prevent committing local data while dropping events. However, consumers can still receive duplicate deliveries, requiring idempotency and inbox/deduplication on the receiving side.

With external providers outside local transactions, true atomic transactions across systems are impossible. Design sagas, intermediate states, timeouts, reconciliation, and compensation instead.

Do not claim "exactly-once" delivery merely because a broker offers scoped exactly-once semantics. Multi-system business operations still need operation IDs and deduplication at each system boundary.

## 14. When Not to Compensate Automatically

Some scenarios require human authority or dedicated business workflows:

- Goods have already been handed to the carrier or customer.
- Financial transactions are disputed or already in settlement.
- Data has already been consumed downstream or published in regulatory reports.
- Granted access was already used to read or download data.
- Notifications already reached recipients and may require formal corrections.
- Compensation could cause greater damage than the original bug.
- Provider cannot determine the operation's state.

In these cases, automated compensation can cause further harm. Workflows should move to `ManualReview`, freeze risky downstream actions, and surface evidence for human operators.

### Compensation Can Cause Secondary Side Effects

Refunds may incur fees; cancelling shipments may incur cancellation charges; correction emails may alarm users; releasing inventory may impact other orders if state is unchecked. Assess each compensation as a distinct business operation with its own risks.

## 15. Example: Order Fails After Payment Authorization

An order creation flow executes:

1. Order service creates a `Pending` order with ID `O-9032`.
2. Inventory service reserves two items.
3. Payment provider authorizes the amount.
4. Shipping provider rejects shipment creation due to an invalid address.

The workflow cannot complete. The system handles it by:

1. Halting subsequent steps and setting saga state to `Compensating`.
2. Verifying with the shipping provider that no shipment was created.
3. Querying the payment provider by transaction ID to verify authorization is active and uncaptured.
4. Sending a `void` authorization request with an idempotency key tied to order `O-9032`.
5. Reading back payment state to verify authorization is voided.
6. Sending a release request for the exact inventory reservation ID.
7. Reading back inventory state to verify quantities are freed.
8. Transitioning the order to `Cancelled` with a reason code linking compensating operations.
9. Recording audit logs, emitting `OrderCancelled`, and notifying per policy.

If payment was already captured, the workflow must pick `refund` per policy rather than `void`. If inventory release timed out, the order remains in `CompensationPending` until reconciled; never assume stock was returned.

This example shows each system has distinct states and APIs. Compensation must rely on authoritative data, not merely the prior request's response.

## 16. Example Saga Execution Record

~~~yaml
saga:
  id: order-saga-9032
  businessId: O-9032
  status: compensating
  failure:
    step: create-shipment
    reason: invalid-destination
  completedSteps:
    - create-order
    - reserve-inventory
    - authorize-payment
  compensations:
    - id: void-payment
      compensates: authorize-payment
      operationId: payment-void-O-9032
      status: succeeded
      evidenceRef: evidence/payment-void.json
    - id: release-inventory
      compensates: reserve-inventory
      operationId: inventory-release-O-9032
      status: outcome_unknown
      evidenceRef: evidence/inventory-release-attempt.json
  nextAction: reconcile-inventory-release
~~~

This example shows payment was compensated successfully while inventory remains uncertain. The saga stays in `compensating` with `nextAction` set to reconciliation. Do not mark `Compensated` until all mandatory compensations are verified or a documented business decision resolves exceptions.

Never store card details, tokens, or secrets in execution records. Store references to redacted, access-controlled evidence.

## 17. Auditing and Traceability

Both original actions and compensating actions need separate audit records:

- Saga ID and business ID.
- Step ID and operation ID.
- Target system and provider transaction ID.
- Actor or service identity.
- Idempotency key reference, without logging secrets.
- Send, receive, and verification timestamps.
- Before/after states.
- Failure reason and compensation reason.
- Correlation ID, trace ID, and release ID if relevant.
- Approvals or manual decisions.
- Evidence references.

Protect audit logs from unauthorized modification or deletion and exclude unnecessary sensitive data. During investigations, operations must be able to reconstruct the chain: which original impact occurred, who/what triggered compensation, what status the provider returned, and how final state was verified.

## 18. Testing Compensation Before Production

Do not test only the happy path. Simulate faults at every boundary:

- Provider receives request, but response times out.
- Provider returns 5xx or rate limits.
- Duplicate requests sent.
- Events delivered twice or out of order.
- One compensation fails after another succeeded.
- Workflow worker restarts mid-state write.
- Provider rejects void/cancel in the current state.
- Compensation deadline expired.
- Users or external systems modified the object after the original impact.
- DLQ or reconciliation queue accumulation.

Tests should validate state machines, idempotency, compensation order, auditing, and alerts. For payment/shipping providers, use sandboxes or contract-compliant mocks; never generate real transactions just to test rollback.

### Controlled Chaos and Fault Injection

Injecting timeouts or dependency faults in test environments helps validate recovery. Keep scope, data, and providers isolated. Never inject faults into real transactions or partner production systems without separate procedures and approvals.

## 19. Common Mistakes

**Assuming code rollback reverses external transactions:** payments, shipments, or emails already executed persist. Business compensation is required.

**Using one `cancel` call for all states:** authorized payments need `void`, captured payments need `refund`; shipped parcels may need returns.

**Compensating when the original operation is `OutcomeUnknown`:** risks causing wrong impacts or compensating non-existent actions. Reconcile with the authoritative system first.

**Omitting idempotency keys on compensations:** retries can trigger duplicate refunds or releases. Attach stable operation IDs and keys.

**Running all compensations in parallel:** can violate dependencies and business ordering. Design explicit ordering or dependency graphs.

**Marking a saga complete while a compensation is pending:** overall state fails to reflect reality. Track partial compensation and manual review.

**Deleting original records as if nothing happened:** loses audit trails and can violate accounting rules. Record separate adjustment entries.

**Ignoring duplicate or out-of-order events:** consumers can overwrite compensated state with stale states. Use event IDs, versions, and idempotent consumers.

**Leaving DLQs unowned:** failed compensations can sit forever. Assign alerts, runbooks, and accountable owners.

**Auto-compensating irreversible impacts:** can cause greater harm. Route to `ManualReview` and require business decisions.

## 20. Checklist for Recovering External Side Effects

- [ ] Mapped all side effects and state-owning systems.
- [ ] Every impact carries an operation ID, business ID, and correlation ID.
- [ ] Technical application rollback distinguished from business compensation.
- [ ] Each compensation defines preconditions, desired outcome, and limits.
- [ ] Compensation chosen based on provider's authoritative state.
- [ ] Void, refund, cancel, release, and correction properly distinguished.
- [ ] Original and compensating actions use stable idempotency keys.
- [ ] Timeouts handled via `OutcomeUnknown` and reconciliation.
- [ ] Compensation ordering honors dependencies and business rules.
- [ ] Partial compensation has explicit state and accountable owners.
- [ ] Retries apply backoff, limits, and error classification.
- [ ] DLQ/reconciliation queues have alerts, owners, and runbooks.
- [ ] Compensating events reference original events/operations and consumers are idempotent.
- [ ] Irreversible side effects route to manual review workflows.
- [ ] Audits capture actor, before/after state, provider outcome, and evidence.
- [ ] Compensation tested in sandboxes against timeouts, duplicates, and partial failures.
- [ ] Final state verified in the data-owning system.

## Conclusion

Rollback restores application versions or configurations, whereas compensation handles business impacts already executed in external systems. Proper compensation relies on authoritative state, respects business rules, carries operation IDs and idempotency, executes in dependency order, and is verified with evidence. When a compensating step fails or state is unclear, workflows must hold partial/unknown status and route to reconciliation or manual review. This approach preserves history, avoids duplicate side effects, and brings the system to an acceptable business state.

# Subscription audit: Tracing and verifying subscription rules

## 1. Audits must explain business changes

In the **Subscription Rules** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module, subscription auditing serves as the mechanism for recording evidence and verifying business-rule enforcement. The goal is to detect behaviors such as self-upgrading plans, unauthorized edits, claiming promotions multiple times, continuing usage after cancellation, or replaying requests to multiply side effects.

A log line like `Subscription updated successfully` is insufficient for investigation. It does not reveal who was authorized to act, which account owned the subscription, what the before-and-after terms were, whether the change committed, or whether service access was actually provisioned properly.

A good audit must help answer:

- Who actually performed the action, and were they acting on behalf of someone else?
- Which subscription, account, and service period did the action affect?
- Which rule allowed or denied the action?
- How did the price, plan, seat count, status, and usage entitlements change?
- Does the new outcome represent a received request, a confirmed state, or an effective change?
- Were any payment transactions, external events, or administrative actions involved?
- When requests were retried or processed concurrently, did duplicate side effects occur?

Audits do not prevent vulnerabilities by themselves. Object-level authorization, state machines, transactions, and idempotency must still block invalid actions at enforcement time. Auditing provides evidence of those decisions and helps surface discrepancies that slip through.

## 2. Distinguishing business audits from other telemetry sources

| Data source | Primary question | Limitation |
| --- | --- | --- |
| HTTP access log | Who called which URL and got what status code? | A `200` status does not prove the service actually took effect properly |
| Application log | Where did execution reach and what errors occurred? | May be sampled, reformatted, or lack business semantics |
| Security event | Are there signs of authorization errors, spoofing, or probing? | A blocked attempt is not a successful subscription change |
| Business audit | What decision was executed, on what data, and why? | Only as trustworthy as its recording source and protection controls |
| Payment record | What state is a payment, refund, or billing obligation in? | Does not by itself prove internal entitlements match |
| Entitlement record | What can the account or user currently access? | Does not fully explain why access was granted |

For investigations, correlate sources using stable identifiers such as `subscription_id`, `command_id`, `provider_event_id`, and `correlation_id`. Do not join across sources using emails or free-form message text.

For example, a plan-change endpoint returning `202 Accepted` is valid if the system only created a command awaiting provider processing. The audit must record `plan_change_requested`, not `plan_changed` which would mislead operators into thinking the new plan is active.

Auditing is also not automatically event sourcing. A system recording only significant changes may lack sufficient data to reconstruct the entire aggregate. Supporting full state reconstruction requires complete events, schemas, initial baselines, and matching interpretation rules.

## 3. Identifying invariants to verify

Before picking log fields, define the business conditions to protect and the evidence needed to verify them.

| ID | Illustrative invariant | Evidence to link |
| --- | --- | --- |
| A1 | Every significant committed change has a durable audit record | Aggregate version, command, audit event in the same transaction |
| A2 | Actor is authorized for the right account at decision time | Actor, account, action, authorization check result, and permission context ref |
| A3 | Plan and pricing come from authoritative data | Before/after plan, price version, quantity, currency, applicable policy |
| A4 | Retries produce no extra business effects | Command ID, deduplication key, receipt, and committed outcome |
| A5 | Entitlements match terms, status, and validity window | Grant/revoke decision, validity interval, and ownership generation |
| A6 | External events affect only the right subscription and context | Provider mapping, environment, source account, and target object ID |
| A7 | Ownership transfers, cancellations, and refunds obey their prerequisites | Before/after state, version, reason, exception approval if any |
| A8 | Corrective adjustments do not erase traces of prior decisions | New adjustment event referencing the original event or finding |

Distinguish **product rules** from **audit rules**. For instance, a product might allow usage during a grace period or temporary seat overages. The audit must accurately record that exception and its expiration rather than rigidly flagging every unpaid or over-seat state as an attack.

Likewise, a free subscription can be valid. What needs verification is that the entitlement has a permitted basis—such as payment, trial, contract, or approved promotion—rather than assuming every active service requires an immediate charge transaction.

## 4. Recording the right stage and timing of a change

### 4.1. Request, confirmation, and effect are three distinct things

| Event | What is proven | What cannot be concluded yet |
| --- | --- | --- |
| `subscription.plan_change_requested` | Plan-change command was received and persisted | Provider accepted or new plan is already effective |
| `subscription.plan_change_confirmed` | Plan-change outcome was confirmed per protocol | Access starts immediately if effective schedule is future-dated |
| `subscription.entitlement_activated` | Access was granted from a specific effective boundary | Payment collected if product supports postpaid or trial |
| `subscription.cancel_renewal_requested` | Intent to stop renewals exists | Current usage entitlement has ended |
| `subscription.renewal_disabled` | Renewal setting was confirmed disabled | Paid service period has ended |
| `subscription.entitlement_expired` | Usage rights for that validity window ended | All subscription data must be deleted |

Event names should state an established fact. Never reuse a generic `subscription.updated` across every stage and force investigators to guess from the payload.

A plan-change workflow can be represented as:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> CONFIRMED: Valid outcome received
    REQUESTED --> FAILED: Terminal error per contract
    REQUESTED --> PENDING_RECONCILIATION: Outcome undetermined
    PENDING_RECONCILIATION --> CONFIRMED: Lookup confirms success
    PENDING_RECONCILIATION --> FAILED: Confirmed unfulfillable
    CONFIRMED --> EFFECTIVE: Effective boundary reached and access granted
```

A timeout is insufficient to conclude an external operation failed. The system may need an undetermined state and follow-up query using the same command identifier rather than immediately creating a replacement transaction.

### 4.2. Timestamps that must be separated

- `recorded_at`: time the server stored the audit event.
- `source_occurred_at`: time the external source reported the event occurred, if present.
- `effective_at`: boundary when term changes or entitlements take effect.
- `received_at`: time the system received an external message, if latency tracking is needed.

An event received today may describe a payment that happened earlier, while a plan change takes effect only next period. Using a single `timestamp` field for everything causes confusion during reconciliation.

Store timestamps with an explicit timezone, typically UTC, and convert on display. Never use client-supplied timestamps to order internal decisions. Provider timestamps likewise do not guarantee global ordering across different entity types.

## 5. Designing a structured audit event

The following example uses hypothetical data. The event records **accepting a plan-change command for the next period**, not that the new plan is already activated:

```json
{
  "event_id": "aud-8421",
  "schema_version": 1,
  "event_type": "subscription.plan_change_requested",
  "subscription_id": "sub-182",
  "account_id_at_event": "acc-company-a",
  "ownership_version": 3,
  "aggregate_sequence": 58,
  "aggregate_version_before": 41,
  "aggregate_version_after": 42,
  "command_id": "cmd-914",
  "correlation_id": "corr-511",
  "actor": {
    "kind": "USER",
    "subject_id": "usr-73",
    "acting_for_id": null
  },
  "authorization": {
    "action": "CHANGE_SUBSCRIPTION_PLAN",
    "result": "ALLOWED",
    "membership_id": "mem-618",
    "membership_version": 9
  },
  "policy_ref": "subscription-policy-v12",
  "reason_code": "ACCOUNT_ADMIN_REQUEST",
  "outcome": "ACCEPTED",
  "before": {
    "confirmed_plan": "BASIC",
    "requested_plan": null
  },
  "after": {
    "confirmed_plan": "BASIC",
    "requested_plan": "PRO"
  },
  "terms": {
    "price_version": "price-pro-v4",
    "currency": "VND",
    "quantity": 10,
    "unit_amount_minor": 100000
  },
  "recorded_at": "2026-01-10T09:00:00Z",
  "effective_at": "2026-02-01T00:00:00Z"
}
```

Key points to note:

- Actor comes from backend-verified authentication context. Never trust arbitrary client-supplied `actorId` or `X-User-Id`.
- When internal support acts on a customer's behalf, store both the real actor and the represented principal. Never overwrite the actor with the customer to hide who performed the action.
- `account_id_at_event` preserves the scope at event time. It must not silently change if the current owner changes later.
- `before` and `after` contain only the fields needed to explain the action; do not dump the entire entity.
- `policy_ref`, `price_version`, and authorization references must point to properly managed historical records. An ID pointing to mutable data that gets overwritten is insufficient for later investigations.
- Monetary amounts use exact integer minor units per currency or fixed-scale decimals; never use binary floating-point numbers for pricing.
- The terms in this example omit taxes, discounts, and proration. If those affect decisions, persist the values or snapshot references required.

Including `schema_version` enables readers and analytics tools to interpret older events accurately. When evolving schemas, maintain compatibility rules or explicit adapters; never rewrite historical records just to match a new schema.

## 6. Transactions: successful audits must accompany committed changes

### 6.1. Recording logs at the wrong boundary

Two common failure patterns:

```text
Write audit "plan upgraded"
→ update subscription
→ transaction rolls back
Result: audit claims a change that never existed.
```

```text
Commit subscription change
→ send log to external system
→ process crashes or network fails
Result: critical change lacks mandatory audit evidence.
```

For local changes, an appropriate design writes business data, audit records, and outbox entries in the same transaction. The outbox delivers events post-commit to analytics stores or workers performing external work.

### 6.2. Java pseudocode

The following is **pseudocode** illustrating the contracts to uphold; the methods do not represent a specific library's API:

```java
PlanChangeReceipt requestPlanChange(Actor actor, ChangePlan command) {
    return transactions.required(() -> {
        // Includes right-account permission and revocation coordination.
        var sub = subscriptions.lockAndAuthorize(
            actor, command.subscriptionId(), CHANGE_PLAN);

        var key = idempotency.claimOrLock(
            sub.ownerAccountId(), actor.id(), "CHANGE_PLAN",
            command.idempotencyKey());
        key.requireSameFingerprint(fingerprint(command));
        if (key.isCompleted()) {
            return key.savedReceipt();
        }

        sub.requireVersion(command.expectedVersion());
        sub.requirePlanChangeAllowed();
        var terms = pricing.resolveAuthoritativeTerms(sub, command.planId());
        var decision = policy.evaluatePlanChange(actor, sub, terms);
        decision.requireAllowed();

        var before = auditSnapshot.ofPlanChangeFields(sub);
        var billingCommand = billingCommands.createPlanChange(sub, terms);
        sub.requestPlanChange(terms, billingCommand.id());
        sub.incrementVersion();

        var event = auditEvents.planChangeRequested(
            actor, sub, before, terms, decision, billingCommand.id());
        auditRepository.appendMandatory(event);
        outbox.appendBillingCommand(billingCommand);
        outbox.appendAuditExport(event.id());

        return key.complete(PlanChangeReceipt.pending(billingCommand.id()));
    });
}
```

Key contracts:

- All writes in the example share the same transaction and a data source supporting transactions.
- `lockAndAuthorize` must verify current membership, owning account, and action. To race-proof against permission revocation, the revocation path must coordinate via the same lock protocol or atomic versioning.
- `claimOrLock` must use a unique constraint and handle contention. Checking existence then inserting without a constraint is insufficient.
- If `appendMandatory` fails, the entire local change rolls back. Never catch and swallow errors on mandatory audit trails.
- If maintaining per-subscription audit order, issue `aggregate_sequence` using a transaction-protected counter or equivalent mechanism.
- Idempotency locks and receipts commit alongside the side effects; retries after lost responses return the saved receipt without emitting new business-change events.

An external audit export system may go down temporarily while transactions still succeed if mandatory audits are durably persisted locally and the outbox committed. Alert on backlogs and maintain appropriate storage capacity. There is no need to turn every analytics outage into a business failure when local evidence remains intact.

The outbox can track delivery state. The audit event record itself should remain immutable; store export progress or attempt counts in a separate delivery table rather than mutating historical events.

### 6.3. Denied requests do not live inside a committed business transaction

If a security event is written and then an exception rolls back the same transaction, the denial trace vanishes too. Unauthorized attempts or rule violations require a separate recording channel as designed, such as an independent transaction or a durable security-event pipeline.

Denial events must explicitly state `DENIED` or `FAILED`, never a success event name. Log only necessary data; for IDs outside the caller's authorization, avoid exposing subscription details in responses or logs accessible to that caller.

When defending against log flooding, distinguish repeated attempts that can be aggregated from committed significant-change evidence. Never sample or silently drop mandatory audits simply because attack traffic is high.

## 7. Auditing across workers, billing, and webhooks

A subscription change often spans multiple systems. An internal database transaction cannot cover an external payment provider.

```mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant D as Database
    participant W as Worker
    participant P as Provider
    U->>A: Request plan change
    A->>D: Commit intent + audit + outbox
    A-->>U: Pending receipt
    W->>D: Read committed command
    W->>P: Send with stable command ID
    P-->>W: Result or undetermined status
    P->>A: Webhook
    A->>D: Inbox + verify mapping + mutate + audit
```

Each hop must distinguish the internal `command_id`, external retry key, provider object ID, and event ID. They are related, not identical identifiers.

### 7.1. Validating webhook origin is insufficient for business safety

After verifying the sender, match the exact environment, provider account, and subscription mapping. Never let client-controlled metadata decide which account receives the service.

Audits should capture verification outcome, inbox reference, event type, external IDs, and the decision to apply or ignore. Never log signing secrets, auth tokens, or full payment payloads in standard logs.

If raw payloads must be retained for investigation, store them in a separate evidence vault with access controls, retention limits, and dedicated data policies; the audit record holds only the reference and required verification details.

### 7.2. Duplicates and out-of-order delivery are two separate problems

An inbox with a unique constraint on `(provider, provider_account, environment, event_id)` prevents reprocessing the same event. Marking processed, updating local state, and writing the corresponding audit must be atomic or follow an explicit recovery protocol.

An older event with a different ID can still arrive after a newer event. Therefore use state machines, source versions if supported by the protocol, or re-query authoritative state. Never apply updates blindly in request arrival order.

When ignoring a duplicate, do not emit another business event as if the plan changed again. You may record a delivery trace or increment a separate counter. When ignoring a stale event, record a structured reason such as `STALE_SOURCE_STATE` linked to the state used to decide.

### 7.3. Stale commands after ownership transfer

A cancellation or plan-change command created before an ownership transfer may finish afterward. Audits must link the command to the account and `ownership_version` at creation time, while also recording the context at application time.

Version mismatches must flow through explicit handling rules; audits cannot substitute for blocking or orchestrating wrong-generation commands. Likewise, never rewrite old events to the new account just to make the timeline look uniform.

## 8. Using audits to reconcile invariants

Reconciliation compares authoritative state sources against related evidence. Counting events in a log store is insufficient because events may lag while current state has already moved on.

| Anomaly to check | Comparison sources | Interpretation |
| --- | --- | --- |
| Active entitlement with no valid grant basis | Entitlement, contract, trial, payment, promo decision | Possible self-granted access or missing migration data |
| Access persists past termination boundary | Effective schedule, termination status, entitlement | Must rule out valid grace periods or authorized exceptions |
| Applied price mismatches allowed price version | Terms snapshot, historical catalog, promotions | Possible price tampering or misapplied policy |
| Multiple effects for one command | Command, idempotency receipt, business mutations | Possible duplicate retries |
| Business version changed without mandatory audit | Source data, command history, local audit | Possible write path bypassing service or deployment bug |
| Provider confirmed while local remains pending | Source API, inbox, command, confirmation audit | Possible missed webhook or stuck worker |
| Entitlement remains on old account after transfer | Ownership history, current version, entitlement | Possible permission leak or unrevoked cache |
| Seat count exceeds permitted scope | Seat allocation, terms, overage policy | Must check against exact product rules |

### 8.1. Reconciling over consistency windows

A query reading the subscription table at 10:00:00 and the audit table at 10:00:05 may see two different states even without any bug. On replicas or analytics warehouses, lag can be even larger.

Use consistent snapshots, watermarks, or suitable lag windows. Findings should record observation timestamps and compared versions. A transient discrepancy is not enough to conclude fraud; persistent discrepancies past committed processing SLAs warrant higher priority.

### 8.2. Record findings, never rewrite history to erase traces

A finding should capture violation type, involved IDs, observed versions, evidence, detection time, priority, and resolution status.

If remediation is needed, execute it through an authorized, idempotent business command. The new corrective event references the finding and prior decision. Never alter `before` values, delete unfavorable events, or falsely mark invoices paid to silence reconciliation errors.

Audits can only detect discrepancies that have sufficient comparison sources. If an unauthorized write path modifies both business data and history within the same privilege domain without leaving an independent trace, internal reconciliation may miss it. This motivates protecting evidence integrity.

## 9. Audit read access is also object-level authorization

Audits can contain sensitive data about customers, negotiated pricing, administrators, and payment history. Audit read or export endpoints must be protected just like any other business resource.

An illustrative policy:

- Regular members see only product-permitted activity info, not full billing audits by default.
- Billing admins view changes belonging to accounts within their assigned scope.
- Support staff use scoped permissions with access reasons and real actor tracing.
- Investigation teams have broader access under dedicated policy, including exports and raw evidence access.

Do not treat `accountId` in a query parameter as the sole security check. The backend must verify membership and event scope. Search, pagination, export downloads, and attachment links require the exact same policy.

### 9.1. Historical audits after ownership transfer

A subscription's current owner is not automatically entitled to view every event from the previous owner. Events involving invoices, users, or private terms remain within the source account's historical scope.

Determine visibility using `account_id_at_event`, event category, and permitted sharing rules. A combined history screen for the recipient should expose only required handoff details; never accidentally expose an entire old account's records by joining all audits to current `subscription.owner_account_id`.

### 9.2. Data minimization and log-input control

Never log passwords, session tokens, API keys, webhook secrets, full card numbers, or personal data unnecessary for audit purposes. Free-text reasons must have length bounds and safe rendering.

Use structured fields and reason codes instead of concatenating user input strings. Newlines or HTML inside account names must not spoof another record or execute code in audit viewers. Values like `actor`, `outcome`, versions, and decision timestamps must be server-determined.

Retention periods and anonymization should match actual system requirements and purpose. Never default to keeping all personal data indefinitely merely by calling it an audit.

## 10. Protecting evidence integrity and completeness

### 10.1. Append-only must be enforced by permissions

A UI without an edit button does not create an immutable log. Restrict the application account's privileges: the audit write path may only append records as designed, while modify/delete or maintenance privileges are separated and tightly controlled.

Depending on required assurance, combine separate storage, snapshots, time-locked tamper-resistant storage, and independent replicas. Administrative actions on the audit store itself must also be observed from an appropriate privilege domain.

If an application can both alter subscriptions and delete all evidence without leaving external traces, audits cannot stop an attacker who has compromised the application at that privilege level.

### 10.2. Hash chains are only one tamper-detection layer

A hash chain can be expressed as:

```text
event_hash[n] = H(previous_hash || canonical_event[n])
```

Define canonical serialization, which fields are hashed, and verification procedures. Hashing detects tampering when anchored to a trusted checkpoint, but anyone able to alter the entire chain can recompute new hashes as well.

To strengthen detection, anchor verification checkpoints independently or use suitable authentication with separated key management. Storing a hash right next to the record in the same database does not by itself prove the record is genuine or unreplaced.

Hashing also does not prove input content is truthful. A spoofed actor mistakenly trusted from a request and written to the chain becomes a false event protected by a valid hash.

### 10.3. Sequence numbers alone do not prove event completeness

In designs using a per-subscription transactional counter, `aggregate_sequence` orders local audit events and reveals certain gaps. With a global database sequence, gaps can occur from rollbacks or allocations; do not treat every gap as log deletion.

Even an unbroken sequence cannot reliably detect truncation at the tail without an independent checkpoint confirming the tail once existed. Cross-check against business versions, commands, export watermarks, or properly protected checkpoints.

Verify all three aspects: whether content was altered, whether events are missing, and whether the recording source held authority to assert that fact.

## 11. Testing audits at transaction and authorization boundaries

### 11.1. Core test cases

| Scenario | What to verify |
| --- | --- |
| Valid plan change | Audits exact actor, account, terms, version, and outcome stage |
| Non-account member edits plan | No business mutation; security event recorded per design; no data leak |
| Client sends fake actor or outcome | Values are never used as decision evidence |
| Mandatory audit write fails | Local changes, command, and outbox roll back together |
| Failure after audit append before commit | No successful audit exists for the rolled-back change |
| External analytics warehouse down | Local audit and outbox remain durable; backlog and recovery work |
| Internal support acts for customer | Captures both real actor and represented principal without hiding actor |
| Read history after ownership transfer | Does not expose old account data to new owner beyond permitted scope |
| Name or reason contains newline/HTML | Cannot forge records or execute scripts on display |

Do not merely assert that a logger function was invoked. Verify committed data and relationships across subscription, command, audit, and inbox/outbox. For transactions and locks, test against a database with semantics matching production rather than mocking repositories.

### 11.2. Retries and concurrency

Example test for a lost response after commit:

```text
Given:
    Subscription is at version 41
    Caller has permission to change plan
    Command has idempotency key K

When:
    First attempt commits plan change and audit, but response is lost
    Client resends the exact same command with K

Then:
    Only one billing command is created
    Only one plan_change_requested business event is created
    Version increments only once for that change
    Returned receipt references the same command
```

Two access logs or two delivery traces may exist; they must never be interpreted as two business changes.

Additional cases:

- Same key with changed plan or quantity: conflict, no new effects.
- Two different commands with the same `expectedVersion`: outcome follows concurrency policy, no lost audit or wrong `before` snapshot.
- Two serialized operations on the same subscription: audit sequence and versions reflect exact commit order per design.
- Permission revocation racing a plan-change command: audit never claims use of a permission that was lost prior to the serialization point.
- Worker crashes after external side effect before saving outcome: recovers via stable ID without arbitrarily creating a new transaction.
- Duplicate webhooks and stale webhooks with different IDs: never duplicate effects or regress state against rules.

To test race conditions, use barriers or transaction coordination right at the contention point. Sequential tests or random `sleep` calls do not prove synchronization works.

### 11.3. Testing detection capabilities

Inject controlled discrepancies in a test environment: missing audit for a mutation, entitlement on the wrong account, confirmed command with ungranted access, or price version mismatch. Verify reconciliation generates findings with sufficient evidence and observation timestamps.

If using hash chains or checkpoints, test tampering, mid-chain deletion, and tail truncation. Test results must accurately reflect limits: which mechanism catches which scenario, and which requires an independent anchor. Do not claim comprehensive tamper resistance just because flipping one character failed verification.

## 12. Using audits in operations and abuse detection

Signals worth monitoring:

- Repeated attempts to modify subscriptions outside account scope.
- Frequent plan or seat changes exploiting proration rules.
- Creating multiple accounts, transferring ownership, or rotating identities to repeat promotions against policy.
- Rapid cancel-and-reactivate cycles where entitlements fail to adjust properly.
- Admin overrides bypassing pricing or required conditions at unusual rates.
- High volume of idempotency conflicts with differing payloads.
- Outbox backlogs, unprocessed inboxes, or commands stuck past expected thresholds.
- Persistent mismatches between provider status and internal entitlements.

These are investigative signals, not automatic proof of user fraud. Alert thresholds must fit product behavior and context; a legitimate bulk plan migration can resemble a spike.

Monitor the health of the audit pipeline itself: write rate, append errors, export lag, remaining storage, and checkpoint verification if present. A system producing heavy logs while silently dropping all audits for one action type still has a critical blind spot.

If a mandatory audit cannot be written durably, the associated mutation path must follow designed policy—typically rejecting or deferring that mutation. Never silently toggle off audits to reduce operational errors.

Audit access and exports must also be monitored, especially bulk exports or cross-account queries. Investigative data itself can become a collection target for attackers.

## 13. Investigation example: a plan-change request mistaken for completion

Suppose account A reports being charged for PRO while still only having BASIC access. Initial observation sequence:

| Step | Event or evidence |
| --- | --- |
| T1 | `plan_change_requested`, command C1, version 41 → 42, confirmed plan still BASIC |
| T2 | Worker sends C1 to provider with stable retry key |
| T3 | Call times out; internally C1 moves to pending reconciliation |
| T4 | Customer retries with same key; receives C1 receipt again |
| T5 | Provider has a confirmed result, but webhook is queued |
| T6 | Reconciliation flags unapplied source outcome past the allowed lag window |

Investigation must link C1 to the external subscription mapping, actual payment outcome, effective schedule, and inbox status. One cannot conclude from the HTTP success at T1 that PRO was activated.

If terms are confirmed to have taken effect, the system processes the message or recovery command idempotently, recording `plan_change_confirmed` and the appropriate entitlement event. The corrective event references the finding and C1; never rewrite T1's event to `EFFECTIVE`.

If the provider never executed it, do not manually grant PRO just to make history look consistent. If double-charged, run the duplicate-payment and refund flow per policy, with separate audits for each decision. Auditing distinguishes delivery failures, entitlement bugs, billing errors, and abuse instead of lumping them into one "subscription update" failure.

## 14. Self-check for subscription audit design

Before considering a flow traceable, answer clearly:

1. Do all significant mutations—including admin, batch, and worker paths—share mandatory auditing?
2. Does the audit separate request, confirmation, and effect along with their corresponding timestamps?
3. Do actor, account, permissions, and terms come from server-verified data?
4. Do local mutations, audits, and outbox entries commit or roll back together?
5. Are denied attempts recorded without becoming success events or vanishing on rollback?
6. Do retries, duplicate webhooks, and out-of-order events preserve exact effect counts and history?
7. Is there reconciliation across business data, payments, and entitlements with explicit consistency windows?
8. Do audit read and export permissions preserve account boundaries, even after ownership transfers?
9. Can tampering or missing evidence be detected within the stated assurance scope?
10. Do corrective actions create new evidence rather than rewriting the past?

Subscription audits deliver value when every significant decision ties back to who acted, what data and policy applied, and what actually occurred. Combining that evidence with runtime business controls and independent reconciliation catches discrepancies early that a single success log line could never explain.

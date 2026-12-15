# Recovery completed event

## 1. What does a recovery completed event assert?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, account recovery may include resetting a password, replacing MFA, enrolling a new passkey, or replacing an authentication device. A flow typically passes through multiple components: identity verification, risk evaluation, consuming a single-use recovery authority, changing credentials, controlling sessions, and sending security notifications.

`recovery.completed` is an event announcing that a specific recovery attempt has met the completion conditions committed to by the system. It describes an outcome that has occurred and been durably recorded at the source. Consumers use the event to update UIs, record audits, send notifications, or continue authorized post-processing.

The event name carries a substantial promise. If a producer emits it upon receiving the request, checking a token, or merely sending a session-revocation command, consumers may mistakenly believe the account is already secured. For account recovery, this confusion can hide an attacker's sessions or open an untimely privilege-granting path.

This lesson explains how to define that promise, choose the authoritative emitter, design the payload, and protect the processing path against distributed failures. The examples are illustrative contracts and implementation models, not descriptions of existing services or brokers already present in the project's current system.

## 2. Distinguishing commands, progress, and completion outcomes

A message asking the system to do work differs from an event announcing work has completed.

| Message or state | Meaning | Can recovery be considered finished? |
| --- | --- | --- |
| `CompleteRecovery` | Command asking to attempt completion under current conditions | Not yet; the command may be rejected |
| `RecoveryProofAccepted` | Evidence was accepted within a defined scope | Not yet; mandatory effects still need to apply |
| `CredentialChangeRequested` | Requested the credential service to make a change | Not yet; no applied outcome yet |
| `CredentialChangeApplied` | Credential service confirms the change committed | Still depends on other completion conditions |
| `SessionControlRequested` | Requested session handling | Does not yet prove old sessions lost validity |
| `SessionControlEffective` | Session mechanism achieved the defined guarantee | A completion condition if policy requires it |
| `recovery.completed` | All mandatory conditions of the recovery attempt have been confirmed | Yes, within the published scope and policy |

If the product only wants to report “credential changed while session revocation is still pending”, use an event with the corresponding meaning and express the pending state. Do not use a generic `completed` name and leave each consumer to guess what work remains.

A completion event is also not a bearer token. Knowing `event_id`, reading the message, or knowing `completion_id` must not grant login authority, bypass MFA, or open a new recovery attempt. Those actions require separate authorization mechanisms.

## 3. Defining completion conditions with explicit policy

### 3.1. An illustrative completion predicate

For a password reset flow requiring old sessions to be invalidated, one can define:

```text
canFinalize(recovery) =
    recovery belongs to the expected tenant and account
    AND the requested purpose is PASSWORD_RESET
    AND the authorization decision permitted the applied action
    AND the one-time recovery authority was consumed correctly
    AND the credential operation is confirmed APPLIED
    AND required session control is confirmed EFFECTIVE
    AND no blocking cancellation or unresolved mandatory step remains
    AND the recovery generation and state still allow finalization
```

This is a policy example, not a universal formula for every recovery type. For MFA or passkeys, the credential operation must reflect the right credential type and permitted replacement scope. Passkey recovery is typically enrolling a new credential after appropriate verification, not recovering a lost private key from the server.

Authorization conditions must be checked when the sensitive action is permitted and executed. If evidence has a lifetime or can be revoked, the executing service must verify validity per contract. Evidence expiring after it was validly used does not automatically make an already committed action un-happened; distinguish checking execution authority from recording historical outcomes.

### 3.2. “Session control effective” needs operational meaning

A `revocation_requested = true` flag only expresses intent. To announce session control is effective, you must know which mechanism enforces that guarantee. For example, a model requiring authentication requests to compare session version against the current authentication epoch can logically invalidate old sessions, provided every relevant access path actually enforces this check.

If the system only checks JWT signatures and expiration, incrementing an epoch in the database does not automatically invalidate JWTs. If there are caches, exception paths, or lagging replicas, define the delay and bounds of the guarantee. Do not use the label `ALL_PREEXISTING_SESSIONS_INVALIDATED` for a mechanism that still lets old sessions access outside what was promised.

Policy must specify which sessions must be affected: all prior sessions, a device group, or another scope. Consumers must not infer from the word “recovery” that all sessions and all token types have been revoked.

### 3.3. Which tasks block completion?

| Task | Can it be a mandatory condition? | Reasonable representation |
| --- | --- | --- |
| Purpose-matched credential change | Yes | Accept only committed results from the owning source |
| Consuming single-use recovery authority | Yes | Have a durable receipt or state preventing reuse |
| Session control per policy | Yes | Wait for outcome achieving the defined guarantee |
| Writing source state and outbox event | Yes in this lesson's design | Same finalization transaction |
| Sending security notification email | Usually post-completion, though policy-dependent | Durable send intent, separate delivery state |
| Updating dashboards or search indices | Usually post-completion | Projection may lag; does not decide authority |
| Shipping audit to central store | Depends on durability requirements | Distinguish local durable event from downstream ingestion |

If a policy makes notification delivery a mandatory condition, define “sent” as provider received, accepted, or backed by other evidence. Do not turn an email reaching a mailbox into a guarantee the system cannot observe.

## 4. Choosing the event emission owner

The Recovery service or a clearly defined coordinator should own transitioning the recovery attempt to a terminal state and emitting the flow-wide completion event. It aggregates authoritative confirmations without fabricating outcomes on behalf of other services.

The Credential service confirms the credential operation; the Session service confirms the session control scope; Verification and Risk services confirm decisions within their business domains. A message broker only transports messages, not concludes that an account has been safely recovered.

```mermaid
flowchart LR
    V[Verification / risk decisions] --> R[Recovery coordinator]
    C[Credential operation result] --> R
    S[Session control result] --> R
    R --> F[Validate completion predicate]
    F --> T[Commit recovery state and outbox]
    T --> B[Publish recovery.completed]
    B --> A[Audit consumer]
    B --> N[Notification consumer]
    B --> P[Status projection]
```

Input confirmations must be source-authenticated, deduplicated, and bound to the right tenant, account, request, purpose, operation, and recovery generation. A `CredentialChangeApplied` from an earlier request must not be used to complete a new request merely because it shares the same account.

Do not emit the same flow-wide completion event from both the credential service and the recovery coordinator. Having multiple sources independently conclude makes it hard for consumers to determine which record is authoritative. Participating services can still emit their own outcome events with clear names and scopes.

## 5. Designing a self-contained payload without secrets

The example below illustrates a completed password reset under a policy requiring control over all sessions existing before the change. Values are solely for contract illustration:

```json
{
  "event_id": "9e47d9a3-cb8e-40ab-9d28-f449e9d6497b",
  "event_type": "recovery.completed",
  "schema_version": 1,
  "producer_id": "account-recovery",
  "tenant_ref": "tenant_40a",
  "recovery_request_ref": "recovery_70b",
  "recovery_generation": 1,
  "completion_id": "completion_63d",
  "subject_ref": "subject_98c",
  "aggregate_version": 24,
  "occurred_at": "2026-11-24T10:20:30.125Z",
  "correlation_id": "correlation_11f",
  "causation_id": "finalization_command_29e",
  "data": {
    "purpose": "PASSWORD_RESET",
    "outcome": "SUCCEEDED",
    "completion_policy_version": "password-recovery-8",
    "credential_operation_ref": "credential_operation_17a",
    "authorization_decision_ref": "decision_32e",
    "actor": {
      "kind": "END_USER",
      "actor_ref": "actor_55d"
    },
    "session_control": {
      "policy": "ALL_PREEXISTING_SESSIONS",
      "status": "EFFECTIVE",
      "operation_ref": "session_operation_81b",
      "authentication_epoch_after": 42
    }
  }
}
```

### 5.1. Distinguishing identifiers

| Field | Role | What it should not be used for |
| --- | --- | --- |
| `event_id` | Identifies an immutable event; kept stable on resend | Do not assign a new ID on every retry |
| `completion_id` | Identifies the business completion | Do not use as a login secret |
| `recovery_request_ref` | Links to the source recovery round | Do not treat knowing the ID as permission to view the request |
| `recovery_generation` | Distinguishes generations if the source model has this concept | Do not use to arbitrarily reopen closed requests |
| `aggregate_version` | State version of that exact recovery aggregate | Do not compare across two different requests to order an account |
| `correlation_id` | Correlates activities in the same flow for observability | Does not replace deduplication keys or permission checks |
| `causation_id` | Points to the operation or message that directly caused the event | Do not assume this is always a domain event ID |

A simpler model can create a new request ID for each recovery round without reusing generations. If generations are used, all involved services must enforce binding and reject effects from old generations. A numeric field in JSON does not create a fencing mechanism on its own.

`occurred_at` must have a clear definition, such as when the source recorded the completion state transition inside the transaction. If the timestamp is generated before commit, do not describe it as an exact commit time when the source has not measured it. Consumers can additionally store reception time for latency analysis.

### 5.2. Self-contained for arrival-order-independent processing

Consumers receiving `recovery.completed` should know which request completed, for what purpose, under which policy, and which mandatory outcomes were achieved. They should not have to wait for every preceding event just to understand the basic meaning of the final event.

This does not require embedding the entire verification history. Use references to decisions and operations when deep investigation is needed. Querying back to the source service can be useful for reconciliation or fetching current state, but should not be the only way to decode a historical event.

### 5.3. Data that must be excluded from the event

Do not put raw recovery tokens, passwords, OTPs, recovery codes, session cookies, private keys, document images, or full verification answers into the payload. Do not copy the entire request body into the event hoping consumers will mask sensitive data themselves.

A credential operation reference suffices to reconcile a change; audit consumers do not need password hashes or credential material details. Opaque IDs can still link to a person, so read permissions, retention, and export paths still need control.

If the notification service needs to send alerts, resolve recipient channels via authoritative sources and relevant policies. Do not trust a new client-supplied email in the payload to send confirmation that the account was recovered. For recoveries that changed contact channels, policies for notifying previously trusted channels must be defined separately.

## 6. Writing completion state and outbox in the same transaction

### 6.1. Why direct publishing easily creates gaps

If committing `COMPLETED` state and then publishing, the process may crash after commit and before publish. If publishing first and then committing, consumers may see “completed” while the source rolls back. Two independent operations are not automatically atomic.

Transactional outbox solves the local boundary: transition source state and write the event to the outbox in the same transaction. The relay only reads committed data and forwards the event afterward.

```text
finalizeRecovery(requestRef, expectedVersion):
    begin local transaction
        recovery = lockRequestWithinAuthorizedTenant(requestRef)

        if recovery is already COMPLETED:
            return persisted completion result
            // Do not create another completion or event ID.

        require recovery.version == expectedVersion
        require recovery state permits finalization
        require current generation matches effect receipts
        require completion predicate is satisfied

        completionId = allocateAndPersistCompletionIdentity()
        recovery.transitionToCompleted(completionId)
        event = serializeAllowlistedCompletionEvent(recovery)

        save recovery with a conditional version check
        insert outbox event with stable eventId and completionId
        require both writes succeeded
    commit local transaction
```

Checks must rely on trusted state or receipts, not on client-sent flags like `credentialChanged=true` or `sessionsRevoked=true`. `expectedVersion` helps detect concurrency races, while the source must still check tenant, purpose, and current state.

You can place a unique constraint on a completion event by `(tenant_id, completion_id, event_type)`, alongside the event's unique identifier. This prevents programming bugs from creating multiple completion events for the same state transition. Constraints do not replace the completion predicate and do not prove receipt data is truthful.

### 6.2. Multiple services do not share the same local transaction

In a model where credentials and sessions have separate databases, the finalization transaction only covers recovery state, receipts stored at the coordinator, and the coordinator's outbox. It does not retroactively commit atomically with every remote operation that occurred earlier.

Each service must durably record the outcome of its own work and confirmation events. The coordinator receives confirmations, stores bound receipts, and updates progress. When all completion conditions meet requirements, it executes the finalization transaction.

If credentials changed while session control failed, the state must reflect that a mandatory step remains unfinished. Do not emit completed to “unblock the workflow” and silently retry the session part as unrelated background work.

### 6.3. Do not replace recovery authority lifecycle with event lifecycle

Single-use recovery authority must be consumed on the sensitive-action execution path per the designed protocol. Do not wait for a consumer to read `recovery.completed` before marking a token used; during that delay window the token could be reused.

Similarly, notification consumers must not generate new recovery tokens upon receiving completed. The event concludes an executed authority; it does not open a new credential-change authority for any subscriber.

## 7. At-least-once delivery and idempotent consumers

### 7.1. An event may be delivered multiple times

The relay may publish successfully and crash before marking the outbox entry as sent. The broker can also redeliver when a consumer disconnects or fails to acknowledge in time. The design must tolerate receiving the same message again.

The relay preserves the same `event_id` and payload across all attempts. Do not generate a new `event_id` to work around timeouts, because consumers will no longer recognize it as the same event. Fields about delivery attempts or transport paths should be managed as delivery metadata, separate from immutable business content.

When the relay receives an acknowledgement from the broker, that acknowledgement follows the broker's durability contract. It does not yet prove every consumer has finished processing. Outbox pruning, broker retention, and recovery policies must accurately reflect that guarantee.

### 7.2. Inbox and local results must commit together

The following pseudocode illustrates a consumer that only updates a projection and creates a durable notification intent:

```text
onRecoveryCompleted(message, authenticatedSource):
    event = parseAndValidateSupportedSchema(message)
    verifyProducerAuthority(authenticatedSource, event)
    verifyTenantScopeAndAllowedEventType(authenticatedSource, event)

    begin consumer local transaction
        result = inbox.insertOrCompare(
            consumerName,
            authenticatedSource.producerId,
            event.eventId,
            canonicalPayloadFingerprint(event)
        )

        if result is SAME_EVENT_ALREADY_COMMITTED:
            commit local transaction
            acknowledge message
            return

        if result is SAME_ID_DIFFERENT_CONTENT:
            abort and route to controlled conflict handling

        updateRecoveryProjectionWithoutStateRegression(event)
        insertNotificationIntentIfBusinessEffectIsNew(
            tenant = event.tenantRef,
            completion = event.completionId,
            purpose = SECURITY_RECOVERY_COMPLETED
        )
    commit consumer local transaction

    acknowledge message
```

The inbox must be in the same transaction as the local changes it protects. If marked received first and the process crashes before creating the intent, redelivery may be skipped and work lost. If updated first and the inbox is written in another transaction, redelivery can apply the effect twice.

Inbox keys are typically scoped by consumer or subscription, authenticated producer identity, and event ID. Two consumers with different jobs need to process the same event independently. Do not use a global deduplication flag where audit receiving it causes notification to skip it.

### 7.3. Event deduplication differs from business idempotency

Deduplicating by `event_id` handles repeated transport of the same event. A business constraint by `(tenant, completion_id, notification_purpose)` prevents creating two intents for the same purpose if a producer bug emitted two different IDs for the same completion.

If the completion is the same while content conflicts, reconcile and report an error. Do not treat every unique constraint conflict as proof of successful processing and proceed to send notifications using the new payload.

Sending email happens outside the consumer's database transaction. Workers sending intents need controlled retries and should leverage provider idempotency if a suitable contract exists. Even with a single intent, network failures between provider acceptance and the worker recording the outcome can cause duplicate sends. Do not promise “exactly once” email delivery merely because the inbox has a unique constraint.

Inbox or receipt retention must match redelivery and replay windows. If deduplication state is purged after one day while month-old messages can be replayed, either active business deduplication or a replay mode with strictly bounded effects is needed.

## 8. Event ordering, versions, and current state

### 8.1. Partition keys help within a defined scope

A routing key combining tenant and recovery request can increase the chance that events of the same request go to the same partition. However, ordering guarantees still depend on producers, brokers, processing configurations, and retries. Choosing the same key does not create global ordering across multiple services or all requests of an account.

Therefore, consumers still need to handle `recovery.completed` arriving before a progress event. The final event payload must suffice to understand the basic result; projections can apply the completed state and note that some prior milestones were not observed.

### 8.2. Do not let old events pull state backward

For a single recovery aggregate, the projection can store `last_applied_version`. When an older-version progress event arrives after completed, it must not revert the UI status back to “verifying”. Audit can still store that historical event with its actual reception time.

Do not mechanically apply a “drop every lower version” rule to all consumers. A projection-building consumer needs to avoid state regression; an audit consumer may need to keep all valid events; a consumer producing business effects must check the specific effect type and idempotency. Receiving an old event does not mean deleting all trace of it.

`aggregate_version` of request A and request B are not on the same ordering axis. Request A version 30 is not necessarily newer than request B version 2. If account-level state protection is needed, use an account security version issued by the authoritative source, or query the source per contract; do not compare version numbers from different scopes.

### 8.3. Historical events are not current state

An account might recover successfully at 10:00 and then be locked due to attack detection at 11:00. The 10:00 completed event remains historically true; it must not be used at 12:00 to clear the lock state.

Similarly, `authentication_epoch_after = 42` describes the outcome of that completion. If the account is currently at epoch 45, consumers must not set the epoch back to 42. The session management source still owns current effective state.

Consumers should not use two machines' timestamps to resolve access authority disputes on their own. Clocks can drift and events can arrive late. Current access authority must be decided by the authoritative authentication mechanism, not by display order on a timeline.

## 9. Competing cancellation, expiry, and finalization

A cancellation request may arrive concurrently with credential change confirmation or a finalization command. To prevent two conflicting terminal states, state transitions must be serialized at the source via locking or conditional updates on version and state.

| Race condition | Handling principle |
| --- | --- |
| Cancellation committed before finalizer checks | Finalizer does not transition a canceled request to completed |
| Finalization committed before cancellation request | Cancellation request does not rewrite history as having no effect |
| Confirmation from old generation arrives after new generation exists | Do not use it as a receipt for the new generation |
| Token expires before action is authorized | Do not execute the action merely because the command entered a queue |
| Token expires after valid consumption and credential change | Accurately record the effect; do not assume all changes were reverted |
| Remote effect state unknown after timeout | Reconcile operation ID; do not guess success or failure |

If cancellation wins before any effect occurred, it can block subsequent steps. If credentials already changed in another service, canceling the workflow does not automatically revert the credential. State must reflect applied effects, remaining pending steps, and whether additional security actions are needed.

Do not restore an old password to simulate rolling back a password reset. Systems should not retain old passwords in a recoverable form. Post-incident responses may include locking the account, disabling credentials, or requiring re-verification, but those are separate authorized, audited actions—not editing an already emitted completed event.

If fencing by generation or account security version is used, credential/session services must also check anti-stale-command conditions before applying. A coordinator rejecting an old confirmation after the effect happened only protects its own workflow; it cannot retroactively prevent changes already executed by another service.

## 10. Securing the event emission and consumption path

### 10.1. Authenticating origin instead of trusting self-declared metadata

Consumers must not trust `producer_id` in JSON merely because it names the recovery service. Require authenticated workload identities, publish permissions by topic or event type, and mechanisms matching real origin against the envelope. If the broker does not automatically provide producer identity to consumers, the architecture needs a way to guarantee provenance, such as trusted ingress attaching protected metadata or suitably authenticated envelopes.

A valid producer identity still needs permission to emit the right event type and tenant scope. A notification worker should not be allowed to forge completed; a producer serving one tenant must not write events for another tenant.

Restricting subscribe permissions is equally important. Topics containing recovery history can reveal when users lost MFA or replaced devices. Do not treat the message bus as an internal network where every workload can read everything.

### 10.2. Validating minimal structure and semantics

Consumers must check supported schema version, required fields, data types, size limits, enums, and basic logical relationships. For example, completed under a policy requiring session control must not have `status = REQUESTED` in the contract chosen for this lesson.

Valid schema does not prove the action was actually performed. Trust in an event also relies on authoritative origin, durable write paths, and producer protections. When conflicts with authoritative sources or signs of tampering appear, handle them as investigable anomalies rather than silently modifying sensitive data based on the event.

### 10.3. Never automatically grant privileges from a completion event

Standard consumers must not do the following merely because they received completed:

- Issue a new login session or access token for the subject.
- Bypass MFA for a current operation.
- Change the recovery destination address to an arbitrary sender-supplied field.
- Delete current credentials to sync with a historical event.
- Initiate a new recovery attempt or create reusable recovery tokens.

If auto-login after recovery is required, it must be a dedicated session-issuance protocol with client binding, assurance checks, and appropriate session policy. Broadcasting an event to many subscribers is not a safe way to distribute login authority.

## 11. Retries, error events, and replay

### 11.1. Classifying errors before retrying

| Error category | Example | Handling approach |
| --- | --- | --- |
| Transient | Consumer database timeout, broker interruption | Bounded retry with backoff and backlog monitoring |
| Contract incompatibility | Unsupported schema version | Quarantine or controlled halt; coordinate consumer deployment |
| Invalid data | Missing completion ID or bad enum | Do not execute effects; log error with investigation IDs |
| Origin or tenant violation | Producer lacks permission to emit completed | Reject, security alert, and preserve appropriate audit trail |
| Immutability conflict | Same event ID with different payload | Do not overwrite; quarantine and reconcile with source |
| Unknown effect | Notification provider accepted but response timed out | Reconcile operation or idempotency before resending |

Do not infinitely retry a poison message at the head of a partition until valid events behind it stall. Nor should you acknowledge and discard failing messages into application logs without a recovery procedure.

If moving a message to quarantine and acknowledging the source, ensure quarantine storage is durable and follow-up ownership is defined. Quarantine records must reflect “not yet business-processed”, not counted as if the consumer completed the effect.

### 11.2. Replay for recovery must not recreate authority

Replay may be needed when rebuilding projections or recovering consumers. For display-only data, use a dedicated consumer or destination that only builds projections, with version and provenance controls. For notifications or side-effecting workflows, require business receipts or a restricted replay mode to avoid mass resends or triggering sensitive steps.

Do not let replaying completed re-invoke password change or credential enrollment paths. Those actions already occurred and the event merely records the outcome. If a business effect must be repeated to fix an error, create a new authorized operation with its own identity and justification.

When replaying, preserve original event identifiers and separate replay run metadata. Do not overwrite `occurred_at` with the current time to turn an old recovery into new activity. Consumers must know they are reading history, especially when old deduplication state has passed retention.

## 12. End-to-end example: credential changed while session remains pending

Suppose a password reset flow's policy requires the new credential to be applied and old sessions invalidated under the committed mechanism. The steps below show why individual service outcomes must be separated from flow-wide completed.

| Milestone | Observed state | Correct behavior |
| --- | --- | --- |
| T1 | User eligible to use recovery authority | Authorize operation with exact purpose, binding tenant/account/request |
| T2 | Single-use authority consumed; credential operation committed | Store receipt, transition to waiting on remaining mandatory step |
| T3 | Session service received command but has not finished applying | Display session control pending; do not emit completed yet |
| T4 | Session command times out at coordinator side | Reconcile operation ID; do not conclude unexecuted |
| T5 | Session service confirms revocation guarantee is effective | Store confirmation matching request, generation, and session scope |
| T6 | Coordinator evaluates completion predicate satisfied | Commit completed state, completion ID, and outbox in same transaction |
| T7 | Relay publishes and crashes before marking sent | Event may be redelivered with identical event ID |
| T8 | Audit, notification, and projection receive redelivered message | Each consumer deduplicates independently, without recreating existing effects |

If the session service does not recover, the system still knows the credential changed. It needs an incomplete state that can be resumed, monitored, and paired with appropriate account restriction policies. Emitting completed at T2 just to make the flow look successful loses the signal that someone else's session might still be active.

If the user resends the completion command after T6, the producer returns the durable result of the same operation when bindings and idempotency contract match. It does not issue a new completion ID. A command using the same idempotency key but requesting a different purpose or effect content must be detected, never reporting the new change succeeded merely because the old request succeeded.

At T8, the notification service may only have saved a send intent in its database. That does not make the source event wrong: policy defined notification as post-completion. The UI should distinguish “recovery completed” from “notification being sent” instead of collapsing all states into an ambiguous flag.

## 13. Contract versioning and operating the event pipeline

### 13.1. Payload changes vs. semantic changes

Adding an optional field can remain backward-compatible with old consumers if parsers and contracts allow. Changing the meaning of completed from “session already effective” to “session only requested” is a major semantic change even if JSON still parses.

`schema_version` describes the representation contract; `completion_policy_version` defines the business conditions applied. They do not replace each other. Consumers must know which policy types they support, or at minimum not infer guarantees beyond what the policy field provides.

Do not re-emit a new completed event merely to migrate historical payloads to a new schema. When upcasting for reads, preserve provenance, business identity, and original meaning; when correcting an actual mistake, use a correction mechanism with explicit references and authority. If a buggy producer emitted completed too early, handle the incident and resulting effects rather than just renaming events in the history store.

### 13.2. Metrics to observe

Monitor oldest outbox item age, relay backlog, time from finalization to broker, per-consumer lag, valid duplicates, ID conflicts, schema errors, and unresolved quarantined events. Beyond transport latency, measure how long requests sit waiting on credential or session control.

Do not use emails, raw tokens, or request IDs as metric labels with unbounded cardinality. Use event groups, producers, consumers, and error types as bounded labels; store reconciliation details in access-controlled channels via correlation references.

A dashboard showing the broker is up does not prove no events are missing. Reconcile completed state at the source against outbox or publish receipts, and as needed against ingestion in audit or critical consumers. Events that reached the broker but sit in a consumer dead-letter queue must still be tracked separately.

### 13.3. Business completion differs from delivery completion

Distinguish the following milestones operationally:

```text
Business completion committed
    -> Event stored in source outbox
    -> Broker accepted event durably under its contract
    -> Consumer committed its local processing
    -> External side effect confirmed where applicable
```

The first two milestones belong to the same source transaction in this lesson's design. Subsequent milestones can lag or fail independently. Do not use a single `published = true` column to infer that emails were sent, audit is searchable, and all projections are up to date.

When querying recovery status right after the API confirms success, projections might not be updated yet. The UI or API must know the projection's freshness watermark, or read durable results from the source per an appropriate contract, so users do not start another flow simply because the screen still shows pending.

## 14. Scenarios to verify during implementation

The table below lists design and verification scenarios for real-world applications. They do not imply the lesson's examples are already implemented or running in the current system.

| Scenario | Expected outcome |
| --- | --- |
| Credential applied while session control remains pending per mandatory policy | Do not emit completed yet; state reflects remaining work |
| Outbox write fails inside finalization transaction | Do not commit completed state for that transaction |
| Process crashes after source commit, before publish | Event remains durable for relay forwarding |
| Relay publishes twice due to lost ack | Same event ID and payload; consumers tolerate duplicates |
| Consumer crashes before committing inbox and intent | Redelivery can reprocess without losing the intent |
| Consumer crashes after commit but before acknowledge | Redelivery recognizes already processed; creates no second local effect |
| Two different event IDs carry the same completion ID and corresponding content | Business idempotency prevents recreating the same effect; buggy producer observed |
| Same event ID with different content | Do not upsert over original; create investigable conflict |
| Old progress event arrives after completed | Projection does not regress; audit can still retain history |
| Old request event arrives after a new account lock | Does not unlock or downgrade epoch based on historical event |
| Confirmation mismatches tenant, purpose, or generation | Not used as a finalization condition |
| Cancellation races with finalization | Only the appropriate source transition commits; existing effects still recorded accurately |
| Spoofed producer writes recovery service name in JSON | Not trusted if workload identity and origin permissions mismatch |
| Replay months of data to rebuild projection | Does not re-execute credential changes or issue sessions |
| Same idempotency key requests a different effect | Mismatch detected; does not report the new effect succeeded |
| Rejected payload contains secret fields | Secrets not copied into logs or unprotected quarantine |

Concurrency verification requires multiple connections or workers genuinely traversing the finalization boundary simultaneously. Delivery verification requires injecting failures both before and after commit/acknowledge. A happy path receiving a single message does not prove idempotency or zero event loss.

## 15. Common mistakes when using a completed event

| Mistake | Risk | Corrective direction |
| --- | --- | --- |
| Emit completed as soon as token is valid | Consumers assume credentials and sessions were handled | Define and verify completion predicate |
| Treat sent message as remote effect applied | Hides pending or failed states | Wait for confirmation from owning source and reconcile operations |
| Commit state then publish directly | Crash can lose the event | Write outbox in the same source transaction |
| Assign new event ID on every retry | Consumers fail to recognize the same event | Keep stable ID from outbox write |
| Inbox and local effects in two transactions | May lose work or execute twice | Combine local changes and inbox in one transaction |
| Use completed event as credential reset command | Replay could modify the account again | Separate authorized commands from historical facts |
| Use request version to compare across all account flows | Misorders and overwrites newer state | Use aggregate-scoped version or authoritative account version |
| Put raw tokens and credentials in payload | Subscribers or stores become account-takeover sources | Allowlist payload, minimal references, restricted read permissions |
| Drop failing messages to shrink backlog | Loses audit trail and post-processing work | Durable quarantine, alerts, and recovery procedures |
| Change completed to cancelled after effects committed | History no longer reflects reality | Record state and follow-up remediation with clear provenance |

A trustworthy `recovery.completed` requires an explicit business promise, a single authorized source to make that promise, and a durable write path tied to completion state. Consumers must treat it as a scoped historical outcome, handle duplicate and late deliveries, and keep access-granting decisions at the authoritative authentication source.

# Factor replaced event in account recovery

## 1. What does this event assert?

In an account recovery flow, a **Factor replaced event** describes a fact recorded by the service owning credentials: an old authenticator has been replaced with a new authenticator under the conditions of the recovery process.

For example, a user loses the phone containing their TOTP app. After completing the permitted recovery method and confirming setup of a new TOTP, the credential service disables the binding to the old authenticator, activates the new binding, and records the replacement event. Session management, notification, audit, and progress components can react to that event.

In the event name, the word “factor” is often used to refer to a registered authenticator. It must be distinguished from **authentication factor categories** such as something you know or something you have. Replacing an old TOTP with a new TOTP does not mean the account just gained an additional independent factor category. The business contract must state clearly which credential it replaced, rather than merely writing “MFA changed”.

An illustrative contract might define `FactorReplaced` as follows:

> At the credential-set version recorded in the event, the authoritative service committed terminating usability of the old authenticator per the service's model and activating the verified new authenticator for the exact account and purpose.

This scope does not by itself assert that all sessions have been revoked, all caches updated, notifications delivered to the user, or the entire recovery case completed. Those outcomes require their own state and execution evidence.

If the system allows keeping both authenticators concurrently for a transition period, name or describe the event according to that state. Do not use the same name meaning “old factor lost usability” while still letting the old factor authenticate without expressing the exception.

## 2. Distinguishing replacement requests from the replaced event

| Message | Meaning | What cannot yet be concluded |
|---|---|---|
| `ReplaceFactor` | Command proposing to perform a replacement | Whether the command is accepted and executed |
| `FactorReplacementRequested` | Accepted a request inside the workflow | That recovery evidence is sufficient or the new factor works |
| `FactorEnrollmentStarted` | Started setting up the new authenticator | That the user proved control of the new authenticator |
| `FactorReplaced` | Replacement per contract committed at the owning service | That effects in other services have completed |
| `RecoveryCompleted` | Completion conditions of the recovery workflow have been met | That every session type or external system is covered unless specified by contract |

A `FactorReplaced` event is not a command for consumers to create a new authenticator from message data. Nor is it standalone proof to log in, escalate privileges, or bypass MFA. Replacement authority must be checked **before** making the change at the service owning credentials.

OWASP treats changing MFA factors as a high-risk operation, recommending appropriate re-authentication, risk checks, and out-of-band notifications. When a user has lost their existing factor, apply the corresponding recovery method instead of treating an open session as sufficient proof. [OWASP: Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors)

NIST describes invalidating an authenticator as removing its binding to the account, while distinguishing lifecycle events such as enrollment, recovery, and notification. An application's event naming should reflect actual changes to that binding. [NIST: Invalidation and Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b.html#invalidation)

## 3. Conditions for emitting `FactorReplaced`

### 3.1. The service owning credentials confirms the change

The authoritative producer is usually the credential service or identity service that actually writes authenticator state. The recovery service may orchestrate and request replacement; the support service may assist with review. Neither component should emit a success event merely because it sent a command or received an “accepted” response.

Before committing, the owning service must verify conditions appropriate to the design, such as:

- Matching account and tenant; the old authenticator belongs to that account.
- Authority to perform replacement comes from an authenticated context with the right scope.
- Recovery evidence or decision is still valid, unrevoked, and matches this action.
- The new authenticator has completed the required verification step and is not bound to the wrong account.
- Policy permits the new authenticator type, including requirements to prevent security downgrades.
- The current credential-set version matches the operation's concurrency condition.
- A single-use authority cannot be used to perform two unintended changes.

These are conditions of the replacement command, not flags that the producer merely copies from the request. A `verified: true` field sent by the client or a ticketing system does not by itself prove the conditions were met.

### 3.2. Accurate semantics for TOTP, passkeys, and devices

For TOTP, generating a new seed or displaying a new QR code is only starting setup. The replacement event must be based on confirmed enrollment state per the workflow, not emitted as soon as the user sees the QR code. Neither the old seed nor the new seed appears in the event.

For passkeys, registration must complete and verification results must be checked per the authentication mechanism used. Recovering access and registering a new passkey is different from “recovering an old private key”. The event only references credentials managed by the server and the corresponding binding change.

A synced passkey may exist across multiple devices. Therefore, `factorId` is not implicitly the ID of a physical phone. When revoking that credential, the impact scope must be understood at the credential level, without assuming only one copy on the lost device was deleted.

If the user merely adds a backup method while keeping the old factor active, that is typically an additional enrollment event. If merely disabling a compromised factor with no new factor yet, that is a revocation event. Do not use `FactorReplaced` to obscure differences that affect consumers.

## 4. Binding the credential change and event in one transaction boundary

Two dangerous errors of direct dual writes are:

1. Emitting the event first and then the credential transaction rolls back: consumers believe the replacement happened even though authoritative data did not change.
2. Committing the credential and then the process dies before emitting the event: notifications, session controls, or progress trackers do not receive the change to process.

The **transactional outbox** bridges this gap by storing the event record in the same local transaction as the business change. The relay only emits committed records. The relay can still emit duplicates, so idempotent consumer handling is required. [AWS: Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)

```mermaid
sequenceDiagram
    participant R as Recovery service
    participant C as Credential service
    participant D as Credential DB and outbox
    participant P as Outbox relay
    participant B as Event broker
    participant K as Consumer
    R->>C: ReplaceFactor with authority and operation ID
    C->>C: Check evidence, scope, and version
    C->>D: BEGIN; replace credential; save event
    D-->>C: COMMIT
    C-->>R: Replacement recorded
    P->>D: Read committed event
    P->>B: Emit FactorReplaced
    B->>K: Deliver event, possibly redelivered
    K->>K: Verify source and persist processing durably
    K-->>B: Acknowledge per broker mechanism
```

Pseudocode at the service owning credentials:

```text
replaceFactor(authenticatedContext, command):
    authenticate caller and require access to the target operation

    begin local transaction
    lock credential aggregate for tenant and account

    if a completed operation exists for the scoped operation ID:
        require the command matches the original operation
        return the recorded result without performing a new replacement

    validate current authorization and recovery conditions
    require expected credential-set version matches
    require the replacement authenticator is verified and eligible
    require the old authenticator belongs to this account

    consume the locally managed one-use replacement permission
    revoke the old authenticator binding
    activate the new authenticator binding
    increment credential-set version

    store operation result
    insert FactorReplaced into the outbox
    commit local transaction
    return recorded result
```

The pseudocode assumes single-use authority is managed within the same transaction boundary or has already been converted into local authority via a protocol with clear guarantees. If the authority lives in a separate recovery DB, you cannot call a check API and declare the whole operation atomic. Design coordination for reservation, authority consumption, and replacement outcomes so retries do not reuse the authority.

Operation IDs must also bind to tenant, account, operation type, and corresponding content. Returning an old result is looking up a change that already occurred; it must not allow re-running the change merely because a past recovery decision was once valid.

## 5. Designing an explicit, data-minimal event contract

### 5.1. An illustrative envelope

CloudEvents can be used as a shared envelope while defining the application's business payload:

```json
{
  "specversion": "1.0",
  "id": "evt-factor-replaced-941",
  "source": "urn:learning:credential-service",
  "type": "com.learning.security.factor.replaced.v1",
  "subject": "tenants/tenant-08/accounts/account-482",
  "time": "2026-11-24T07:15:00Z",
  "datacontenttype": "application/json",
  "data": {
    "tenantId": "tenant-08",
    "accountId": "account-482",
    "recoveryCaseId": "recovery-731",
    "replacementOperationId": "replace-219",
    "credentialSetVersion": 18,
    "previousFactor": {
      "factorId": "factor-old-17",
      "type": "TOTP",
      "bindingState": "REVOKED"
    },
    "replacementFactor": {
      "factorId": "factor-new-39",
      "type": "TOTP",
      "bindingState": "ACTIVE"
    },
    "reasonCode": "LOST_AUTHENTICATOR",
    "authorizationDecisionRef": "decision-314",
    "securityActionPlanRef": "plan-512"
  }
}
```

Names, IDs, and versions are design examples. CloudEvents standardizes the envelope; fields inside `data` still require the system's own contract. Per the specification, the `source` and `id` pair uniquely identifies an event; when the same event is redelivered, consumers can use this pair to detect duplicates. `specversion: "1.0"` is the envelope version, not the payload version `v1`. [CloudEvents 1.0.2: Context Attributes](https://github.com/cloudevents/spec/blob/v1.0.2/cloudevents/spec.md#context-attributes)

### 5.2. Meaning of identifiers

| Field | What it is used for | Must not be used in place of |
|---|---|---|
| `source` + `id` | Recognizing the same event on redelivery | Producer identity authentication based solely on a self-declared string |
| `replacementOperationId` | Linking the event to one business replacement operation | Bearer token or authority to re-run the operation |
| `recoveryCaseId` | Tracing the related recovery workflow | Proof that all steps of the case are complete |
| `credentialSetVersion` | Monotonically increasing version of the credential set at the owning service | Global version across all sessions and all microservices |
| `previousFactor.factorId` | Identifying the old binding within the account scope | Seed, private key, or unique identifier of a physical device |
| `replacementFactor.factorId` | Identifying the committed new binding | Data for consumers to reconstruct the authenticator themselves |
| `authorizationDecisionRef` | Tracing the decision permitting replacement | Access permission requiring no further checks |
| `securityActionPlanRef` | Referencing the plan for handling security consequences | Confirmation that actions in the plan have executed |

In this one-old-one-new contract, the two factor IDs must be distinct and belong to the right account. If business logic replaces multiple credentials at once, a contract explicitly representing the change set and atomicity is needed; do not stuff a list into a field meant for a single object.

`time` represents occurrence time under the producer's contract, not broker delivery time or consumer processing time. Timestamps do not create reliable global ordering across services. You may need to additionally store reception and processing times to measure latency, without changing the meaning of the original event time.

### 5.3. Data that should not travel over the event bus

Do not put TOTP seeds, provisioning QRs, OTPs, recovery codes, password reset tokens, cookies, refresh tokens, or private keys into the payload. Consumers need to know change states and business references, not hold authentication secrets.

Emails, phone numbers, and identity documents should also not appear in full if consumers do not need them. Use references to data managed with separate access controls. References, account IDs, and timing information can still be sensitive data; do not treat them as public data merely because they contain no passwords.

Do not use free-form agent notes as a required field in integration events. A `reasonCode` with a controlled value set is usually easier to protect and interpret than a conversation transcript containing personal data.

## 6. Each consumer performs a specific responsibility

| Consumer | Appropriate reaction | Boundary to maintain |
|---|---|---|
| Recovery workflow | Record credential replacement step succeeded for the exact operation | Do not close the case while other completion conditions are missing |
| Session or security coordinator | Execute or orchestrate the session control plan | Do not treat receiving the event as proof all sessions were revoked |
| Notification service | Generate a factor-change alert via an authorized channel | Do not take an arbitrary address from the client as the recovery destination |
| Audit and risk detection | Record change, correlate with attack signals | Do not issue login authority from an audit record |
| Projection for support or UI | Display view-authorized progress and history | Do not use projections as the authoritative source for authenticator verification |

One event can trigger multiple independent effects. Determine which effects are mandatory for recovery to be considered complete, which can continue processing later, and behavior when one effect is delayed.

Consumers should not infer different security plans independently from the same reason code. If the system needs a unified plan, an authoritative component creates a plan with explicit scope and version; the event references that plan. Consumers execute their assigned parts and report outcomes under the same operation.

## 7. Handling duplication for both events and business effects

### 7.1. Relays can emit the same event multiple times

A relay can publish successfully and die before saving its checkpoint. Upon restart, it re-emits the outbox record. Preserve the same event ID for the same record instead of generating a new ID on every publish.

Consumers can manage an inbox with a unique constraint on:

```text
(logicalConsumer, eventSource, eventId)
```

`logicalConsumer` is the stable identity of the processing function, not the ID of an ephemeral pod. If every deployment changes the deduplication key, redeliveries may be processed as brand new.

In the same local transaction, the consumer records event acceptance and saves the work to be performed. Acknowledge the message per the broker mechanism only after required data has been durably stored.

### 7.2. An inbox does not make external APIs atomic

A typical handling pattern can look like:

```text
handleFactorReplaced(event):
    validate envelope, supported schema, producer provenance and tenant

    begin local transaction
    if this logical consumer has already accepted source + event ID:
        commit and acknowledge delivery
        return

    derive the permitted effect from the bound security action plan
    persist a work item with a unique business-effect key
    persist any required outgoing command in a local outbox
    record inbox status as ACCEPTED
    commit local transaction

    acknowledge delivery
```

`ACCEPTED` means the work was durably accepted. A separate worker must still execute the work, save results, and retry by state. Do not interpret that inbox row as meaning the notification was sent or sessions were revoked.

If calling an external API inside the transaction and then writing the inbox, a gap remains: the API may have succeeded while the local transaction rolled back. On retry, the API gets called again. You need idempotency at the receiving API or an effect execution protocol with the same business key and outcome reconciliation.

For example, an effect key can be bound to:

```text
(tenantId, replacementOperationId, effectType, effectScope)
```

This key complements the event ID. It helps detect the same effect being requested again via remediation flows, two event versions, or multiple integration paths. Key scope must be defined carefully so two legitimate actions are not accidentally merged.

For sending notifications, a provider accepting a request and losing the response can leave the system unsure whether it was sent. Do not promise “delivered exactly once” if the provider and protocol do not guarantee it. Designs should minimize duplicates, reconcile when feasible, and make notification content tolerant of resends.

### 7.3. Deduplication retention must match replay capability

If the broker retains events longer than the inbox retains processed keys, an old replay can recreate effects. Therefore, retention policies, backup restoration, and replay must be designed together.

Some effects may need operation records or business keys more durable than the inbox lifecycle. Do not delete all processing trails merely because a message was acknowledged at the broker.

## 8. Ordering, versions, and replay do not share the same meaning

### 8.1. Maintaining per-account ordering when infrastructure supports it

An illustrative routing key is the tenant and account pair. With brokers supporting ordering within each partition or queue, keeping changes for the same account on one stream makes consumer handling easier. Relays and retry mechanisms must also preserve that assumption; picking the same key alone is insufficient to guarantee the entire pipeline.

Routing keys are only a transport decision, not a tenant authorization mechanism. Consumers still need to verify that the message belongs to the scope they are allowed to handle.

### 8.2. Do not drop every event with a lower version than a global watermark

Suppose there are two independent changes for the same account:

```text
credentialSetVersion 18: replace factor A with factor B
credentialSetVersion 19: replace factor C with factor D
```

If event 19 arrives first, a consumer updating `lastVersion = 19` and dropping event 18 may forget to process the consequences of replacing A. That is a bug when the payload is a **delta**—describing only what changed—rather than a full snapshot of the entire state.

Distinguish:

- Full-state projections may apply version rules if the contract truly provides enough information to replace the old version.
- Mandatory effects for each operation must be tracked per operation, not dropped merely because a higher version was seen.
- If context is missing, the consumer reconciles with authoritative data or waits per a defined strategy; do not guess which authenticators remain active.

Gaps in `credentialSetVersion` also do not necessarily prove missing events. Versions may increment due to other change types that the consumer does not subscribe to. Stream contracts must clarify which versions are contiguous for specific subscribers.

### 8.3. Replay must not re-activate credentials or revoke the wrong scope

A `FactorReplaced` from last month is a historical fact, not a directive to re-activate last month's new factor. That factor may have since been replaced again or revoked. Consumers building projections need a strategy to reconstruct state accurately without overwriting current data with stale assumptions.

Replay should also not turn into “revoke all sessions existing when the message is received”. If the user already has a valid new session after recovery, a late old event could accidentally revoke that session.

Session control plans must bind to the original scope, such as a session generation or session set determined by the authoritative service. Consumers look up and execute the exact plan. If new risk requires broader revocation, that is a new security decision with its own traceability, not silently changing the meaning of an old event.

Resending notifications for an old event must also avoid giving the impression the change just happened. Content and replay rules must distinguish initial sends, error retries, and projection rebuilds that do not send notifications.

## 9. Event latency and session control

Replacing an authenticator does not automatically invalidate previously issued sessions. Someone holding a valid cookie or refresh token can continue accessing the account if the system has not applied the corresponding revocation policy.

A timeline must be analyzed clearly:

```text
t0: credential service commits replacement
t1: relay emits FactorReplaced
t2: consumer receives the event
t3: session service performs the requested action
t4: access checkpoints observe revocation effect
```

The interval from `t0` to `t4` does not disappear merely because messages are delivered fast in tests. If the safety requirement is to block a group of sessions immediately during replacement, an enforcement mechanism meeting that requirement is needed: for instance, restricted state checked at access points, session generation checked from a sufficiently fresh source, or a mandatory synchronous step in the workflow.

Each option must explicitly state scope, cache freshness, and behavior when the check source is unreachable. Incrementing a version number in the credential DB while resource services do not check that number produces no revocation effect.

Similarly, deleting refresh tokens can block issuing new access tokens, without immediately invalidating still-valid self-contained access tokens. The workflow must understand actual token and session mechanisms before recording completion.

Progress can be displayed by separate outcomes:

- Authenticator has been replaced.
- Session control plan is processing or has met required conditions.
- Notification was accepted for sending or has an appropriate delivery result.
- Completion conditions of the recovery case have been met.

These states help users and support staff understand exact outcomes. Do not automatically issue a full login session merely because a consumer saw `FactorReplaced`; session issuance must follow an authorized authentication or recovery flow.

## 10. Trusting producers and protecting the event stream

### 10.1. Event names do not authenticate origin

A message carrying `source: "urn:learning:credential-service"` can still be forged data if any application has permission to write to the topic. Producers need workload identity, restricted publish permissions, and protected transport channels; consumers need to verify which sources are allowed to create this event type.

When events cross intermediaries or organizational boundaries, origin and integrity verification mechanisms suited to the trust model may be needed. Signatures, if used, still require rules on keys, issuers, audiences, and validity periods; signature verification alone does not turn an event into credential-change authority.

Do not grant support services or frontends permission to publish success events into the same stream as the credential owner. Separate command sending, outcome event emission, and data reading according to responsibility.

### 10.2. Validating before producing effects

Consumers should validate the envelope, event type, supported version, size, payload structure, tenant, reference consistency, and trusted origin. If `subject` and `data.accountId` describe two different accounts, reject or quarantine per procedure; do not arbitrarily pick one field and continue.

Action plan references should be resolved through authorized interfaces and formats. Do not accept an arbitrary URL in a message and call it, as that can create access paths to unintended destinations.

Valid schema only proves data is well-structured. It does not prove the operation truly exists, the user was verified, or the message came from an authorized producer.

### 10.3. Limiting copies in logs, DLQs, and analytics systems

Events can appear in many places: brokers, history stores, dead-letter queues, traces, dashboards, and projection-building environments. Access policies and retention must cover those copies.

Do not log full payloads by default if only event ID, operation ID, event type, and processing outcome are needed. When moving to a DLQ, keep enough data for investigation and controlled replay, while protecting the DLQ as part of the security data system.

## 11. Retries, quarantine, and reconciliation

| Scenario | Required behavior |
|---|---|
| Credential transaction rolls back | No success event exists that the relay could emit from that transaction |
| Commit succeeds then producer dies | Outbox still holds enough data to emit the event after recovery |
| Broker receives event before relay saves checkpoint | Allow re-emitting the same event; consumers guard against duplicate processing |
| Consumer dies after local commit before ACK | Redelivery produces no unintended extra business effects |
| Session API times out after receiving command | Look up by operation or idempotency key; do not assume failure and issue a broader command |
| Unsupported schema | Quarantine or halt the processing branch per policy; do not silently skip a mandatory security effect |
| A consumer lags for a long time | Monitor lag and operation progress; recovery must not close under false conditions |
| Old event is replayed | Do not reactivate old factor, recreate recovery authority, or revoke the wrong scope of new sessions |
| Notification delivery fails | Bounded retry with monitoring; do not reactivate the old authenticator to compensate for a send error |

Retries should distinguish transient failures from data or authorization errors. Infinitely retrying a malformed message will not finish the workflow and can block other messages.

When a mandatory effect sits in a DLQ, moving the message to the DLQ does not mean the security task is resolved. There must be an owner, a pending state, and a clear reconciliation path.

Reconciliation can inspect committed operations lacking required processing outcomes, undelivered outbox entries, or incomplete action plans. Remediation must not generate a fake “success” event to force dashboards green. If replaying the same event, preserve event identity; if creating a new corrective action, require separate identity, authorization, and traceability.

A failure in notifications or projections is not a reason to re-enable a revoked authenticator. Compensation in security business logic must weigh risk; do not mechanically apply rules reversing all prior steps.

## 12. Schema evolution and implementation verification

When extending events, optional fields with clear meanings and safe default rules may be added. Do not change the meaning of `ACTIVE` from “usable” to “pending verification” while keeping the same contract version.

If running two event versions concurrently for the same operation, prevent two consumers or two processing branches from duplicating effects. Operation linkage and business effect keys protect beyond event-ID deduplication. Do not rely on two messages having similar names to recognize they describe the same change.

Key test scenarios for an implementation of this lesson:

| Test | What must be proven |
|---|---|
| New TOTP not yet confirmed | Do not emit `FactorReplaced` meaning activated |
| Command uses wrong tenant or wrong account | Does not change credentials and does not record a success event |
| Two requests concurrently use one replacement authority | Only the permitted outcome occurs; single-use authority cannot create two changes |
| Two requests race on the same credential version | Conflict handling or serialization matches contract |
| Rollback after writing outbox inside transaction | No event from the rolled-back transaction is emitted as a committed fact |
| Same event delivered multiple times | Inbox and business effects are not duplicated unintentionally |
| Event 19 arrives before event 18 of two different deltas | Mandatory effect of the earlier operation is not dropped |
| Replay after the new factor has been replaced again | Does not restore stale authenticator state |
| Replay after user has a valid new session | Session action stays within the original plan's scope |
| Consumer receives forged event from unauthorized producer | Does not produce notifications or security actions from that source |
| Event has conflicting references and tenant | Rejected or quarantined with appropriate investigation trail |
| A mandatory effect has not completed | Recovery workflow accurately reflects pending state |
| Events stored in logs and DLQ | No seeds, OTPs, recovery tokens, or session secrets appear |

Operationally, you can measure age of unpublished outbox records, time from commit to consumer, duplicate deliveries, effects currently retrying, incomplete operations, and quarantined messages. Measurements should be correlatable via event ID and operation ID without logging secrets.

A `FactorReplaced` is useful when it accurately describes a committed change and lets services carry out follow-up responsibilities in a controlled manner. Recovery safety still depends on the replacement being properly authorized, effects executed within exact scope, and completion outcomes reflecting the system's real guarantees.

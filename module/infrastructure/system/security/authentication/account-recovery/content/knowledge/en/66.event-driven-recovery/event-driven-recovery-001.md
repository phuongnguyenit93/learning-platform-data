# Recovery initiated event

## 1. What does a recovery initiated event represent?

A **recovery initiated event** is an event indicating that the system has durably recorded a valid account recovery request at the business intake level. In this lesson, the event name used is `RecoveryInitiated`.

The event describes something that **has happened**: a recovery record with its own identifier has been created and placed in the initial state. It does not prove the sender is the account owner, does not confirm that identity evidence has met requirements, and does not grant permission to change a password, MFA, passkey, or authentication device.

For example, a user reports losing the phone containing their MFA app. After the necessary intake checks, the Recovery Service records the request in the `INITIATED` state and records the corresponding event. The Risk Service can use the event to start an assessment; the Notification Service can send an alert to an authorized channel; the audit system can correlate the progression. Those steps must still comply with permissions and the current state of the request.

Three meanings must be separated clearly:

| Concept | Meaning | Does it allow immediate recovery? |
|---|---|---|
| HTTP request received | The server received a message from outside | No |
| `RecoveryInitiated` | A request was accepted according to the contract and durably stored | No |
| `RecoveryApproved` or an equivalent authorizing state | Required business conditions have been met according to policy | Only permits the specific approved steps, does not implicitly create a full session |

The event name is not a mandatory standard for every system. What matters is that the development team agrees precisely on the conditions under which it is emitted and not emitted. If `RecoveryInitiated` has a different meaning in a system, that contract must be documented explicitly; do not leave consumers to guess from the name.

## 2. Boundaries between commands, public responses, and internal events

### 2.1. Commands request an action; events record a result

A command such as `InitiateRecovery` asks the Recovery Service to attempt to initiate a record. The service has the authority to validate, reject, merge with an existing record, or create a new record. `RecoveryInitiated` is only created when initiation is actually recorded.

```text
InitiateRecovery
    → check intake conditions
    → create and save new request
    → record RecoveryInitiated
```

Do not allow the browser side to emit a message named `RecoveryInitiated` directly into an internal topic and treat it as a business fact. A message with valid JSON structure can still originate from a source that has no authority to establish the event.

### 2.2. Public responses do not need to reflect every internal detail

The recovery form can return a generic message such as:

> If the information matches an eligible account, instructions will be sent through a registered channel.

For inputs that cannot be mapped to an account or do not meet intake conditions, the system may not create a real recovery record. In that case, do not create a fake `RecoveryInitiated` just to make public responses look uniform.

If all form submissions need to be tracked, use anti-abuse data or a different intake observation event with its own contract, such as `RecoverySubmissionObserved`. Consumers must not interpret it as meaning a real account exists or a request has been accepted.

Account enumeration protection must consider content, HTTP status codes, structure, response timing, and rate limiting together. Keeping an event strictly internal does not by itself eliminate leaks in APIs, support logs, or status check pages.

### 2.3. Initiation does not implicitly alter authentication factors

When a request is created, the system may begin a risk assessment or verification workflow. A consumer should not infer that it needs to automatically remove MFA, change email, create a temporary password, or revoke all sessions from this event alone.

In particular, unauthenticated users can often start a forgot-password flow. If every initiation automatically locks the account or revokes all sessions, an attacker who knows an email address can cause disruption for others. Protective actions that affect access must be based on an authoritative decision and specific conditions.

## 3. When may `RecoveryInitiated` be emitted?

In this lesson's illustrative contract, the event exists only after the following conditions are met:

1. The request has passed structural validation and the intake controls applicable to that flow.
2. The account and organization scope have been resolved by an authoritative component, rather than taking an arbitrary `accountId` straight from the client and trusting it immediately.
3. The intake policy has decided to create a new record, rather than rejecting or returning an existing record.
4. The record has a `requestId`, the `INITIATED` state, a server-assigned initiation timestamp, and the first version.
5. The record and the outbox event record to be emitted have committed in the same storage transaction, following the outbox design.

“Eligible for intake” does not mean every verification step is complete. Expensive or asynchronous assessments can run afterward, provided the initial state and consumers do not interpret them as an approval result.

### Illustrative decision table

| Scenario | Create a new initiated event? | Explanation |
|---|---|---|
| Successfully created a new record | Yes | The event accurately describes the record just saved |
| Record creation transaction rolled back | Do not publish to broker as an occurred event | There is no durable state for consumers to rely on |
| Client retries the same operation that already succeeded | Do not create a new business event for the same outcome | Return an idempotent result or continue processing the existing record |
| Broker redelivers the same event | Not a new initiation | Consumers handle duplicate delivery |
| User submits additional evidence for an open record | Do not reuse `RecoveryInitiated` | This is a different progression of the same record |
| An old record is closed and policy allows creating a new record | Yes, with a new `requestId` | Two requests have different lifecycles and histories |
| Input has no corresponding account | No under this lesson's contract | Do not turn form observation data into a real record |

Do not emit the event before committing and hope the transaction succeeds. Consumers can run very quickly and send alerts or start work for a request that never actually existed.

## 4. Invariants to preserve

**Each record has one business initiation.** This event has a stable identifier. Outbox relay or broker retries must not generate a different `eventId` for the same record merely because it is being redelivered.

**An initiation does not verify the sender's identity.** If the requester merely declares a lost passkey, the declared value is unverified input. It does not mean the passkey was actually lost or the account was compromised.

**The event grants no authority to act.** Knowing `requestId`, `eventId`, or receiving the event does not authorize setting a new password. Consuming a recovery capability or performing a state transition must go through separate checks.

**State version follows the record.** Under this lesson's contract, `aggregateVersion = 1` is the initial version. Subsequent state transitions increment the version according to the aggregate's rules; do not increment the version merely because the broker redelivers.

**Timestamps have specific meanings.** `initiatedAt` is the business time when initiation was recorded using the server clock. The time the relay actually sends and the time the consumer receives are different milestones; do not overwrite `initiatedAt` with a retry timestamp.

**Consumers act only within their authority.** The Risk Service evaluates risk; the Notification Service sends alerts; the audit system records trails. No consumer may assume additional authority to change credentials just because it heard the event.

These invariants must be enforced through access permissions, transactions, data constraints, and state transition rules. Writing them in documentation without corresponding mechanisms is not enough to protect accounts.

## 5. Data contract design

An initiated event should contain enough information for consumers to route and correlate work, without carrying the entire identity profile.

```json
{
  "eventId": "a79c4c5f-0a58-4c09-8e56-f71bdf6ca721",
  "eventType": "RecoveryInitiated",
  "schemaVersion": 1,
  "producer": "recovery-service",
  "tenantRef": "2cf0b3fe-1c39-4431-8f5f-3494bc94d61e",
  "aggregateType": "RecoveryRequest",
  "aggregateId": "3ed83ec4-d1b5-4435-bb65-310e034cf5bf",
  "aggregateVersion": 1,
  "occurredAt": "2026-12-10T07:30:00Z",
  "correlationId": "47aa228e-f13c-4497-af2f-8d5c354696de",
  "causationId": "2b2d3ed7-4b45-49b5-aef1-bcbfbeb9bd37",
  "data": {
    "requestId": "3ed83ec4-d1b5-4435-bb65-310e034cf5bf",
    "accountRef": "60e8c724-6820-48dc-a271-37f5d1438b96",
    "declaredLoss": "MFA_DEVICE",
    "initiationChannel": "PUBLIC_WEB",
    "initiatedAt": "2026-12-10T07:30:00Z"
  }
}
```

### Meaning of field groups

| Field | Role | What must not be inferred |
|---|---|---|
| `eventId` | Stable event identifier for tracking and deduplication | Not an access token |
| `eventType`, `schemaVersion` | Identify the meaning and structure of the contract | Does not replace producer authentication |
| `producer` | Declares the business source per the contract | A string in JSON does not prove origin on its own |
| `tenantRef` | Scopes the organization when the system is multi-tenant | Do not trust if supplied only by the client |
| `aggregateId`, `requestId` | Link back to the exact recovery record | Does not grant permission to read the record |
| `aggregateVersion` | State transition version described by the event | Not a delivery count or retry count |
| `occurredAt`, `initiatedAt` | Server-assigned business milestones; identical in this example | Not proof of successful delivery time |
| `correlationId` | Correlates work across the same flow | Not a login session identifier |
| `causationId` | Links the command or event that caused this progression | Not proof of user consent |
| `accountRef` | Internal reference to route authorized work | Does not mean the requester's identity has been verified |
| `declaredLoss` | Normalized loss type declared by the requester | Does not confirm the device or factor was actually lost |
| `initiationChannel` | Intake context assigned by the server | Does not express authentication strength or trust level by channel name alone |

`aggregateId` and `data.requestId` are repeated to illustrate the envelope and payload. If this approach is chosen, verify that they match. Alternatively, design it to appear in only one place; do not create two sources of truth that can conflict.

Not every consumer needs `accountRef` or `declaredLoss`. You can use audience-filtered integration contracts or a narrowly scoped resolver. A shared topic for all components is not a reason to stuff sensitive data into the payload.

### Data to avoid putting in shared events

- Passwords, OTPs, recovery codes, or password reset tokens.
- MFA seeds, private keys, or credential secret material.
- Identity document images, biometric templates, or full verification answers.
- Raw cookies, bearer tokens, authentication headers, or unfiltered device fingerprints.
- Free-form user text that may contain personal information or content unsafe for logs.

`accountRef` can still be linked to an individual even if it is not a plaintext email. Data replaced with IDs still requires access controls, retention limits, and usage restrictions.

## 6. Durable publishing with transactional outbox

A common problem is that writing to the database and sending to the broker are two separate operations:

```text
Error-prone approach A:
  save request → commit → send to broker
  If the process stops before sending, the request exists but the event may be lost.

Error-prone approach B:
  send to broker → save request → commit
  If the transaction rolls back, consumers already saw an event with no corresponding record.
```

The transactional outbox bridges the gap between the business change and the intent to emit an event by writing both in the same local transaction.

```text
BEGIN TRANSACTION
  Receive or look up the result of the same command via the idempotency mechanism.
  If a result already exists: return the result, do not create another record.
  If it is a new command:
    - check business conditions requiring consistency within the transaction;
    - create RecoveryRequest in INITIATED, version = 1;
    - create RecoveryInitiated with a stable eventId;
    - write the event to the outbox;
    - store the link between the command and the result.
COMMIT
```

A relay reads committed records and forwards them to the broker. If the relay finishes sending but fails before marking the record as sent, the record may be redelivered. Thus, the outbox durably records the publishing intent but does not by itself guarantee exactly-once delivery across all components.

If a transaction creates only one record, do not detect duplicate commands via “SELECT not found then INSERT” without concurrency constraints. Two concurrent requests can still both see that it does not exist. Use unique constraints, a claim/lock mechanism, or an equivalent protocol with explicit conflict handling.

Idempotency keys must be properly scoped, for example by tenant, operation type, and authorized subject or intake context. Do not use a global client-chosen key to return someone else's recovery result. Idempotency does not replace authorization and does not prevent an attacker from creating multiple new commands with different keys.

## 7. Coordination flow after the event is emitted

```mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery Service
    participant D as Recovery DB and Outbox
    participant B as Broker
    participant K as Risk Service
    participant N as Notification Service
    participant A as Audit System

    U->>R: InitiateRecovery
    R->>R: Validate intake and account scope
    R->>D: Write INITIATED record and RecoveryInitiated
    D-->>R: Commit succeeded
    R-->>U: View-authorized response
    D->>B: Relay committed event
    B-->>K: RecoveryInitiated
    B-->>N: RecoveryInitiated
    B-->>A: RecoveryInitiated
    K->>K: Evaluate per permissions and current state
    K-->>R: Evaluation result with version context
    N->>N: Select message and authorized channel
    A->>A: Record filtered audit trail
    R->>R: Validate and decide next state transition
```

Independent consumers may run at different times and do not necessarily finish in a common order. Sending an email does not mean the Risk Service has finished; the Risk Service having a result does not mean the user has received an alert.

If one step depends on the result of another, express that condition using state, a follow-up command, or an authoritative coordinator. Do not use arbitrary wait timers between consumers to simulate a business ordering.

## 8. How should consumers process the event?

A consumer should go through origin verification, contract validation, deduplication, authorization, and current applicability checks before producing a business side effect.

### 8.1. Durable processing before acknowledging to the broker

For a side effect within the consumer's own database, the transaction can be structured as follows:

```text
Receive event.
Verify source and validate contract.

BEGIN LOCAL TRANSACTION
  Claim event using unique constraint (consumerName, eventId).
  If already processed successfully: do not recreate the side effect.
  If not yet processed:
    - check conditions within the consumer's authority;
    - save local result or pending task to execute;
    - mark processing succeeded in the same transaction.
COMMIT

ACK to broker after durable processing succeeds.
```

“Claim” here is a concurrency-safe operation across multiple concurrent workers, not an in-memory check. If the transaction rolls back, the processed marker must also roll back. If the process stops after commit but before ACK, redelivery is recognized from the persisted state.

If a consumer needs to call an external provider, that call cannot be treated as an atomic part of a standard database transaction. Write a local task or local outbox entry and process it separately, with deduplication and handling for uncertain outcomes at the external boundary.

A notification consumer can deduplicate in two layers:

- `(consumerName, eventId)` to detect redelivery of the same event.
- `(requestId, notificationPurpose, recipientBinding, channel)` or a suitable business key to avoid duplicating the same effect when multiple valid paths lead to it.

The business key must distinguish genuinely different updates. Do not use only `accountRef` for permanent deduplication, because an account can have multiple valid records over time.

### 8.2. Malformed events must not default to valid recovery

If `requestId` is missing, the schema version is unsupported, or the declared loss type is invalid, the consumer must reject processing per policy, log a filtered error code, and route to the appropriate error handling destination. Do not default to “verified” or fall back to a less strict recovery method.

Distinguish unrecoverable data errors from transient infrastructure errors. Malformed JSON will not become valid after thousands of retries; a transient connection error should also not be discarded as invalid data.

### 8.3. Receiving an event does not grant read access to the entire record

A consumer may need additional data, but lookup APIs must still check service identity, tenant, purpose, and field scope. Permission to read a topic does not automatically grant permission to fetch identity document scans, tokens, or full session histories.

## 9. Late events, out-of-order events, and stale decisions

### 9.1. Ordering within a single record

Partitioning by `requestId` can help preserve ordering for events of the same record when the broker and publishing path satisfy the corresponding conditions. It does not guarantee global ordering across the system, across multiple topics, or between two records for the same account.

Suppose a consumer already knows a request was canceled at version 3 and then receives a redelivered `RecoveryInitiated` at version 1. The consumer must not reset the projection back to `INITIATED` or reopen the request. It can record the historical event if needed, while keeping the current state accurate according to the projection update protocol.

An incrementing `aggregateVersion` does not automatically require the consumer to receive every consecutive integer. If a topic carries only certain event types, version gaps can be valid. Only wait for consecutive versions when the stream contract guarantees an event exists for every step; if needed, define a separate sequence for the stream the consumer actually receives.

### 9.2. Risk assessments can become stale

A common race sequence:

```text
T1: Record is initiated at version 1.
T2: Risk Service starts evaluation from version 1 context.
T3: Account owner objects; record transitions to CANCELED.
T4: Stale evaluation result returns and recommends allowing continuation.
```

The Recovery Service must check that the result is still applicable before performing a state transition. This may require comparing the record version, account security data version, evaluation identifier, and current terminal state. A stale result must not overwrite a canceled request merely because it arrived last.

Checking state at the consumer and acting later still leaves a race window. The final decision must be checked inside an atomic/consistent operation at the component owning the change, using locking, conditional updates, or an appropriate protocol.

### 9.3. Multiple records for the same account

Two different `requestId`s can relate to the same `accountRef`. Per-record ordering does not prevent them from concurrently requesting MFA removal or a password change. Rules regarding active records, request supersession, and credential conflicts must be enforced at the account scope when needed.

`RecoveryInitiated` provides a fact to start work; it does not resolve all account-level constraints on its own. Do not delegate that authority to a consumer merely because it happened to receive the event first.

## 10. Java example: immutable event contract

This Java example uses `record` support to represent the data of an event already created by an authoritative service. It is not complete code for source authentication, outbox writing, or recovery approval.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record RecoveryInitiated(
        UUID eventId,
        UUID requestId,
        UUID tenantRef,
        UUID accountRef,
        long aggregateVersion,
        Instant initiatedAt,
        UUID correlationId,
        UUID causationId,
        DeclaredLoss declaredLoss,
        InitiationChannel initiationChannel) {

    public enum DeclaredLoss {
        PASSWORD,
        MFA_DEVICE,
        PASSKEY,
        AUTHENTICATOR_DEVICE,
        UNSPECIFIED
    }

    public enum InitiationChannel {
        PUBLIC_WEB,
        MOBILE_APP,
        SUPPORT_WORKFLOW
    }

    public RecoveryInitiated {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(tenantRef);
        Objects.requireNonNull(accountRef);
        Objects.requireNonNull(initiatedAt);
        Objects.requireNonNull(correlationId);
        Objects.requireNonNull(causationId);
        Objects.requireNonNull(declaredLoss);
        Objects.requireNonNull(initiationChannel);

        if (aggregateVersion != 1L) {
            throw new IllegalArgumentException(
                    "RecoveryInitiated requires initial version 1");
        }
    }

    public String eventType() {
        return "RecoveryInitiated";
    }

    public int schemaVersion() {
        return 1;
    }
}
```

Key points when using this model:

- `declaredLoss` expresses a normalized declaration. `MFA_DEVICE` does not prove the sender owns the account or that the device was actually lost.
- `SUPPORT_WORKFLOW` does not by itself mean a support agent has finished verifying identity. Channel and verification outcome are separate concepts.
- The illustrative contract requires the initial version to be 1. If a system uses a different rule, change the contract consistently rather than letting producers and consumers interpret it differently.
- `eventId`, `requestId`, and initiation timestamp are created once in the business flow, stored alongside the record/outbox, and reused unchanged when republished.
- `record` provides an immutable data representation in the Java model, but does not prove origin or business state correctness.
- `eventType()` and `schemaVersion()` express contract values. Serialization adapters must map the envelope explicitly; do not assume every JSON library serializes these methods the same way.

The `aggregateVersion == 1` check only validates one invariant of the model. It does not prove the record was committed, the tenant is valid, or the creator had authority. Those checks belong to the business flow, intake layer, and corresponding persistence mechanism.

## 11. Producer authentication and data boundaries

### 11.1. The `producer` string is not proof

An attacker sending JSON can set `producer = recovery-service`. Origin must be authenticated via infrastructure mechanisms, topic/API authorization, and workload identity. If message signatures are used, verify keys, producer scope, and authenticated content according to the protocol.

Only the Recovery Service or an explicitly delegated component may establish this event type. A support tool, analytics service, or client has no authority to emit arbitrary business events merely because it can connect to the broker.

Authenticating the event source also does not authenticate the end user. A valid source may be recording a request from someone who has not yet proven their identity; consumers must preserve that distinction.

### 11.2. Tenant and account identifiers must be bound

In a multi-tenant system, publishing and processing permissions must align with `tenantRef`. Consumers should not take the tenant from the payload and bypass service identity scope, subscription configuration, or lookup API permissions.

When account data is resolved from an email, username, or client-submitted reference, the mapping must be performed by an authorized component. Never allow a recovery request from tenant A to spawn work on a tenant B account by changing a field.

### 11.3. Brokers and dead-letter queues are data stores

Payloads may be retained, replicated to other environments, placed into dead-letter queues, or loaded into observability tools. Therefore, read access, retention periods, and exported fields must be controlled according to purpose.

Do not log the entire event if the payload or extensions could carry sensitive data. For invalid schemas, log the failing field name or appropriate error code instead of dumping the full unvalidated body into logs. A secret reference capable of being exchanged for a token must also be evaluated by its actual usage privileges, not superficially dismissed as “just an ID”.

## 12. Schema evolution and event replay

### 12.1. Structural changes must not silently alter semantics

Optional fields may be added under published compatibility rules. Changing the meaning from “request was created” to “identity was verified” is a major business change that must not be hidden under the same name and old version.

Consumers need a policy for unsupported schemas or enums. Do not map a new lost-factor type to a lower-assurance method automatically. The `UNSPECIFIED` value in the example is a defined declaration option, not a dumping ground for invalid data to keep recovery moving.

Distinguish three kinds of versions:

| Version | Description |
|---|---|
| `schemaVersion` | Shape and data contract of the event |
| `aggregateVersion` | State transition step the event describes in the record |
| Consumer program version | Deployed version interpreting and handling the event |

Upgrading a consumer version does not turn an old event into a new initiation.

### 12.2. Replay must distinguish rebuilding data from creating external side effects

Reading history to rebuild projections should not automatically resend all alerts, create new tokens, or trigger batches of assessments that can affect account state. Use a dedicated consumer solely for rebuilding data, or a replay mode with clearly bounded permissions and effects.

If the goal is to reprocess a genuinely failed task, still check current state and action validity. A canceled or completed request must not be reopened because the system is replaying an initiation event from days ago.

Deduplication data also has retention limits and operational boundaries. When an old inbox is purged or a backup is restored, an old event can appear as never processed. Therefore, sensitive actions still need invariants and state checks at the decision owner, rather than relying solely on the inbox retaining `eventId` forever.

### 12.3. Using events does not mean using event sourcing

A system can store current state in a database and emit integration events via an outbox. In that case, the broker or a lagging projection does not become the authoritative source of recovery authority.

If choosing event sourcing, explicitly design stream write authority, versioning, aggregate reconstruction, and sensitive data in history. Simply having a `RecoveryInitiated` topic does not provide those properties automatically.

## 13. Observing the initiation flow without leaking accounts

Useful metrics include outbox lag, age of unprocessed events, duplicate deliveries, schema error rates, tasks skipped due to terminal state, and per-consumer lag. They help distinguish “request was saved” from “post-initiation tasks have run”.

Logs can be correlated by `eventId`, `requestId`, `correlationId`, version, and outcome code. Lookup permissions for those identifiers still need access control; someone who merely knows an ID must not be able to view the recovery record.

Do not use email addresses, phone numbers, tokens, or full identifying data as metric labels. Do not expose internal dashboards with per-account metrics to unauthorized users. Support tools must display accurate states, avoiding saying “recovered” when only an initiated event has been observed.

If the outbox backs up, an “accepted” response may still be accurate when the record is saved, but the system needs to detect that subsequent steps have not run. Timeout handling, user notifications, and continuation conditions belong to business policy; do not assume queues will eventually drain so every request can wait indefinitely.

## 14. Learning scenarios to verify the design

| Scenario | Expected behavior |
|---|---|
| Record creation transaction rolls back | No initiation event is published as a committed fact |
| Record and outbox committed, application process stops | Relay can recover publishing from durable data |
| Relay sends successfully then stops before marking sent | Consumers tolerate receiving the same `eventId` again |
| Two concurrent initiations use the same idempotency key in the same scope | Does not create two records due to inconsistent duplicate checks |
| Same account has two requests with different keys | Apply open-record limits and conflict policy; idempotency alone does not solve this |
| Unauthenticated user initiates a lost-MFA flow | Do not treat the event as proof of account ownership |
| Notification Service receives the event | Creates notifications only per permissions; does not remove MFA or issue tokens |
| Request is canceled before risk result returns | Stale result does not transition the request to an allowed continuation state |
| Consumer already saw terminal state then receives initiated event again | Does not regress state to `INITIATED` or reopen the record |
| Topic only emits certain event types so version gaps exist | Does not wait forever for a version the contract does not guarantee will appear |
| Client spoofs `producer` or `tenantRef` fields | Controlled by source authentication and scope authorization |
| Delivery callback reports email delivered | Does not turn into identity verification or successful recovery |
| Rebuild projection from history | Does not resend alerts or recreate unintended sensitive side effects |
| Inbox exceeds retention then encounters old event again | Business invariants still prevent recovering a closed record |
| Input matches no account | API maintains anti-enumeration behavior, creates no fake record event |

## 15. Design mistakes to recognize

**Emitting before commit.** Consumers can start work for a record that never exists. State and publishing intent must be coupled in a durable transaction.

**Using the event name as verification evidence.** `RecoveryInitiated` only proves initiation per the contract; it does not prove who sent the request or that they have authority to change authentication factors.

**Generating a new `eventId` on every retry.** The same business progression turns into multiple distinct events, making consumer deduplication difficult and skewing initiation counts in logs.

**Putting tokens in a shared payload for consumer convenience.** Visibility into a business notification gets expanded into capability to execute recovery. Minimize data and grant purpose-specific permissions.

**Letting the last-arriving event always win.** A late initiated event or stale risk result can overwrite a canceled state. Check version, transition conditions, and authority at the component owning the change.

**Using infrastructure retries to re-initiate business logic.** Event redelivery or broker call retries must not create new records, reset cooldowns, or reissue tokens.

**Assuming every consumer of the event has account management authority.** Data distribution is not an authorization mechanism. Each consumer may produce only the effects within its responsibility and permissions.

A well-designed initiated event helps components start work from the same durable fact: a recovery request has been recorded. Duplicate delivery, late arrival, and replay must be accounted for from the outset, while identity verification, credential changes, and session issuance continue to be enforced by authoritative components.

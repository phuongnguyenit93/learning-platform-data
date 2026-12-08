# Consent audit history: Auditing history of consent

In the **Consent Rules** chapter, consent audit history helps answer: who consented to which purpose, based on which content, through which state transitions, and what basis the system relied on when executing an action. This is part of business logic security: an attacker can abuse a completely valid API to spoof consent, replay old requests, or keep processing after a user withdraws consent.

This lesson focuses on business invariants, object-level authorization, state machines, transactions, and idempotency when building consent history. The goal is a system capable of explaining and verifying its decisions, rather than having only a `consent = true` column.

## 1. What problem does consent history solve?

Suppose a platform has a product newsletter feature. A user consents at 09:00, withdraws at 09:10, and an old consent request is resent at 09:11 because the app lost connectivity. If the API only updates a boolean, the old request can re-enable sending and erase traces of the withdrawal.

A sound system must separate three layers of information:

| Layer | Core question | Example |
| --- | --- | --- |
| Current state | Does consent currently permit this purpose? | Withdrawn; newsletter sending disallowed |
| Change history | Which valid changes produced that state? | Granted at version 1, withdrawn at version 2 |
| Usage decision trail | Which consent did a task rely on at decision time? | Job J checked against version 2 and was blocked |

Change history does not replace per-task decision logs. Conversely, email-sending logs do not replace proof of the consent action. Link them using reference IDs and consent versions during investigations.

Consent also does not replace access control. A user agreeing to receive notifications does not mean an employee may read all of their data. An action may simultaneously require actor permissions, matching resource scope, and valid consent under product rules.

## 2. Identify the right target and consent scope

Before designing history, identify whom consent belongs to and what it applies to. An illustrative business key is:

```text
ConsentKey = (
    tenantId,
    subjectId,
    purposeCode,
    scopeKey
)
```

Where:

- `tenantId`: the organization or data space owning the record.
- `subjectId`: the subject of consent; use an internal ID rather than email or phone number in the key.
- `purposeCode`: a system-managed purpose, such as `PRODUCT_NEWSLETTER`.
- `scopeKey`: a defined additional scope, such as a specific product or `GLOBAL` within that tenant.

Do not assume consent for purpose A applies to purpose B. Nor assume `GLOBAL` means all tenants, all products, or all purposes. Each scope's meaning must be clearly defined by the server.

Interaction channels such as web, mobile app, or support desk are usually evidence of how consent was captured. Include channel in the consent key only if the business genuinely requires separate consent per channel. Otherwise, creating independent consent records per channel could prevent a withdrawal on web from blocking tasks from the mobile app.

The API must not trust `tenantId`, `subjectId`, `purposeCode`, or `scopeKey` merely because they appear in the request body. The server must cross-check against authenticated identity, actual resources, and supported values.

## 3. Business invariants to protect

An invariant is something that must always hold after every committed transaction, even when multiple requests run concurrently or clients resend requests.

| Invariant | Abuse behavior to prevent |
| --- | --- |
| Each event belongs to exactly one `ConsentKey` | Attributing one person's history to another person or another tenant |
| Only authorized actors may modify consent | Changing `subjectId` to consent on someone else's behalf |
| Every committed change has exactly one matching business event | Modifying current state without leaving a trace |
| Every applied event has a unique sequence number within the same key | Two requests both writing the next version |
| Current version reflects the last applied event | History shows withdrawn while snapshot still permits |
| Replaying the same command creates no additional changes | Timeouts causing extra grants or renewals |
| Commands based on stale versions must not silently beat newer versions | Stale grant request overwriting newer withdrawal |
| Consented content can be re-identified | Editing policy text while reusing the same version code |
| Client-sent timestamps do not dictate application order | Backdating consent to legitimize prior actions |
| Failed capture attempts never become successful consent events | Rejected requests appearing as granted consent |

"Exactly one event" here scopes to a state transition or a business-recognized renewal. Data reads, invalid requests, or retries returning an old result do not need new state-transition events.

Rejected attempts can still be logged in a separate security log with minimal necessary info. Do not mix them into the applied-event stream and risk state reconstruction misinterpreting consent as granted.

## 4. State and validity model

A simple model has three stored states:

- `UNSET`: no decision has been applied for this key yet.
- `GRANTED`: consent has been recorded.
- `REVOKED`: withdrawal has been recorded.

```mermaid
stateDiagram-v2
    [*] --> UNSET
    UNSET --> GRANTED: Valid GRANT
    GRANTED --> REVOKED: Valid WITHDRAW
    REVOKED --> GRANTED: New GRANT with new evidence
    GRANTED --> GRANTED: Explicit RENEW, if business supports it
```

`RENEW` is a distinct action requiring new substantiation. Do not treat reading consent, retrying requests, or logging back in as a renewal. If the product has no renewal business flow, omit this transition.

Stored state `GRANTED` alone is insufficient to conclude consent is still valid. Example:

```text
isUsable(consent, action, now) =
    consent.state == GRANTED
    AND (consent.expiresAt IS NULL OR now < consent.expiresAt)
    AND purposeMatches(consent, action)
    AND scopeMatches(consent, action)
    AND policyCompatibilityAllows(consent, action)
```

This function covers only consent conditions; permission to perform the action must still be checked separately. `now` must come from a trusted server time source, not from the request.

In this model, expiration is a validity predicate computed from `expiresAt`, not a state requiring a background job update. Thus delayed jobs do not allow expired consent to keep being used. If the product needs an `EXPIRE` event for history, design explicit application and idempotency rules for it; do not assume it already exists.

If `expiresAt` exists, use a half-open validity interval: valid before expiration and invalid at the exact expiration moment. For two changes with the same timestamp, the version sequence determines ordering within the same key.

## 5. What must each event store?

A history event should contain enough information to explain the change without copying entire requests or unnecessary personal data.

| Group | Illustrative fields | Meaning |
| --- | --- | --- |
| Identification | `eventId`, `ConsentKey`, `sequence` | Identifies the event and its position in the chain |
| Transition | `eventType`, `beforeState`, `afterState` | Shows which action was applied |
| Actor | `actorId`, `actorType`, `subjectId` | Distinguishes who acted from the subject of consent |
| Consent scope | `purposeCode`, `scopeKey` | Specifies what consent applies to |
| Accepted content | `policyVersion`, `policyDigest`, `locale` | References the exact presented content |
| Evidence | `captureMethod`, `evidenceRef` | Points to appropriate confirmation evidence |
| Timing | `recordedAt`, `effectiveAt`, `clientOccurredAt` if needed | Separates recording time, effective time, and client-reported info |
| Request linkage | `commandId`, `correlationId` | Tracks retries and cross-service investigations |
| Validity condition | `expiresAt` if applicable | Reconstructs conditions of the decision |
| Format | `eventSchemaVersion` | Interprets old events after software changes |

### 5.1. Actor identity must come from trusted context

Do not take `actorId` or `actorType = ADMIN` directly from client-supplied JSON. For authorized staff or delegates, record authorization basis, scope, and actual operator identity. Support accounts cannot implicitly create consent on a user's behalf.

If the system has an admin data-repair flow, that flow must have its own event type and rules. Fixing a data bug must not automatically imply the user just expressed new consent.

### 5.2. Policy versions must point to immutable content

`policyVersion = v3` helps little if content labeled `v3` can be overwritten. Retain published content or an immutable reference to it, along with language and applicable scope.

Digests help verify whether content matches a reference copy. Digests do not prove who consented, whether permissions held, or what the UI displayed. Those require proper evidence and capture flows.

The server must verify that the accepted version is permitted in the current flow. Do not silently replace an old client-submitted version code with a newer code and record it as if the user accepted the new version.

### 5.3. Distinguish observed time from application order

`clientOccurredAt` can help diagnose offline devices, but must not be used to insert an event before a committed withdrawal. An old report just received does not automatically constitute a permissible change to apply.

In the illustrative online flow, effective time is determined by the server when applying commands. Historical data imports or offline reports require separate reconciliation rules; do not reuse standard APIs to backdate state.

`sequence` defines change order within the same `ConsentKey`. Timestamps serve time queries and correlation, not reliable global ordering across servers. When precise queries like "what did the system know at time T" are needed, define recording-time semantics and handling for clock skew, overlapping transactions, and late events.

## 6. Separate snapshot, history, and command ledger

A relational data model can use these logical tables:

| Table | Primary key or constraint | Role |
| --- | --- | --- |
| `consent_current` | Primary key is `ConsentKey`; has `version` | Snapshot used to check current conditions |
| `consent_event` | Unique on `(ConsentKey, sequence)`; unique event ID | History of applied changes |
| `consent_command` | Unique on `(tenantId, actorId, idempotencyKey)` | Stores fingerprint and command result for retries |
| `consent_outbox` | Unique message ID; references event | Publishes change notifications externally after commit |

`consent_event` should store necessary policy versions and validity conditions at change time, rather than referencing only a mutable record. When reconstructing state, do not inspect current configuration and assume it was the configuration when an old event occurred.

Minimal constraints to consider:

```text
PRIMARY KEY consent_current (ConsentKey)
UNIQUE consent_event (ConsentKey, sequence)
UNIQUE consent_event (tenantId, eventId)
UNIQUE consent_command (tenantId, actorId, idempotencyKey)
CHECK sequence > 0
CHECK version >= 0
CHECK state IN (UNSET, GRANTED, REVOKED)
```

This is design notation, not a runnable migration. In actual implementations, `ConsentKey` expands into concrete columns and foreign references must include full tenant dimensions.

Unique constraints protect uniqueness under concurrency. They do not verify that a state sequence is valid or that an event has sufficient evidence. Those conditions must be checked in a controlled write path.

Do not let other services arbitrarily update `consent_current` directly. If multiple write paths exist, each must maintain the same invariants for events, versions, and authorization.

## 7. Consent write transactions and idempotency

### 7.1. Distinguish retries from a new intent

`idempotencyKey` identifies a single command execution, not permanently identifying a subject or purpose. Clients keep the same key when resending the same command after failing to receive a result; a new intent requires a new key.

The server computes a fingerprint from a canonical representation of business-significant fields, such as:

```text
operation + ConsentKey + expectedVersion
+ acceptedPolicyVersion + evidenceReference + requestedParameters
```

The fingerprint must cover target object, operation, and meaningful parameters. Canonicalize consistently so identical commands are not treated as different due to JSON property ordering. Do not include server-generated per-attempt timestamps in the fingerprint.

Processing rules:

| Scenario | Outcome |
|---|---|
| Same key, same fingerprint, old command succeeded | Return stored result; do not re-apply |
| Same key but different fingerprint | Reject conflict; do not modify state |
| New key but stale `expectedVersion` | Reject version conflict |
| New key, valid authorization and transition | Execute exactly one new change |

Command ledger retention must match the supported retry window. Purging the ledger too early can lose the ability to recognize an already-succeeded request. Version checks and state rules must still exist independently of idempotency.

### 7.2. An object-locked write path

The pseudocode below describes handling `GRANT`, `WITHDRAW`, or `RENEW` using a database transaction. This is an algorithm, not complete Java code.

```text
handle(command, authenticatedActor):
    key = resolveAndValidateTarget(command, authenticatedActor)
    fingerprint = canonicalFingerprint(command, key)

    begin transaction

    ensureCurrentRowExists(key, state = UNSET, version = 0)
    current = lockCurrentRow(key)  // lock held until commit/rollback

    authorizeMutation(authenticatedActor, key, command.operation)

    receipt = findCommandReceipt(
        key.tenantId, authenticatedActor.id, command.idempotencyKey
    )

    if receipt exists:
        require receipt.fingerprint == fingerprint
        commit transaction
        return receipt.originalResult

    claimCommandKeyWithUniqueConstraint(command, fingerprint)
    // If duplicate key encountered because another transaction just committed:
    // re-read receipt and apply replay/conflict rules above.

    require current.version == command.expectedVersion
    require transitionIsAllowed(current, command)
    require policyAndEvidenceAreValid(current, command)

    next = applyTransition(current, command, trustedServerTime())
    next.version = current.version + 1
    event = buildEvent(current, next, command, authenticatedActor)

    insertConsentEvent(event)
    updateConsentCurrent(next)
    saveCommandResult(command, fingerprint, event.id, next.version)
    insertOutboxMessage(event)

    commit transaction
    return savedCommandResult
```

Several important details in the algorithm:

1. **Locks must still exist when consent does not yet exist.** Running `SELECT ... FOR UPDATE` on a nonexistent row alone cannot guarantee two initial requests serialize as above. Use an `UNSET` row creation mechanism with a unique key, handle creation races then lock the existing row, or use an equivalent database mechanism.
2. **Check authorization before returning receipts.** Knowing an idempotency key is not permission to view the command's outcome. Retries must still be authenticated and checked for current authorization.
3. **Success receipts and consent changes commit together.** Do not save success outcomes in a separate transaction after updating state, because a crash in between prevents retries from knowing the command was applied.
4. **Any failure before commit must roll back.** Never catch an event-insert error and still commit the snapshot. On transaction rollback, event, state, success receipt, and outbox for that attempt must all not apply.
5. **Unique keys remain necessary.** Row locks do not replace unique constraints on command ledgers or event sequences. An idempotency key might be mistakenly reused for another object; the conflict branch compares fingerprints and must not blindly proceed.

When an `INSERT` hits a duplicate key, transaction recovery depends on the database and data-access API. Pick supported conflict-handling patterns; never continue on an aborted transaction. Write paths also need consistent lock ordering to reduce deadlocks and controlled transaction retries when needed.

Optimistic locking can substitute for row locking, in which case the conditional `version` update and event, receipt, and outbox writes must still sit in the same transaction. On version mismatch, roll back and do not emit success events.

### 7.3. Successful replay does not mean consent is still granted

Suppose grant command `G1` created version 1. Then withdrawal command `W1` created version 2. When the client retries `G1`, the server may return the success receipt for version 1 without altering version 2.

The response should state which command and version that result belongs to. Clients must read current state when needing to display status or make new decisions. Newsletter services must not treat an old receipt as evidence that consent is currently valid.

## 8. Tracing a concrete sequence of operations

Assume all operations below belong to the same `ConsentKey`:

| Time | Request | Correct result | Snapshot after processing |
| --- | --- | --- | --- |
| 09:00 | `GRANT`, key `G1`, expected version 0, policy v3 | Creates event sequence 1 | `GRANTED`, version 1 |
| 09:10 | `WITHDRAW`, key `W1`, expected version 1 | Creates event sequence 2 | `REVOKED`, version 2 |
| 09:11 | Retry exact command `G1` | Returns receipt for sequence 1, no new event | `REVOKED`, version 2 |
| 09:12 | Old grant command with new key `G2`, expected version 1 | Rejected because current version is 2 | `REVOKED`, version 2 |
| 09:15 | User actively re-consents, key `G3`, expected version 2, policy v4 | Verifies new evidence then creates sequence 3 | `GRANTED`, version 3 |

Event sequence 3 does not rewrite sequence 2 to "never withdrawn". It records a new decision. The window after withdrawal and before re-consent must still be explained as having no usable consent for this purpose.

If a task ran during that window, inspect the task's decision log, the version it checked, and its commit milestone. A later re-consent does not retroactively legitimize actions that occurred earlier.

## 9. Delivering changes to other services without losing events

Writing to the database and then calling a message broker directly leaves a failure gap: the database commits, then the process crashes before publishing. Calling the broker before commit creates the opposite issue where consumers receive an event for a transaction that later rolls back.

A transactional outbox resolves the gap between writing state and recording the intent to publish messages:

```mermaid
sequenceDiagram
    participant API as Consent API
    participant DB as Database
    participant PUB as Outbox publisher
    participant CON as Consumer
    API->>DB: BEGIN, lock and check
    API->>DB: Write event + snapshot + receipt + outbox
    API->>DB: COMMIT
    PUB->>DB: Read committed outbox
    PUB->>CON: Publish eventId and consent version
    CON->>CON: Deduplicate and process by version
```

Publishers may resend when unsure if a prior delivery succeeded. Consumers need deduplication by event ID and version-aware updates instead of assuming every message arrives once.

If consumers reconstruct state by applying sequential deltas, detecting a version gap must trigger waiting, retrying, or resyncing. If each message carries a full snapshot and consumers only need the latest state, older versions can be ignored under defined rules. Do not use arbitrary skipping when consumers must process every business transition.

### 9.1. Caches and TOCTOU on consent withdrawal

A slow-updating cache may still hold `GRANTED` after the primary source recorded `REVOKED`. Recording history accurately does not make caches or queues immediately consistent.

For pending jobs:

- Check consent for the exact purpose and scope at the execution milestone defined by the product.
- Do not rely solely on the job having been created while consent was valid.
- If the decision source is unavailable, apply blocking or waiting rules for mandatory-consent actions; do not turn missing information into consent.
- Record the checked version and result in the task's decision trail.

A single read right before sending only narrows the TOCTOU window: consent can still be withdrawn between that read and external effects. If business requirements demand tight boundaries, define commit milestones and serialization protocols between execution authorization and withdrawal—for instance, a durable authorization step under the same locking mechanism, followed by an executor enforcing version checks or fencing at the point of effect.

Simply attaching `consentVersion` to a message does not create fencing. The executing component must genuinely compare and reject versions no longer valid per protocol. An effect already accepted by an external system also cannot be retracted just because a withdrawal event arrived. Define clearly which operations remain cancelable versus past commit, and log that outcome.

## 10. Protecting history integrity and privacy

### 10.1. Append-only is a control mechanism, not a label

Do not provide APIs to arbitrarily edit or delete old events. When corrections are needed, append a corrective event referencing the original event, actor, reason, and corresponding authorization. Correction flows must have clear semantics during state reconstruction; never use them to fabricate user consent actions.

At the data layer, separate event-write permissions, business-read permissions, and administrative permissions. Direct access by operational accounts must be controlled and separately audited. If one account can modify both full history and audit evidence, tamper detection is limited.

Hash chains across events can aid tamper detection when independently protected anchors exist. If attackers can rewrite the entire chain and all anchors, they can recompute hashes. Signatures or HMACs also require key protection and verification procedures; they cannot replace access control or input-event validity.

### 10.2. Store only necessary evidence

Do not log access tokens, session cookies, raw OTP codes, or full request bodies into events. That data creates takeover or exposure risks without helping reconstruct consent.

For IP addresses, user agents, or documentary evidence, collect only with clear purpose, restricted read permissions, and retention matching defined requirements. Sensitive evidence stores can be separated from the event stream and linked via `evidenceRef`.

Define in advance what remains explainable when evidence is purged under retention policy. A digest of a deleted document does not let you read that document's content. Do not describe an event containing a hash as having complete evidence if the data needed for verification is no longer retrievable.

### 10.3. History-viewing APIs must also check object-level authorization

A user allowed to view their own history is not implicitly allowed to view history for the same `subjectId` in another tenant. Queries and pagination must enforce full tenant and subject boundaries.

An admin screen may need richer investigative details than user UIs. Authorize and filter fields on the server; never send full evidence to the browser and merely hide it with CSS. History-read permissions and consent-modification permissions are distinct rights requiring context checks.

## 11. Testing logic attack scenarios

Tests must inspect responses, snapshots, events, receipts, and outbox messages. Checking only HTTP statuses fails to catch requests that returned an error after writing unauthorized state.

| Scenario | Setup or action | What must be proven |
| --- | --- | --- |
| Target tampering | User A sends request with B's `subjectId` | Rejected; no business change for B |
| Cross-tenant access | Use valid object ID from another tenant | Cannot read history or write consent out of scope |
| Actor spoofing | Send `actorType = ADMIN` or different `actorId` | Recorded identity comes from trusted source; request cannot self-elevate |
| Policy version tampering | Send retired old version code or nonexistent code | Cannot commit under a version differing from accepted content |
| Concurrent retries | Multiple requests with same key and fingerprint | One change, one event, one success receipt; consistent retry results |
| Key reuse | Same key changing subject, purpose, or operation | Conflict; does not execute new payload |
| Old request after withdrawal | Retry old grant, then try grant with new key and stale expected version | Neither re-enables withdrawn consent |
| Version race | Two different commands with same expected version | At most one creates next version; the other conflicts |
| Initial race | Two requests when `consent_current` does not yet exist | Does not create two current rows or two events with same sequence |
| Mid-transaction crash | Inject failure after inserting event before updating snapshot | Full rollback; no half-applied history remains |
| Lost response after commit | Commit completes, client times out then retries | Returns receipt; does not duplicate events or renew |
| Expired while job delayed | Current time reaches `expiresAt`, snapshot still `GRANTED` | Validity predicate blocks task without waiting for job |
| Duplicate or out-of-order messages | Replay events and reorder delivery | No duplicate effects; projection never reverts to older version |
| Stale cache after withdrawal | Cache holds granted while primary source has revoked | Behavior matches published consistency boundary; sensitive paths do not blindly trust stale cache |
| Backdating | Send `clientOccurredAt` prior to a committed withdrawal | Cannot insert past validity or legitimize earlier processing |
| Unauthorized history access | Swap query key or cursor to another object | Authorization checked on actual object; no evidence leaked |

For concurrency tests, use synchronization barriers so competing requests contend on identical initial conditions. For fault injection, errors must occur precisely at the write and commit boundaries under test. Afterward, count records per business key and reconcile versions rather than relying solely on thread log order.

"No change" expectations in the table refer to consent business data. Recording a security log for blocked attempts is separate and must avoid exposing sensitive details.

## 12. Criteria for evaluating a design

A consent history design can be evaluated via concrete questions:

- Given a `ConsentKey`, can you reconstruct the chain of applied changes and explain the current version?
- Does each grant trace back to the exact content, purpose, scope, and evidence accepted in that flow?
- Can a stale request, an abused idempotency key, or two concurrent commands overwrite a withdrawal?
- Is authorization checked for mutations, retries, and history reads on the exact target object?
- When a transaction fails or a process crashes, do snapshot, events, receipts, and outbox share the same commit or rollback fate?
- When consent expires or is withdrawn, which decision boundary do effect-producing services use, and is there a verifiable trail?

Being able to answer these questions with data and test behavior turns consent history into a mechanism enforcing business rules, while providing an investigative basis whenever disputes arise over how the system handled a request.

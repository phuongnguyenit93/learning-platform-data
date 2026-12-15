# Password changed event

## 1. Meaning in account recovery flows

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, users may need to recover access when losing a password, MFA, passkey, or authentication device. When a recovery flow actually sets a new password, other components need to know about that change to apply session policies, send alerts, update records, and record audits.

A **password changed event** is a notification of a password change confirmed by the domain managing credentials. It describes an event that has occurred, not a request to change a password or proof that the entire recovery process is complete.

A sufficiently clear contract should answer:

- Which changes cause the event to be created?
- Who has authority to emit the event?
- When is the change considered to have occurred?
- Which data do consumers need, and which secrets must they not receive?
- When events are duplicated, late, or out of order, how does the system protect the account?

This event is especially important after recovery: an attacker may still hold sessions or have altered contact methods. Changing a password and emitting a message do not automatically resolve all of those possibilities.

## 2. Distinguishing requests, decisions, and outcomes

| Illustrative message name | Meaning | Does it prove the password changed? |
|---|---|---|
| `PasswordChangeRequested` | There is a password change request to process | No |
| `RecoveryEvidenceVerified` | A verification step yielded a valid result per contract | No |
| `RecoveryAuthorized` | Permits a specific recovery operation | No |
| `PasswordChanged` | New password credential has been authoritatively recorded | Yes, within contract scope |
| `SessionsRevoked` | Revocation effect confirmed for the defined scope | Not separate proof of password change |
| `RecoveryCompleted` | Completion conditions of the record have been met | Only indicates password change if that flow required and confirmed it |

The UI should not emit `PasswordChanged` right after the user clicks “Save”. Strength check results, an HTTP request having been sent, or a reset token having been verified are also not yet qualifying moments.

The proper emitter is the Identity/Credential domain owning the password record. In systems using an external identity provider, an adapter may only translate callbacks or authoritative outcomes according to the exact semantics the provider guarantees; do not infer success from a request being accepted.

### Changes that are not automatically PasswordChanged

- Setting a flag requiring a password change at next login.
- Creating a reset challenge or sending a recovery email.
- Upgrading storage algorithms by rehashing after a successful login when the actual password did not change.
- Registering or removing a passkey without changing the password credential.
- Completing identity verification without updating the credential yet.

If the product needs events for these actions, name them accurately. A passkey-only account should not be assigned a fake `PasswordChanged` just to fit a shared recovery pipeline.

## 3. Emission timing: after the change is committed

An illustrative sequence:

```mermaid
sequenceDiagram
    participant U as Requester
    participant I as Identity
    participant D as Identity DB
    participant R as Outbox Relay
    participant B as Event Broker
    participant C as Consumers

    U->>I: Password change request and appropriate authority
    I->>I: Verify authority, scope, expiration, and policy
    I->>D: Transaction: update credential, version, outbox
    D-->>I: Commit
    I-->>U: Operation result
    R->>D: Read committed outbox records
    R->>B: Publish PasswordChanged
    B->>C: Deliver event, possibly redelivered
```

Creating the outbox record can reside inside the password update transaction. Publishing the message to the broker occurs afterward. If the transaction rolls back, no success event may be published as if the change existed.

Conversely, if the database commits but the relay is failing, the password has still changed. The API or workflow must reflect the actual result; do not ask the user to change it again merely because consumers have not received the event yet.

Transactional outbox is the pattern of writing business data and records to be emitted in the same transaction, then publishing after commit. This mechanism can still produce duplicate deliveries, so it does not replace idempotency handling. See [Transactional Outbox Pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

### What should an illustrative transaction contain?

In a design where Identity owns the related data, the transaction can:

1. Re-check password change authority and concurrency conditions at write time.
2. Update the credential processed according to password storage policy.
3. Increment `passwordVersion`.
4. Update security state such as `securityEpoch` if policy requires.
5. Consume the single-use reset authority and invalidate old authorizations that must be blocked within the same data boundary.
6. Record the operation result for safe lookup or retry.
7. Write an outbox record containing no secrets.

If reset tokens, credentials, and revocation mechanisms live in different services, do not assume all of the above steps form a single atomic transaction. The architecture must have corresponding protocols and completion conditions.

## 4. Minimal event contract

A consistent envelope such as CloudEvents can be used. The following example uses mock identifiers and data:

```json
{
  "specversion": "1.0",
  "id": "evt-password-example-104",
  "source": "urn:service:identity",
  "type": "com.example.identity.password.changed.v1",
  "subject": "tenants/tenant-example/subjects/subject-example-28",
  "time": "2026-11-24T03:10:00Z",
  "datacontenttype": "application/json",
  "correlationid": "correlation-example-73",
  "data": {
    "tenantId": "tenant-example",
    "subjectRef": "subject-example-28",
    "operationId": "password-operation-example-61",
    "passwordVersion": 12,
    "securityEpoch": 42,
    "changeReason": "ACCOUNT_RECOVERY",
    "recoveryCaseRef": "recovery-example-19"
  }
}
```

In the example, `specversion` is the envelope version, while the `v1` suffix in `type` is the business contract version. They serve two different purposes.

CloudEvents specifies that the `source` and `id` pair uniquely identifies a distinct event; consumers may treat events with the same pair as duplicates. The `source` field remains mere data without a producer authentication mechanism. See [CloudEvents Specification 1.0.2](https://github.com/cloudevents/spec/blob/v1.0.2/cloudevents/spec.md).

### Meaning of business fields

| Field | Meaning in the illustrative contract |
|---|---|
| `tenantId` | Tenant boundary to enforce in all downstream operations |
| `subjectRef` | Internal identifier of the account; not authentication evidence |
| `operationId` | Identifier of one password change operation, kept stable when retrying that operation |
| `passwordVersion` | Version incremented across the subject's password changes |
| `securityEpoch` | Current security generation published for enforcing validity policies |
| `changeReason` | Context of the change, determined by the authoritative domain |
| `recoveryCaseRef` | Link to the case if the change originated from recovery |

Required and optional fields must be documented in the schema. For instance, `recoveryCaseRef` may be absent in a self-service password change flow after login.

Do not let clients set `changeReason=SELF_SERVICE` to make consumers skip recovery protective policies. Do not infer security assurance from a reason string alone; consumers require defined contracts and policies.

`time` expresses event time per the producer's convention. If the system cannot capture the exact commit timestamp, document the meaning of the recorded time, such as the business time inside the transaction. Do not use that timestamp as a sequence number in place of an authoritative version.

## 5. Data that must not be placed in the event

A password changed event does not need to carry the password.

Data to exclude from broadcast payloads, headers, traces, and automatic logs include:

- Old passwords, new passwords, or character subsets of passwords.
- Password hashes and stored credential data unnecessary for consumers.
- Reset tokens, OTP codes, recovery codes, or URLs containing usable tokens.
- Access tokens, refresh tokens, or session cookies.
- MFA seeds, private keys, or identity verification documents.
- Raw request bodies if they contain credentials.

Password hashes remain sensitive data: having a hash gives legitimate consumers no extra capability to process the event, while creating offline password-cracking risk if exposed. Do not pass hashes so consumers can “double-check”.

OWASP recommends excluding or protecting data such as passwords, access tokens, and session identifiers from direct logs. In event-driven architectures, apply the same principle to brokers, outboxes, DLQs, and message inspection tools. See [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Pseudonymous identifiers like `subjectRef` help avoid putting emails into every message, but do not make the data anonymous. If a consumer can link it to an individual, appropriate access controls and retention limits are still required.

If a consumer needs extra sensitive information, evaluate a permissioned, minimal-data API instead of expanding the shared event for all subscribers. Do not attach the full profile just because one service needs one field.

## 6. What are consumers permitted to do?

### 6.1. Recovery workflow

The workflow uses the event to match the awaited operation:

- Matching tenant and subject.
- Matching `operationId` and related record.
- Matching change type.
- Trusted producer origin.
- Consistent with current state.

If the workflow is waiting for MFA replacement and receives a password change event, it must not treat the two as equivalent. If the case requires both changing the password and enrolling a new factor, `PasswordChanged` confirms only part of it.

### 6.2. Sessions and refresh tokens

Consumers can update revocation watermarks or execute actions according to defined policy. Scope must be explicit: all prior sessions, one session type, a refresh token family, or another set.

Do not blindly issue a delete-all-sessions command for the user on every late event. A valid new login after the password change may have created a session that should be preserved per policy.

### 6.3. Notification

The consumer creates an alert that the password changed. Do not send the new password, do not resend reset tokens, and do not treat email delivery as proof the account owner read it.

Alert recipients must be resolved from authoritative contact data per policy. In account compromise scenarios, a prior contact channel may be needed; do not automatically make a newly entered email from the requester the sole alert destination.

### 6.4. Audit and risk monitoring

Audit stores the event and correlates the operation. Risk systems can use it to detect anomalous behavior sequences, such as changing a password close to when recovery details changed.

The event does not by itself prove the actor is the legitimate account owner. An attacker who compromised a sufficiently privileged session can also trigger a real change. The producer must describe the event accurately, while risk conclusions require separate evidence.

### 6.5. Privileges that must not be generated from the event

Receiving `PasswordChanged` must never become a reason to:

- Grant a full login session to whoever holds the correlation ID.
- Skip MFA or unverified passkey enrollment.
- Change the recovery email.
- Reopen a consumed grant.
- Assume the account is free of takeover risk.
- Reset the password a second time as a default reaction.

This is a fact in the system, not a capability authorizing other changes.

## 7. Java producer: writing result and outbox in the same transaction

The following is Java pseudocode for transaction boundaries. Repositories, command classes, and encoders are illustrative interfaces, not complete implementation code.

```java
PasswordChangeResult changePassword(
        ChangePasswordCommand command,
        AuthenticatedContext context) {

    access.requirePasswordChangeCaller(context, command.tenantId());

    return identityTransaction.execute(() -> {
        AccountSecurity account =
                accounts.lock(command.tenantId(), command.subjectRef());

        PasswordChangeResult previous =
                results.find(command.tenantId(), command.operationId());

        if (previous != null) {
            previous.requireSameAuthorizedOperation(command, context);
            return previous;
        }

        ResetAuthorization authorization =
                authorizations.lock(command.authorizationRef());

        authorization.requireValidFor(account, command, context, databaseClock.now());
        account.requirePasswordVersion(command.expectedPasswordVersion());

        // Process credential per policy; do not put secrets in the event.
        account.installPassword(command.preparedPasswordCredential());
        account.advancePasswordVersion();
        account.applyRecoverySecurityPolicy();
        authorization.consume(command.operationId());

        PasswordChangeResult result = results.insertUnique(
                PasswordChangeResult.from(account, command.operationId()));

        outbox.append(PasswordChangedEnvelope.from(
                result, authorization.recoveryCaseRef()));

        return result;
    });
}
```

The purpose of the example is to show:

- Permissions and versions are checked in the domain owning the credential.
- The result record ensures retries do not change the password a second time.
- Secrets do not enter `PasswordChangedEnvelope`.
- The outbox cannot commit independently of the credential change.
- This transaction covers only data within Identity's boundary.

All update, grant revocation, and reset paths need consistent locking or concurrency control rules. Database unique constraints must support the operation identifier; merely calling `find` then `insert` without concurrency handling is insufficient.

`preparedPasswordCredential` here represents credential data already securely prepared in the appropriate domain. Do not let clients submit an arbitrary password hash and treat it as a trusted stored value.

Checking whether a retry matches the same operation requires a dedicated design for inputs containing secrets. Do not store a request fingerprint using a fast hash of the password for easy deduplication, because that can become another offline password-checking oracle. Use server-managed prepared references, authorization bindings, and appropriate idempotency policies instead; do not store the raw request body.

## 8. Idempotent consumer: redelivery causes no duplicate effects

Two types of duplication must be distinguished:

| Duplicate type | Example | Common mechanism |
|---|---|---|
| Delivery duplicate | Same event delivered twice by the broker | Inbox scoped by consumer and `source + id` |
| Business effect duplicate | Two different envelope versions describing the same password change | Effect key scoped by business operation identifier |

An alert-sending consumer might use a key such as `tenant + operationId + notificationPurpose`, assuming the contract defines one operation as one password change. If policy has multiple destinations or alert types, the key must distinguish those necessary effects.

Keeping event IDs only in process memory fails when the consumer restarts. Marking processed before the effect is saved can also cause events to lose their effects permanently.

A suitable processing pattern:

1. Validate envelope, schema, authorized source, and tenant.
2. Start the consumer's data transaction.
3. Insert into inbox with a unique key; if already present, skip the duplicate.
4. Update projection or create a work record with a stable identifier.
5. Commit transaction.
6. Acknowledge message per broker mechanism.
7. Worker executes saved work and handles its own retries.

If step 4 needs to call an external service, the consumer transaction cannot make that call atomic on its own. You can write a work outbox in the same database and call after commit.

For instance, an email provider may have accepted an email while the response was lost. Workers should use the provider's idempotency mechanism if available and an appropriate delivery ledger. An inbox alone does not guarantee an email is received exactly once.

Do not claim “exactly once for the whole recovery” merely because the broker supports some delivery mode or transaction feature. Consider the database, consumers, and external side effects together.

## 9. Out-of-order events and security versions

Suppose a user changes their password twice:

| Change | Password version | Security epoch |
|---|---:|---:|
| A | 12 | 42 |
| B | 13 | 43 |

Due to processing delays, a consumer might receive B before A. It must not downgrade the current version from 13 to 12 or the epoch from 43 to 42.

Distinguish:

- `passwordVersion` describes the subject's password change sequence.
- `securityEpoch` can increment due to multiple types of security changes, not just passwords.
- `time` serves business timing, not replacing authoritative ordering.
- Broker offsets only have meaning within the scope defined by the broker, not as global system ordering.

An epoch projection can use monotonic updates:

```text
storedEpoch = max(storedEpoch, incomingEpoch)
```

This only suits data with “highest validity watermark” semantics. Audit must not drop a real change merely because a newer event arrived. Notifications also need dedicated policies on coalescing or sending stale alerts, rather than applying a max rule to every effect.

### Java pseudocode for epoch projection

```java
void onPasswordChanged(PasswordChanged event, VerifiedSource source) {
    trustedPublishers.requireIdentityPasswordEvent(source, event);

    consumerTransaction.execute(() -> {
        boolean firstDelivery = inbox.tryInsertUnique(
                CONSUMER_NAME, event.source(), event.id());

        if (!firstDelivery) {
            return;
        }

        SecurityProjection projection =
                projections.lockOrCreate(event.tenantId(), event.subjectRef());

        boolean advanced = projection.advanceEpochToAtLeast(
                event.securityEpoch());

        if (advanced) {
            tasks.insertUnique(SecurityEpochTask.from(
                    event.tenantId(), event.subjectRef(),
                    projection.securityEpoch()));
        }
    });
}
```

The projection, inbox, and task record in the example belong to the same consumer transaction. Workers executing tasks must also preserve monotonicity and exact scope. Two workers processing epoch 43 then 42 must not revert the system back to 42.

Partition keys by tenant and subject can help maintain ordering on some brokers, but do not replace consumer checks. Repartitioning, retry queues, multiple sources, or replays can invalidate ordering assumptions.

If a consumer must read every consecutive change and detect missing versions, the contract must clarify which event types appear in the stream. A jump in security epoch does not necessarily mean a `PasswordChanged` is missing, because the epoch can increment due to MFA changes or permission changes.

## 10. Revoking sessions without breaking on late events

This is one of the most important effects of `PasswordChanged` during recovery.

Suppose:

1. Password is changed; Identity increments epoch from 41 to 42.
2. User logs in validly with the new credential and receives a session at epoch 42.
3. Consumer receives the password change event late.
4. Consumer revokes sessions belonging to generations prior to 42 per policy.

If the consumer merely calls `deleteAllSessions(subject)` at step 4, it can delete the new session from step 2. An epoch-based contract lets you express explicitly “block sessions with an epoch lower than the required watermark”, if that is the product policy.

Login paths must also avoid races: verifying the old password before commit and then issuing a session tagged with the new epoch after commit. Session-issuing components must check that the verified credential state remains valid at issuance time, via an appropriate transaction or protocol.

### Emitting an event does not mean all tokens are blocked

If a resource server only verifies JWT signatures without checking validity state, old access tokens can continue to be accepted until expiration. Updating an epoch in a database or projection does not automatically change that.

The design must specify:

- Whether resource servers check epochs, introspection, a session store, or another mechanism.
- How long caches are allowed to be stale.
- Whether refresh tokens are blocked independently of access tokens.
- Behavior when revocation state cannot be read.
- When recovery is considered to meet security requirements.

If immediate blocking is required, an enforcement mechanism meeting that requirement must exist across all relevant access paths. Asynchronous queues alone can leave a delay window.

OWASP discusses re-authentication after risk events such as password changes and recovery, along with session validity management. Applying it to a concrete system still requires defining policies and enforcement components. See [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

Changing a password after recovery also does not automatically revoke passkeys or MFA previously added by an attacker. Those credential types need separate decisions and events according to the case's policy.

## 11. Notifications, alerts, and replay

An appropriate alert might say:

> Your account password was changed at the time shown. If you did not perform this action, open the official app or support page to check your security.

Content, displayed timestamps, and recipients must be defined by product policy. Do not send the password or a long-lived “undo” link merely for ease of implementation.

If there is an action link, it needs its own authorization, expiration, and anti-replay design. Replaying an old `PasswordChanged` must not automatically reissue reset tokens or initiate a new recovery authority.

For delayed emails:

- Do not replace the event occurrence time with the consumer processing time.
- Explain delays according to communication policy if appropriate.
- Avoid unbounded duplicate sends during operational replays.
- If coalescing alerts for multiple changes, preserve auditability for each event.
- Do not let duplicate-send optimizations suppress security alerts with different purposes.

An event may arrive after the email address has changed. Recipients should not be chosen arbitrarily by grabbing “current email” without considering the alert's goal. A notification plan or target reference generated from authoritative data at the appropriate time may be needed.

## 12. Processing failures, DLQs, and reconciliation

Not all errors should be retried identically:

| Error | Handling approach |
|---|---|
| Consumer database temporarily unavailable | Retry with backoff and cap |
| Unsupported schema | Quarantine and notify contract-owning team |
| Unauthorized emitter | Reject or quarantine as a security event |
| Redelivered event | Finish idempotently |
| Stale event for monotonic projection | Do not regress state; handle other effects per contract |
| Alert delivery service times out | Reconcile delivery status then retry per provider capability |
| Tenant or subject mismatch | Do not modify other tenant data; investigate linkage error |
| Outbox backlog | Monitor and recover relay; do not create a new password change |

A DLQ is an isolation area for investigation and recovery, not for completing business logic. There must be an owner or operational process responsible for handling it, message age, and impact on mandatory security effects.

When replaying:

1. Preserve provenance and event identifiers per the defined replay strategy.
2. Do not change `operationId` to bypass deduplication.
3. Know which consumers will produce external side effects.
4. Do not silently mutate historical payloads to make them look like a new schema.
5. If schema transformation is needed, preserve provenance and control duplicate effects.
6. Reconcile results with the authoritative domain when states conflict.

Inbox retention must match the window over which redelivery or replay can occur. If the inbox is purged earlier than historical data, an old event can trigger effects again. Business deduplication or monotonic effects must still be designed, rather than assuming having read the event once suffices.

Reconciliation can compare change results at Identity against the outbox and required processing states. Never reconstruct a password changed event merely from seeing a reset request in logs, because a request does not prove the change committed.

## 13. Schema versioning and access permissions

When adding an optional field, ensure old consumers can handle it per contract. When changing meaning or required structure, establish an explicit contract version and migration plan.

Some subtle mistakes:

- Changing `passwordVersion` to a version across all credentials while keeping the old name and type.
- Changing `changeReason` from contextual information into a directive to skip session revocation.
- Putting a timestamp under the name `securityEpoch` while consumers still compare it as a generation number.
- Emitting v1 and v2 concurrently and letting Notification send two alerts for the same change.
- Letting a new consumer read all historical data without considering retention limits and access permissions.

When a single change produces multiple envelopes during a version transition, each distinct envelope has its own identifier per contract, while the business operation identifier is preserved to prevent duplicate effects. Consumers must actively handle this transition phase.

Brokers must restrict who can publish each event type, who can read topics, and who can replay. Transport encryption does not replace ACLs. A `source=identity` string in the payload does not replace workload identity or source verification mechanisms.

Outboxes, brokers, DLQs, backups, and support tools all contain event data. Apply protection policies across the entire chain, not just on the entry API.

## 14. Complete scenario and test criteria

A user forgets their password, completes a single-use reset authority, and sets a new password. Identity commits:

- New password credential.
- `passwordVersion=12`.
- `securityEpoch=42` per the example's recovery policy.
- Reset authority consumed.
- Result `operationId=password-operation-example-61`.
- Outbox containing `PasswordChanged`.

The HTTP response is lost. The client retries the same operation in an authorized context. Identity returns the old result, does not change the password again, and does not create a new business event for that retry.

The relay publishes the event; the broker delivers it twice. The Session consumer updates the revocation watermark monotonically. Notification records one task keyed by business operation. Audit records the event and handles duplicates according to its model.

Later the user changes their password again, creating version 13 and epoch 43. If a consumer receives the version 12 event again, it does not lower the epoch, create a new grant, or mark a newer case as completed by the old operation.

Test scenarios for an implementation:

| Scenario | Required outcome |
|---|---|
| Password update rolls back | No success event published for that change |
| Commit finishes, relay stops | Result remains accurate and outbox can still be sent later |
| Response lost, retry same operation | Return old result per permissions, do not change a second time |
| Same operation ID but different business request | Reject per idempotency contract |
| Concurrent duplicate broker deliveries | Do not create two effects merely because of two deliveries |
| Version 13 arrives before 12 | Projection does not regress; audit does not lose real events |
| Event arrives after new login session | Apply exact revocation scope, do not blindly delete new session |
| Publisher spoofs type or source | Do not trust event solely from JSON contents |
| DLQ replay | Do not reissue tokens or send duplicate alerts outside policy |
| Password changed while MFA is still lost | Do not declare the entire recovery resolved |
| Tenant A consumer receives tenant B data | Do not update across tenants |
| Inspect broker, traces, and DLQ | No passwords, hashes, OTPs, or reset tokens appear |

## 15. Practice exercise

Design a `PasswordChanged` contract for a system with Identity, Recovery, Session, Notification, and Audit.

Describe:

1. Exactly which changes create the event and the commit conditions.
2. Minimal schema, forbidden fields, and authorized emitters.
3. Idempotency keys for the producer, consumer inbox, and alert task.
4. Handling two password changes when events arrive out of order.
5. Session revocation scope and acceptable delay window.
6. Retrying after a lost response without producing a new change.
7. Replaying historical data without re-initializing recovery authority.

A well-founded solution must show that the event accurately describes the change that occurred, data does not leak credentials, and each consumer performs its exact effect even when messages are duplicated or late.

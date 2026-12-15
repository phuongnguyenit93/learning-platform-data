# Token creation event

## 1. What does a token creation event mark?

In the recovery token lifecycle, a **token creation event** is an event recording that the server has successfully generated and persisted a token along with its usage constraints. In a transactional model, the event is emitted externally only after the token creation transaction has committed.

A user clicking "Forgot password" only creates a **request**. The random generator producing a new string only creates **secret material**. Neither is sufficient to conclude that a server-managed recovery token exists.

A token requires a purpose, a target account or subject, an expiration time, and a lifecycle state. When an event is emitted too early, mail delivery or risk-processing systems may act on a token that does not yet exist or on a transaction that is later rolled back.

For example, a user loses their password and requests a recovery link via an established channel. If the service sends the email before persisting the token, a database error can leave the user with a link that can never be used. If the service persists the token first and then loses connectivity before sending the email, the token exists, but the user has not received it.

OWASP requires password reset tokens to be generated using a cryptographically secure random generator, stored securely, single-use, and given an appropriate expiration time. The token creation event must be bound to those properties as soon as the token is issued. [Source: OWASP, General Security Practices](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#general-security-practices).

This lesson uses an opaque token model backed by server-side records and database transactions. The event names, schemas, and states are an illustrative design, not a mandatory standard protocol.

## 2. Distinguishing requests, events, and recovery outcomes

| Illustrative name | Type | What it actually expresses |
| --- | --- | --- |
| `RequestRecoveryChallenge` | Command | There is a request asking for a recovery challenge |
| `RecoveryTokenCreated` | Event | The token and its lifecycle data have been persisted successfully |
| `SendRecoveryChallenge` | Scoped delivery task | The delivery component is assigned to transmit the challenge to the right channel |
| `RecoveryChallengeSubmittedToProvider` | Transport event | The provider has accepted the send request per the integration protocol |
| `RecoveryTokenConsumed` | Event | The token has been consumed for an authorized operation |
| `AccountRecoveryCompleted` | Event | All conditions for completing recovery have been satisfied |

Do not infer from `RecoveryTokenCreated` that:

- The requester is the account owner.
- The email or message has reached the recipient.
- The recipient has taken control of the token.
- The token is definitely still valid at the time the event is processed.
- The requester is permitted to bypass MFA, replace a passkey, or sign in fully.

A password reset token can be created before the account owner proves control over the token delivery channel. That fits the role of a challenge: proof will be collected in a subsequent step.

Conversely, a token for an MFA replacement operation after support handling may require verification conditions to be met before it is created. Do not apply a single issuance gate to every type of recovery token.

Event names should describe the fact that actually occurred. A generic label like `RecoverySucceeded` at token creation time will mislead downstream services and may cause permissions to be granted prematurely.

## 3. Issuance gate before creating a token

### 3.1. Resolving the right subject and purpose

The server needs to resolve the request into a trusted internal scope, such as:

```text
tenant_id
    + subject_id
    + recovery_case_id
    + purpose
    + delivery_channel_binding
```

For public endpoints, a user may supply an email address to initiate the flow. However, the relationship between the email, account, tenant, and delivery channel must be determined by the server according to policy—not by taking an arbitrary group of IDs from the request body and issuing a token.

`purpose` must reflect the operation the token will support. `PASSWORD_RESET` and `MFA_REBIND_AUTHORIZATION` have different impacts; do not treat them as two display names for the same permission.

The token must also be bound to the appropriate channel version. Do not let a user undergoing recovery enter a new address and immediately receive a challenge that was supposed to go to a previously established channel.

### 3.2. Applying conditions by flow type

A token issuance request may need to check:

- Whether the recovery flow and purpose are supported for the account.
- Whether the case is still in a state permitted to issue a challenge.
- Whether prior evidence or verification steps satisfy the conditions for the purpose.
- Whether the delivery channel is valid under current policy.
- Whether creation and delivery rate/quota limits allow a new operation.
- Whether a corresponding token or task is already in flight.

Do not require a user who has lost all authentication factors to sign in normally just to start any form of recovery. At the same time, do not let a public initiation endpoint unilaterally issue a sensitive authorization token without sufficient evidence.

Being eligible to **create a challenge** and being eligible to **complete recovery** are two distinct states.

### 3.3. Keeping public responses free of account enumeration

For public requests, responses should avoid revealing whether an account exists for an email or whether a token was actually created. OWASP recommends consistent messages and limiting timing differences that could be used for account enumeration. [Source: OWASP, Forgot Password Request](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

Internal events may contain subject references for operational purposes, but they must not be exposed to clients or to a public tracking channel.

## 4. Data to freeze at creation time

An illustrative token record might include:

| Field | Role |
| --- | --- |
| `token_id` | Record identifier; not the secret used for recovery |
| `token_digest` | Verification or lookup value of the high-entropy token |
| `subject_id`, `tenant_id` | Subject and account scope |
| `case_id`, `purpose` | Workflow and operation supported by the token |
| `issued_at`, `expires_at` | Server-managed issuance timestamp and expiration time |
| `status` | Lifecycle state, e.g., `ISSUED` |
| `generation` | Generation within the defined issuance scope |
| `security_epoch` | Security version used to detect when conditions have changed |
| `channel_binding_ref` | Delivery channel and its corresponding binding version |
| `policy_version` | Policy used to make the issuance decision |

The secret string must be generated using an appropriate cryptographic mechanism. A record containing only `token_id` or a string derived from email and timestamp does not produce an unguessable secret.

In a high-entropy token design, storing a digest can avoid keeping the raw token in the token table. However, if a delivery system still needs the raw token, copies used for sending must still be protected separately.

Fields that govern authorization should be recorded at creation time. Do not let a delivery worker pick a purpose itself or fetch the latest address to replace the authorized channel.

If channel information changes afterward, the system must check current conditions and handle it according to policy. Never silently send the same token to a different destination to "fix a delivery failure."

## 5. Token creation transaction and event record

Two separate operations—"write to database" and "emit event"—can be interrupted in between:

| Order | Failure point | Consequence |
| --- | --- | --- |
| Emit event, then save token | Token write fails | Other components see a token that does not exist |
| Save token, then emit event directly | Process crashes before emitting | Token exists, but the event may be lost |
| Send challenge, then commit | Transaction rolls back | Secret is sent out without corresponding server state |

One approach is the **transactional outbox**: write the business state change and the record to be relayed in the same transaction; another component reads committed records to dispatch them. AWS describes this pattern for handling the dual-write problem and notes that consumers must tolerate duplicate messages. [Source: AWS, Transactional Outbox Pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

Applied to this lesson's model, a transaction might perform:

1. Re-verify case state, policy, and issuance authorization.
2. Determine the token version and generation.
3. Persist the new token along with its bindings.
4. Apply policy to any prior token in the same scope.
5. Write the `RecoveryTokenCreated` event to the outbox.
6. Write the protected, separate delivery task.
7. Write the idempotency result of the operation.
8. Commit.

`RecoveryTokenCreated` represents an event about committed data. While the transaction is still open, the event object may have been constructed in memory or the outbox record may have been inserted, but it must not be processed externally as a durable fact.

If any mandatory part of the transaction fails, the token, event, and delivery task must all be treated as not issued. Never catch an outbox write error and still report that the token was fully issued.

An outbox does not make the email delivery service part of the database transaction. It creates a job that can be forwarded and recovered after failure; it does not guarantee that the end user will receive the email.

## 6. Event payloads are not the place for bearer secrets

A token creation event generally needs enough metadata for correlation, without needing to contain the raw token:

```json
{
  "eventId": "evt_example",
  "eventType": "RecoveryTokenCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-23T09:00:00Z",
  "tokenId": "tok_example",
  "caseId": "case_example",
  "subjectRef": "subject_example",
  "purpose": "PASSWORD_RESET",
  "generation": 3,
  "issuedAt": "2026-11-23T09:00:00Z",
  "expiresAt": "2026-11-23T09:20:00Z",
  "policyVersion": "recovery-issuance-v2",
  "correlationId": "flow_example",
  "causationId": "command_example"
}
```

The 20-minute lifetime is illustrative data only, not a recommendation for every channel or purpose.

These identifiers are still internal data that can be linked to a user. "Contains no secret" does not mean public or safe to send to every consumer.

Do not add the following fields to shared events merely for convenience:

- `rawToken` or a `recoveryUrl` containing the secret.
- Full OTP codes.
- Passwords or MFA material.
- Identifying data unnecessary for the consumer.
- Original request payloads containing user data.

### Separating business events and delivery tasks

The challenge delivery component has different needs from audit or analytics systems. It may require access to an envelope containing the token and destination. That envelope should reside in a separate, narrowly permissioned, protected stream with an explicit retention period.

One design approach is to store an encrypted delivery envelope within the same transaction, allowing only the authorized delivery component to decrypt it. Internal shared metadata still references only `token_id` and `delivery_task_id`.

Envelope protection must include binding: the ciphertext or wrapping mechanism must be bound to the specific token, case, purpose, and delivery channel per the design. Do not allow intermediate components to swap the delivery destination via an unverified external field.

Encryption does not eliminate the need to govern decryption permissions, key lifecycles, queue copies, and logs. If every consumer can decrypt it, encryption does not establish the intended access boundary.

## 7. Idempotency: a retry does not mean creating a new token

A user double-clicking a button, a client timeout, or a request relay can cause the same operation to be processed multiple times.

If every received request generated a new token, a network glitch could:

- Create multiple valid secrets.
- Immediately supersede a token that was just sent.
- Trigger unnecessary emails or messages.
- Skew issuance metrics and increase abuse surface.

Distinguish the following identifiers:

| Identifier | Purpose |
| --- | --- |
| `request_id` | Identifies a single request at the transport/communication layer |
| `idempotency_key` | Identifies the same issuance operation being retried |
| `token_id` | Identifies the token actually created |
| `event_id` | Identifies a recorded event |
| `delivery_task_id` | Identifies a challenge delivery job |

Do not use a client-supplied key alone as a global namespace across all accounts. The key must be bound to the server-determined subject scope, purpose, and operation context.

The same key with the same valid content may return the recorded outcome. The same key with a changed purpose or delivery channel must be detected as a conflict rather than mutating the old record or creating an additional token.

Retries should not return the raw token over a public API. The transport outcome can be a receipt or a generic message depending on the endpoint type.

If an earlier operation created a token that has since expired, do not silently extend its lifetime and call it a retry. Issuing a new token must go through a new issuance decision under current quotas and conditions.

### Preventing race conditions during issuance

Idempotency must be enforced via unique constraints, transactions, or appropriate synchronization mechanisms. Merely "reading and not seeing the key" followed by "inserting a new record" in two separate steps can still create two tokens under concurrent requests.

In a model where each case and purpose has only one active token, incrementing the generation and superseding the previous token must also fall within the same synchronization boundary. Never allow two transactions to both treat themselves as the sole next generation.

This is a policy choice of the model, not a requirement that every system invalidate all tokens for an account upon any public request. If a stranger can repeatedly submit "forgot password" requests to invalidate the account owner's link, the design has created a denial-of-service vector.

## 8. Creation time and delivery time must not be conflated

There are at least four distinct timestamps:

```text
request_received_at
    -> issued_at
    -> submitted_to_delivery_provider_at
    -> consumed_at
```

`issued_at` and `expires_at` must be determined by a controlled server-side time source. Never accept an arbitrary expiry from the client.

In this model, the lifetime starts from the stored issuance timestamp. A slow delivery worker must not alter `issued_at` or push `expires_at` forward. If a token expires before it is sent, the worker should not send a link that is already unusable; reissuance must follow policy.

Example:

| Time | Event |
| --- | --- |
| 09:00 | Token created, expires at 09:20 |
| 09:02 | Delivery task begins retrying due to provider failure |
| 09:18 | Provider accepts the challenge |
| 09:21 | User presents the token |

At 09:21, the token has expired according to its issued data. Do not treat it as having 19 minutes left simply because the system sent it at 09:18.

`occurredAt` in an event describes the business timestamp as defined by the schema; it is not necessarily when the broker receives the event. If set equal to `issuedAt`, keep that meaning consistent, while still ensuring the event is dispatched only after commit.

Do not use timestamps as a substitute for business ordering mechanisms. Two tokens can have close timestamps or be processed on machines with clock skew. Generation or state version is the dedicated data for determining replacement relationships within the chosen scope.

## 9. Reference creation and forwarding flow

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Recovery Service
    participant DB as Data Store and Outbox
    participant W as Delivery Component
    participant P as Channel Provider

    C->>R: Request challenge
    R->>R: Resolve scope and validate input conditions
    R->>DB: Begin issuance transaction
    R->>DB: Check idempotency and current state
    R->>R: Generate secret, digest, and protected envelope
    R->>DB: Persist token, event, and delivery task
    R->>DB: Commit
    R-->>C: Response appropriate to endpoint type
    W->>DB: Read committed task
    W->>DB: Verify token and binding are still allowed to send
    W->>P: Send challenge per task
    P-->>W: Acceptance result
    W->>DB: Record forwarding status
```

The delivery component must verify that the token has not been revoked, superseded, or expired, and remains bound to the right authorized channel. Do not blindly trust a delayed event saying "created."

However, pre-send checks cannot guarantee recall of an email already in transit to the recipient. Security must continue to rely on token checks at consumption time. A revoked link must still be rejected even if the email arrives later.

If the provider accepted the request but the response was lost, the system may not know whether the message was sent. A provider idempotency key, when properly supported, can reduce duplicate sends. Do not claim end-to-end "exactly-once delivery" solely because an outbox is used.

Redelivering the same message must not cause a consumer to create a new token. A consumer of the token creation event only performs its assigned role; it does not reinterpret the event as a command to issue another credential.

## 10. Example organization of an issuance function

The following snippet is **Java-like pseudocode**. It illustrates transaction and data boundaries, not a library API or a complete implementation.

`ValidatedIssueCommand` is the result of processing input into a clear internal scope. The server must still re-check mutable state inside the transaction rather than assuming a prior check remains true forever.

```java
IssueReceipt createRecoveryToken(ValidatedIssueCommand command) {
    admissionControl.requireAllowed(command.requestContext());

    return repository.inIssuanceTransaction(command.scope(), tx -> {
        var previous = tx.findIdempotencyResult(command.operationKey());

        if (previous != null) {
            previous.requireSameRequestFingerprint(command.fingerprint());
            return previous.receipt(); // No new token or creation event.
        }

        var caseState = tx.currentCaseState();
        var policy = tx.currentIssuancePolicy();
        var channel = tx.authorizedChannelBinding();

        policy.requireIssuanceAllowed(command, caseState, channel);
        tx.requireNewIssuanceBudgetAvailable();

        Instant issuedAt = tx.trustedNow();
        Instant expiresAt = issuedAt.plus(policy.tokenLifetime());
        long generation = tx.allocateAllowedGeneration();

        var secret = tokenGenerator.create();
        var digest = tokenProtection.digest(secret);
        var tokenId = identifiers.newTokenId();

        var envelope = deliveryProtection.protectAndBind(
            secret,
            tokenId,
            command.scope(),
            channel,
            expiresAt
        );

        tx.applyPreviousTokenPolicy(generation);

        tx.insertIssuedToken(
            tokenId, digest, command.scope(), channel.reference(),
            issuedAt, expiresAt, generation, caseState.securityEpoch()
        );

        tx.appendCreationEventWithoutSecret(
            identifiers.newEventId(), tokenId, command.scope(),
            issuedAt, expiresAt, generation, policy.version()
        );

        tx.enqueuePrivateDelivery(tokenId, envelope, expiresAt);

        var receipt = IssueReceipt.forOperation(command.operationId());
        tx.saveIdempotencyResult(
            command.operationKey(), command.fingerprint(), receipt
        );
        tx.consumeIssuanceBudget();

        return receipt;
    });
}
```

Conditions of this example:

- The repository must properly protect the idempotency scope, generation, budget, and related state from concurrent requests.
- If secret generation, envelope protection, or any required record write fails, the transaction must not partially commit.
- The envelope protection function must use appropriate mechanisms and managed keys; never treat Base64 as encryption.
- The result is returned as an internal success only after the transaction mechanism confirms commit.
- The HTTP layer remains responsible for mapping to a public response that does not enumerate accounts.
- Never log `secret`, the decrypted envelope, or URLs containing the token.

If the encryption or signing step must call an external service, design realistic timeouts and transaction boundaries. This snippet does not assume a database transaction can roll back external side effects such as sending an email.

## 11. Handling errors according to true state

| Scenario | Interpretation | Handling approach |
| --- | --- | --- |
| Secret generator fails | No token has been issued | Abort issuance; do not use a predictable fallback value |
| Token saved in transaction, but outbox fails | Transaction is not eligible to commit | Roll back related changes |
| Commit succeeds, process crashes before responding | Token may already exist | Retry based on idempotency and committed data |
| Worker has not yet forwarded task | Token created but not yet relayed | Retry task within limits; do not auto-extend token lifetime |
| Event arrives late after revocation | Creation history is real, but current permission has changed | Do not send or reactivate based on stale event |
| Duplicate delivery notification from provider | Duplicate transport outcome | Process idempotently; do not count another token creation |
| Event replayed to rebuild projection | Rebuilding observability data | Do not resend challenge or regenerate secret from history |

An event record is history, whereas permission to use a token depends on current state. A consumer must not overwrite `CONSUMED` or `REVOKED` with `ISSUED` simply because it just received a delayed creation event.

If the event schema changes, there must be a `schemaVersion` and explicit compatibility rules. Unrecognized fields or unsupported purposes are not a reason to fall back to a broader-permission token type.

Do not regenerate a secret from event metadata to recover email sending. If the system no longer holds a protected copy for delivery, follow the reissuance workflow; do not generate a new secret under the same token ID while keeping the old creation event.

## 12. Tracing creation without expanding access

Token creation events help answer specific operational questions:

- Which token was created for which case and purpose?
- Which policy, channel, and security version were used?
- Which operation triggered the event, and was it a retry?
- What state is the corresponding challenge delivery job in?
- Was the token later consumed, expired, or revoked?

`correlationId` can be used to link steps of the same flow, and `causationId` to point to the operation that directly caused the event. Never use the raw token as a correlation ID.

Analytics systems can count tokens actually created by `event_id` or `token_id` as appropriate. Do not count every client button click as a successful issuance, nor count every broker redelivery as a new token.

Audit read access, token metadata read access, and delivery task decryption access should be separated. A support agent able to view "token created" history does not necessarily need to view the secret or the full destination.

Token creation should also not lock the entire account or disable MFA merely because an external recovery request was made. Those sensitive changes require an authorized decision at the appropriate step, avoiding turning the challenge creation endpoint into a denial-of-service tool.

A token creation event is valuable when it accurately records a committed fact, carries no out-of-scope secrets, and can be reprocessed safely. Completing recovery remains a downstream decision, based on a still-valid token together with all required evidence and policy checks.

# Challenge issued event in account recovery flows

## 1. What does this event confirm?

In an event-driven recovery architecture, a **challenge issued event** records that the authoritative service has created and durably stored a verification challenge for a specific recovery flow. Other components can use the event to update progress, schedule delivery, or record security activity.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, users may lose a password, MFA, passkey, or authentication device. Issuing a challenge is an evidence-collection step in regaining control of an account. It does not yet prove the requester's identity and does not yet permit changing authentication methods.

For example, Linh requests a password reset. The recovery service approves issuing a challenge via the recovery address bound to the account. After the database transaction commits, the `recovery.challenge.issued` event becomes a fact that has occurred. The email might not have been sent yet at that moment.

This lesson's contract uses the convention:

```text
ChallengeIssued = challenge has been durably stored in the ISSUED state,
                  bound to the right flow, subject, and purpose,
                  with a defined lifetime and verification conditions.
```

This is a design convention for the example, not an event name defined identically across all products. When integrating, parties must agree on the meaning of `issued` and when the event is created.

## 2. Distinguishing requests, events, and delivery outcomes

A command expresses work to be done; an event describes work that has happened. Confusing the two turns an ordinary message into reset authority or spawns unintended extra challenges.

| Message or state | Meaning in the example | Cannot yet conclude |
| --- | --- | --- |
| `IssueRecoveryChallenge` | Request for the service to consider issuing a challenge | That the request passed policy |
| `recovery.challenge.issued` | Challenge was recorded after commit | That the delivery channel works or the user received it |
| `SendRecoveryChallenge` | Internal command to send per an authorized delivery plan | That the recipient proved ownership of the account |
| `ChallengeDeliveryAccepted` | Provider accepted the send request under their contract | That email reached the inbox or SMS reached the user |
| `ChallengeDelivered` | Delivery evidence exists per the channel's contract | That the person recovering is the account owner |
| `ChallengeVerified` | Verification service accepted evidence for the challenge | That all recovery conditions are complete |
| `RecoveryCompleted` | Flow finished permitted actions | That all old sessions were revoked if not confirmed separately |

A delivery receipt must not be turned into `ChallengeVerified`. An analytics consumer receiving `ChallengeIssued` must also not be granted authority to remove MFA or register a passkey on the user's behalf.

MFA or passkey recovery flows may require multiple types of evidence, waiting periods, and additional approvals. Do not use a generic event name to implicitly downgrade those requirements to “sending an email is enough”.

## 3. Preconditions before issuance

The producer of the event must be the service owning challenge business logic or an explicitly authorized component. An API gateway, mobile app, or support agent must not publish the event on their own as if a valid challenge were created.

Before creating a challenge, the service must determine:

- The recovery flow, target subject, tenant, and authoritative source managing credentials.
- The specific purpose, such as channel verification for `PASSWORD_RESET` or an evidence step in `MFA_RECOVERY`.
- Policy-approved channels, recipient binding source, and relevant recent channel changes.
- Risk conditions, issuance rate limits, cooldowns, and verification attempt budgets.
- Rules for existing challenges: reuse per policy, wait, reject, or issue a new generation.

Do not send a challenge to a new address merely because the caller filled it into a `recoveryEmail` field. Accepting or changing a recovery channel is a separate business decision requiring appropriate evidence and authorization.

For federated identities, the service must respect the authoritative source. A local challenge verifying a product-specific step does not automatically grant the product authority to change passwords or remove MFA at an external identity provider.

Public responses must also be separated from internal outcomes. The same message “If the request matches, instructions will be sent through a registered channel” can be used for multiple outcomes. Do not emit fake business events for non-existent accounts just to mimic the success path. Response uniformity and anti-abuse controls must be designed on the public surface. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) recommends avoiding account enumeration and limiting excessive automated requests.

## 4. Challenge lifecycle differs from delivery lifecycle

In the illustrative model, a challenge has the following business states:

```mermaid
stateDiagram-v2
    [*] --> ISSUED: Write challenge and outbox then commit
    ISSUED --> VERIFIED: Valid evidence, atomic update
    ISSUED --> EXPIRED: Lifetime elapsed
    ISSUED --> REVOKED: Flow canceled or policy revoked
    ISSUED --> SUPERSEDED: Replaced by a new generation
```

The branches in the diagram are not a mandatory list for every application. A system may store additional states such as locked due to exceeded attempts or awaiting evidence. The contract must state clearly which states still allow verification.

Delivery state should be managed separately, for example `PENDING`, `SENDING`, `ACCEPTED`, `UNCERTAIN`, `FAILED`, or `SKIPPED_STALE`. Delivery failure does not mean the user failed verification. Delivery success also does not change the challenge from `ISSUED` to `VERIFIED`.

When delivery is delayed, the lifetime does not extend automatically. If a challenge is created at 10:00 and expires at 10:10, a consumer receiving the event at 10:09 does not create ten extra minutes of validity. Sending can be skipped when remaining time is insufficient for a reasonable experience, per defined policy.

Expiration takes effect at the evidence-checking step even if a background job has not updated the state column to `EXPIRED`. Do not wait for an expiration event before rejecting an expired token.

## 5. Minimal event contract

The payload should be sufficient for consumers to understand and correlate business work, without becoming a bundle containing all account data. The following example is an internal contract proposed by the lesson; all IDs are illustrative data:

```json
{
  "eventId": "evt_7b23c90e",
  "eventType": "recovery.challenge.issued",
  "schemaVersion": 1,
  "producer": "account-recovery-service",
  "occurredAt": "2026-11-24T03:00:00Z",
  "correlationId": "corr_24c9d810",
  "causationId": "cmd_ef9107a2",
  "tenantId": "tenant_a",
  "aggregateId": "recovery_42a0",
  "aggregateVersion": 9,
  "data": {
    "challengeId": "challenge_580f",
    "generation": 3,
    "purpose": "PASSWORD_RESET",
    "channelType": "RECOVERY_EMAIL",
    "issuedAt": "2026-11-24T03:00:00Z",
    "expiresAt": "2026-11-24T03:10:00Z",
    "policyVersion": "recovery-policy-7"
  }
}
```

The ten-minute lifetime is purely illustrative. Actual lifetimes depend on challenge type, risk, channel, latency, and required assurance level.

| Field | Role | What to avoid |
| --- | --- | --- |
| `eventId` | Identifies one logical event; kept stable on republish | Generating a new ID for each retry of the same event |
| `eventType`, `schemaVersion` | Selects contract and interpretation | Reusing the same version while changing what `issued` means |
| `producer` | Describes business origin | Trusting a JSON string instead of authenticating the producer |
| `correlationId` | Correlates trace of the flow | Using it as an access token or sole deduplication key |
| `causationId` | Points to the command or message leading to the event | Treating an ID's presence as proof the caller was authorized |
| `tenantId`, `aggregateId` | Locates scope and recovery flow | Looking up solely by an arbitrary client-chosen ID |
| `aggregateVersion` | Represents position of change in the aggregate | Using it as a global ordering across all tenants |
| `challengeId`, `generation` | Distinguishes challenge and replacement generation | Letting an old event revive a superseded challenge |
| `purpose` | Binds the type of evidence being collected | Using password-reset evidence to allow MFA removal |
| `issuedAt`, `expiresAt` | States business time and decided expiration | Recalculating expiration from when the consumer starts processing |
| `policyVersion` | Helps explain issuance decision | Assuming an old policy remains sufficient authority for all later actions |

Account IDs do not need to appear in every event if `aggregateId` suffices for authorized consumers to look up. Even as opaque IDs, correlation fields can reveal recovery activity and must have data classification, access limits, and retention periods.

## 6. Where do secrets live if not in the event?

Do not put OTPs, URL tokens, backup codes, secret keys, session cookies, or verification documents into broadcast events. A broker typically has multiple replicas, consumers, observability tools, archives, and replay mechanisms. Permission to read events should not equate to permission to complete recovery.

For challenges with a token or secret code, the service still needs a way to deliver the secret to the approved channel. Storing only a hash and expecting a consumer to recover the token from the hash is an infeasible design.

One concrete approach for this lesson is storing a separate delivery plan in the same transactional database:

```text
recovery_challenge
  tenant_id, recovery_id, challenge_id, generation, purpose
  verifier_digest, verifier_key_version
  state, issued_at, expires_at, attempt_budget
  channel_binding_version, policy_version

challenge_delivery_plan
  plan_id, tenant_id, recovery_id, challenge_id, generation
  authorized_channel_binding, encrypted_delivery_payload
  encryption_key_reference, expires_at, delivery_state
  provider_idempotency_key

recovery_outbox
  event_id, aggregate_id, aggregate_version
  event_type, schema_version, event_payload, publish_state
```

`encrypted_delivery_payload` contains the minimum required to deliver the challenge and is protected by encryption with managed keys. Verification data stored in `recovery_challenge` is not plaintext token material. For short codes, do not treat an ordinary hash as sufficient against offline brute force; a keyed verification mechanism with protected keys and online attempt limits may be needed.

Only the dedicated delivery component may fetch and decrypt the plan. That permission must bind tenant, challenge, purpose, channel, and lifetime; knowing `plan_id` or reading the event is not enough for access. Each ciphertext should also be bound to its corresponding context, such as via authenticated data in an appropriate encryption scheme, to prevent swapping ciphertexts across plans.

General events do not need to carry `plan_id`. Authorized delivery consumers can ask the plan service to look up by verified identifiers from the event; the lookup service re-verifies scope and eligible plans. Analytics consumers only read metadata and have no path to fetch tokens.

Ciphertexts and their copies remain sensitive data. They need retention lifecycles, backup limits, decryption authorization, and disposal procedures. Do not retain delivery material long-term merely because events have a longer retention period.

Recommendations for strong random, single-use, time-limited, and securely stored tokens are described in the [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html). Separating events, verification data, and delivery plans above is this lesson's illustrative design approach.

## 7. Creating challenges and events via transactional outbox

Writing a challenge and calling the broker separately yields two clear failure modes: the database commits while the event is lost; or the event is emitted while the business data rolls back. [AWS Prescriptive Guidance on transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) describes writing business changes and outbox records in the same transaction to solve the dual-write problem.

With the example's storage model, an issuance follows this sequence:

```text
BEGIN DATABASE TRANSACTION

  Load and validate recovery flow in the correct tenant.
  Check issuance conditions and permission for the selected channel.
  Protect generation rules with locking or conditional updates.
  Apply supersession rules for old challenges if any.
  Create challenge, lifetime, and verification material.
  Create delivery plan with encrypted payload.
  Write one ChallengeIssued into the outbox with a stable eventId.

COMMIT

Relay reads committed records and publishes to the broker.
```

If the database reports a version conflict or a mandatory check fails, the transaction must leave neither a partial challenge nor a partial event. The relay only sees committed records.

Encryption keys, external quotas, or risk evaluation tools do not automatically participate in the database transaction. The design must define checkpoints, failure handling, and realistic consistency. Do not annotate `@Transactional` and assume every remote call also rolls back with the data.

If the delivery plan lives in another store, the single-transaction pattern above no longer applies directly. You need a preparation protocol or recoverable orchestration handling orphaned material and unready states. Specifically, do not emit an event meaning “issued and ready to send” when the delivery material has not been successfully created per contract.

The outbox preserves the relationship between data and events; it does not make email part of the transaction and does not itself guarantee external side effects happen exactly once.

## 8. Redelivery and idempotency

The relay can publish successfully and crash before marking the record as sent. When restarted, it publishes the same `eventId`. Consumers can also finish processing and crash before ACK. Thus, designs must handle receiving the same event again without issuing extra challenges or corrupting state.

Distinguish the following deduplication scopes:

| Scope | Illustrative key | Goal |
| --- | --- | --- |
| Issuance command | Tenant, flow, command type, bound request key | HTTP retries do not automatically create multiple challenges |
| Consumer receiving event | `consumer_name` and `event_id` | Same consumer does not create multiple internal jobs for the same event |
| Delivery task | `plan_id` and delivery purpose | Multiple processing paths do not resend the same plan outside policy |
| Provider request | Stable key for one logical send effect | Leverage provider deduplication if available |

Request keys must bind to business content. If the same key is reused for a different account, purpose, or channel, detect the conflict instead of returning an unrelated result.

A consumer can write the inbox and delivery job in the same local transaction:

```text
BEGIN CONSUMER TRANSACTION
  INSERT inbox(consumer_name, event_id) WITH UNIQUE CONSTRAINT
  INSERT delivery_job(plan_id, source_event_id) WITH UNIQUE CONSTRAINT
COMMIT
ACK BROKER MESSAGE
```

If the inbox entry already exists from a previously committed transaction, the consumer can acknowledge the message per contract. If the previous transaction rolled back, redelivery must still be allowed to create the job. Do not mark as processed before durably saving the work to be done.

This transaction only protects the inbox and job queue in the same data store. Calling the delivery provider happens afterward and has its own failure window. Do not hold a long database transaction while waiting on the network to simulate email atomicity.

If the provider receives the request but the response times out, the state is uncertain. The worker must reconcile using the request ID or reuse the same idempotency key within the provider's supported window. If the provider lacks that capability, accept and manage duplicate-send risk; do not claim an exactly-once guarantee.

Delivery retries do not generate new tokens, reset lifetimes, or increment challenge generations. A new issuance must return to the business service and go through policy for a new issuance.

## 9. Stale events, out-of-order events, and superseded challenges

Suppose challenge C1 of generation 3 is issued, and then the user requests a new challenge C2 of generation 4. Due to network issues, the consumer receives C2's event before C1's.

If the consumer blindly sends upon seeing `ChallengeIssued`, the user could receive an old code after the new code. An even more dangerous consumer resets the challenge state to `ISSUED` when reading the old event, making revoked evidence valid again.

Consumers producing side effects must verify current state via the authoritative source:

```text
Valid event source and supported schema?
Correct tenant, recovery, challenge, generation, and purpose?
Does the flow still permit this delivery task?
Is the challenge still ISSUED and neither superseded nor revoked?
Not expired and enough remaining time to send per policy?
Is the delivery plan still valid, with the approved channel?
Is the task not yet completed or in a safely resumable state?
```

A partition key by tenant and recovery can help preserve ordering within what the broker supports. It does not replace state checks when there are multiple publishers, multiple consumers, replays, or side effects outside the broker.

Do not use `occurredAt` to decide which event may overwrite security state. Machine clocks can drift; timestamps also fail to capture full causal relationships between changes. `aggregateVersion` has meaning within the defined aggregate, while `generation` distinguishes challenge replacements per policy.

It is not strictly necessary to require the event's `aggregateVersion` to equal the current version of the entire flow: changes that do not invalidate the challenge may have incremented the version. What must be checked are the current constraints deciding whether the task is still permitted.

Checking and then calling the provider still leaves a race window: the challenge could be revoked right after the check. Stale sends can be reduced via coordination gates and checks right before sending, but an email that has left the system cannot be pulled back. The verification gate must reject old challenges so a delivery race does not turn into access.

## 10. Java example: representing a secret-free event

This example uses a Java `record` to represent the event payload. This is an illustrative model in documentation; it excludes serializers, repositories, transaction managers, or broker adapters.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

enum RecoveryPurpose {
    PASSWORD_RESET,
    MFA_RECOVERY,
    PASSKEY_RECOVERY
}

enum RecoveryChannel {
    RECOVERY_EMAIL,
    RECOVERY_SMS
}

record ChallengeIssued(
        UUID eventId,
        UUID tenantId,
        UUID recoveryId,
        UUID challengeId,
        long aggregateVersion,
        long generation,
        RecoveryPurpose purpose,
        RecoveryChannel channel,
        Instant issuedAt,
        Instant expiresAt,
        String policyVersion) {

    ChallengeIssued {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(recoveryId, "recoveryId");
        Objects.requireNonNull(challengeId, "challengeId");
        Objects.requireNonNull(purpose, "purpose");
        Objects.requireNonNull(channel, "channel");
        Objects.requireNonNull(issuedAt, "issuedAt");
        Objects.requireNonNull(expiresAt, "expiresAt");
        Objects.requireNonNull(policyVersion, "policyVersion");

        if (aggregateVersion < 1 || generation < 1) {
            throw new IllegalArgumentException("Invalid version");
        }
        if (!expiresAt.isAfter(issuedAt)) {
            throw new IllegalArgumentException("Invalid lifetime");
        }
        if (policyVersion.isBlank()) {
            throw new IllegalArgumentException("Missing policy version");
        }
    }
}
```

The data type has no token, verification code, full email, or URL with secrets. Having valid fields in the record only validates local structure. It does not confirm the producer is trusted, the tenant is permitted, policy was satisfied, or the transaction committed.

`eventId` must be generated and stored once per logical event; the relay reads that value back from the outbox on retries. Do not place ID generation inside serializers or send callbacks because they can run multiple times.

IDs are also not access permissions. Even without tokens, avoid logging full `record.toString()` by default; log only fields needed for observability, per permissions and data policy.

## 11. Tenant, producer, and consumer boundaries

The `producer` string in JSON does not authenticate the sender. Enforce service identity, publish permissions, subscribe permissions, and appropriate transport security. If using message signatures, verification must cover content and bound context; signatures still do not replace current business policy.

Each consumer should have only capabilities matching its responsibility:

| Consumer | May need | Should not have by default |
| --- | --- | --- |
| Challenge delivery | Read relevant events and fetch authorized delivery plans | Permission to verify challenges or reset accounts |
| Progress updater | Read minimal business state | Permission to fetch tokens or change recovery addresses |
| Abuse detection | Permitted metadata and signals | Plaintext secrets or identity documents |
| Audit | Record trails per contract | Permission to re-execute actions from logs |
| Analytics | Aggregated or de-identified data | Broad subscription containing all recovery details |

The tenant in the event must match server-managed challenge and delivery plan data. Do not use it merely to pick templates or log keys while omitting tenant predicates in database queries.

Events belonging to tenant A must not be sent to tenant B's webhook because of a client-selected configuration field. Integration targets, if any, must be separately registered and authorized. User notifications and partner integration events also do not necessarily share the same internal contract.

## 12. Retries, dead-letter queues, and replay

Retries must distinguish recoverable errors from cases business rules no longer permit:

| Scenario | Illustrative handling |
| --- | --- |
| Broker temporarily unavailable after commit | Relay retries with the same event ID |
| Connection to plan service temporarily fails | Bounded retry with backoff and jitter |
| Challenge expired or superseded | Record skipping stale task; do not extend lifetime via retry |
| Unsupported schema | Quarantine for contract handling; do not guess structure and execute |
| Tenant or resource mismatch | Reject side effect and route for appropriate investigation |
| Provider returns permanent error | Terminate or reroute per policy; do not arbitrarily change recipient |
| Provider times out after possibly receiving | Reconcile or controlled retry using the same key |

Retry windows must align with `expiresAt`. A task sitting in a DLQ for three days has no authority to send an expired code just because an operator hits replay.

A DLQ is also a data store requiring access controls and retention. Do not append tokens or email contents to error messages for “easier debugging”. Provider error details can contain addresses or sensitive data, so filter them before storing.

Replays for rebuilding reports or projections should be separated from real delivery consumers. A historical event may remain valid for counting issuance volume, while no longer valid for triggering a delivery effect. Authority to replay data does not implicitly grant authority to re-execute business actions.

## 13. Observing without creating new data leak paths

Useful metrics include time from commit to publish, age of unsent outbox records, latency to delivery task, duplicate delivery rate, expirations skipped, schema errors, and uncertain delivery outcomes.

Distinguish events received from the broker from logical challenges issued. Incrementing by one for every delivery without deduplication can cause a relay retry wave to be mistaken for a surge in recovery requests.

Do not use challenge ID, event ID, or account ID as unbounded metric labels. Detailed traces can retain necessary identifiers in appropriately permissioned stores; aggregate metrics should use dimensions with controlled cardinality.

Audit logs can record event ID, recovery ID, tenant, generation, purpose, policy version, consumer type, outcome, and rejection reason. Do not log tokens, decrypted payloads, or URLs containing codes. Audit tables and dashboards also need permission boundaries; they can reveal who is recovering an account even without containing secrets.

An unusual spike in issuances can be an abuse signal, but is not sufficient evidence to lock the victim's account. Anti-abuse actions must consider context and avoid turning the recovery endpoint into a denial-of-service vector.

## 14. End-to-end walkthrough

Linh loses her password and submits a recovery request. The server determines the right tenant, subject, purpose, and approved recovery address. One transaction creates challenge C1, an encrypted delivery plan, and event E1 in the outbox. The API returns the public notice per the flow's contract.

The relay publishes E1 and restarts before saving the publish result. It sends E1 again. The delivery consumer uses an inbox and task with unique constraints, so it does not create two logical jobs for the same plan. The audit consumer and analytics consumer handle deduplication independently within each side's scope.

Before C1's email is sent, a policy-permitted re-issuance creates C2 and supersedes C1. When the old job is processed, the delivery gate reads the current state, detects C1 is no longer permitted, and records skipping the task. Even if an old email had left the system during a race window, the verification gate still rejects C1.

The provider receives the request to send C2 but the response times out. The worker holds an uncertain state and reconciles or retries according to the provider's deduplication capability. It does not create C3 merely to resolve a delivery error.

When Linh submits evidence for C2, the verification service checks the exact challenge, purpose, flow, state, lifetime, and attempt count; accepting evidence must have concurrency control so reuse is not accepted. Only then can `ChallengeVerified` be emitted. The remaining gates decide whether the password may be changed and how sessions are handled.

If Linh were recovering MFA or a passkey, the same `ChallengeIssued` reflects only the corresponding challenge step. It does not allow the email consumer to remove authentication factors, skip waiting periods, or create a full login session.

## 15. Misconceptions that break the contract

| Misconception | Consequence | Correct interpretation in this lesson |
| --- | --- | --- |
| Emit event before commit to reduce latency | Consumers see non-existent or rolled-back challenges | Write outbox with business change, publish after commit |
| `issued` means the user received it | UI misreports and business logic advances too early | Track issuance, delivery, and verification separately |
| Put token in event so every consumer has easy access | Expands people and systems that could hijack the flow | Separate event metadata from separately authorized delivery material |
| Event ID is the idempotency key for everything | HTTP retries or delivery calls still duplicate effects | Define keys per logical side effect |
| Replay means resend everything | Sends old challenges and causes channel abuse | Separate projection rebuilding from live side effects |
| Timestamp alone suffices for ordering | Wrong decisions under clock skew or reordering | Use scoped versioning and authoritative state |
| Delivery consumer succeeding allows reset | Bypasses evidence and policy gates | Only authorized services execute the next step |
| Broker promises deduplication so email is exactly once | Ignores timeout windows and off-broker side effects | Evaluate real guarantees across the entire delivery path |

The value of a challenge issued event lies in accurately expressing a committed fact with enough bindings for components to coordinate. Delivery reliability, secret retrieval authority, and recovery authority are separate mechanisms; the design must connect them via explicit identifiers and checks rather than inferring authority from event names.

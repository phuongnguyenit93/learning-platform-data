# Cross service consistency in account recovery

## 1. A recovery flow can span multiple state sources

A user completes identity verification, changes their password, and receives a success notification. Yet the session service has not revoked old refresh tokens, the risk service still holds a blocking request, and a worker is preparing to resend an email containing the previous recovery link. Each component may report success from its own perspective while the overall system outcome fails to satisfy security conditions.

**Cross service consistency** is maintaining proper business relationships and conditions when a workflow executes across multiple services, databases, messages, and caches. In account recovery, what matters is not merely that final data looks alike, but that no window opens allowing a token to be reused, a credential to be changed twice, or an old session to retain unauthorized access outside policy.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, this chain can include identity verification when a password, MFA, passkey, or device is lost; risk evaluation; single-use tokens; abuse prevention; credential changes; and session control. A single local transaction cannot be assumed to cover all these steps.

The design must answer: which service holds authority over each state, when is a decision considered effective, and what evidence suffices to declare recovery complete?

## 2. Start with invariants, not with the message broker

Invariants determine which parts need strong consistency and which parts can update lazily.

| Invariant | What must be protected | Design consequence |
|---|---|---|
| One capability does not produce multiple independent actions | Single-use tokens or codes | Consumption atomically bound to a durable operation |
| One operation does not change credentials multiple times | Retries and duplicate messages | Idempotency at the executing service, not just the gateway |
| Commands are not applied to the wrong subject | Tenant, account, factor, and purpose | Scope binding on commands and validation at the receiver |
| Stale commands do not bypass newer decisions | Revocation, cancellation, version changes | Versioning or fencing enforced at the authoritative source |
| Completion is not reported before security conditions are met | New factor, old sessions, restrictions | Completion gate based on specific states and receipts |
| Committed changes are not lost track of | Credential changed but event unsent | Audit or outbox written in the same appropriate transaction |
| Compensation does not revive dangerous credentials | Mid-flow error handling | Forward transition to a safe state rather than blind rollback |

Projections serving UI, analytics, or notification content can usually update with bounded lag. Decisions to accept a token or allow an old session to access sensitive data should not rely on that same lag assumption if policy requires immediate effect.

"Eventual consistency" is not a sufficient explanation for a token being used twice. It must be made explicit which invariants still hold while components are not yet synchronized.

## 3. Assign an authoritative source for each state

An illustrative division of responsibilities:

| Component | Authoritative state |
|---|---|
| Recovery coordinator | Case, accepted evidence, operations, and orchestration progress |
| Authentication service | Credentials, factors, authentication epoch, and related fencing |
| Session service | Refresh token families, sessions, and revocation state within its scope |
| Risk service | Risk signals or decisions per defined protocol |
| Authorization service | Memberships, roles, grants, and security holds belonging to that source |
| Notification service | Notification handoff status; does not decide recovery validity |

This is a conceptual division, not a mandate to split into separate microservices. If several states reside within one authoritative transaction, the design can be simpler.

Do not let two services independently claim authority to decide whether a factor is active. A cache in the coordinator might say "pending" while the authentication service has already committed; there must be a protocol to fetch the result from the canonical source rather than writing backward to force them to match.

Inter-service commands must authenticate both machine identity and permission to act on the resource. A valid service account does not implicitly get permission to reset any account or bypass tenant scope. Commands must be bound to the authorized purpose, case, operation, account, and version.

## 4. Bind token consumption to a durable operation

A common mistake is marking a token as used, calling the authentication service, hitting a timeout, and not knowing how to proceed. Allowing the token to be reused may create another action; abandoning it entirely may leave the user stuck even though the credential did not change.

The solution is converting the single-use grant into **an operation that can be tracked and retried**, rather than treating each network request as a new action.

```text
Transaction at the capability-managing source:
  verify token, purpose, tenant, account, expiration, and version
  check token is neither consumed nor revoked
  create operation O bound to the exact recovery scope
  mark token consumed for O
  write command to be sent into outbox
  commit
```

After commit, the token must not create another operation. All retries continue with O and O's outcome. If the token and operation live in two sources without a shared transaction, an authoritative protocol is needed to preserve this relationship; do not pretend two sequential writes are atomic.

The critical linearization point here is when the system accepts a single operation. It does not mean the credential has been changed or recovery is complete.

A retry request must be processed according to current status access permissions. Do not return the entire case or a new secret just because the client knows the operation ID. Token expiration after an operation has been accepted also does not automatically cancel an in-flight operation; continuation deadlines and execution conditions must be defined separately.

## 5. Idempotency must exist where effects occur

Keeping an idempotency key at the gateway is insufficient if workers or downstream services can resend the same command. The credential-changing service needs to know which operations have already been applied.

A key may include the scope:

```text
tenantId + accountId + operationId
```

Alongside this is a fingerprint of the authorized content: purpose, target factor or candidate factor, expected version, case version, and relevant decision fields. Do not put secrets in logs or events just to compute a fingerprint; protected references to credential material can be used per design.

Rules:

- Same operation and same content: return stored result; do not change credential again.
- Same operation but different content: reject conflict and leave a trace.
- New operation: verify permissions, version, expiration, and state before creating an effect.
- Committed success result: must not be turned into failure just because a network response was lost.

A transaction at the authentication service can be structured as:

```text
BEGIN TRANSACTION
  lock account security state by scope
  look up applied operation result
  if already exists, verify fingerprint and return stored result
  verify command, candidate factor, version, and current fence
  apply permitted credential change
  increment authentication epoch and set required restrictions
  record operation result
  record audit or outbox of the change
COMMIT
```

The operation record and credential change need the same atomic boundary or an equivalent mechanism. If marked "processed" first while the credential update fails in a separate transaction, retries may drop the necessary effect. If the result is only recorded after an unprotected effect, retries may apply the effect a second time.

## 6. What do transactional outbox and inbox solve?

An outbox helps connect a local change with the intent to emit a message. For example, a credential is updated and a `CredentialRecoveryApplied` event is written in the same transaction. A relay publishes events from the outbox to the broker.

The relay may send successfully and fail before marking the event as sent. Thus consumers must handle duplicate messages. A broker with deduplication features does not by itself guarantee every effect in databases or external services happens only once.

An inbox or processed-results table at the consumer must be updated atomically with the corresponding local effect:

```text
BEGIN TRANSACTION
  identify source, tenant, and event ID
  if event already processed with same content: create no new effect
  check scope, version, and application conditions
  update local state
  record inbox or receipt
COMMIT
```

The deduplication key must have an appropriate namespace. Same ID with different content must be treated as a discrepancy, not by overwriting history. If a consumer also calls an external API, the local transaction does not cover that effect; the external API needs idempotency or a separate reconciliation mechanism.

Outbox does not solve all ordering, revocation, or security issues. It does not prove the session service has applied the new epoch, and does not stop a stale command from being accepted after a case is cancelled if the receiver does not check the fence.

## 7. Timeout is an unknown outcome, not a default failure

A common scenario:

```text
T0: Coordinator sends operation O.
T1: Authentication service commits new credential and result O.
T2: Response is lost on the network.
T3: Coordinator times out.
```

At T3, the coordinator does not know the outcome; it has no evidence that the authentication service did nothing. The right approach is to hold O in a confirmation-needed state, query the result, or resend the same O per the idempotent protocol.

Do not create O2 just because O timed out. Do not reset the token to unused. Do not restore the old credential just to return the UI to its initial state.

The user-facing API can return an "in progress" state and an access-controlled tracking reference. A "failed, please start over" message is only appropriate when it is known the operation produced no effect or there is a clear termination procedure.

Retries need limits, backoff, and observability. When an outcome cannot be determined, escalate to reconciliation with a responsible person or task; do not retry indefinitely without knowing the state.

## 8. Versions and fencing prevent stale commands from creating new effects

Idempotency stops repeating the same operation, but is insufficient to prevent an unapplied stale operation from bypassing a newer decision.

For example, O1 was created when the case was at version 4. Later the case was revoked and a new recovery opened. If O1 arrives late, the authentication service needs to detect that the scope or execution authority is no longer valid.

A command may contain:

```yaml
operationId: operation_example
tenantId: tenant_example
accountId: account_example
purpose: REPLACE_RECOVERY_FACTOR
caseVersion: 4
expectedCredentialVersion: 12
recoveryFence: 57
candidateFactorReference: candidate_reference
scopeDigest: approved_scope_digest
```

Fields are server-issued and verified by protocol, not self-declared permissions from the client.

`expectedCredentialVersion` helps detect that the credential has changed. `recoveryFence` helps distinguish old execution authority from a new decision generation. Fencing only works when the party producing the effect compares it against authoritative state right at the boundary of application.

If the coordinator increments the fence but only emits an asynchronous event, an authentication service that has not received the event may still apply O1. Therefore, "immediate cancellation" must not be promised solely by changing state in the coordinator.

One design places the execution fence at the authentication service. The apply command and the cancel or fence-increment command compete over the same concurrency-controlled state. If cancel wins first, the old command is rejected. If apply committed first, cancel cannot pretend the credential did not change; it must accept the result and transition to protection or remediation per policy.

Other risk decision or security hold sources also need clear validity protocols. A stale risk cache cannot provide an immediate revocation guarantee that the system has not been designed to deliver.

## 9. Late and out-of-order events

A projection may receive event version 15 before version 14. Handling depends on whether the event is a full snapshot or a delta.

- For full snapshots of an aggregate, it may accept only newer snapshots according to authoritative revision.
- For deltas, dropping an older event may lose a portion of changes not represented in the newer event; sequence checking, ordered processing, or re-reading the canonical source is required.

Do not use client timestamps as versions. Clock skew or delayed messages can make an old event look newer. Revisions need clear semantics within the scope of the aggregate and producer.

The Java example below illustrates a gate receiving a **full snapshot** of security state. It does not yet write to a database, authenticate the producer, or implement an inbox. Those steps must be performed in the appropriate local write mechanism.

```java
import java.util.Objects;
import java.util.UUID;

public final class SecuritySnapshotGate {
    public enum State { RECOVERY_RESTRICTED, SECURITY_READY }
    public enum Action { APPLY, IGNORE_OLDER, DUPLICATE, CONFLICT }

    public record Snapshot(
            UUID tenantId,
            UUID accountId,
            long revision,
            long authenticationEpoch,
            long recoveryFence,
            State state,
            String canonicalDigest) {
        public Snapshot {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(accountId);
            Objects.requireNonNull(state);
            Objects.requireNonNull(canonicalDigest);
            if (revision < 1 || authenticationEpoch < 0 || recoveryFence < 0) {
                throw new IllegalArgumentException("Invalid security version");
            }
        }
    }

    public static Action decide(Snapshot current, Snapshot incoming) {
        Objects.requireNonNull(incoming);
        if (current == null) {
            return Action.APPLY;
        }
        if (!current.tenantId().equals(incoming.tenantId())
                || !current.accountId().equals(incoming.accountId())) {
            return Action.CONFLICT;
        }
        if (incoming.revision() < current.revision()) {
            return Action.IGNORE_OLDER;
        }
        if (incoming.revision() == current.revision()) {
            return current.canonicalDigest().equals(incoming.canonicalDigest())
                    ? Action.DUPLICATE : Action.CONFLICT;
        }
        if (incoming.authenticationEpoch() < current.authenticationEpoch()
                || incoming.recoveryFence() < current.recoveryFence()) {
            return Action.CONFLICT;
        }
        return Action.APPLY;
    }
}
```

The digest must be generated and verified from a canonical representation of the entire relevant snapshot, without trusting a client-sent string as accurate. Even when no projection exists yet, the source and scope must still be authenticated before applying.

After the decision function returns `APPLY`, writing the projection must check the revision atomically. If two consumers both read an old revision and write unconditionally, a lower snapshot can still overwrite a higher snapshot.

An aggregate's revision also does not automatically order all services. If an outcome depends on both session and credential states, the coordinator needs receipts or condition checks from each source rather than comparing two revision numbers with unrelated meanings.

## 10. Session revocation is an enforcement gate, not just an event

A changed credential does not automatically invalidate old refresh tokens or access tokens across every service. The system must define revocation policy and how verifiers enforce it.

Options may include introspection, authoritative epoch checks, revocation lists, or state distribution mechanisms with explicit latency bounds. If a service only checks old token signatures and knows nothing of the new epoch, a "sessions revoked" event at the coordinator does not invalidate that token.

A design needing immediate effect for sensitive actions may require verifiers to check current state before permitting the action. If that source is unreachable, behavior must follow policy and not automatically grant access via a stale cache.

A design accepting bounded revocation delay must declare and enforce that bound using real mechanisms. Do not call it immediate revocation. Leaving recovery unmarked as `COMPLETED` also does not automatically stop someone holding an old token; resources must have real blocking gates.

A receipt may need to bind:

```text
operationId + tenantId + accountId
applied authenticationEpoch
processed token family or session scope
verifier or authoritative source issuing receipt
revision and execution result
```

There is no need to wait for every analytics cache if access gates already enforce the correct state. Conversely, receiving all messages does not prove old access is blocked if consumers only update dashboards.

## 11. End-to-end workflow state machine and completion conditions

A coordinator can represent:

```mermaid
stateDiagram-v2
    [*] --> PROOF_ACCEPTED
    PROOF_ACCEPTED --> APPLY_REQUESTED: create operation and consume capability
    APPLY_REQUESTED --> CREDENTIAL_APPLIED: confirm authoritative result
    APPLY_REQUESTED --> RECONCILIATION_REQUIRED: outcome unknown
    RECONCILIATION_REQUIRED --> CREDENTIAL_APPLIED: committed result found
    CREDENTIAL_APPLIED --> SECURITY_PENDING
    SECURITY_PENDING --> SECURITY_READY: required gates satisfied
    SECURITY_READY --> COMPLETED
```

Rejection, cancellation, and expiration branches must be defined per stage in the actual implementation. Do not use a single `FAILED` label for both "command not yet sent" and "credential changed but session service has not confirmed."

Completion conditions may require:

- The properly scoped operation has been applied or reached a defined valid outcome.
- The new factor has completed required verification.
- Mechanisms preventing reuse of the capability and old sessions are effective per policy.
- Current security holds, restrictions, and authorizations are respected.
- Mandatory audits have been durably written at required boundaries.

Notifications are typically retryable tasks after security changes. If policy requires a notification or waiting period prior to a specific step, that condition must reside in the state machine. Do not let a failed email cause the system to restore a suspected compromised credential.

## 12. Sagas and compensation: prefer safe forward transition

A saga breaks a workflow into local steps and defines how to handle when a later step fails to complete. However, compensation in recovery is not like undoing an arithmetic operation.

For example, an old factor was revoked due to suspected compromise and a new factor was enrolled. Temporary unavailability of the session service is no reason to reactivate the old factor. An undelivered notification email also does not mean the new password should be reverted to the previous password.

More appropriate actions may include:

- Keep the account in a restricted state with the committed new credential.
- Retry session revocation using the same operation and scope.
- Revoke any remaining unused capabilities.
- Escalate the case to reconciliation with a responsible party.
- Require additional verification if state or evidence is no longer trustworthy.

Orchestration helps a coordinator clearly express progress and completion conditions. Choreography reduces centralized coordination but easily becomes hard to trace when each consumer independently decides the next step. Whichever approach is used, an authoritative source or protocol determining recovery state is needed to avoid infinite mutually triggering event loops.

No compensation can erase data that was already viewed or a token already used externally. Audits must preserve traces of known effects rather than rewriting history to make a run look as if it never started.

## 13. Network partitions, retries, and reconciliation

When a dependent service is unreachable, the system must choose behavior according to the invariant being protected. It may continue accepting cases or storing evidence, while blocking issuance of recovery grants if required conditions cannot be verified.

Useful operational rules:

- Distinguish errors guaranteed to have produced no effect from errors with unknown outcomes.
- Keep the operation ID stable across retries of the same action.
- Separate retryable errors, scope or policy errors, and errors requiring investigation.
- Set job deadlines and backoff to avoid retry storms.
- Track stuck operations alongside the state source needing reconciliation.
- Do not let dead-letter queues become a place where account-protection tasks are forgotten.

Reconciliation can read results from the authentication service, revocation state from the session service, and case state from the coordinator to determine missing steps. It should not overwrite everywhere with the coordinator's snapshot because another component may already hold newer state.

If data is insufficient to determine a safe state, maintain restrictions and escalate per policy. Do not infer "no result event seen" means the credential did not change; the event may be delayed while the transaction already committed.

## 14. Audits and observability must link the entire operation

Each component needs to preserve sufficient references for reconciliation:

```text
tenantId, accountId, recoveryCaseId, caseVersion
operationId, commandId, eventId, causationReference
purpose, scopeDigest, expectedCredentialVersion
recoveryFence, authenticationEpoch, sourceRevision
stateBefore, stateAfter, resultCode, receiptReference
occurredAt, receivedAt, retryAttempt
```

Do not log tokens, password hashes, factor secrets, or full evidence in messages and logs just for debugging convenience. Sensitive data requires dedicated channels and stores; events typically carry only scoped references.

Observable metrics may include pending operation age, outbox lag, duplicate message count, fingerprint conflicts, fence-blocked commands, revocation application time, and cases requiring reconciliation. An operation that committed successfully without passing the security gate must surface as a state needing attention.

Time does not replace causal relationships. Use operation, version, and receipt to link decisions, and use timestamps for observation and investigation. Events from other tenants or under-privileged sources must be blocked by scope even if the correlation ID looks right.

## 15. End-to-end example: lost response after replacing a factor

An loses their MFA device and completes recovery evidence. The coordinator consumes the capability for operation O, stores the scope, and writes the command to the outbox in the same transaction. The authentication service validates execution authority, candidate factor, and fence, then replaces the factor, increments the epoch, and stores O's result and its own outbox entry.

The network response is lost. The coordinator does not create a new operation or reopen the capability. It holds O in an unconfirmed state and resends O. The authentication service finds the committed result, verifies the fingerprint, and returns the result without changing the factor a second time.

Meanwhile, the session service is slow. Sensitive access gates by design still check authoritative state and prevent old sessions from bypassing restrictions. The coordinator waits for required conditions rather than treating event emission as completed revocation.

A late lower-revision snapshot event must not lower the epoch or overwrite newer state. Consumers follow proper snapshot rules, versions, and projection write transactions. If events are deltas, they do not apply arbitrary ignore rules, but handle missing gaps per protocol.

Once revocation and remaining conditions are confirmed, the coordinator transitions to `SECURITY_READY` and then `COMPLETED`. Notifications are sent via a separate retry mechanism. If cancellation is needed after the credential has committed, the system handles the effects and protects the account; it does not pretend O never occurred.

Cross-service consistency in recovery is achieved through authoritative boundaries, durable operations, idempotency at execution, properly placed versions and fencing, and evidence-based completion gates. Reliable messaging helps transport changes, but invariants and their enforcement are what keep the workflow safe amid delays, duplicates, failures, and retries.

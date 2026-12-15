# Recovery state across services

## 1. A recovery flow does not have just a single state variable

Account recovery in a distributed system can pass through multiple services: request intake, identity verification, risk evaluation, approval management, credential management, session management, and notification delivery. Each service observes a part of the process and may process it at a different time.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, a user may need to reset a password, re-enroll MFA, create a new passkey, or replace an authentication device. A "verified" result at the evidence service does not automatically mean the credential has changed; a "credential changed" result also does not prove old sessions have been invalidated according to policy.

**Recovery state across services** is the way to model, assign ownership to, and coordinate these states so that the entire system executes exactly one permitted recovery action, even in the presence of timeouts, duplicate events, out-of-order processing, or temporary service unavailability.

### Opening example

A user loses their MFA phone. The recovery service receives sufficient approvals and sends an MFA re-enrollment command to the identity service. The identity service writes the change, but the response is lost. The coordinator resends the command; meanwhile, the session service has not yet confirmed that affected sessions have been revoked.

If the system only uses `recoveryCompleted = true`, it may both repeat a sensitive action and report completion too early. The design needs to know which changes have committed, which outcomes remain unknown, and which conditions are still pending.

## 2. Define an owner for each state

An ownership table helps prevent multiple services from independently deciding the same security truth.

| State domain | Illustrative owner | What may other components hold? |
|---|---|---|
| Request and workflow version | Recovery service | Projections for display or tracking |
| Evidence verification result | Verification service | Accepted references and snapshots |
| Risk evaluation | Risk service | Versioned result with timestamp and scope |
| Approval decision | Approval management service | Decision reference and observable status |
| Credential and credential change operation | Identity service | Operation result and security version |
| Sessions and revocation state | Session service or session authorization mechanism | Projection for tracking |
| Notification delivery | Notification service | Pending, sent, or failed status |

This is an illustrative division. Smaller systems may group multiple domains in the same service to simplify atomicity. What matters is that every fact has a clear authoritative source and replicas do not independently become new sources of authority.

For example, a projection showing `APPROVED` in a support portal may be stale. It should not be sufficient for the identity service to change MFA if the original decision has expired, been revoked, or does not match the request version.

There is no need to replicate every state into a single aggregate field and let all services update it freely. That approach easily creates unexplainable states, such as a slow consumer overwriting `REVOKED` with `APPROVED` from an old event.

## 3. Separate business state from transport state

A business state describes what has happened to a request or grant. A transport state describes whether a command or event has been sent, received, or retried.

| State | Actual meaning |
|---|---|
| `EVIDENCE_ACCEPTED` | A specific set of evidence was accepted under recorded conditions |
| `EXECUTION_AUTHORIZED` | A decision exists authorizing an action within a defined scope |
| `COMMAND_DISPATCHED` | The command has been sent or placed into the delivery mechanism |
| `CREDENTIAL_CHANGE_COMMITTED` | The credential-owning service confirms the change has committed |
| `SESSION_POLICY_PENDING` | Session handling conditions remain unconfirmed |
| `COMPLETED` | Completion invariants have been satisfied |
| `NOTIFICATION_RETRYING` | Notification delivery is being retried |

`COMMAND_DISPATCHED` does not mean `CREDENTIAL_CHANGE_COMMITTED`. Similarly, receiving a message from a broker does not prove a business transaction has completed.

Step-by-step results or separate state dimensions should be stored instead of forcing everything into a linear string. After a credential change succeeds but email delivery fails, the security state and the notification delivery state need to be represented separately.

## 4. Security invariants that must be coordinated

Before choosing a queuing mechanism or orchestration style, it is necessary to identify what must always hold true:

1. The executed action is bound to the correct tenant, account, request, and content version.
2. Evidence, risk, and approval satisfy the conditions of the authorization decision.
3. A single-use grant does not produce multiple credential changes outside the permitted scope.
4. A stale command must not remain valid simply because a consumer processed it slowly.
5. Credential changes have durable results that can be looked up when responses are lost.
6. Session policy is applied as required before the system announces the corresponding completion level.
7. Revocation, cancellation, or version changes are not overwritten by an old event.

Invariants may have different consistency requirements. A dashboard updating a few seconds late may be acceptable by design. Conversely, using a stale replica to accept a revoked token may violate security objectives.

Do not solve both kinds with a blanket "eventual consistency for everything" choice. Clearly specify where something is only for observation and where it is permitted to make authorization decisions.

## 5. Transaction boundaries and authoritative decision points

Within the same database, changes can be coordinated using a transaction. Across independent services, a local transaction does not automatically cover the entire workflow.

Suppose the recovery service marks a grant as used and then calls the identity service. If the call fails, the grant may be consumed without changing the credential. If done in reverse, the credential may be changed while the grant is still viewed as unused. A clear execution contract is needed to handle both scenarios.

### Colocate sensitive decision logic when appropriate

One way to reduce complexity is for the credential-owning service to also own the single-use execution record associated with that change. It can verify the granted authority, record the operation, consume the execution grant, and change the credential within the same appropriate atomic scope.

This does not mean moving all evidence logic into the identity service. There can be a previously established authorization decision with clear scope, version, expiration, and basis reference.

### Distinguish pre-authorization from validation at the final operation

One of the appropriate semantics must be clearly chosen:

- A prior decision issues a constrained execution grant with its own lifecycle; the final operation checks this grant and the specified current conditions.
- Approval must still be accepted as valid at the final operation; the execution mechanism must check and coordinate that condition at the corresponding decision point.

Reading the approval service and then changing the credential in another service does not make the two steps atomic. A decision may be revoked between the two steps. If policy requires revocation to take effect immediately at the point of execution, a serialization, coordination, or version-binding mechanism strong enough for that requirement is needed.

Do not claim a race condition is solved simply because a message is signed or contains `approved = true`. A signature protects the issued content; it does not automatically update subsequent revocation state.

## 6. Data model for a cross-service operation

An operation may contain:

```text
operationId
tenantId
accountId
recoveryRequestId
requestVersion
action
actionPayloadDigest
authorizationReference
authorizationVersion
createdAt
executionDeadline
workflowState
credentialOperationReference
sessionActionReference
lastObservedResults
```

Identifiers that must be distinguished:

| Field | Purpose |
|---|---|
| `recoveryRequestId` | Identifies a business request |
| `requestVersion` | Binds the content and basis of the request |
| `operationId` | Identifies a specific execution action |
| `eventId` | Identifies an emitted event |
| `aggregateSequence` | Represents ordering within a state domain that has a clear ordering source |
| `securityEpoch` | Supports invalidating grants or sessions per security design |

Do not use timestamps for all of these purposes. Two events can occur at the same displayed time, while the same event can be redelivered multiple times.

`operationId` and the idempotency key must be bound to the tenant, caller, and action content. The same key with a different account or different payload must be handled as a conflict, not by returning the success result of an unrelated operation.

## 7. Commands request actions; events describe facts

A command such as `ExecuteMfaRecovery` requests the authoritative service to perform an action. The receiving service must still check the authorization contract and current conditions.

An event such as `MfaRecoveryCommitted` describes that the credential-owning service has successfully recorded the change. Consumers use this event to update projections or perform the next step; dispatching a command must not be treated as equivalent to a completion event.

Illustrative envelope example:

```json
{
  "schemaVersion": 1,
  "eventId": "event-demo-501",
  "eventType": "MFA_RECOVERY_COMMITTED",
  "producer": "identity-service",
  "tenantId": "tenant-demo-12",
  "accountId": "account-demo-742",
  "recoveryRequestId": "recovery-demo-33",
  "requestVersion": 4,
  "operationId": "operation-demo-19",
  "aggregateId": "account-demo-742",
  "aggregateSequence": 18,
  "securityEpoch": 7,
  "occurredAt": "2026-11-24T06:10:00Z"
}
```

These values are dummy data. The envelope does not contain OTPs, raw recovery tokens, passwords, or MFA secrets.

Consumers need to verify the authoritative producer for the event type. A message with `producer = identity-service` in the payload does not by itself prove it actually came from that service; publishing permissions and delivery channels must be appropriately controlled.

## 8. Outbox and duplicate delivery handling

A common gap occurs when a service commits a credential change and stops before sending the event. The source data has changed, but other services do not know.

The outbox pattern can write within the same transaction:

```text
Credential change
    + store operation result
    + update security version if applicable
    + insert outbox event
    → commit
```

A relay then sends the event from the outbox. If it encounters an error or loses an acknowledgment, it may resend. Therefore, consumers need to handle duplicate delivery.

For a consumer updating a local database, the processed event record and business change can be written in the same transaction. If the same `eventId` is received again, the consumer returns the appropriate outcome without executing again.

An outbox does not by itself guarantee every side effect occurs exactly once. Sending emails, calling external providers, or writing to another system still requires a separate contract for retries, idempotency, and unknown states.

Do not mark an event as processed before a side effect completes and treat that as sufficient. If marked beforehand, the side effect may be lost if the application stops; if executed first and marked afterward, it may repeat on retry. Design according to the target system's capabilities and explicitly accept remaining limitations.

## 9. Out-of-order events and stale projections

Suppose a consumer receives `ApprovalRevoked` before `ApprovalGranted` due to different delivery delays. If it simply overwrites state with the last received message, the approval could be treated as valid again.

Version or sequence within the same aggregate can be used to detect old events. However, handling must match semantics:

- Old events in the same state domain may not be allowed to overwrite newer state.
- If all events are required to build a projection, gaps must be detected and resynchronized or awaited.
- Do not compare sequences from two independent services as if they share a single counter.
- Do not ignore a revocation event merely because its timestamp is older than a timestamp from an event in another domain.

A projection should indicate the source version or update level it has observed. If a sensitive operation requires a fresher state than that level, query the source or go through an authoritative mechanism instead of guessing.

A UI still showing "pending" after the source operation has completed is an experience and observability issue. Accepting a revoked grant because a projection has not updated is an authorization issue. The two issues may require different handling mechanisms.

## 10. Timeouts, retries, and unknown outcomes

A timeout means the caller does not yet know the outcome within the wait window; it does not mean the receiver did nothing.

A good contract for sensitive commands usually allows lookup:

```text
GET operation status by:
    tenantId
    accountId
    operationId
```

Lookup must still be authorized. Knowing an operation ID does not automatically grant permission to view another account's data.

When a response is lost:

1. Keep an unknown or reconciling state on the coordinator side.
2. Query the service owning the operation using the original identifier.
3. If already committed, record that result; do not issue an additional new action.
4. If there is no result yet, retry with the same content and same idempotency mechanism per contract.
5. If there is a conflict or the state cannot be determined, restrict subsequent steps and escalate to appropriate handling.

Do not mark the entire request as failed and automatically reopen the token simply because the MFA change call timed out. If the credential has already changed, reopening the grant could cause an unintended additional execution.

Retries need operational limits and observability. Exhausting automatic retries must not be interpreted as proof that the source state definitely did not change.

## 11. Deadlines and revocation in asynchronous flows

A job created before a deadline does not automatically reserve execution authority. The authoritative service must check the deadline at the decision point according to defined semantics.

Do not use a client timestamp or the time a message was enqueued as the current time. Services need a time strategy consistent enough for security requirements and must understand how clock skew can affect expiration boundaries.

Separate the limits:

| Limit | What is bounded |
|---|---|
| Request deadline | Processing lifecycle of the recovery case |
| Evidence freshness | Ability to use verification results for a decision |
| Approval expiration | Ability to use an approver's decision |
| Execution grant expiration | Ability to perform a specific action |
| Retry or lease expiration | Worker operational mechanism |

An active lease does not extend execution authority. An expired lease also does not prove the old worker has stopped. If multiple workers exist, mechanisms such as version checks or fencing at the write path are needed so commands from an old worker are no longer accepted outside the contract.

When request cancellation competes with an execution command, the system must determine which decision point wins via the serialization mechanism of the authoritative domain. A cancellation event sent later cannot make an already-committed change never have happened. If the granted result needs to be invalidated, that is a subsequent security action that must be executed and recorded separately.

## 12. Sessions, caches, and completion conditions

After changing a password or re-enrolling MFA, policy may require revoking a set of sessions, incrementing the security version, or restricting access until the user re-authenticates.

It cannot be asserted that these requirements have been met merely because the identity service emitted an event. The enforcement mechanism and confirmation basis must be defined. A broker ACK only proves the corresponding transport step, not that every access point has rejected old sessions.

Designs can vary:

- Access points check the authoritative security version for actions requiring immediate protection.
- The session service updates revocation state and acknowledges the operation before the coordinator opens the next step.
- A bounded-lifetime cache mechanism and revalidation rules explicitly accepted based on risk level.

If the requirement is to block old sessions immediately while a component still accepts an unsuitably unbounded stale cache, the design does not meet that requirement. Do not use the "eventual consistency" label to hide a remaining access window.

`COMPLETED` should be defined by invariants—for example, credential changed within scope, grant consumed once, and required session policy applied. Notifications may remain in a pending delivery state if policy permits, but that state must be displayed separately.

## 13. Compensation and forward recovery

Recovery steps do not always have a safe inverse operation. After changing a password, restoring the old password could reopen access for an attacker. After revoking sessions, reactivating old sessions just to restore prior state can also be harmful.

Therefore, when a later step fails, the system often needs to move toward a new safe state rather than rewinding every step:

```text
Credential changed
    + session handling unconfirmed
    → hold security-completing state
    → continue session handling using identified operation
    → apply necessary access restrictions
    → announce completion when conditions are met
```

If evidence is determined to be invalid after an action has committed, treat it as a new security event: revoke the related grants or factors per policy, restrict access, and require re-verification when necessary. Do not edit historical records to pretend the action never happened.

A saga or coordinator can track steps and compensating actions. It does not automatically make every effect reversible, nor does it replace authorization at the executing service.

## 14. State reconciliation and system observability

Beyond the event flow, the system needs a mechanism to detect stuck states or drift between services. A reconciliation task can locate operations with unknown outcomes for too long, query authoritative sources, and update projections per contract.

Examples to watch for:

- Coordinator records "executing" while the identity service already has a committed result.
- Outbox backlog prevents the session service from receiving the handling request.
- A projection is missing a sequence or holding an old version.
- An execution grant is consumed but lacks a link to an operation requiring investigation.
- A notification is queued for a grant that has expired or been revoked.

Reconciliation must not fabricate a new approval or bypass evidence just to make tables match. It must use recorded facts and each domain's contract.

Logs must link requests, operations, commands, and events while preserving tenant, account, and source producer. Do not log raw tokens or authentication secrets. Metrics on latency, retries, unknown states, and reconciliation errors help identify where action is needed, but do not replace business evidence.

If a safe conclusion cannot be drawn from available data, keep an explicit state for continued coordination. Do not transition to `COMPLETED` just to clear an operational alert.

## 15. Design scenarios to clarify

The following scenarios illustrate desired behavior, not reports of executed system tests:

| Scenario | Appropriate behavior |
|---|---|
| Credential committed but response lost | Look up the same operation and avoid a second change |
| Event delivered twice | Consumer processes by identifier without repeating business side effects outside contract |
| Revocation event arrives before grant event | Do not allow the old event to make the grant valid again |
| Projection still shows a valid approval | Do not use it as an authorization source if it does not meet freshness and contract |
| Job runs after execution grant expiration | Check at the decision point and reject the expired grant |
| Old worker continues after losing lease | Mechanism at the write path blocks the no-longer-valid command |
| Cancellation competes with execution | Have a clear decision point; do not assume cancellation reversed a commit |
| MFA change succeeded but session handling pending | Hold appropriate state and continue completing security conditions |
| Email fails after credential change | Retry notification without restoring old credential or reopening token |
| Unable to determine outcome at source service | Keep unknown state and restrict next steps per policy |
| Same idempotency key with different payload | Reject conflict; do not mistakenly return another operation's result |

The core mistakes are letting multiple services co-own a decision, treating timeouts as certain failures, treating command dispatch as execution, and using slowly replicated state to authorize sensitive grants.

Recovery state across services should be organized around authoritative sources, security invariants, and queryable execution results. Events, retries, and projections help coordinate the system, but authority to reset passwords, MFA, or passkeys should only be used within scope, under valid conditions, and at a clearly designed decision point.

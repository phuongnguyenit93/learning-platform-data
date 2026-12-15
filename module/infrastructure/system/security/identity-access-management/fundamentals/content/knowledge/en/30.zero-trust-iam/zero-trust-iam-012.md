# Continuous access evaluation

## 1. Login-time decisions do not remain valid forever

A user logs in legitimately at the start of the day, receives tokens, and opens an application. Later, the account is locked, a role is revoked, or the device is found to no longer meet access conditions. If the application only checks evidence issued at login, access can continue even though the permitting conditions have changed.

**Continuous access evaluation** is a design approach so ongoing access is re-evaluated upon relevant requests or changes. Decisions are updated based on identity, permissions, session, resource, and context states in effect per policy.

In this article, the term is used in its general IAM architectural sense, not to describe any single vendor's feature. Integration patterns, event types, revocation capabilities, and reaction times depend on each system.

"Continuous" does not mean everyone must enter a password before every API call, nor does it mean every system always receives changes instantaneously. What is needed is re-evaluation mechanisms, clear validity bounds, and verifiable enforcement.

## 2. What can change an access decision?

An allow decision usually rests on multiple conditions. Each condition can change after a session or token has been issued.

| State group | Example change | Question to re-evaluate |
| --- | --- | --- |
| Identity | Account disabled, partner relationship ended | Is the principal still permitted to operate? |
| Permissions | Removed from group, role changed, temporary grant ended | Is the principal still permitted to perform this action? |
| Session | Session hijacking detected, session revoked by administrator | Is session evidence still accepted? |
| Device | Device no longer meets management conditions | Do environment conditions still hold? |
| Network and risk | Connection path changed, indicators warranting investigation | Does current policy require restriction or extra verification? |
| Resource | Data sensitivity changed, resource locked | Do old permissions still suit resource state? |
| Policy | Access conditions or authorization rules updated | Does the prior decision remain valid under the new policy? |

Not every change requires locking the entire account. Removing approval rights may remove only approval capability while read permissions remain. A confirmed session-hijacking incident may require revoking that session and investigating a broader scope.

Responses should match the meaning of the change rather than applying the same action to every signal.

## 3. Distinguishing re-authentication, re-evaluation, and revocation

These concepts are related yet not synonymous:

| Mechanism | Purpose | What it does not guarantee on its own |
| --- | --- | --- |
| Re-authentication | Require proving identity again | User gains extra business permissions |
| Step-up authentication | Satisfy higher assurance level for a specific condition | Revoked roles get restored |
| Authorization re-evaluation | Check current permissions and conditions for an action | Session must always be terminated |
| Revoking a permission | Remove a permission or grant relationship | All replicas, tokens, and caches receive change instantly |
| Revoking a session | Stop accepting the session per system management mechanism | Every token issued from the session becomes invalid across all resources |
| Denying token renewal | Prevent obtaining new tokens via that renewal path | Existing tokens immediately stop working |

For example, an employee who lost the `payment-approver` role cannot regain approval rights by completing extra MFA. What must be evaluated is whether the business permission still exists, not merely authentication certainty.

Similarly, a user logging out of one application has not necessarily ended their session at the identity provider and all other SSO applications. The scope of each operation must be clearly understood in session architecture.

## 4. What components make up a re-evaluation architecture?

High-level flow:

```text
State sources and events
    account / permissions / session / device / resource
                         |
                         v
Verify, normalize, and update authoritative state
                         |
                         v
Policy evaluation component
                         |
                         v
Enforcement points at API, application, or connection
                         |
                         v
Allow / restrict / request extra verification / deny
                         |
                         v
Decision logs, outcomes, and enforcement latency
```

**State sources** supply data such as active account, membership, revoked sessions, or non-compliant devices. Each attribute needs a clearly accountable source.

**Policy evaluation component** combines data with principal, action, and resource to render a decision. It may reside inside the same application or as a separate service.

**Enforcement point** is where operations are actually blocked or allowed to proceed. If a state source updated yet the API does not use the new information, the change has no protective effect at that API.

**Transport and synchronization layer** helps parties receive changes: events, direct queries, periodic checks, or hybrid mechanisms. Failures, delays, duplicates, and desynchronization must all be handled.

A design connecting the identity provider only to a gateway may leave direct service access paths, background jobs, or already-open connections uncovered. All points requiring enforcement within resource scope must be identified.

## 5. Ways to detect changes

### 5.1. Checking state during request processing

An API can look up current state or a controlled replica before permitting an action. This keeps decisions using fresher data than token claims, while introducing response-time and availability dependencies.

Every request does not necessarily have to query all sources from scratch. Aggregated state or caches can be used if freshness and invalidation mechanisms meet resource requirements.

### 5.2. Receiving change events

The authorization source emits an event when membership is removed; the session management source emits an event when a session is revoked. Consumers update state and invalidate related decisions.

Events enable reaction without waiting for long polling intervals. However, being able to emit events does not guarantee every consumer applied them successfully.

### 5.3. Periodic checks and reconciliation

A periodic task can detect drifted replicas or recover state after outages. Latency depends on cadence and processing duration, so do not describe this mechanism as instant revocation.

### 5.4. Combining multiple mechanisms

A practical design may ingest events for fast updates, reconcile periodically to fix drift, and check directly before sensitive actions. Combinations must have clear semantics; never let a weaker check silently override a known revocation.

## 6. Example: revoking approval permission in an active session

Suppose Minh holds a valid session and the `payment-approver` role in unit A. After changing roles, Minh's approval permission is revoked.

Desired sequence:

1. The authorization store records the revocation and creates a new state version for that permission relationship.
2. Evaluation points receive the change via the designed sync mechanism.
3. Caches tied to Minh's approval permissions in unit A are updated or invalidated.
4. When Minh sends the next approval request, the API uses sufficiently fresh permission state.
5. The API denies approval, even though the login session or access token remains unexpired.
6. Other actions continue only if Minh still meets the corresponding permissions and conditions.

Pseudocode illustrating a check at the API:

```text
approvePayment(request):
    principal = authentication.requireValidApiPrincipal(request)
    payment = payments.loadWithinAuthorizedScope(request.paymentId)

    state = accessState.read(
        subject = principal.id,
        session = principal.sessionReference,
        scope = payment.organization
    )

    require state.isFreshEnoughFor("payment.approve")
    require state.subjectActive
    require not state.sessionRevoked
    require state.hasActivePermission("payment.approve")
    require payment.createdBy != principal.id
    require currentContextMeetsPolicy(principal, payment)

    payments.approveWithRequiredConcurrencyControls(payment)
    audit.recordOutcome(principal, payment)
```

This is pseudocode about check responsibilities, not a complete implementation. Scope loading, state checking, and concurrency control functions must have concrete enforcement mechanisms in the real system. Attributes received from requests do not automatically become trustworthy permission state.

If state indicates permission was revoked, do not fall back to a stale allowing replica to complete the request. If sufficiently fresh state cannot be read, apply the missing-data policy defined for that action.

## 7. Handling tokens and sessions realistically

### 7.1. Unexpired tokens do not mean current permissions are intact

A token may contain roles or scopes from issuance time. If the application checks only signature and expiration, permission changes at the source system may not be reflected yet.

Self-contained tokens and current-state checks solve different problems. Signatures verify evidence under a trust model; fresh state tells whether conditions or permissions have changed.

Design options can include appropriately timed tokens, state lookups, revocation lists, permission versions, or event-driven reaction mechanisms. Not every platform supports every option, and each carries its own operational cost.

### 7.2. Token renewal and usage are two distinct paths

Denying a refresh token can stop new access tokens from being issued for that session. Yet an access token currently accepted by a resource server can still be used until expiration or until the resource server receives and enforces revocation info.

Therefore, meeting fast-block requirements means checking the usage path at the resource, not only the token-issuance path.

### 7.3. Do not conflate all session identifiers

An identity provider login session, an application local session, an access token, and a long-lived connection can have different identifiers and lifecycles. Accurate revocation requires knowing how they link together.

Revocation scope must also be clear: one session, all sessions of a principal, one permission, one device, or one workload. Do not use email or display name as the sole basis to infer every entity requiring handling.

## 8. Events must be trustworthy, versioned, and fault-tolerant

An illustrative event:

```json
{
  "eventId": "event-4007",
  "source": "authorization-store",
  "type": "permission-assignment.revoked",
  "subjectId": "principal-1042",
  "scopeId": "organization-A",
  "assignmentId": "assignment-208",
  "assignmentVersion": 18,
  "occurredAt": "2030-01-01T09:00:00Z"
}
```

Field names and timestamps above only illustrate data structure. This is not a schema for any specific protocol.

Key design requirements:

- **Source verification:** consumers accept events only from permitted sources, via appropriate authentication and integrity protection.
- **Accurate target identification:** identity source, tenant, or scope must be interpreted alongside principal ID and permission relationship.
- **Idempotency:** receiving the same event again must not produce corrupt state or unintended duplicate side effects.
- **Out-of-order handling:** an older event must not overwrite newer state for the same object. Versions need clear comparison rules within that object's scope.
- **Outage recovery:** provide retries, backlog monitoring, and reconciliation with authoritative sources.
- **Effectiveness tracking:** distinguish sent, received, state updated, and active at enforcement points.

Do not compare one permission relationship's counter against a device version or another session's version. If sources lack a shared ordering, design reconciliation or source re-querying; timestamps alone can suffer from clock skew and latency.

Events should not carry secret tokens as lookup keys. Use identifiers or references suited to the system model while protecting read and publish permissions for events.

## 9. Long-lived connections, background jobs, and in-flight requests

An API checking permissions before every request has relatively clear re-evaluation points. For data download streams, persistent connections, or long-running jobs, this boundary needs extra design.

### 9.1. Long-lived connections

A connection opened while permissions were valid should not automatically keep streaming sensitive data indefinitely after revocation. Systems can re-check at appropriate milestones, receive termination signals, or bound connection session lifetimes.

The mechanism must operate where the connection is held. Simply updating an authorization store without a path affecting the open connection is insufficient to stop data transfer.

### 9.2. Background tasks

A job must know the executing workload identity, requesting principal if any, resource scope, and applicable policy. Determine whether permissions are checked at enqueue time, runtime, or across specific processing stages.

When the requester's permissions are revoked before the job runs, the system must have explicit rules. Never assume an allow decision at enqueue time remains valid forever.

### 9.3. Already-started requests

Re-evaluation cannot automatically undo side effects that already occurred. Downloaded data cannot be clawed back merely by locking a session; committed changes also need business workflows if compensation is required.

For sensitive actions, define permission acceptance timing, conditions that must hold at write time, and how concurrent changes are handled. Some systems can re-check near execution; others need transactional, versioning, or cooperative cancellation mechanisms. Never promise revocation safely halts all in-flight tasks without that design.

## 10. Designing latency bounds and missing-data states

To evaluate effectiveness, define concrete measurement milestones. Example:

```text
t0: authoritative permission source finishes recording revocation
t1: event is emitted or change is observed
t2: consumer updates state and related caches
t3: enforcement point begins denying access within revoked scope

Effective latency at enforcement point = t3 - t0
```

Measuring from when an administrator clicks a button before the source commits, or stopping when a queue accepts the event, does not fully reflect how long access actually remains accepted.

Latency requirements must tie to resources and access paths. Different targets can be set for privilege changes, ordinary reads, and batch processing. Targets must not be treated as guaranteed until both failures and relevant enforcement paths are verified.

When data is too stale or sources are unavailable, apply defined policy. For operations requiring sufficiently fresh state, failing to verify conditions must result in appropriate handling such as denying or deferring. Any pre-approved degraded scope needs bounds, duration, and monitoring; never silently turn all requests into allow.

Do not treat "no revocation event received yet" as proof permissions definitely have not been revoked. To rely on known state for a time window, explicitly define the validity window and accepted risk level.

## 11. Logs and verification scenarios

Logs should connect changes to actual decisions: change source, affected entities, state version, application time, enforcing API or connection, and outcome.

Logging full sensitive request payloads or tokens is unnecessary for traceability. Correlation IDs, reason codes, and policy versions can support investigation within appropriate data scopes.

| Scenario | What to verify |
| --- | --- |
| Role revoked while access token remains unexpired | Corresponding action blocked per designed mechanism and latency |
| User completes extra MFA after losing permission | Permission is not automatically restored |
| Token renewal denied yet old token still sent | Old token usage path controlled per revocation requirements |
| Event arrives twice | State and side effects remain accurate |
| Old event arrives after new event | State does not revert to older version |
| A consumer experiences an outage | Can recover, reconcile, and observe update lag |
| Cache holds old allow decision | Invalidation or expiration meets requirements |
| API has entry path bypassing gateway | Permissions still enforced on all supported paths |
| Long-lived connection streaming data when session revoked | Handling at connection-holding point matches design |
| Job runs after requester loses permission | Permissions evaluated per job lifecycle policy |
| Principals share the same name across two tenants | Only the exact target entity and scope are affected |
| State source does not respond | Missing-data policy applied; un-designed access not granted |

Continuous access evaluation delivers value when a relevant change actually changes how resources accept access. Achieving that requires linking identity, permission, session, and context lifecycles with synchronization mechanisms, caches, and verifiable enforcement points.

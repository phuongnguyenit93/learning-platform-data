# Factor service responsibility

## 1. Where does the factor service sit in the recovery process?

When a user loses a phone containing MFA, a passkey, or their last authentication device, the system must decide whether to permit recovery and then execute the change on the right authentication factor. Those two tasks are related, but they do not share the same responsibility.

The **Factor service** is the component with authority over the authentication factors assigned to it by the architecture: enrollment data, lifecycle state, binding to a subject, factor-based verification, and security state transitions across the lifecycle.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the factor service ensures that an authorized change affects only the right factor, the right account, the right scope, and the right version. It does not conclude that someone contacting support is the account owner simply because the request says "please remove MFA."

Depending on the architecture, passwords may belong to a separate credential service, while the factor service manages MFA and passkeys. This lesson uses that split for illustration; what matters is that each type of data has a single authoritative writer, not that every product uses the same microservice names.

Separating responsibilities does not necessarily require deploying multiple processes. Inside a well-modularized monolith, the same ownership boundaries and invariants must still be preserved.

## 2. What the factor service owns

Core responsibilities may include:

| Responsibility | Details |
|---|---|
| Factor registry | Knows which factors are bound to which subject and authentication scope |
| Lifecycle | Creates pending enrollments, verifies, activates, suspends, or revokes per contract |
| Factor usage verification | Checks cryptographic proofs or valid codes for the assigned purpose |
| Replacement execution | Replaces an old factor with a new one under valid recovery authorization |
| Concurrency control | Prevents stale requests, duplicate requests, or conflicting replacements |
| Protection of authentication material | Stores or references secrets, keys, and metadata according to factor type |
| Audit and events | Records facts about enrollments, revocations, and completed changes |

The factor service must distinguish **authorization to make a change** from **proof that the new factor works**. An attacker can easily create a valid passkey on their own device. Completing a new passkey registration ceremony does not prove they are authorized to replace the victim's passkey.

Similarly, a valid recovery decision does not automatically guarantee the new factor has been properly enrolled. The system must still complete verification checks on the new method before activation.

## 3. What it should not decide on its own

An illustrative division of responsibilities:

| Component | Primary authority over | Should not infer on its own |
|---|---|---|
| Recovery orchestration | Case, progress, and step coordination | Must not directly write secrets or factor state |
| Identity proofing or risk service | Scoped verification results, signals, and assessments | Must not activate a factor on its own |
| Approval or authorization domain | Scoped change decisions and permissions | Must not treat every approved status as allowing every change |
| Factor service | Factors and executing changes within its domain | Must not verify identity from a support story |
| Session service | Sessions, refresh tokens, and corresponding revocation mechanisms | Must not infer every factor request requires logging out the whole account |
| Notification service | Delivering notifications over permitted routes | Must not use email delivery status as a recovery decision |

The factor service should not manage entire support tickets, inspect every identity document, select approvers, or alter tenant policies. It may need references to decisions and policies to verify execution authority, without copying entire sensitive profiles.

Conversely, "another service already approved it" must never mean the factor service drops all checks. The enforcement point must still validate caller authorization, purpose, scope, validity, revocation state, and mandatory local preconditions.

## 4. Binding factors to subject and scope

A factor has more than an identifier and a type. It must be bound to a specific identity domain:

```text
factor_reference
subject_reference
identity_scope_reference
factor_type
lifecycle_state
factor_version
enrollment_reference
created_at / activated_at / revoked_at
method_specific_metadata
```

`identity_scope_reference` may represent a tenant-local account or a global principal, depending on the product. Do not take the tenant selected in the UI as proof that a factor belongs to that tenant.

For example, a principal uses a shared passkey to access multiple organizations. An administrator of organization A having permission to recover A's membership does not implicitly hold permission to replace that global passkey. The factor service must enforce the exact scope of the factor and change permission.

A factor ID should remain stable across an enrollment's lifecycle. During replacement, a new enrollment with its own identifier is typically needed rather than overwriting the secret inside the old factor and erasing history. Old data is retained or destroyed per policy, rather than presented as if it were still the same unchanged version.

In multi-tenant data, queries, joins, and caches must all preserve scope. A `factorId` existing in the system does not prove the caller is allowed to act on it.

## 5. Lifecycle: pending enrollment vs. active factor

A simplified model might look like:

```text
PENDING_ENROLLMENT
        |
        v
VERIFIED_PENDING_ACTIVATION
        |
        v
      ACTIVE ------> REVOKED
        |
        v
      SUSPENDED
```

These states are illustrative. Every state transition requires a clear contract; in particular, restoring from `SUSPENDED` may require different conditions than creating a new enrollment.

A candidate that has passed enrollment checks may still not be usable for sign-in because the replacement permission has not yet been executed. Never let a secret generated in a recovery flow become an active factor merely because the user scanned a QR code or submitted a valid code.

A revoked factor must not reactivate automatically when a user opens an old page, retries a request, or receives a delayed event. Re-enrolling requires going through a valid workflow with a new state.

If the product requires maintaining at least one strong authentication method after a change, that invariant must be checked at the appropriate enforcement domain. Do not revoke the last method first and hope the step to activate the new method will succeed.

## 6. Factor-type-specific data

### TOTP and backup codes

For TOTP, the service may need a shared secret for verification. The secret must be encrypted or protected via an appropriate key management mechanism; never write it to audits, public events, or request logs.

Single-use backup codes need verifiable values and consumption state as designed. If only verifying codes presented by the user is required, avoid storing unnecessarily readable plaintext. Successfully using a code must be recorded consistently so two concurrent requests cannot both consume it.

Time windows, attempt limits, and replay protection must belong to the verifier's contract. Do not let each calling service choose a different wide window.

### Passkeys or public-key authenticators

The factor service typically manages the public key alongside the credential identifier and metadata required to verify ceremonies. The private key belongs to the authenticator per the method model, not data the backend asks the user to submit for recovery.

Checks such as challenge, relying party context, origin, and user verification requirements must follow the protocol contract and product policy. Do not simply store a client-provided public key and treat it as a valid enrollment.

Metadata such as counters or sync state must be interpreted according to authenticator type and protocol. Do not apply a rigid assumption that every non-incrementing counter is definitely an attack, nor ignore all anomalous signals.

### Externally managed devices or factors

If a factor is actually owned by an external IdP or another service, distinguish the binding registry from permission to modify the underlying factor. An application's factor service must not pretend to have removed MFA at the IdP just because it deleted a local link row.

## 7. Factor replacement contract in recovery

A replacement command must be specific enough to prevent privilege escalation:

```json
{
  "operationRef": "operation_example_462",
  "executionPermitRef": "permit_example_89",
  "caseRef": "case_example_316",
  "decisionRef": "decision_example_72",
  "identityScopeRef": "tenant-account-scope-example",
  "subjectRef": "account_example_48",
  "action": "REPLACE_FACTOR",
  "oldFactorRef": "factor_example_old",
  "candidateEnrollmentRef": "enrollment_example_new",
  "expectedAuthenticationVersion": 19
}
```

References are not self-proving evidence. The calling workload must be authenticated and authorized to send this command type; execution permission must be verified via the mechanism specified by the architecture.

Preconditions at the enforcement point typically include:

1. The permit matches the audience, action, subject, and identity scope.
2. The permit is valid, unrevoked, unconsumed, or already bound to this exact retry.
3. The decision binds to the exact permitted content, not merely an `approved=true` flag.
4. The old factor belongs to the subject and is in a replaceable state.
5. The new candidate belongs to the right enrollment session and has passed required checks.
6. Related state versions still match the authorization preconditions.
7. The new factor type and transition are permitted by policy.
8. No other request has already executed a conflicting change.

A command proposing to replace one factor does not grant permission to delete all factors, change email, and reset the password. A shared account support service should not expose a "remove all authentication" endpoint that other systems can invoke arbitrarily.

## 8. Which boundary owns atomicity?

This is a frequent mistake in microservice architectures: checking a grant in service A and then updating a factor in service B does not automatically form an atomic transaction.

If A returns "valid," and the permit is then canceled before B executes, a conventional remote check can leave a race window. Conversely, A marking it used before B fails can leave the workflow with the factor unreplaced while the authorization is no longer usable in a straightforward way.

One approach is placing the final execution authorization record inside the factor service's transaction domain. The decision is conveyed through an authoritative contract to create a scoped execution permit; the factor service manages the consumption state of that permit alongside the factor change.

In this approach:

- Consuming the permit, revoking the old factor, activating the candidate, and writing audit or outbox records can all sit in the same local transaction.
- Permit cancellation requests must also be enforced at that same source of state.
- Recovery orchestration must not declare a permit effectively canceled simply because it enqueued a cancel command.
- If the permit was already consumed before the cancel command, the system records the actual outcome and transitions to subsequent handling rather than rewriting history.

Another approach uses an authorization and reservation mechanism with a clear serialization point. It must be clear which party owns the final decision and which state constitutes execution commitment. Do not let two services both act as the source of truth for a `consumed` flag while updating inconsistently.

A signed token also does not automatically guarantee instant revocation or single-use enforcement. Corresponding state or enforcement mechanisms are required; signatures only address part of authority origin and integrity.

## 9. Replacement transaction and security versions

In an approach with a local permit, the transaction flow may be:

```text
BEGIN
  Check or lock the execution permit and authentication aggregate.
  Verify scope, state, expiration, and expected version.
  Verify the candidate alongside the old factor.
  Mark the permit as consumed by the current operation.
  Transition the old factor to REVOKED.
  Transition the candidate to ACTIVE.
  Advance the authentication state version per contract.
  Record operation result, audit, and outbox.
COMMIT
```

If any mandatory step fails, roll back local writes. Never leave the candidate active while the permit remains reusable, or leave the old factor revoked while reporting that no change occurred.

Locking can sit at the account aggregate or use optimistic concurrency depending on the model. The essential condition is that two factor replacements based on the same stale version cannot both win if they conflict.

Factor-level versions protect that specific enrollment. Subject-level authentication versions may be needed to detect changes to the factor set or overall security conditions. The two versions serve different purposes; the right version must be chosen for each invariant.

Do not hold a transaction open while sending emails or waiting for the session service to respond. External effects need explicit coordination mechanisms and clear result states.

## 10. Illustrating state transitions in Java

The example below only constructs the replacement state for two enrollments. It assumes the outer layer has already verified execution permissions and policy. It does not itself consume permits, persist data, or guarantee concurrency safety.

```java
import java.util.Objects;
import java.util.UUID;

public final class FactorReplacementTransition {
    public enum Kind { TOTP, PASSKEY }
    public enum State { VERIFIED_PENDING_ACTIVATION, ACTIVE, REVOKED }

    public record Factor(
        UUID id,
        UUID subjectId,
        String identityScopeRef,
        Kind kind,
        State state,
        long version
    ) {
        public Factor {
            Objects.requireNonNull(id);
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(identityScopeRef);
            Objects.requireNonNull(kind);
            Objects.requireNonNull(state);
            if (identityScopeRef.isBlank() || version < 1) {
                throw new IllegalArgumentException("Invalid factor metadata");
            }
        }
    }

    public record Result(Factor revokedOldFactor, Factor activeNewFactor) {}

    public Result apply(Factor oldFactor, Factor candidate,
                        long expectedOldVersion, long expectedCandidateVersion) {
        Objects.requireNonNull(oldFactor);
        Objects.requireNonNull(candidate);

        if (oldFactor.id().equals(candidate.id())
                || !oldFactor.subjectId().equals(candidate.subjectId())
                || !oldFactor.identityScopeRef()
                    .equals(candidate.identityScopeRef())) {
            throw new IllegalArgumentException("Factor binding mismatch");
        }
        if (oldFactor.version() != expectedOldVersion
                || candidate.version() != expectedCandidateVersion) {
            throw new IllegalStateException("Factor version changed");
        }
        if (oldFactor.state() != State.ACTIVE
                || candidate.state() != State.VERIFIED_PENDING_ACTIVATION) {
            throw new IllegalStateException("Invalid replacement state");
        }

        Factor revoked = new Factor(
            oldFactor.id(), oldFactor.subjectId(), oldFactor.identityScopeRef(),
            oldFactor.kind(), State.REVOKED,
            Math.addExact(oldFactor.version(), 1)
        );
        Factor activated = new Factor(
            candidate.id(), candidate.subjectId(), candidate.identityScopeRef(),
            candidate.kind(), State.ACTIVE,
            Math.addExact(candidate.version(), 1)
        );
        return new Result(revoked, activated);
    }
}
```

`identityScopeRef` is a canonical reference resolved by the backend, not a client-asserted tenant string. A successfully instantiated record does not prove the metadata came from a trusted source; the read and authorization layers must ensure that.

The example allows two different kinds in the state transition, but whether switching from TOTP to passkey or vice versa is permitted remains governed by execution authorization and policy. Do not take the function returning a result as proof that every kind transition is allowed.

The result must be persisted alongside version preconditions and required changes within an appropriate transaction. Checking versions in memory and then writing unconditionally will not prevent another request from modifying data between the two steps.

## 11. Idempotency and indeterminate outcomes

The network may time out after the factor service has already committed. Recovery orchestration must distinguish "no response received" from "no change occurred."

A stable operation reference and persisted result record at the factor service help handle:

| Scenario | Desired outcome |
|---|---|
| Same operation, same payload and scope | Return the recorded result, do not replace again |
| Same operation but different candidate or subject | Report conflict, do not interpret as a new operation |
| Permit already consumed by another operation | Do not execute further |
| Timeout with unknown outcome | Query or retry the same operation per contract |
| New request based on stale version | Detect conflict, do not overwrite newer state |

Idempotency keys must have appropriate namespaces and permission scoping. A caller-chosen key must not be usable to read results belonging to another tenant or subject.

Do not compensate for failures by reactivating the old factor. That factor may have been lost, compromised, or revoked due to risk. If replacement succeeded but a later step failed, advance the workflow or initiate a new security process rather than pretending everything can be safely undone with an update command.

## 12. Coordinating with the session service

Factor replacement and session revocation do not always reside in the same database. The factor service must emit events with exact semantics, while the session domain enforces actions within its authority.

An event may carry:

```json
{
  "eventType": "AUTHENTICATION_FACTOR_REPLACED",
  "eventId": "event_example_537",
  "operationRef": "operation_example_462",
  "subjectRef": "account_example_48",
  "identityScopeRef": "tenant-account-scope-example",
  "oldFactorRef": "factor_example_old",
  "newFactorRef": "factor_example_new",
  "authenticationVersion": 20,
  "decisionRef": "decision_example_72"
}
```

Do not include shared secrets, private keys, tokens, or recovery codes in this event. Having a factor-replaced event does not mean all related sessions have already been revoked.

If policy requires invalidating sessions immediately upon change, a sufficiently strong enforcement gate is needed: for example, session verification points must check the authoritative security marker as designed. Merely publishing an asynchronous event and claiming all old access tokens are instantaneously invalidated is an unfounded guarantee.

States such as `FACTOR_CHANGE_COMMITTED`, `SESSION_ACTION_PENDING`, and `RECOVERY_COMPLETED` may be needed. Report overall completion only when mandatory workflow conditions have been met, not merely when the factor service returns success.

Revocation scope must also be accurate. Replacing a tenant-local factor does not automatically justify logging the principal out of all other organizations; conversely, replacing a global factor may require broader action under platform policy.

## 13. Coordination, events, and data boundaries

A generalized flow with local execution authorization:

```mermaid
sequenceDiagram
    participant R as Recovery orchestration
    participant A as Authoritative decision domain
    participant F as Factor service
    participant S as Session service
    participant N as Notification service
    R->>A: Request decision by case and evidence
    A-->>R: Scoped and versioned decision
    R->>F: Register execution authority via permitted contract
    F-->>R: Execution permit and status
    R->>F: Execute replacement with verified candidate
    F->>F: Consume permit, replace factor, write audit and outbox
    F-->>R: Committed operation result
    F-->>S: Scoped factor-replaced event
    S-->>R: Session action result per contract
    R-->>N: Notify appropriate outcome
```

The diagram illustrates responsibilities, not an assertion that each arrow shares a single transaction. Registering a permit must verify the authoritative decision and current preconditions; do not simply trust a command claiming the case was approved.

An outbox prevents events from being lost between commit and publish. Consumers still need deduplication and version-based ordering. A stale `ACTIVE` event must not resurrect a factor that is already `REVOKED` in a read model.

Other services may maintain projections to display factor counts or recovery status. Projections must not become a new source allowing direct state writes or bypassing checks in the factor service.

## 14. Protecting APIs and authentication material

Internal APIs still require workload authentication and authorization by action, subject, tenant, or identity scope. An encrypted connection only proves part of the channel and caller identity; it does not grant every service permission to replace every factor.

Administrative endpoints must be separated from regular verification endpoints. A notification service does not need permission to read shared secrets; an analytics service does not need permission to activate factors; support staff do not need to view QR codes containing secrets to handle a case.

Data requiring protection includes TOTP secrets, key material, registration tokens, challenges, and metadata that could reveal device details. Each type has its own storage mechanism, retention window, and read permissions. Public keys are not private secrets, yet accompanying metadata may still require restricted access.

Verification paths need attempt limits and multi-dimensional abuse protection. Do not allow an internal workload with verifier access to become an unlimited code-guessing oracle.

Backups or restores of factor data must preserve revocation state and security versions. An old snapshot must not automatically make replaced factors or consumed backup codes valid again.

## 15. Audits, errors, and observability

The factor service should record facts within its domain: candidate verified, factor activated, permit consumed, factor revoked, or operation blocked due to version mismatch.

An audit record may hold:

```text
operation_reference / execution_permit_reference
case_reference / decision_reference
subject_reference / identity_scope_reference
actor_reference / calling_workload_reference
old_factor_reference / new_factor_reference
factor_versions / authentication_version
action / outcome / controlled_reason_code
occurred_at
```

Do not log user-submitted OTP codes, secrets, registration tokens, or content that can reconstruct authorization. Details about factor counts and types should also not be returned to callers not authorized to know the account exists.

Errors must preserve their true nature: unverified candidate, expired authorization, version conflict, unauthorized workload, or unavailable infrastructure. Do not label every failure as "user failed identity verification."

Metrics such as duplicate operations, permits used outside scope, session action lag, and outbox backlog help detect coordination failures. When authoritative authorization state cannot be read, do not fall back to a stale cached flag to allow factor replacement.

## 16. End-to-end scenario and pitfalls to avoid

Minh loses his phone containing TOTP. The recovery domain completes evaluation and approves factor replacement on the right account. Minh registers a candidate passkey through a valid ceremony; policy permits this transition path.

1. The decision domain establishes the action, subject, scope, and execution preconditions.
2. The factor service receives execution authorization through an authenticated contract, rather than reading a UI-submitted flag.
3. The candidate is verified separately and stays in pending activation, not yet usable for sign-in.
4. Inside a local transaction, the factor service checks versions, consumes the permit, revokes the old TOTP, activates the passkey, and records the operation result and outbox event.
5. The response times out. Recovery orchestration retries the same operation and receives the stored result without creating another passkey or consuming another authorization.
6. The session service applies session actions per policy; the workflow does not declare all sessions revoked before corresponding guarantees exist.
7. Result notifications use minimal data without carrying TOTP secrets or passkey material.

Mistakes that commonly break boundaries:

- The recovery service directly writes to factor tables or modifies shared secrets.
- The factor service approves a case on its own because text-based evidence sounds convincing.
- A new candidate is treated as proof of authority over the old account.
- A command can alter the subject, scope, or candidate after approval.
- Remote check-then-update is misrepresented as an atomic single-use operation.
- Retries create new operations instead of returning the committed operation result.
- A factor-replaced event is treated as confirmation that all sessions have been revoked.
- Compensating by automatically reactivating an old factor that may be compromised.
- Internal services granted unrestricted platform-wide factor replacement privileges.

The factor service fulfills its responsibility when it acts as the authoritative source for authentication factor state and strictly enforces change permissions within its scope. Recovery drives progress, specialized domains supply evidence and authorization, and the factor service preserves local invariants along with traceable execution outcomes. Clear boundaries enable account recovery without turning a support operation into unrestricted power to alter every sign-in method.

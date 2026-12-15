# Administrator factor override: controlled authentication factor override

## 1. What kind of decision is an authentication factor override?

During account recovery, a user may still know their password but have lost the phone containing TOTP, lost a security key, or no longer have the device storing a passkey. When all self-service recovery paths are exhausted, support staff sometimes need to intervene. An **administrator factor override** is an intentionally granted exception to change the requirement for a specific authentication factor, in order to place the legitimate account owner into a re-enrollment flow for that factor.

This is a permission that can lead to account takeover if granted to the wrong person. Within the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` service, an override must belong to the same control chain as identity verification, risk assessment, single-use tokens, abuse prevention, and session management. A single “Reset MFA” button cannot replace this control chain.

For example, an account has a password and TOTP; the user loses the TOTP device and has no backup codes left. After completing policy-accepted evidence, an administrator may allow the user to **re-enroll TOTP within a restricted recovery session**. That decision does not mean the user just passed TOTP, nor does it automatically grant access to the entire application.

Three operations that are often conflated must be distinguished:

| Operation | Actual change | What must not be inferred |
| --- | --- | --- |
| Invalidate a lost factor | The old factor is no longer accepted under policy | The requester's identity has been verified |
| Allow replacement factor enrollment | Opens a restricted, time-limited capability | All APIs can skip authentication checks |
| Complete recovery | The new factor has been verified and account state updated | All sensitive permissions are immediately restored |

An override should be a business object with state and history, rather than an unbounded `mfaDisabled=true` flag.

## 2. Precisely identifying the target and scope

Before approval, the system must know **which factor, belonging to which account, in which tenant, for what purpose** is being changed. An account may have multiple factors: two security keys, one TOTP, and a set of recovery codes. Losing one factor does not implicitly permit deleting all remaining factors.

An override request may contain:

```yaml
overrideId: ovr_example_42
tenantId: tenant_example
accountId: account_example
factorId: factor_totp_example
action: REPLACE_FACTOR
allowedCapability: ENROLL_REPLACEMENT_FACTOR
caseId: recovery_case_example
reasonCode: LOST_AUTHENTICATOR
state: REQUESTED
expiresAt: 2030-01-10T10:30:00Z
```

The timestamp in the example only illustrates structure. Actual lifetimes are defined by system policy. IDs must be resolved and validated by the server; do not trust `tenantId` or `accountId` simply because they appear in an admin UI request.

Key invariants:

- An override belongs to exactly one account and one verified tenant scope.
- An override specifies a particular factor or factor set, without defaulting to “all.”
- The granted capability is only sufficient to complete the authorized recovery step.
- An override has an expiration time, can be revoked, and has usage limits.
- An override must not be used to self-escalate administrative privileges or self-approve an operator's own recovery.
- Do not alter history to represent that the old factor was used successfully.

For passkeys, distinguish the server-registered credential from the private key on the authenticator. Administrators can revoke a credential or allow registering a new credential per workflow; they cannot recover a lost private key via a database operation.

## 3. Authorization conditions: evidence must precede intervention authority

Being able to sign in to the admin portal only proves the operator's authority. It does not prove the person requesting recovery is the account owner. The workflow must resolve two independent questions:

1. Is this employee authorized to propose, approve, or execute an override for the target account?
2. Does the recovery case have sufficient evidence and conditions to allow replacing the factor?

A call with a familiar voice, displayed phone number, email sent from an address resembling the user's name, or information found on social media should not by itself be considered strong enough evidence. Operators need to use policy-specified methods while considering the possibility that communication channels have been compromised.

Information groups that may be included in a case consist of still-active factors, identity evidence per policy, links to verified enterprise records, and request risk signals. There is no single fixed combination suitable for every product. Tenant admin accounts, financial accounts, and standard user accounts may require different control levels.

A verification result should clearly record:

- Method and policy applied, along with policy version.
- Verified subject and the account for which the result is valid.
- Completion timestamp and expiration timestamp of the result.
- Conclusion status: eligible, insufficient, or requires further review.
- Reference to evidence stored in an access-controlled location.

Do not place document images, secret answers, or full personal data into override logs. The case should reference a dedicated evidence store and apply an appropriate retention policy.

Risk assessment must be able to **block** a request, rather than merely producing a score that operators ignore. For example, an account that recently changed email and phone number and then requests a factor replacement from a new context may require additional review. The excuse “the user is in a big hurry” is not evidence that reduces risk.

## 4. Separating proposal, approval, and execution

A common model is maker–checker: the requester does not self-approve that request. For sensitive accounts, the system may require additional approvers or separate the executor as well. The count and roles are policy decisions, but those conditions must be enforced by the server.

| Role | Typical permissions | Limits |
| --- | --- | --- |
| Support agent | Open case, collect evidence, propose override | Cannot directly change authentication state |
| Approver | Review case and accept exact scope | Cannot approve requests created by themselves |
| Execution service | Re-check conditions and create bounded recovery permission | Cannot expand approved factors or deadlines |
| Audit team | View decisions and history | Cannot issue or use recovery tokens |

Operational permissions should combine RBAC with resource-based conditions: the role indicates what type of action is allowed; tenant, account group, and sensitivity level determine which accounts can be acted upon. Someone holding the `RECOVERY_APPROVER` role in tenant A does not hold the corresponding authority in tenant B.

Approval and execution actions require sufficiently strong admin authentication, potentially requiring step-up and authentication freshness limits. Checking a login cookie from hours earlier is insufficient for a decision as impactful as changing an authentication factor.

Temporary per-case permissions that expire after the task and are fully logged are usually easier to control than permanent reset permissions for all support agents. Break-glass scenarios need a separate predefined control path, not a `force=true` parameter that skips all gates.

## 5. Lifecycle of an override

An illustrative lifecycle:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REVIEW_REQUIRED
    REVIEW_REQUIRED --> APPROVED: sufficient evidence and approval
    REVIEW_REQUIRED --> DENIED: policy not met
    APPROVED --> ACTIVATED: re-check and issue capability
    ACTIVATED --> COMPLETED: enroll and verify new factor
    REQUESTED --> EXPIRED
    REVIEW_REQUIRED --> EXPIRED
    APPROVED --> EXPIRED
    ACTIVATED --> EXPIRED
    APPROVED --> REVOKED
    ACTIVATED --> REVOKED
```

Each state transition requires clear conditions. `APPROVED` does not mean a token has been issued; `ACTIVATED` does not mean the user has proven control of the new factor; `COMPLETED` is recorded only after all mandatory changes have succeeded.

Approval must bind to the decision content. If `factorId`, target account, capability, evidence, or expiration changes, the system must invalidate the prior approval or force re-evaluation. Case versioning and a digest of approved fields can be used to detect changes.

For example:

```text
approval binds to:
  tenantId + accountId + factorId + action
  caseVersion + evidenceVersion + policyVersion
  requestedCapability + maximumExpiry
```

A digest helps detect content discrepancies; it does not replace approver authentication or system signatures. A valid decision also depends on current state, time, and current permissions of the involved subjects.

At execution time, re-checking is necessary because new events may occur after approval: the case was revoked, the account was locked due to suspected compromise, the approver lost permissions, or the target factor changed. Do not use a stale `allowed=true` result to execute indefinitely.

If a dependency needed to verify conditions is unavailable, the request should wait or be denied in a retryable manner per policy, rather than defaulting to eligible.

## 6. Execution flow from support to new factor enrollment

A complete flow may proceed as follows:

1. An agent opens a recovery case for an account located via an authoritative source.
2. The service evaluates self-service paths and collects evidence per policy.
3. The agent proposes replacing the exact lost factor; the system saves the scope and case version.
4. An independent approver reviews the case, performs step-up if required, and records the decision.
5. Upon activation, the server re-checks permissions, evidence, risk, factor, and expiration under a concurrency control mechanism.
6. The system issues a single-use token or equivalent capability for a restricted recovery session.
7. The user enrolls the new factor and completes verification appropriate for that factor type.
8. The system consumes the recovery capability, revokes the old factor per decision, updates session state, and records completion.
9. Notifications are sent to appropriate channels; post-recovery restrictions remain in effect per policy.

This flow should not create a temporary password for staff to log in on the user's behalf. Staff should also not see the user's new TOTP secret, new recovery codes, or token in the standard admin interface.

If the old factor is suspected compromised, suspending or revoking that factor may need to happen immediately during incident assessment, before replacement enrollment finishes. This is a separate account protection decision that must be clearly recorded, because early revocation can remove another access path for the user. Do not let a failed replacement operation restore a factor that was identified as compromised.

## 7. Restricted capability instead of system-wide authentication bypass

After an override, the requester should only have access to actions serving recovery. A dedicated principal can be modeled:

```json
{
  "principalType": "RECOVERY",
  "accountId": "account_example",
  "tenantId": "tenant_example",
  "overrideId": "ovr_example_42",
  "capabilities": ["factor:replacement:enroll", "recovery:status:read"],
  "expiresAt": "2030-01-10T10:30:00Z"
}
```

The fields above represent permission semantics, not a token the client is allowed to construct itself. The server must authenticate the actual session credential and derive scope from authoritative state.

A recovery principal must not pass a “fully authenticated” check simply because it carries an `accountId`. Every sensitive API must distinguish a recovery session from a normal application session. A factor re-enrollment capability does not include viewing private data, changing email, creating API keys, adding administrators, or executing transactions.

After new enrollment, that factor must be verified. For TOTP, generating a secret is insufficient; an appropriate proof step must be completed showing the user has the corresponding authenticator. For public-key factors, the server must complete registration ceremony verification and the constraints of the protocol in use. Do not mark a factor active simply because the UI reports “QR code scanned.”

Attributes regarding authentication method and freshness must reflect actual events. For example, do not automatically add `amr=otp` to a session just because an administrator approved a TOTP reset. A newly enrolled factor also does not turn weak recovery evidence into a higher-assurance prior authentication.

## 8. Java example: decision gate before activation

The example below isolates policy checking into a pure decision function. It illustrates rejecting when conditions are missing, without executing transactions, issuing tokens, or calling identity services. Input values must be obtained by the server from authoritative sources; do not map booleans directly from client requests.

The example policy requires an approver independent from the proposer, an executor with current permissions, fresh admin authentication, and an approval matching the case version. Sensitive systems may apply stricter conditions.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class OverrideActivationPolicy {
    public record Request(
            String tenantId,
            String accountId,
            String requestedBy,
            long caseVersion,
            Instant expiresAt) {}

    public record Approval(
            String tenantId,
            String accountId,
            String approvedBy,
            long approvedCaseVersion,
            Instant expiresAt,
            boolean currentlyAuthorized,
            boolean approvedScopeMatches) {}

    public record Executor(
            String actorId,
            String tenantId,
            Instant authenticatedAt,
            boolean authorizedForTarget,
            boolean requiredStepUpSatisfied) {}

    public record Evidence(
            boolean validForTarget,
            boolean fresh,
            boolean riskGatePassed,
            boolean factorStillEligible,
            boolean caseStillApproved) {}

    public record Decision(boolean allowed, String reason) {
        static Decision deny(String reason) {
            return new Decision(false, reason);
        }

        static Decision allow() {
            return new Decision(true, "ELIGIBLE_FOR_ATOMIC_ACTIVATION");
        }
    }

    public static Decision evaluate(
            Request request,
            Approval approval,
            Executor executor,
            Evidence evidence,
            Instant now,
            Duration maxAuthAge) {
        Objects.requireNonNull(request);
        Objects.requireNonNull(approval);
        Objects.requireNonNull(executor);
        Objects.requireNonNull(evidence);
        Objects.requireNonNull(now);
        Objects.requireNonNull(maxAuthAge);

        if (maxAuthAge.isZero() || maxAuthAge.isNegative()) {
            return Decision.deny("INVALID_AUTH_POLICY");
        }
        if (!Objects.equals(request.tenantId(), approval.tenantId())
                || !Objects.equals(request.tenantId(), executor.tenantId())
                || !Objects.equals(request.accountId(), approval.accountId())) {
            return Decision.deny("TARGET_SCOPE_MISMATCH");
        }
        if (Objects.equals(request.requestedBy(), approval.approvedBy())
                || Objects.equals(request.accountId(), executor.actorId())
                || Objects.equals(request.accountId(), approval.approvedBy())) {
            return Decision.deny("SEPARATION_OF_DUTIES_REQUIRED");
        }
        if (!executor.authorizedForTarget()
                || !executor.requiredStepUpSatisfied()
                || !approval.currentlyAuthorized()) {
            return Decision.deny("ADMIN_AUTHORIZATION_REQUIRED");
        }
        if (executor.authenticatedAt() == null
                || executor.authenticatedAt().isAfter(now)
                || executor.authenticatedAt().plus(maxAuthAge).isBefore(now)) {
            return Decision.deny("ADMIN_AUTH_TOO_OLD_OR_INVALID");
        }
        if (request.expiresAt() == null || approval.expiresAt() == null
                || !now.isBefore(request.expiresAt())
                || !now.isBefore(approval.expiresAt())) {
            return Decision.deny("OVERRIDE_OR_APPROVAL_EXPIRED");
        }
        if (request.caseVersion() != approval.approvedCaseVersion()
                || !approval.approvedScopeMatches()) {
            return Decision.deny("APPROVAL_IS_STALE");
        }
        if (!evidence.validForTarget() || !evidence.fresh()
                || !evidence.riskGatePassed() || !evidence.factorStillEligible()
                || !evidence.caseStillApproved()) {
            return Decision.deny("RECOVERY_GATE_NOT_SATISFIED");
        }
        return Decision.allow();
    }
}
```

The example assumes required IDs have been checked as non-empty and within the same identifier namespace. In systems separating employee identifiers from customer identifiers, self-recovery checks must use a normalized subject link rather than comparing two unrelated ID strings.

An allow result is only an input to an atomic activation step. Reading state, calling the function above, and updating without locks or version checks can still allow a request to execute after the case has changed. The policy function also does not replace CSRF protection, API authorization checks, rate limits, or admin credential protection mechanisms.

## 9. Transactions, concurrency, and single-use semantics

Double-clicks, network retries, or two operators may trigger the same request. The system must ensure at most one valid transition from `APPROVED` to `ACTIVATED`.

One way to organize the data layer:

```text
BEGIN TRANSACTION
  lock the override and account recovery state in a fixed order
  re-read caseVersion, approval, factor, and account state
  check expiration using authoritative server time
  re-check policy and revocation conditions
  transition APPROVED -> ACTIVATED with expectedVersion
  create capability record and store token verifier
  write audit event and outbox event in the same transaction
COMMIT
```

If using optimistic locking, a conditional update might look like:

```sql
UPDATE recovery_override
SET state = 'ACTIVATED',
    version = version + 1,
    activated_at = :server_now
WHERE tenant_id = :tenant_id
  AND override_id = :override_id
  AND state = 'APPROVED'
  AND version = :expected_version
  AND expires_at > :server_now;
```

The number of affected rows must equal one. The SQL statement only illustrates the state transition condition; related approval, factor, and account records still need locking, version checks, or corresponding consistency protection. Locking only the override record does not prevent another transaction from modifying the factor out-of-band.

When the user uses the capability to enroll a factor, checking non-consumption and recording consumption must also be atomic. Do not follow a pattern of “read `used=false`, process, then write `used=true`” without concurrency protection.

Idempotency supports retry handling, but it does not permit reusing an already-consumed capability. An idempotency key must be bound to the actor, target account, and operation fingerprint. Sending the same key with a different payload must be rejected. If a token is displayed only once and the response is lost, the system needs a controlled re-issuance policy that revokes the previous token; do not store plaintext tokens long-term solely for retries.

In a multi-service architecture, a database transaction cannot by itself guarantee all external side effects succeed together. A transactional outbox and idempotent consumers can be used to emit session revocation events, notifications, or related system updates. Sensitive authorization gates must check account protection state while those effects are still in flight.

## 10. Factor re-enrollment tokens

A token is a privileged secret, not a support case ID. It must be generated using a cryptographic random source, be sufficiently unpredictable, have a short policy-defined lifetime, and be usable only for the exact granted step.

Server-managed attributes should include:

- Binding to `overrideId`, account, tenant, and target factor.
- Purpose, expiration timestamp, and revocation status.
- Allowed usage count, typically a single valid completion.
- Recovery version to invalidate when the case changes.
- Verifier or appropriate protected representation instead of storing a plaintext secret.

Do not send the token via a channel newly added in the same request simply because that channel was provided by the requester. The delivery channel must be selected based on policy and verification results. If the old channel is also suspected compromised, an approved alternative workflow is required rather than switching directly to a newly entered email.

If the token is embedded in a link, avoid exposing the URL in logs, analytics, redirect histories, or third-party resources. A GET request by an email link scanner should not automatically complete recovery. Capability consumption must be tied to a confirmation action with appropriate protection and server-side factor enrollment verification.

If using self-contained tokens, a valid signature does not satisfy single-use and early revocation requirements. The server still needs state or an equivalent mechanism to know whether the capability remains permitted. A long TTL is not a remedy for slow notification delivery.

## 11. Old factors, old sessions, and post-recovery permissions

Succeeding in recovery while leaving all old sessions and credentials intact can allow an account hijacker to remain active. However, “logout all” also needs to be defined by concrete resources, not merely clearing one cookie in the current browser.

| Resource | Decision to consider |
| --- | --- |
| Lost or suspected compromised factor | Suspend or revoke; reject new challenges from that factor |
| Application sessions | Terminate or require re-authentication based on risk scope |
| Refresh tokens, trusted device sessions | Revoke family or increment authentication version per design |
| Recovery codes | Invalidate old set and issue a new set if policy requires |
| API keys or independent credentials | Evaluate separately; not implicitly revoked by an MFA operation |
| Recovery session | End upon completion, expiration, or revocation |

A design may increment an account's `authenticationVersion` or `recoveryEpoch` and require verifiers to reject sessions carrying an older version. For immediate effect, token-accepting components must check an appropriate state source or have a revocation distribution mechanism with controlled latency. Self-contained access tokens verified solely by signature will not automatically become invalid because a database record changed.

If the system uses SSO federation, revoking sessions at the application does not implicitly terminate the session at the identity provider. Post-recovery login flows must be designed so an old upstream session does not immediately recreate unintended access.

After enrolling a new factor, a waiting period or additional verification may be needed before allowing email changes, adding administrators, exporting data, or transferring funds. Restriction scope is based on risk and policy; do not solve this by labeling the account “MFA verified” and skipping all checks.

## 12. Audits and notifications must explain decisions

A useful audit record must answer who requested, who approved, who executed, for which account, which factor was replaced, under which policy, and with what outcome. Simply storing the string “admin reset MFA” leaves far too little evidence for investigation.

Fields may include:

```text
eventId, occurredAt, correlationId
tenantId, accountId, overrideId, caseId
requesterActorId, approverActorIds, executorActorId
factorReference, action, capabilityScope
caseVersion, evidenceReference, policyVersion
previousState, nextState, decisionCode
authenticationContextReference
```

Do not log recovery tokens, TOTP secrets, backup codes, session cookies, or full evidence contents in audit records. Audit read access must be controlled; someone with reset permissions does not automatically need permission to view full identity data.

Writing the business change and audit event in the same transaction or an equivalent durable mechanism helps avoid a state of “reset succeeded without a trace.” Denied requests must also be recorded with an appropriate level of detail, while protecting against attackers generating unbounded logs.

Notifications to the account owner should state that a factor request or change occurred, the timestamp, how to dispute it, and official support channels. Do not send secrets in security notifications. Old channels, new channels, and organizational channels may have different roles under policy; sending a notification must not be treated as proof that the recipient consented.

If notification delivery fails, the system must retry and alert according to procedure. Do not delete audit records or automatically reverse a completed operation just because an email could not be delivered immediately. If policy requires successful notification before a certain step, that condition must appear explicitly in the state machine.

## 13. Abuse scenarios and how to block them

| Scenario | Direct control point |
| --- | --- |
| Attacker impersonating a user needing urgent help | Policy-mandated evidence, risk assessment, and independent approval |
| Support agent altering ID in request to reset another account | Server-side resource and tenant checks on every operation |
| Requester self-approving | Separation-of-duties checks using normalized subject identifiers |
| Case changing factor after approval | Approval bound to version and scope; mandatory re-approval |
| Two concurrent requests using one override | Locking or version checks with atomic update |
| Recovery link reused | Single-use capability, state checks, and revocation |
| Attacker retaining refresh tokens | Revoke appropriate credentials and enforce authentication version |
| Administrator session hijacked | Step-up, temporary permissions, scope limits, and anomaly alerts |
| Collusion among privileged personnel | Separation of duties, independent auditing, and behavioral pattern detection |

Beyond user entry failure counts, the system should rate-limit request creation, notification sending, approvals, and token re-issuance. Rate-limit scopes can combine target account, operator actor, tenant, and network context. Rate-limiting by IP alone is insufficient, while hard-locking a target account on every unauthenticated request can be abused to cause denial of service.

Monitoring should detect an agent resetting an unusually large volume, multiple requests for privileged accounts, multiple rejected cases reopened, or approvals occurring too quickly relative to the workflow. These signals aid investigation; they do not by themselves prove every request in that group is fraudulent.

## 14. End-to-end example: lost TOTP device

Mai belongs to tenant A, still knows her password, but lost her TOTP phone and has no backup codes left. A support agent opens a case solely for Mai's account. Identity verification results are recorded per applicable policy with an expiration window; sensitive information resides in the evidence store, not in public ticket fields.

The agent proposes `REPLACE_FACTOR` for the exact TOTP factor. Another authorized person reviews the case, confirms the scope, and approves the current version. If Mai's account belongs to a privileged group, the system routes to additional policy rather than using standard reset permissions.

Upon activation, the service checks tenant, admin permissions, authentication freshness, case version, expiration, and risk. Success creates only a recovery session allowed to enroll a new TOTP. This session cannot yet read application data, change email, or create API keys.

Mai receives recovery access via a channel matching the verified case, enrolls the new TOTP, and completes verification. In a concurrency-protected completion operation, the system consumes the capability, updates the new factor, revokes the old factor per decision, and records completion. Sessions or credentials within revocation scope are invalidated per design.

If Mai does not complete before the deadline, the capability expires and the recovery session cannot proceed. The system retains audit records, handles the suspended factor state per policy, and requires re-evaluation before issuing new access. Staff do not “extend for convenience” by directly editing `expiresAt` on an old approval.

If it is later discovered that the requester was an impersonator, response procedures can revoke any live capability, suspend the newly enrolled credential, and protect the account. Do not delete the case or overwrite history to hide the mistaken operation; compensating events must clearly show what happened.

## 15. Key takeaways

An administrator factor override is an exception bounded by scope, evidence, accountable actors, and expiration. It places the user into a controlled factor re-enrollment path without replacing authentication evidence or granting default application access.

Sound design starts by accurately locating the account and factor, evaluating identity independently from admin permissions, binding approvals to case content, and executing state transitions atomically. Single-use tokens, restricted recovery sessions, verification of new factors, appropriate session revocation, and durable auditing complete that control chain.

If a “Reset MFA” feature cannot explain who authorized it, what was changed, what the recipient is allowed to do, when that permission expires, and which old credentials remain valid, that feature is missing the security model of a complete account recovery workflow.

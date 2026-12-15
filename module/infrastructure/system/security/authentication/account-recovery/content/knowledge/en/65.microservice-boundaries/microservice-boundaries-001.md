# Identity service responsibility: the role of the identity service in account recovery

## 1. Which boundary must the identity service maintain?

An "account recovery" request may involve customer support, identity verification, risk evaluation, password replacement, MFA re-enrollment, session revocation, and notification delivery. If every service could modify the user table or mark a user as authenticated on its own, the system would no longer have an authoritative source to determine which credentials are currently valid.

The **Identity service** is the domain responsible for login identity and authentication state according to the product architecture. In recovery, its core duty is to ensure that credentials are changed for the right principal, under the right authorization, and in accordance with the authentication invariants it has authority to enforce.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, recovery serves users who have lost a password, MFA, passkey, or authentication device. The identity service must coordinate with identity proofing, risk evaluation, single-use tokens, abuse prevention, and session control, without becoming the owner of all business logic across the system.

A well-defined boundary answers three questions: which data may only be modified by the identity service, which decisions it must verify at apply time, and which outcomes must be communicated to other services through explicit contracts?

## 2. Distinguishing identity, credentials, and access permissions

These three concepts are related but not identical:

- **Principal or account:** the stable internal subject recognized by the system.
- **Credential and factor:** the means used to prove control over a principal, such as a password, TOTP, or public key.
- **Authorization:** the permission to perform actions on resources, such as reading documents or administering a workspace.

Replacing a factor should not create a new principal. Recovering a credential also does not automatically re-grant a revoked role or transfer resource ownership according to a new email address.

Example:

```text
principal_42
  ├── Identity: login bindings and credentials
  ├── Organization: tenant A membership
  ├── Authorization: EDITOR permission on project X
  └── Application: documents and business data
```

In a given design, the identity service may store certain attributes supporting authorization, but it must be explicit whether it is the source of truth or merely a replica. A role claim inside a token does not make the identity service the owner of all authorization decisions.

## 3. Data over which the identity service typically holds authority

The exact scope depends on the architecture, but it must be defined as an explicit contract rather than left for each service to infer.

| Data or state | Typical responsibility of the identity service |
| --- | --- |
| Principal ID and account bindings | Maintain stable identifiers and authoritative login relationships |
| Local credentials | Create, verify, replace, or revoke according to policy |
| Factors and enrollments | Manage pending enrollment, verified, suspended, or revoked states |
| Provider links | Map external subjects to the right principal within trusted configuration |
| Authentication epoch or revision | Represent changes that may invalidate prior authentication sessions |
| Authentication eligibility state | Enforce gates related to sign-in and recovery within its domain |
| Trusted recovery channels | Manage bindings and verification status if this is the product's source of truth |
| Credential change operation results | Persist durable outcomes for retry and reconciliation |

Not all profile attributes belong to the identity domain. Display names or billing addresses may be managed by a profile service or another business domain. In particular, an email address used to receive notifications is not automatically an eligible channel for password reset.

Fields such as `emailVerified` or `phoneVerified` must be bound to the exact value and verification semantics. Do not copy a verified flag from a profile update and treat it as evidence permitting recovery.

## 4. Responsibilities to distinguish from other domains

An illustrative allocation:

| Domain | Primary responsibility in recovery | What it should not do on its own |
| --- | --- | --- |
| Recovery coordinator | Manage cases, progress, conditions, and operations | Directly modify the credential store |
| Identity service | Apply authoritative authentication changes | Self-grant business roles or modify ownership |
| Identity proofing | Execute verification methods and provide scoped results | Treat every result as permission to reset any account |
| Risk service | Provide risk signals or decisions per contract | Override credentials based on a score |
| Authorization service | Decide resource permissions and security holds within its scope | Infer that a new factor is valid from a user's role |
| Session service | Manage sessions and token families when separated | Reactivate old credentials on its own |
| Notification service | Send authorized notifications and report delivery status | Choose an account or new recovery channel outside the command scope |

These are responsibility boundaries, not a requirement to deploy every row as a separate microservice. A modular application can still maintain clear data boundaries and write permissions. Network separation while sharing write access to every table does not create meaningful domain isolation.

If the identity service also owns login sessions, it can enforce session revocation within the same domain. When sessions are separated, an effectiveness confirmation protocol is required; do not assume that publishing an event means all old sessions have already been blocked.

## 5. Credential write access must be centralized at the authoritative source

A common boundary flaw is allowing a recovery service or support tool to directly update password hashes, delete factors, or set `mfaEnabled=false` in the identity database. Such write paths can bypass version checks, single-use enforcement, auditing, and session revocation.

The identity service should expose operations with concrete semantics, such as:

- Preparing a scoped enrollment for an identified principal.
- Verifying a candidate factor according to its credential type.
- Applying an authorized credential change operation.
- Revoking a specified credential.
- Returning an operation result so the coordinator can handle retries or reconciliation.

It should not expose an internal API like `updateUser(anyFields)` that allows recovery to send arbitrary attributes. A factor replacement command does not need permission to modify tenants, roles, owners, or verification statuses of other channels.

New credentials must pass through an appropriate secret-handling path. Plaintext passwords, TOTP secrets, or sensitive enrollment data should not be published onto a shared event bus. The coordinator can use a protected candidate reference; the identity service still verifies that the candidate belongs to the right principal, purpose, and operation.

Database permissions and service accounts should reflect this boundary. If a service is not responsible for modifying credentials, it does not need direct write permissions simply because it runs on the same internal platform.

## 6. The identity service does not rely solely on a "verified" flag

The recovery coordinator may have completed evidence collection and approval steps. However, the identity service should not accept a request like the following merely because it originates from the internal network:

```json
{
  "accountId": "account_example",
  "verified": true,
  "skipMfa": true,
  "resetAllFactors": true
}
```

Booleans do not explain who verified, what was verified, until when the authorization is valid, or whether it has been revoked.

A recovery authorization mechanism must explicitly bind:

```text
trusted issuer and authority source
audience permitted to consume it
exact principal, tenant, or identity scope
permitted purpose and change type
case, case version, and operation ID
required credential version or fencing
expiration, usage conditions, and revocability
evidence or approval references per policy
```

The mechanism may be a protected capability, a reference grant looked up at an authoritative source, or another protocol. The identity service must authenticate the source and check the relevant constraints at the credential-change boundary, not merely verify that a token string has a valid signature.

Caller service identity and recovery authorization are two distinct checks. An authenticated workload does not implicitly have permission to change credentials for every principal. Similarly, knowing an operation ID is not authorization to read the entire case or use a candidate factor.

## 7. Global principals and tenant scopes must be modeled separately

In tenant-isolated accounts, a credential may belong to a specific tenant account. In a shared-principal model, the same credential may grant login access across multiple organizations.

A tenant admin does not implicitly have permission to reset a global credential simply because the user holds a membership in that tenant. The identity service must understand the credential's scope and the authority provided by the grant.

Cases that must be distinguished:

- Recovering a credential specific to a tenant account.
- Replacing a tenant-scoped IdP link.
- Recovering a platform-wide principal's credential.
- Merging or linking two principals, which is a different operation from factor replacement.

Scope must be determined from authoritative data, not merely from a header or the tenant selected in the UI. If a request specifies tenant A but the credential has global scope, labeling the request with A cannot be treated as limiting its blast radius.

The identity service must also avoid lookup leaks. Public APIs should not confirm whether an email has an account, which factors exist, or which tenants it belongs to outside permitted scope. Internal flows with lookup privileges must keep their purpose and scope explicit.

## 8. Command contracts and operation results

An illustrative internal command might be represented as:

```yaml
operationId: recovery_operation_example
subjectReference: principal_example
identityScopeReference: tenant_account_scope_example
purpose: REPLACE_FACTOR
candidateCredentialReference: candidate_example
authorizationReference: recovery_grant_example
expectedCredentialVersion: 12
recoveryFence: 57
```

This is a conceptual structure, not a ready-made endpoint. References must be resolved and validated; they do not carry authority merely by appearing in the payload.

Results must be clearly distinguished:

| Result | Meaning |
| --- | --- |
| Not accepted | No operation was applied; the reason may be scope or policy |
| In progress | Work has been accepted, but the final outcome is not yet determined |
| Applied | The credential change committed and has a durable result |
| Version conflict | Current state no longer matches the command's preconditions |
| Reconciliation required | The caller has not determined the effect, or dependencies still need confirmation |

Idempotency at the identity service must be bound to the operation and a fingerprint of the permitted payload. The same operation with the same payload returns the stored result; the same operation with a different principal, candidate, or purpose must be rejected.

When the caller times out, the identity service may have already committed. The caller must query or retry the same operation rather than creating a new reset or marking the capability as unused. The identity service must retain results long enough for both sides to reconcile within the policy-required window.

## 9. Java example: pre-commit gate for recovery

The example below models an account with an explicit scope and checks a previously authenticated grant. It does not perform transactions, factor verification, or caller service authentication. The name `VerifiedGrant` only describes the input contract; constructing a record from a request does not turn the request into trustworthy evidence.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class IdentityRecoveryCommitPolicy {
    public enum Purpose { REPLACE_PASSWORD, REPLACE_FACTOR }

    public record Subject(UUID scopeId, UUID principalId) {}

    public record CommitRequest(
            UUID operationId,
            Subject subject,
            Purpose purpose,
            UUID candidateReference,
            long expectedCredentialVersion,
            long recoveryFence) {}

    public record VerifiedGrant(
            UUID operationId,
            Subject subject,
            Purpose purpose,
            UUID candidateReference,
            String audience,
            long expectedCredentialVersion,
            long recoveryFence,
            Instant expiresAt) {}

    public record SecurityState(
            Subject subject,
            long credentialVersion,
            long recoveryFence,
            boolean localMutationAllowed) {}

    public record Decision(boolean allowed, String reason) {}

    public static Decision evaluate(
            CommitRequest request,
            VerifiedGrant grant,
            SecurityState current,
            String expectedAudience,
            Instant now) {
        Objects.requireNonNull(request);
        Objects.requireNonNull(grant);
        Objects.requireNonNull(current);
        Objects.requireNonNull(expectedAudience);
        Objects.requireNonNull(now);

        if (!expectedAudience.equals(grant.audience())
                || !request.operationId().equals(grant.operationId())
                || !request.subject().equals(grant.subject())
                || !request.subject().equals(current.subject())
                || request.purpose() != grant.purpose()
                || !request.candidateReference().equals(grant.candidateReference())) {
            return new Decision(false, "RECOVERY_SCOPE_MISMATCH");
        }
        if (grant.expiresAt() == null || !now.isBefore(grant.expiresAt())) {
            return new Decision(false, "RECOVERY_GRANT_EXPIRED");
        }
        if (!current.localMutationAllowed()) {
            return new Decision(false, "LOCAL_MUTATION_NOT_ALLOWED");
        }
        if (request.expectedCredentialVersion() != current.credentialVersion()
                || request.expectedCredentialVersion()
                        != grant.expectedCredentialVersion()
                || request.recoveryFence() != current.recoveryFence()
                || request.recoveryFence() != grant.recoveryFence()) {
            return new Decision(false, "STALE_RECOVERY_AUTHORIZATION");
        }
        return new Decision(true, "ELIGIBLE_FOR_ATOMIC_COMMIT");
    }
}
```

Required IDs are assumed to have already been validated as non-empty and non-null. The grant is produced via an authoritative verifier with appropriate source, validity, and usage checks. `localMutationAllowed` is a policy result of the identity service for the exact credential type and current state, not a client-supplied flag.

If the decision allows it, the write operation must still verify that the candidate has completed enrollment and preserve version or fence preconditions at commit time. Reading state, calling the function, and then writing without concurrency control still leaves a time-of-check to time-of-use gap.

An already-committed operation must be recognized and return an idempotent result per protocol before treating a retry as a new application. The function above is a gate for an unapplied commit, not the full retry implementation.

## 10. Transaction boundaries and identity events

At the authoritative credential owner, a transaction may consist of:

```text
BEGIN TRANSACTION
  lock or check the version of the principal's security state
  look up already-applied operation to handle retries
  verify grant, scope, fence, and candidate
  replace the specified credential or factor
  update authentication epoch and identity-scoped restrictions
  record the operation result
  write audit or outbox
COMMIT
```

All other credential write paths must follow the same version or locking mechanism. An administrative API that bypasses the fence can break recovery guarantees even if the dedicated recovery path is properly designed.

Post-commit events should describe the authentication event that occurred, such as which operation applied credential recovery and at which revision. Events should not contain secrets, password hashes, or a vague command instructing all consumers to decide on additional resets.

Consumers must handle duplicate messages and ordering according to contract. The coordinator can use the event to update progress, the session service to handle revocation scope, and the notification service to prepare notifications. No consumer may infer permission to modify roles or ownership outside its domain.

If an epoch change only occurs in the identity database while verifiers in other services do not check it, the new epoch does not automatically invalidate old tokens. Ownership boundaries must be paired with enforcement contracts, not just clean event schemas.

## 11. Relationship with sessions, tokens, and authentication assurance

The identity service must clearly define what a recovery outcome means for authentication context. Approving recovery does not mean the user just succeeded with an old factor.

Do not automatically add claims such as "MFA passed" merely because an administrator granted an MFA reset. The new factor must be enrolled and verified according to the method type. A recovery session permitted to perform enrollment is not implicitly a full application session.

Effects that may require separate contracts:

- Revoking or requiring re-authentication for sessions issued before the change.
- Handling refresh token families according to risk scope.
- Clearing trusted device or remembered MFA state that is no longer appropriate.
- Terminating recovery capabilities and sessions upon completion.
- Maintaining restrictions before sensitive actions until conditions are met.

If the session service is independent, the revocation decision source, receipts, or authoritative verification mechanism must be defined. An event received by a broker does not prove that every verifier has already rejected old sessions.

If policy accepts a bounded revocation lag, a practical mechanism must enforce that bound. Do not claim instant revocation simply because the identity service incremented a number in a database.

## 12. Federated identity: knowing the limits of local authority

A credential may be managed by an external identity provider. The local identity service typically holds subject links, trust configuration, and local account state, but does not thereby own upstream passwords.

If a user needs to reset a credential at an IdP, recovery must be routed to the authoritative path of the corresponding provider or organization. Do not create a local password as a hidden fallback to bypass enterprise login policy.

Identity linking must rely on authoritative identifiers within trusted configuration, such as the issuer and subject of an OIDC integration within the appropriate namespace. Matching display email alone is insufficient to link a new subject to an existing principal.

A federated account may still retain some local factors if the product supports them. Therefore, credential change permissions must be evaluated per type and scope rather than attaching a "federated" label and inferring that all changes are either allowed or forbidden.

Local session revocation does not automatically terminate an upstream SSO session. If the old upstream session can immediately re-issue local access, the post-recovery login contract must handle that per policy; do not treat clearing a single cookie as ending all sessions.

## 13. Collaboration with risk, proofing, authorization, and notification

### Risk and identity proofing

The identity service needs to know which subject was granted a result, for which purpose, for what validity window, and whether it has been revoked. It does not need to inspect every identity document if a dedicated proofing domain already provides an authoritative result sufficient for policy.

A risk score or a "verified" label is not by itself permission to change credentials. A decision to allow recovery must be translated into a scoped authorization along with conditions the identity service can enforce.

### Authorization

Credential recovery does not grant additional memberships, restore expired roles, or clear security holds managed by other domains. The identity service may need to check holds or mandatory signals prior to commit; the validity protocol must be explicit enough not to rely on stale caches when policy requires current state.

### Notification

The identity service or coordinator provides the event and permitted channel reference. The notification service does not pick a new email entered by the requester and treat it as a trusted recovery address.

Successful notification delivery does not prove a credential change is valid. Delivery failure also does not authorize rolling back to a potentially compromised credential. If advance notice or a waiting period is required, it must be modeled in the workflow.

## 14. Auditing, access control, and error handling at the boundary

Identity recovery audits must link principal, scope, case, operation, actor, grant, credential revision, and outcome. Events must distinguish rejected requests, committed changes, and caller-indeterminate states.

Do not log secrets in errors or events for support convenience. Reason codes such as scope mismatch, stale version, grant expired, or ineligible candidate can be used with detail tailored to the recipient. Public endpoints must avoid disclosing account state outside permitted authorization.

Internal permissions must also be least-privilege: reading identity metadata, preparing candidates, applying recovery, and reading audits do not necessarily share the same permission. Workload identity must be verified by audience and purpose; an internal network or mTLS alone does not decide all business permissions.

When a required source is unavailable, the system needs defined behavior: wait, fail retryably, or hold the operation for reconciliation. Do not treat a timeout from risk, grant verifier, or session service as sufficient evidence to open access.

In operations, operations that changed credentials but have not yet satisfied full workflow completion criteria must be visible. The identity service reports its own scope of success; the coordinator must not expand that into "all services are synchronized."

## 15. End-to-end example: replacing MFA without modifying business data

Mai loses her TOTP phone. The recovery coordinator opens a case, collects evidence per policy, and obtains the required risk decision. A scoped authorization is issued for the exact principal, factor replacement type, candidate, and operation O.

Mai completes enrollment through a path controlled by the identity service and finishes candidate verification. The coordinator requests applying O using an authorized service identity. The identity service authenticates the command, validates the grant, version, fence, account state, and candidate, and then commits the factor replacement.

Within the same transaction domain, identity records the outcome of O, advances the epoch or applies appropriate restrictions, and writes audit or outbox records. It does not modify roles, memberships, or ownership of Mai's documents.

If the response is lost, the coordinator queries or retries O. Identity returns the stored result instead of changing the factor again. The session service enforces the revocation contract, while the coordinator waits for mandatory security conditions before completing the case. The notification service sends notifications over permitted channels.

After recovery, Mai remains the same principal. Current permissions continue to be governed by the authorization domain; a role revoked during processing does not automatically return. If part of Mai's credentials are managed by an external IdP, the identity service only changes the part over which it holds authority and does not create a local login path to bypass the provider.

The identity service's responsibility boundary is preserved when it acts as the source of truth for the authentication changes it owns, checks authorization precisely at apply time, and provides reconcilable results. Other services coordinate through explicit contracts rather than sharing write access to all data or inferring that successful recovery means all permissions have been restored.

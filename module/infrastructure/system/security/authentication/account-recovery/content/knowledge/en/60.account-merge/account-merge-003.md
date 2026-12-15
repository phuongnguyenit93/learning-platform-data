# Credential conflict resolution: handling credential conflicts when merging accounts

## 1. Merging accounts means changing the authentication boundary

A user may unintentionally create two accounts: account A signing in with a password and TOTP, and account B using an external identity provider. Upon losing A's authentication device, the person signs in to B and requests a merge to regain data. If the system simply transfers A's data to B and accepts all credentials from both, anyone holding an old credential could gain a broader access scope than before.

**Credential conflict resolution** is the process of determining which credentials are kept, which types must be re-enrolled, which links must be re-verified, and which credentials must be revoked when two accounts become a unified access identity.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, account merging must combine identity verification, risk evaluation, single-use tokens, abuse prevention, and session control. Account merge must not become a bypass around recovery for an account whose control the requester has not proven.

This article uses two concepts:

- **Source account — source:** the account that will cease operating as an independent login principal.
- **Destination account — survivor:** the account that continues to exist after the merge.

The merge direction must be chosen explicitly. "Merge A and B" is insufficient to determine which password remains valid, whom the factors belong to, or whether old sessions may access the new data.

## 2. Types of conflicts to identify

Conflicts are not merely two database records with colliding keys. There are conflicts of ownership, trust level, and usage semantics.

| Conflict type | Example | Risk if automatically merged |
| --- | --- | --- |
| Two different passwords | A has a new password, B has an old leaked password | Weaker password unlocks the entire merged account |
| Two MFA sets | A has a security key, B only has TOTP | New factor set weakens the policy of a sensitive account |
| Two federated identities | Two accounts bound to different subjects of the same provider | Links the wrong person or creates an unapproved login path |
| Same login identifier | Two records use the same email per legacy data | Arbitrarily choosing a record leads to account takeover |
| Different verification states | Email verified on A but unverified on B | Verified flag gets copied onto an unproven link |
| Credential suspected compromised | Source recently had a takeover event | Dangerous credential gets brought into survivor |
| Live sessions and tokens | B's refresh token is still valid | Holder of old session receives A's additional data or privileges |

A login link may contain no secret yet still serve as a pathway into an account. For instance, an external identity link record determines which upstream subject maps to which local account. Therefore, that link must be treated as part of the authentication surface.

Access privileges and credentials must also be separated. Merging credentials does not automatically authorize unioning all roles, administrative privileges, tenant memberships, or entitlements of both accounts. Authorization conflicts require their own policy; new privileges must not be inferred from confirming two accounts belong to the same person.

## 3. Proving control of both accounts

Successfully signing in to the survivor does not prove ownership of the source. Having the same name, profile photo, or email string is also insufficient to establish that two accounts belong to the same subject.

A secure workflow requires one of the paths permitted by policy:

1. The user re-authenticates to each account using a sufficiently strong and fresh method.
2. If one side cannot authenticate, complete an approved recovery for that exact account before permitting the merge.
3. For enterprise scenarios with identity governance, use the verification and approval workflow defined for that exact organizational scope.

Each proof must bind to the account, the merge purpose, and the current case. Do not use a generic password reset token for A as unlimited proof that the recipient is allowed to transfer all of A's data to any account B.

A merge case may reference:

```yaml
mergeCaseId: merge_example_15
sourceAccountId: account_source
survivorAccountId: account_survivor
tenantScope: tenant_example
sourceProofReference: proof_source_example
survivorProofReference: proof_survivor_example
purpose: ACCOUNT_MERGE
state: PROOF_PENDING
```

Values only illustrate structure. Real proofs are verified server-side, time-bound, and scoped, rather than strings self-asserted as valid by the client.

Accounts belonging to two different tenants or two different policy domains require separate evaluation. Do not allow a routine merge to cross tenant boundaries merely because emails match. Privileged accounts, accounts with different owners, or accounts under investigation may need to be blocked or routed to a specialized workflow.

## 4. Building the merge plan before changing credentials

A merge plan is an explicit list of decisions for each credential type and related impact. It must be constructed from current snapshots of both source and survivor, then confirmed according to policy.

Key contents:

- Merge direction and the surviving account.
- List of credentials, factors, identity links, and their statuses.
- Results of control verification for each account.
- Credentials kept, revoked, replaced, or requiring additional verification.
- Mandatory new enrollment steps required before completion.
- Policy for revoking sessions, refresh tokens, recovery codes, and trusted devices.
- Which login identifiers continue to be usable after merge.
- Blocking conditions and post-merge restrictions.

Condensed example:

```yaml
planVersion: 4
sourceCredentialVersion: 12
survivorCredentialVersion: 8
policyVersion: merge-recovery-policy-example
passwordDecision: SET_FRESH_FOR_SURVIVOR
totpDecision: REENROLL_FOR_SURVIVOR
passkeyDecision: EXPLICIT_REVIEW_OR_REENROLL
recoveryCodeDecision: REVOKE_BOTH_AND_REGENERATE
federationDecision: REVERIFY_EACH_PROPOSED_LINK
sessionDecision: REVOKE_PRE_MERGE_SESSIONS
apiCredentialDecision: EXPLICIT_REVIEW_AND_ROTATION
```

This is an illustrative policy leaning toward caution in recovery, not a mandatory rule for every product. A system may retain certain credentials when it can prove that retention does not alter the security boundary beyond the approved scope. Retention decisions need reasons and conditions, not the default behavior of a foreign-key update.

User approval or confirmation must bind to the merge plan and the versions of both accounts. If a factor is added, email is changed, provider link is altered, or proof changes, the system must re-evaluate affected decisions.

## 5. Password conflicts: do not merge two secrets

Password hashes are not data to concatenate, pick by sort order, or compare for password strength. Two different hashes can come from the same password due to different salts; inspecting hashes does not tell which password is controlled by the legitimate account owner.

Applicable policies include:

- Keep the survivor's password after sufficiently strong re-authentication, while invalidating the source's password.
- Require setting a new password for the survivor within a properly authorized, restricted merge session.
- Transition to passwordless if the product and policy support it, after the user completes the required authentication method.

Do not accept both A's and B's passwords simultaneously for the same account after merge just to reduce user friction. That preserves an additional attack path and makes password changes hard to reason about: which password change actually terminates access for someone holding the old password?

If a new password must be set, that step must have dedicated authorization bound to the merge case and survivor. Operators must not know the new password. Passwords must be processed through the system's secure hashing mechanism; merging is no reason to export plaintext or log hashes for "comparison."

Password history state, last change timestamp, and rotation requirements must be handled per policy rather than taking whichever value is most convenient between the two accounts. A recovery decision should not erase the signal that the account recently underwent a sensitive authentication change.

## 6. MFA, TOTP, HOTP, and recovery codes

### TOTP and HOTP

Copying the source's TOTP secret to the survivor does not prove the merging user currently controls the authenticator. It can also bring a suspected compromised secret into an account holding more data.

A cautious policy is to create a replacement factor for the survivor, require the user to complete verification, and revoke the old factor per plan. If retaining an existing factor, re-authenticate with that factor and verify policy permits it to protect the post-merge account. Do not automatically mark all factors verified merely because the user passed any single factor.

HOTP carries counter state; TOTP carries timing and replay-rejection controls depending on implementation. Do not arbitrarily merge secrets or reset anti-replay state. Moving factor data as a regular record can break guarantees the verifier relies on.

### Recovery codes

Recovery codes of both accounts are backup secrets that may still reside on old devices or have been copied. For a recovery-involved merge flow, a clear option is invalidating the old sets and generating a fresh set for the survivor once required conditions are met.

Do not concatenate two remaining code lists and treat them as a new backup set. Maintain secure verifier storage, single-use consumption, and race protection during use. New code sets must be displayed or delivered per policy only to the legitimate subject, never sent to an approving staff member.

### Account protection level

Suppose A has administrative privileges requiring a security key, while B has TOTP. Merging A into B does not automatically make TOTP an allowed method for administrative privileges. The survivor's factor policy must be computed according to post-merge scope, and administrative privileges still require separate evaluation.

## 7. Passkeys and security keys: avoid changing ownership via foreign key alone

With public-key credentials, the private key resides in the authenticator or user's storage mechanism; the server typically holds the public key and metadata. Merging does not allow the server to recreate a lost private key.

A credential also carries protocol bindings such as RP, credential ID, and user handle. Simply changing the record's `account_id` may leave the data returned by the authenticator inconsistent with the user identifier the server expects. Assertion handling may also differ between username-first flows and discoverable-credential flows.

Therefore, make an intentional choice:

1. Enroll a new credential for the survivor following the system's standard enrollment and verification flow.
2. Or retain the credential under an explicitly supported identity migration design that preserves protocol bindings and verifies current control.

The second option is not a generic copy operation applicable to all implementations. If the system has not defined how to handle user handles, login routing, and credential versions, requiring re-enrollment is usually easier to explain and control.

If the same credential ID appears under two subjects due to legacy data or import errors, do not use "most recently updated record wins." Block the affected plan, determine the credential's actual uniqueness scope, and clarify which binding is authoritative. Do not swallow duplicate errors with `INSERT IGNORE` and then report merge success.

New credentials must be enrolled within the survivor's context and the restricted merge session. Inserting a public key into the database is not enough; the server must complete the corresponding ceremony verification before allowing it for login.

## 8. Federated identities and login identifiers

### Do not substitute email for provider subject

An external identity must be identified by the stable identifier supplied by the provider within the trusted configuration scope, such as issuer and subject for an OIDC integration. Consider the integration namespace when designing local keys; do not compare only the display email field.

Two identical email addresses do not guarantee two subjects are the same person. Conversely, the same person can have different subjects across different applications or provider configurations. Policy should not infer links from string comparison of emails.

Before bringing a link into the survivor, re-verify control per policy and confirm the link does not already belong to another account outside the merging pair. If a third account is involved, that is a conflict to resolve; do not silently detach the link from that account.

### Separate login links from memberships

An upstream subject approved for survivor login does not automatically carry all privileges of another tenant. If the provider sends groups or roles, privilege mapping must still check organizational scope and current policy. Merging must not let a tenant A credential unlock tenant B administrative privileges.

### Email, phone number, and verified flags

Contact identifiers can serve login, notifications, or recovery. These roles must be evaluated separately. An email added for receiving notifications does not implicitly become an address usable for password reset.

Do not copy `emailVerified=true` or `phoneVerified=true` as generic attributes of the survivor. Verification meaning must remain tied to the exact value, link, and proof method. If an address or phone number changes, old proof does not automatically apply to the new value.

If retaining the source's old identifier as a login alias, the system must distinguish routing the user to the survivor from accepting credentials. An alias must not allow the source's old password, token, or challenge to be used as a valid credential of the survivor.

## 9. Java example: generating credential handling decisions

The following snippet illustrates a pure planner for a cautious recovery policy. It does not read secrets, modify data, or execute a merge. Proof of control and link states must be verified server-side beforehand, not taken from client-submitted booleans.

```java
import java.util.List;
import java.util.Objects;

public final class CredentialMergePlanner {
    public enum Kind {
        PASSWORD, TOTP, HOTP, PASSKEY, RECOVERY_CODES,
        FEDERATED_IDENTITY, API_CREDENTIAL, DEVICE_TRUST
    }

    public enum Action {
        RETIRE_AND_SET_FRESH,
        RETIRE_AND_REENROLL,
        REVOKE_AND_REGENERATE,
        LINK_AFTER_REVERIFICATION,
        REVOKE_AND_REISSUE_IF_REQUIRED,
        CLEAR,
        BLOCK
    }

    public record CredentialView(
            String reference,
            Kind kind,
            boolean suspectedCompromised,
            boolean identityLinkReverified,
            boolean linkedOutsideMergePair,
            boolean unresolvedIdentifierCollision) {}

    public record Decision(
            String credentialReference, Action action, String reason) {}

    public record Plan(List<Decision> decisions, boolean blocked) {
        public Plan {
            decisions = List.copyOf(decisions);
        }
    }

    public static Plan plan(List<CredentialView> credentials) {
        Objects.requireNonNull(credentials);
        List<Decision> decisions = credentials.stream()
                .map(CredentialMergePlanner::decide)
                .toList();
        boolean blocked = decisions.stream()
                .anyMatch(item -> item.action() == Action.BLOCK);
        return new Plan(decisions, blocked);
    }

    private static Decision decide(CredentialView credential) {
        Objects.requireNonNull(credential);
        Objects.requireNonNull(credential.kind());

        if (credential.unresolvedIdentifierCollision()) {
            return new Decision(credential.reference(), Action.BLOCK,
                    "UNRESOLVED_IDENTIFIER_COLLISION");
        }
        if (credential.kind() == Kind.FEDERATED_IDENTITY) {
            if (credential.suspectedCompromised()
                    || credential.linkedOutsideMergePair()
                    || !credential.identityLinkReverified()) {
                return new Decision(credential.reference(), Action.BLOCK,
                        "FEDERATED_LINK_REQUIRES_REVIEW");
            }
            return new Decision(credential.reference(),
                    Action.LINK_AFTER_REVERIFICATION,
                    "LINK_REVERIFIED_FOR_EXPLICIT_MERGE_SCOPE");
        }

        Action action = switch (credential.kind()) {
            case PASSWORD -> Action.RETIRE_AND_SET_FRESH;
            case TOTP, HOTP, PASSKEY -> Action.RETIRE_AND_REENROLL;
            case RECOVERY_CODES -> Action.REVOKE_AND_REGENERATE;
            case API_CREDENTIAL -> Action.REVOKE_AND_REISSUE_IF_REQUIRED;
            case DEVICE_TRUST -> Action.CLEAR;
            case FEDERATED_IDENTITY -> throw new IllegalStateException();
        };
        String reason = credential.suspectedCompromised()
                ? "DO_NOT_PRESERVE_SUSPECTED_CREDENTIAL"
                : "CONSERVATIVE_RECOVERY_MERGE_POLICY";
        return new Decision(credential.reference(), action, reason);
    }
}
```

`RETIRE_AND_SET_FRESH` and `RETIRE_AND_REENROLL` are decisions for old credentials, not commands to create one new credential per record. The orchestrator must consolidate new enrollment requirements for the survivor, verify them, and choose the exact revocation timing based on transaction state.

The example intentionally does not preserve passwords or passkeys automatically. If the product supports retention, add a decision branch with specific conditions rather than changing the default action to "copy all." Suspected compromised credentials may also need immediate revocation via account protection workflows without waiting for the merge case to finish.

An unblocked `Plan` is still insufficient for execution: both accounts must have proven control, risk must be accepted, mandatory new enrollments must be completed, and snapshots must still match. Session actions are planned separately, not inferred from the credential list in the example.

## 10. Merge tokens and sessions must bind to both accounts

One party's login session must not become a full-privilege session for both. A restricted merge capability may be issued once necessary conditions are met, with minimum scope:

```text
purpose = ACCOUNT_MERGE
sourceAccountId + survivorAccountId
mergeCaseId + planVersion + planDigest
sourceCredentialVersion + survivorCredentialVersion
allowedActions + expiresAt + singleUseState
```

The actual capability credential must be protected, unpredictable or properly authenticated, revocable, and never logged. The server derives scope from authoritative state; do not trust JSON where the client self-asserts that proofs are complete.

A capability used to enroll a new factor or confirm a merge must not allow reading all data of both accounts. Nor may it be reused for another account pair or for the reverse merge direction.

Consumption of completion authority must be atomic with the corresponding state transition so two concurrent requests cannot merge one source into two survivors. Even a validly signed token requires single-use tracking and revocation if policy requires those properties.

If the user changes credentials after the capability is issued, the bound versions may no longer match. The system must force re-evaluation or issue a new capability per policy, rather than skipping version checks simply because the token has not expired.

## 11. Concurrency control, uniqueness, and merge states

Both accounts may receive password changes, factor additions, MFA resets, and logins while a merge is underway. Without concurrency control, unplanned credentials may be created or login paths slated for revocation may be resurrected.

An illustrative state model:

```mermaid
stateDiagram-v2
    [*] --> PROOF_PENDING
    PROOF_PENDING --> PLAN_READY: Sufficient proof
    PLAN_READY --> ENROLLMENT_PENDING: New credential needed
    ENROLLMENT_PENDING --> READY_TO_COMMIT: Verification complete
    PLAN_READY --> READY_TO_COMMIT: No enrollment steps missing
    READY_TO_COMMIT --> COMMITTING: Re-check snapshot
    COMMITTING --> COMPLETED: Security updates succeeded
    COMMITTING --> RECONCILIATION_REQUIRED: Distributed effects incomplete
    PLAN_READY --> CANCELLED
    ENROLLMENT_PENDING --> EXPIRED
```

Intermediate states must restrict update paths that could alter the plan. It is not always necessary to lock all functionality indefinitely; credential issuance and related recovery triggers can be blocked specifically, or a version fence can be used to force writers to detect the ongoing merge.

A conceptual local sequence:

```text
BEGIN TRANSACTION
  lock both accounts in deterministic ID order
  confirm source not merged and survivor still valid
  verify tenant, proofs, risk, and plan version
  verify credential versions of both accounts
  confirm mandatory new credentials are verified
  verify uniqueness of retained identifiers and links
  consume completion capability exactly once
  update credentials per plan and increment authentication epochs
  mark source no longer an independent login principal
  write audit and outbox for session revocation and notifications
COMMIT
```

Locking both accounts works only if other credential write paths also obey the corresponding consistency mechanism. An API for adding a passkey that ignores merge state can still create unplanned credentials.

Unique keys for identity links and credentials must accurately reflect the system's namespace. Checking "does not exist" at the application layer and then inserting without proper constraints is prone to races. When a constraint detects a collision, stop and re-evaluate; do not ignore the error to continue with a partial plan.

In a multi-service architecture, a local transaction cannot atomically update everywhere. Orchestration, idempotent handling, and explicit reconciliation states are required. When it is not yet certain all security constraints have taken effect, do not declare the account fully merged or let old sessions receive extra privileges.

## 12. Old sessions, refresh tokens, and machine credentials

Suppose an attacker holds a refresh token of the source from before the merge. If the refresh service simply resolves `source -> survivor` and mints a new access token for the survivor, the attacker can continue signing in even though all interactive credentials were replaced.

Therefore, plan for each category:

| Resource | Handling decision required |
| --- | --- |
| Browser sessions of both accounts | Revoke or require re-authentication in survivor context |
| Refresh tokens and token families | Revoke per approved scope; do not auto-map to survivor |
| Self-contained access tokens | Use epoch checks, revocation lists, or lifetime limits suited to the design |
| Pending login or reset challenges | Cancel or invalidate via version and state |
| Trusted devices, remembered MFA | Clear or re-evaluate; do not use to skip MFA post-merge |
| API keys, PATs, integration credentials | Decide to revoke or reissue per approved scope and owner |
| Merge session | Terminate upon completion, cancellation, expiration, or revocation |

Incrementing `authenticationEpoch` helps only if verifiers actually check the epoch or receive revocation info through an effective mechanism. Self-contained tokens validated purely by signature do not automatically become invalid when a database record changes.

Integration credentials deserve special attention: a source API key might originally have read access only to a narrow dataset. Changing its owner to the survivor while preserving default permissions can expand its effective scope. If reissuing, define scope and new consent rather than copying the credential or unioning privileges.

Post-merge, subsequent logins must be evaluated under the survivor's credentials and policy. Do not alter authentication history to depict an old session as having proven control of a new credential or having passed new MFA.

## 13. Cancellation, mid-flight failure, and post-merge revocation

If a merge is cancelled before commit, revoke temporary capabilities, clean up pending enrollments, and preserve profile history. An incomplete new credential must not become an active login path into another account.

Do not automatically restore credentials that were revoked due to suspected compromise merely to "roll back to the initial state." Pre-transaction security state is not necessarily still safe. Business data rollback and credential handling must be differentiated by stage.

When distributed effects have been partially applied, the system must know exactly which services finished, which steps can be retried, and what is blocking login. Jobs must carry idempotency keys bound to the merge case and version so retries do not create extra credentials or links.

If mistaken identity or fraud is discovered after merge, prioritize protecting the account: revoke live sessions and capabilities, suspend related credentials, lock sensitive operations per policy, and escalate to incident response. Do not automatically "unmerge" by copying all credentials back to two accounts, because data may already have been accessed and old credentials may no longer be trustworthy.

Source history may be kept as a tombstone or investigative link by design. That historical link is not permission for old credentials to authenticate to the survivor. ID resolution for traceability and subject mapping for authorization must be kept strictly distinct.

## 14. Audit, notifications, and privacy

Audit logs must explain why the system accepted the merge and how each authentication path was handled. Useful fields include:

- Merge case, source, survivor, tenant, and merge direction.
- Requesting actor, approver if any, and executing service.
- Proof references for each account and policy version.
- Plan version, credential versions, and confirmed scope digest.
- Decision to keep, revoke, re-enroll, or block for each credential reference.
- Post-change epochs or session versions and revocation status.
- Completion status, errors, retries, and reconciliation.

Do not log passwords, password hashes, TOTP secrets, backup codes, private keys, recovery tokens, or session cookies. Credential references and statuses suffice to trace decisions without copying secrets to logging systems.

Notifications should be sent to channels evaluated as appropriate for both accounts, stating the merge direction, major authentication changes, and how to report if not requested by the user. Do not send merge tokens or full sensitive data in security notifications.

The plan display UI must also restrict information disclosure. Someone who has only signed in to the survivor should not see the full email, phone number, credentials, or private data of the source merely by knowing its account ID. Minimal info can be shown and expanded only after required proof has been verified.

## 15. End-to-end example: two accounts with different login paths

An has account A containing learning data, signing in with a password and TOTP. An loses the TOTP phone, then signs in to account B using an external provider. An requests to merge A into B.

The system does not use the matching email as a conclusion. It requires fresh proof of control over B and completion of policy-compliant recovery for A. Only then does the system create a merge plan with B as the survivor.

The illustrative plan requires setting a new password for B, enrolling a replacement factor, invalidating old recovery codes, and re-verifying the retained provider link. Any other passkeys or links, if present, are evaluated per credential. Plan scope and version are confirmed by An per workflow.

While An is enrolling the new factor, another request adds a factor to A. The version fence detects the change and forces the plan to be recomputed. The system does not ignore that new credential merely because the previously displayed list did not include it.

Once all conditions are met, the commit step re-checks both accounts, consumes the completion capability, and updates credentials according to plan. Old sessions slated for revocation lose validity; A ceases to be an independent login principal. Old tokens of A are not automatically exchanged for tokens of B.

After merging, An signs in under B's policy with accepted credentials. If sensitive privileges are involved, they remain subject to authorization evaluation and post-recovery restrictions. Control over two accounts does not automatically turn into new administrative privileges.

The core of credential conflict resolution is making proof-backed decisions for every login path, preserving the exact approved scope, and closing risky legacy paths. A completed merge must be able to explain which credentials authenticate the survivor, which credentials were revoked, and why no old secret accidentally opens broader access.

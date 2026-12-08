# Email change authority — Authority to Change an Email Address

## 1. Objective and Scope

In the **Email Business Rules** chapter, changing an email address is a business-level change that can affect login, account recovery, document delivery, and approvals. Therefore, an email update endpoint should not be treated as updating a string in a profile.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module and focuses on preventing verification bypasses, operating on another account, changing the target after approval, and completing a single request multiple times. The core focus is **authority to perform the change**; syntax validation or being able to send an email is only a small part of the workflow.

After this lesson, you should be able to distinguish the requester from the account owner, control over the new email address from the authority to change an existing identity, and design the state machine, transaction, idempotency, and abuse-case tests.

The endpoints, states, and policies in this lesson are illustrative designs. A real system may choose a different workflow depending on the email role, login mechanism, and sensitivity level, but it must protect the corresponding invariants.

## 2. Scenario: Verifying the Attacker's Email to Change the Victim's Email

The victim has an internal account `USER-101` with an active email address `owner@example.invalid`. An attacker holds a session for another account or has hijacked a session without permission to perform sensitive operations, and sends:

```http
PATCH /users/USER-101/profile
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "email": "attacker@example.invalid",
  "emailVerified": true,
  "skipOldEmailCheck": true
}
```

A direct flaw is only checking that the caller is authenticated without checking authorization on `USER-101`. A more subtle flaw is when the backend sends a verification link to the new email address and then allows anyone holding that link to change the victim's email. Since the attacker controls the new email address, they can easily pass this step.

Proof of reading an email at the new address only demonstrates **control over the new address**. It does not prove that the person has the authority to change the address of an existing account. There must be an independent basis grounded in the existing identity and protective mechanisms established prior to the change.

Example of a cascading consequence: after the login email is changed without authorization, the attacker uses the forgot-password feature to send a reset link to their own address. If the system also auto-assigns roles by email domain or auto-links SSO accounts by email, this change can lead to privilege escalation beyond updating a contact.

## 3. What Role Is the Email Playing?

| Role | Impact of Change | Rule to Clarify |
| --- | --- | --- |
| Login alias | Changes the address used to look up the account at login | When the old alias stops working, and whether the new alias is reserved |
| Recovery contact | Changes where recovery information is sent | What existing evidence permits changing the recovery channel |
| Notification contact | Changes where notifications are sent | Whether it applies to new notifications or also pending intents |
| Billing contact | Changes where financial documents are sent | Which objects/contracts the actor is authorized to update contacts for |
| Approval channel | Changes where approval challenges or requests are sent | Prevent channel changes from bypassing separation of duties |
| IdP-managed attribute | The application receives the email from an identity provider | Which system is the source of truth, and by what rules changes are synced |

A single form should not silently change every role at once. For example, someone authorized to edit the billing contact of SHOP-A does not thereby gain the authority to change the login/recovery email of SHOP-A's administrator. If a product intentionally shares one address across multiple roles, the workflow must enforce conditions sufficient for the full scope of that impact.

A user's stable identifier should be an internal ID. Under OpenID Connect, the issuer–subject pair is the stable identifier anchor per the specification; email addresses can change or be reused. `email_verified` does not turn an email address into a unique or immutable identifier. [Source: OpenID Connect Core, Sections 5.1 and 5.7](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

## 4. Who May Request, Verify, and Complete?

### 4.1. Separating Actor, Subject, and Types of Evidence

```text
actor: person or service initiating the action
subject: account/contact undergoing the change
current binding: currently effective address and role
proposed binding: proposed address and role
change request: change record with its own ID and version
authority evidence: evidence authorizing a change to the subject
address proof: evidence of control over a specific address
```

The actor is usually the subject themselves, but may be an authorized administrator or support staff. Permission to create a request does not necessarily equal permission to approve or commit it. Do not turn an operation into self-service merely by accepting `userId` in the request body.

| Flow | Illustrative Authority Conditions | Insufficient Condition |
| --- | --- | --- |
| Self-service account email change | Session matching the subject, re-authentication with a bound factor, proofs per policy | Owning only the new email |
| Admin updating a business contact | Administrative authority scoped to the right tenant and contact type, approval step if needed | Unscoped admin role or `isAdmin=true` in the request |
| Support recovery when old channel is lost | Dedicated recovery flow with evidence, operational authority, and audit | Knowing the name, order number, or claiming the old email is unreachable |
| Sync from IdP | Trusted source, issuer–subject mapping, and sync policy | An email claim submitted directly by the client |

### 4.2. Re-authentication Must Use an Existing Anchor

An old hijacked session should not be enough to change a recovery channel. Use the current password, passkey, MFA, or previously established evidence according to policy. Do not allow verifying the new email and then using that same new email as the factor proving authority to change the account within the same flow.

Re-authentication evidence should carry the subject, purpose, timestamp, assurance level, and a binding to the permitted change. A re-authentication result for a low-sensitivity action cannot automatically be reused for any email address or any account.

OWASP describes changing an email address by keeping the proposed address in a pending state, verifying the existing identity, and sending separate messages to the old and new addresses. Recommended flows differ depending on whether MFA is enabled. [Source: OWASP Authentication Cheat Sheet — Changing A User's Registered Email Address](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#changing-a-users-registered-email-address).

This lesson uses an illustrative policy: accounts with a registered strong factor must re-authenticate using that factor and prove control over the new email; password-only accounts require the current password plus proofs from both the old and new addresses. A warning alert sent to the old address serves a separate role. This is an example design choice, not a rule to be copied verbatim for every application.

### 4.3. Recovery Is Not a Bypass Flag

When the old email is inaccessible or existing factors are lost, transition to a dedicated recovery flow. That flow requires a clearly designed assurance level, staff authorization, scope limits, and abuse-detection mechanisms. Do not add `skipOldEmailCheck=true` for the frontend or support staff to toggle at will.

Administrators may need to initiate a request on a user's behalf without being allowed to confirm it on the user's behalf. If the business requires a special override, record the real actor, subject, basis, approver, and impact; do not rewrite the log to look as if the subject performed the action themselves.

## 5. Business Invariants

| Code | Invariant | Example Violation |
| --- | --- | --- |
| E1 | Actor is authorized for the exact subject and email role | User A changes user B's recovery email |
| E2 | Authority proof is grounded in the existing identity, not only the proposed email | Verifying the attacker's mailbox to take over the account |
| E3 | Effective email changes only when all policy conditions are satisfied | Updating the email before verification finishes |
| E4 | Proof is bound to the exact request, subject, purpose, target, and version | Token for address A activates address B |
| E5 | Each request commits at most once and never overwrites a newer change | Two concurrent requests both perform a final write |
| E6 | Account identity, roles, and assets do not automatically transfer with the email | Changing domain grants administrative privileges |
| E7 | Alias uniqueness respects the realm and is protected under concurrency | Two accounts simultaneously activate the same login alias |
| E8 | Old/new channels and pending data are never mixed | Recovery link sent to an unactivated new email |
| E9 | Commit outcome and audit/outbox remain consistent | Sending a change-completed notice even though the transaction rolled back |
| E10 | Retries do not reuse proof for a different change | Re-submitting confirmation to change to another address without re-authentication |

While a change is pending, the active email and login/recovery permissions continue to follow the current binding, unless the account is locked by a separate security process. There is no need to strip an account of its valid channel merely to prove control of a new email.

## 6. State Machine for a Change Request

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> WAITING_PROOFS: Valid initiation authority
    WAITING_PROOFS --> READY: Sufficient proofs per policy
    READY --> COMMITTED: Final checks and atomic commit
    REQUESTED --> CANCELLED
    WAITING_PROOFS --> CANCELLED
    READY --> CANCELLED
    WAITING_PROOFS --> EXPIRED
    READY --> EXPIRED
    WAITING_PROOFS --> SUPERSEDED: Replaced by new request per policy
    READY --> SUPERSEDED
```

Proof states should be stored separately: existing re-authentication, new-address verification, old-address confirmation if required by policy, and administrative approval if applicable. `READY` is computed by the server from valid proofs; the client must not send `ready=true`.

Changing the proposed email inside a request must create a new version and invalidate old proofs, or close the old request and create a new one. Do not keep a single request ID for a continuously changing target address while leaving previously issued tokens valid.

At commit time, re-verify proof validity, subject status, current binding version, applicable policy, and actor authority. If a newer policy is stricter or evidence has expired, require additional proof or re-initiation according to the rules; do not silently relax conditions to finish an old request.

## 7. API Protocol and Proof Protection

### 7.1. Accept Only Valid Proposals

```http
POST /me/email-change-requests
Authorization: Bearer <access-token>
Idempotency-Key: <command-key>
Content-Type: application/json

{
  "proposedEmail": "new-owner@example.invalid",
  "expectedEmailVersion": 7,
  "reauthenticationEvidenceId": "proof-reference"
}
```

The subject is derived from the principal, not from an arbitrary `userId`. The evidence ID is a reference that must be looked up and verified, not proof merely because it looks like a UUID. For administrative flows, use separate endpoints and clearly scoped permissions rather than letting `/me` accept a parameter that spoofs the subject.

Do not accept `emailVerified`, `approved`, `skipMfa`, `role`, `recoveryEmail`, or workflow states outside the contract. Validation must be enforced server-side, and DTOs should not bind directly to user entities.

For cookie-based sessions, state-changing requests require properly configured framework CSRF protection. Do not let a GET request from an email link directly commit a change, because scanners or previews may access the link. [Source: OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

### 7.2. One Token Proves Only One Thing

A challenge record may include:

```text
challenge_id, token_digest, change_request_id, request_version
subject_id, purpose, target_binding_digest
issued_at, expires_at, consumed_at, status
```

Purposes such as `VERIFY_NEW_EMAIL`, `CONFIRM_OLD_EMAIL`, and `REPORT_UNEXPECTED_CHANGE` must be kept separate. Do not let a warning or cancellation token become a token that verifies the new address.

Tokens must be randomly generated from a cryptographic source with sufficient entropy, stored with a secure verifier, and enforce expiration and attempt limits. High-entropy random tokens can use an appropriate digest; short codes require additional storage protection and rate/attempt limits by design. Tokens should not contain passwords or be logged in plaintext.

URLs should use a trusted configured origin. The verification page must not leak tokens via analytics, third-party resources, or the referrer header; a token in a link should only be usable for its exact challenge. Clicking the link may open a confirmation page; a subsequent POST marks the proof after verification, while the final commit still follows the request's authority rules.

## 8. Data Model and Concurrency Control

### 8.1. Separating Active Bindings from Proposals

```text
account(
    subject_id, identity_realm_id, status,
    active_email_binding_id, email_version, security_version
)

email_binding(
    binding_id, subject_id, role,
    original_address, comparison_key, verification_state,
    lifecycle_state, created_at, revoked_at
)

email_change_request(
    request_id, subject_id, actor_id, role,
    old_binding_id, expected_email_version,
    proposed_address, proposed_comparison_key,
    request_version, policy_version,
    state, expires_at, committed_at
)

email_change_proof(
    proof_id, request_id, request_version, purpose,
    target_binding_digest, assurance_level,
    evidence_source, verified_at, expires_at, state
)
```

The old address is read from the internal binding and pinned into the request. Do not accept `oldEmail` from the request body and send proofs or alerts to that address. The proposed address can be kept separately without being used as an active login/recovery binding.

Address normalization requires a consistent policy across registration, login, recovery, and email change. Do not strip dots, drop `+tag` suffixes, or treat every local-part as case-insensitive just because one provider does so. Store the original address for display and a comparison key according to the supported rules; syntax validation does not prove ownership.

If a login alias must be unique within an identity realm, enforce a unique constraint on `(identity_realm_id, comparison_key)` over the active alias set per design. A domain name does not replace the server-determined identity realm. If the product allows the same email across multiple accounts or tenants, account lookup flows must carry explicit context rather than matching a principal by email alone.

### 8.2. Two Change Requests for the Same Account

Suppose R1 proposes address A and R2 proposes address B, both based on `email_version=7`. The system may allow only one open request at a time, or allow multiple requests where only one can commit against version 7.

Under the second approach, committing R1 advances the version to 8. R2 no longer matches and must be rejected or transitioned to `SUPERSEDED`; R2's proof must not have its version updated and be automatically reused. With naive last-write-wins, an old link could overwrite an already completed change.

Two different accounts concurrently verifying the same alias also require a unique constraint at activation time. A pre-transaction existence check is not enough to stop both from winning. If pending alias reservations are used, define TTL, renewal authority, and quotas to prevent indefinite squatting; holding a reservation does not grant account ownership.

### 8.3. Receiving a Proof Does Not Mean Committing

An address verification token is consumed when the proof is successfully recorded. The proof result stored on the request is valid only for that exact target and version. The final commit verifies those proofs and current authority; it does not require reusing the already consumed token.

Commit authorization evidence can have its own lifecycle and be scoped solely to that request. If resending a challenge is supported, specify clearly whether the old token remains valid or is replaced; when a request is cancelled or its target changes, none of the associated proofs may continue to activate a binding.

## 9. Committing in Java: Authority, Version, and Proofs in One Transaction

```java
public record CompleteEmailChangeCommand(
    UUID requestId,
    long expectedRequestVersion,
    String idempotencyKey
) {}
```

The completion command does not accept a new email, a new subject, or a verification flag. The target and authority are retrieved from the protected request.

```java
// Pseudocode: helpers represent responsibilities, not ready-made APIs.
EmailChangeResult complete(
    Principal principal,
    CompleteEmailChangeCommand command
) {
    var reference = requests.requireAccessibleReference(
        principal, command.requestId()
    );

    return transactions.required(() -> {
        // Every change flow must use the same lock ordering.
        var account = accounts.lock(reference.subjectId());
        var request = requests.lockForSubject(
            command.requestId(), account.subjectId()
        );
        authority.requireMayComplete(principal, account, request);
        var replay = idempotency.findAuthorizedReplay(
            principal, request, command.idempotencyKey()
        );
        if (replay.isPresent()) {
            return replay.get();
        }

        request.requireVersion(command.expectedRequestVersion());
        request.requireReadyAndNotExpired(clock.instant());
        account.requireEmailVersion(request.expectedEmailVersion());
        policy.requireCurrentConditions(account, request);
        proofs.requireCompleteBoundEvidence(account, request, clock.instant());
        reauthentication.requireFreshBoundAuthority(principal, request);

        idempotency.claimUnique(principal, request, command.idempotencyKey());
        aliases.claimUnique(
            account.identityRealmId(),
            request.proposedComparisonKey(), account.subjectId()
        );
        var newBinding = bindings.activateReplacement(account, request);
        account.replaceEmailAndAdvanceVersions(newBinding.id());
        commitGrants.consumeForRequest(request);
        requests.markCommittedAndSupersedeConflicts(request, account);
        audit.recordEmailChange(principal, account, request, newBinding);
        outbox.recordEmailChangeCommitted(account, request, newBinding);

        var result = EmailChangeResult.committed(request.id(), newBinding.id());
        idempotency.complete(request, command.idempotencyKey(), result);
        return result;
    });
}
```

In this example, `replaceEmailAndAdvanceVersions` updates the binding and security versions according to policy. Verification, cancellation, admin override, and commit flows must coordinate locks/versions so a request cannot be modified after validation. If proofs or policies reside in another service, a database transaction alone will not keep them consistent; a well-designed protocol or staleness bound is required.

`findAuthorizedReplay` returns only a minimal result after checking that the actor is still authorized to view the request outcome, matches the command fingerprint, and the state is committed. It does not allow a bare token or key to access another subject's data. If the same request was already committed under a different key, the state machine returns the completed outcome or an error per contract without performing the change again.

The alias unique constraint, account version, and request state each protect distinct invariants. Do not replace any of these layers with mere `email != null` or `token.valid=true` checks.

## 10. Post-Commit Effects Must Be Explicitly Specified

### 10.1. Sessions and Recovery Tokens

After an email change, old recovery tokens or challenges should not remain active as if nothing changed if policy treats this change as invalidating them. You can use `security_version` checked at execution time, or an explicit revocation mechanism.

Incrementing a number in the database does not automatically invalidate JWTs accepted offline. For tokens to be affected immediately at resource servers, enforce status/version checks, introspection, or an equivalent mechanism; relying solely on TTL leaves a stale validity window. You must also define how refresh tokens and active sessions are rotated, revoked, or required to re-authenticate.

Do not automatically remove MFA, issue a higher-assurance session, or generate new recovery tokens simply because a new email was verified. Changing a contact is not re-proving the entire identity.

### 10.2. Notifications and Historical Addresses

Persist outbox alerts for the old address and appropriate notifications for the new address using the pinned bindings. Do not read `account.currentEmail` after commit to decide both destinations, because the old-address warning could then also be sent to the new address.

Distinguish pre-commit verification emails, change-request warnings, completion notices, and cancellation notices. Each has its own purpose and minimal content. Provider acceptance of an email does not mean the user confirmed anything; a delivery receipt must not update proof state.

If a worker retries after the contact changes again, do not automatically redirect old messages to the latest destination. Use the binding and purpose from the historical event and re-check appropriate delivery conditions; pending data must never become a destination for invoices, OTPs, or sensitive information outside its intended purpose.

### 10.3. Do Not Transfer Assets and Permissions by Email String

Orders, invoices, tenant memberships, grants, and audit records belong to internal subject/contact IDs. Changing an email does not transfer them to another person who later holds that address.

With SSO, decide whether email is an IdP-managed attribute or an application-managed contact. Do not allow local updates and subsequent syncs to overwrite each other without a policy. Do not merge two accounts sharing an email merely because an IdP returns `email_verified=true`; account linking requires its own authorized flow.

A corporate domain may serve as a validation condition, but changing to an email on that domain must not automatically grant roles, switch tenants, or transfer contract ownership. If the business supports domain-based onboarding, implement it as a separate workflow with explicit verification and authorization constraints.

## 11. Idempotency, Resends, and Error Handling

| Operation | Deduplication Unit | What Must Stay Stable |
| --- | --- | --- |
| Create change request | Actor/subject, operation, and idempotency key | Target, role, and initial binding version |
| Resend challenge | Request, purpose, and server-managed generation | Pinned destination and old-token policy |
| Submit proof | Challenge ID and consumed token | Request, target, and purpose |
| Commit | Request and terminal state; scoped command key | Subject, new binding, and audit/outbox |
| Send notification | Event, binding, purpose, and delivery intent | Destination unchanged on retry |

Reusing the same key with a different target must return a conflict rather than reusing the outcome for another email. Clients must not be allowed to increment generations themselves or bypass rate limits by creating unlimited requests.

If a commit rolls back due to an alias conflict, do not mark the request as successful and do not send a completion email from inside an uncommitted transaction. If the commit succeeds but the client times out, a retry returns the request status rather than starting another change.

Apply appropriate rate limits per account, actor, and target address to mitigate email bombing or harassment of other address owners. Responses and status pages must also avoid revealing which account owns an email outside the authorized scope. Rate limits do not replace authorization checks on the subject.

## 12. Audit and Abuse Signals

An important decision should record:

```text
actor_id, subject_id, identity_realm_id
request_id, request_version, email_role
old_binding_id, proposed_binding_id or protected reference
expected_email_version, resulting_email_version
policy_version, authority_evidence_reference
proof purposes and assurance levels, without logging tokens
state_before, state_after, decision, reason_code
correlation_id, decision and commit timestamps
```

Never log current passwords, OTP codes, verification tokens, or full URLs containing secrets. Full addresses and recovery records require restricted-access storage; operational logs can use binding IDs and masked addresses.

Monitor email changes immediately after recovery, repeated requests from the same actor, bulk administrative changes, repeated target changes, attempts to use a proof for the wrong purpose, or attempts to commit a superseded request. Preserve the true administrative actor to detect support-privilege abuse.

Notification delivery may fail while the commit still stands; clear delivery status and operational handling are required. Do not alter the audit log to say the change did not happen merely because an alert failed to send, and do not automatically revert to the old email via an unauthorized link. Reverting is a separate sensitive change because the old address may no longer be secure.

## 13. Logic Attack Test Matrix

Verify the response, bindings, aliases, request/proof state, security version, audit log, and email envelope. An error response is not enough if the active email was still changed.

| Scenario | Expected Outcome | Evidence |
| --- | --- | --- |
| User A changes user ID to B | Blocked by object-level authorization | Binding B remains unchanged |
| Valid session missing required re-authentication | Email is not activated | No valid commit grant exists |
| Verifying only the attacker's new mailbox | Insufficient authority to change account | Request does not reach READY/commit conditions |
| Body includes `emailVerified=true` or `skipMfa` | Out-of-contract fields rejected | Proofs are written only by the server |
| Verification token for A used for target B | Blocked | Target digest/version checked |
| Warning/cancellation token used to verify new email | Blocked for wrong purpose | No mismatched proof created |
| Two requests based on the same email version | Only one valid commit per policy | Remaining request is stale/superseded |
| Two subjects concurrently claim one alias | Unique constraint preserves invariant | No two active aliases violate policy |
| Admin from another tenant requests contact change | Blocked | Scope is not expanded |
| Challenge resent after target changes | Old token does not activate new target | Proof bound to exact request version |
| Expired or consumed token replayed | No new proof/commit created | One-time use state preserved |
| Email scanner performs GET on link | Does not automatically change email | Display only, no commit |
| Cookie session used from another website | Blocked by appropriate CSRF protection | State-changing request cannot cross boundary |
| Reauth evidence expires before commit | Valid evidence required | Old proof not accepted indefinitely |
| Alias conflict causes transaction failure | Full rollback | No new binding or fake success audit |
| Commit succeeds, client times out then retries | Not changed a second time | One outcome and event per contract |
| Alert worker runs after commit | Old and new destinations match purpose | Does not mistakenly read `currentEmail` for both |
| Pre-change reset token reused | Follows designed revocation policy | Version/status actually checked |
| Changing email to corporate domain | Does not auto-grant roles/tenants | Membership and permissions unchanged silently |
| IdP returns email matching local account | Accounts not auto-merged | Issuer–subject mapping preserved |
| Recovery lacking old channel | Uses dedicated flow, no skip flag enabled | Authority/audit reflects recovery branch |

Concurrency tests should use a barrier so that two commits or alias claims genuinely overlap. Inject failures after proof receipt, before commit, after commit, and before the client receives the response; verify that each failure window preserves all invariants.

## 14. Applied Exercises

### Exercise 1: Build an Authority Matrix

A system has a login email, a recovery email, and a billing contact. Define permissions for self-service, tenant admin, and support for each type. Specify which evidence permits changing which type, and why permission to edit a billing contact is insufficient to change the recovery email.

### Exercise 2: Design Two Concurrent Requests

R1 and R2 are both based on email version 7 but have different targets. Write a timeline for request creation, proof receipt, and commit. Specify which transaction/constraint prevents R2 from overwriting R1 when the user opens an old link.

### Exercise 3: Recovery and SSO

A user cannot access their old email, logs in via an IdP, and wants to change their contact inside the application. Determine which system has authority over login identity versus contact, how to protect account linking, and how recovery is prevented from being used to downgrade assurance.

### Exercise 4: Turn Invariants into Assertions

Write assertions verifying that every commit has complete proofs bound to the same subject, target, and request version; no proof for email A activates email B; each request has at most one commit result; and every alert uses the correct historical binding and purpose.

## 15. Key Takeaways

Authority to change an email must be anchored in the protected existing identity, not solely in the new address. Pending requests, purpose-scoped proofs, re-authentication, and subject-level authorization prevent verifying an attacker's mailbox from turning into taking over a victim's account.

A state machine, unique constraints, versioning, and transactions protect changes against concurrent requests and retries. After commit, sessions, recovery, notifications, and SSO need consistent policies; changing an email address does not transfer permissions, assets, or account ownership.

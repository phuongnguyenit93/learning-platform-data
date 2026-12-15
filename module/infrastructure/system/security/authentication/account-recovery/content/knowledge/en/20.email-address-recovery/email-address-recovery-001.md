# Recovery workflow when forgetting the registered email or losing mailbox access

## 1. Objectives and scope

In the **Email Address Recovery** chapter, the **Lost email address workflow** lesson presents how to return users to the right account when they cannot remember their registered email or can no longer use their old mailbox. This lesson belongs to the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module: designing secure recovery when losing a password, MFA, passkey, or authentication device, through risk assessment, single-use tokens, identity verification, anti-abuse controls, and session controls.

An email address can simultaneously serve as a login identifier, a notification destination, and a channel for receiving password reset links. Therefore, changing the email can transfer the authority to receive future recovery secrets. A feature that appears to merely update contact information can become an account takeover vector.

After this lesson, learners should be able to explain:

- How to distinguish finding a lost login identifier from replacing a lost email channel.
- Which evidence authorizes continuation, and which evidence only assists routing or risk evaluation.
- How to separate account-owner verification, new-mailbox verification, and the authority to apply the change.
- How to bind tokens to transactions, handle concurrency, invalidate sessions, and send post-recovery notifications.
- When to escalate to manual handling or terminate without being able to recover yet.

The states, APIs, data structures, and timeframes below are **an illustrative design**. They must be tailored to the account type, takeover impact, and actual architecture; they do not claim that a system satisfies a specific NIST assurance level.

## 2. Classify the incident accurately before requesting evidence

### 2.1. Three scenarios easily lumped together

| Scenario | What does the user still have? | Target outcome |
| --- | --- | --- |
| Forgot the registered email address | May still have a passkey, username, active login session, or backup channel | Identify the right account and help log back in; changing the email may not be necessary |
| Remembers the email but lost access to the mailbox | May still have a password, MFA, or recovery codes | Replace the email address after sufficient proof of account ownership |
| Suspected compromise of the mailbox or account | Previously trusted channels may be controlled by someone else | Handle the incident, remove unauthorized access, and then restore a safe contact channel |

For example, Lan does not remember whether she used her personal or work address to register, but still has a passkey on her phone. The system should let Lan log in with the linked credential and check her email in settings. There is no need to force Lan to re-verify with identity documents just for forgetting an identifier.

Conversely, Minh remembers his exact work address, but he has left the company. Sending a code to that address will not resolve the incident. Minh needs to use another registered method or a recovery workflow with appropriate assurance to attach a new email.

### 2.2. Separate stable identity from the email address

A simple model:

```text
account_id:       stable internal identifier
login_email:      mutable login attribute
notification:     set of established notification channels
authenticators:   password, passkey, TOTP, security key...
recovery_methods: backup codes, recovery channels or contacts...
```

Ownership of learning data, billing, and activity history is bound to `account_id`, not directly to the current email string. Changing the email must not create another account, transfer data to the wrong person, or automatically merge accounts.

For federated login, use the verified provider identifier mapping, such as the issuer and subject pair in OIDC. Do not automatically link accounts solely because a user-entered email matches an email in another profile. Receiving an email address from an unverified flow is also not proof of a federated relationship.

## 3. Security invariants of the workflow

The illustrative design maintains the following conditions across all branches:

1. **Knowing account information is not sufficient to control the account.** Name, old email, and order ID may help locate a profile but do not grant recovery authority on their own.
2. **Controlling the new mailbox does not prove ownership of the old account.** Any requester can own a new address.
3. **Changing the email does not automatically reset the password or remove MFA.** Each sensitive change requires its own authority; combined transactions must be explicitly allowed by policy.
4. **An existing session is not sufficient on its own to change the recovery channel.** A session may be stolen or left open on a shared machine.
5. **Transaction state and evidence are decided on the server.** The client must never self-assert `owner_verified=true` or swap `account_id` at the final step.
6. **Each confirmation grant serves exactly one purpose and destination.** An email verification token must not become a login token, an MFA removal token, or a token to change to a different email.
7. **A transaction can be applied successfully at most once.** Retries or two concurrent requests must not produce two different outcomes.
8. **Without sufficient evidence, recovery does not proceed.** Waiting periods and staff agreement do not substitute for missing evidence.

These invariants serve as the design criteria for this lesson. When adding a shortcut for customer support or a new feature, verify whether that path still preserves them.

## 4. Threat model

Assets to protect include login access, recovery email, MFA, access sessions, private data, and account availability.

| Attacker behavior | Weakness that can be exploited | Decision in the illustrative design |
| --- | --- | --- |
| Trying many names, phone numbers, or emails | Responses reveal whether an account exists | Neutral public responses; rate-limit lookups and restrict information disclosure |
| Possessing a leaked password but lacking MFA | The "lost email" branch bypasses the missing factor | Apply recovery policy corresponding to the account's assurance level |
| Stealing a login cookie | Changing email requires only an open session | Require re-authentication using an appropriate linked method |
| Persuading staff with public data | Support can overwrite the email arbitrarily | Evidence-based workflow, approvals, and scoped operational permissions |
| Changing the target email after verification | Evidence is not bound to the new value | Bind evidence to the destination and transaction version |
| Reusing a link or sending parallel requests | Checking and updating in two separate steps | Consume token and transition state atomically |
| Retaining sessions after the victim recovers | Only changing the email, missing old sessions | Invalidate access according to policy and security epoch |
| Regaining control of the old email after the change | An "undo" link directly restores old authority | Accept reports, investigate, and re-verify before making further changes |

Someone who already controls the old mailbox can both read notifications and dispute legitimate requests. Therefore, notifying the old address is a detection signal, not an absolute veto right in all situations.

## 5. Evaluating remaining evidence

### 5.1. Evidence must exist prior to the recovery request

The value of a method comes from an already-established relationship with the account. A phone number, backup email, or passkey just added within the unverified request itself cannot prove that relationship.

| Usable remaining method | What can it contribute? | Limitations to handle |
| --- | --- | --- |
| Registered passkey or security key | Proves control of a credential linked to the account | Verify the full assertion; require user verification when policy requires it; consider potential device loss |
| Registered password and TOTP | Re-authentication using existing factors | Do not allow TOTP to be replaced by a newly entered address; check for signs of compromise |
| Issued recovery codes | Evidence within the scope granted to the codes | Single-use; the combined evidence must still satisfy the account's policy |
| Previously verified backup channel | Receives a challenge per recovery policy | Consider SIM swap, reassignment, time of change, and dependency on the lost mailbox |
| Active login session | Locates the account and provides context | Requires re-authentication for sensitive changes; do not assume a long-lived session is safe |
| Familiar device, IP, or activity history | Risk assessment signal | Can change or be spoofed; does not replace proof of credential control |
| Identity documents | Can support matching in an appropriate workflow | Requires a verifiable link to the existing account; a standalone document photo is insufficient |

When using a passkey as MFA, check user verification according to policy and verify the corresponding flag on the server. A user merely tapping to show presence does not constitute a second factor on its own. Changing authentication factors must also be treated as a high-risk operation, with re-authentication and notification. Reference [OWASP Multifactor Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html).

### 5.2. Do not combine weak signals into strong evidence

Full name, date of birth, and profile picture can all be scraped from a single public profile. Those three pieces of information do not create three independent sources of evidence.

Similarly, a backup email that automatically forwards to a compromised mailbox is not independent of that mailbox. Two passkeys synced via the same platform account may both be affected if the platform account is compromised. Simply having two different labels does not mean they are independent in risk.

Example policy decisions for a learning service:

- User still has a valid passkey and no anomalous signals: allow the self-service branch after appropriate re-authentication.
- User still has a password but lacks mandatory MFA: route to the factor recovery workflow; do not change the email with a password alone.
- User has a recovery code: verify the code and additional conditions defined for that account type.
- User has no remaining established methods: route to manual handling if the service has a verification basis; otherwise, inform them that recovery is not currently possible.

NIST SP 800-63B-4 distinguishes methods such as stored recovery codes, codes sent during recovery, recovery contacts, and identity re-proofing. Choosing a combination depends on assurance requirements; a self-constructed decision table does not on its own demonstrate NIST compliance. Accounts that have never been identity-proofed cannot automatically use "document re-verification" as a basis. See [NIST — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery).

## 6. Branch A: forgetting the registered email address

The primary goal is to find a way to log in using an available method. Do not immediately collect a new email or identity documents.

### 6.1. Start from methods the user still controls

Suggested order for the UI:

1. Allow using a passkey if the system supports logging in without entering an email. The server verifies the credential and maps it to the linked `account_id`.
2. Allow using a username or another login identifier if the product already supports it.
3. Guide users to check their password manager or their own devices; do not ask them to upload their password vault to the service.
4. If an established recovery channel exists, challenge that channel before disclosing corresponding account information.
5. If the account still cannot be identified safely, open a support case with the minimum information needed for matching.

Do not build an account lookup feature by public display name that returns a list of emails. Similarly, when one phone number is associated with multiple profiles, do not turn it into a public account directory.

### 6.2. Control hint disclosure

For example, a hint like `l***@example.com` can still leak the relationship between a user and the service, an organization name, or a personal domain. Masking part of the email alone does not eliminate privacy risk.

In this design, the unauthenticated entry point only replies:

> If the information matches an established method, the system will send next-step instructions through the corresponding channel.

Only after the user passes the appropriate level of verification should necessary hints be displayed. The full email can be viewed in settings after login and according to sensitive-information access policy.

Do not send account identity details to an arbitrary contact email just because the requester proved they can read that mailbox. Proving control of an unlinked mailbox still does not link that mailbox to the target account.

## 7. Branch B: losing access to the old mailbox

The flow below assumes the email needs to be replaced and the account can be identified safely. The system must still verify ownership before allowing recovery authority to be transferred.

### Step 1 — Accept the request, do not modify the account yet

The UI asks which methods the user can still use: passkey, authenticator device, backup code, or an established recovery channel. Do not ask for all sensitive data right on the first screen.

The public entry point may return `202 Accepted` with neutral content. A random receipt ID only helps track intake; it does not grant permission to view the current email, select an account, or confirm changes. The account-exists branch and account-does-not-exist branch must avoid observable differences in content, status code, and processing time.

Avoid sending emails synchronously on the public response path. Queues can help reduce timing differences, but overall observable behavior still needs evaluation; adding random delay does not solve all leakage channels on its own. Uniform response principles and automated-request throttling are covered in [OWASP Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

### Step 2 — Verify the account owner according to policy

The server selects checks from linked methods, validates evidence, and evaluates risk. The client only provides challenge data and never decides which method may be skipped.

For WebAuthn, use an appropriate verification library instead of manually checking a few JSON fields. The result must belong to a credential linked to the right account; the challenge must match the transaction, still be valid, and satisfy origin, RP ID, signature, and user verification conditions per policy.

If the user must also recover MFA, the transaction requires separate authority for that. Do not let a "lost email" label become a blanket permission to replace all factors.

### Step 3 — Issue a narrowly scoped recovery grant

After sufficient evidence is provided, issue a short-lived, server-managed `recovery_grant` authorized only to propose and complete an email change for that specific `account_id`. When the user chooses a new email, the grant and subsequent evidence must bind to that exact destination.

The grant must not be used to read private learning data, export invoices, create API keys, disable MFA, or change the password outside the approved scope. Do not convert an unverified support-case cookie into a regular login cookie.

### Step 4 — Collect and verify the new email

Validate format using an appropriate tool, applying the same email comparison policy as registration and login. Store the new email in a pending state, then send a challenge used solely to verify that mailbox.

The challenge binds to the following set of values:

```text
purpose = VERIFY_RECOVERY_DESTINATION
request_id + account_id + pending_email_key + destination_version
```

If the user edits the new email, increment `destination_version`, invalidate evidence and tokens from the previous destination, and then verify again. Do not keep an `email_verified=true` flag when the destination string has changed.

### Step 5 — Notify and handle a waiting period if applicable

Send notifications via established channels still appropriate under the risk model. The old address may receive an alert when changing the email, but if the user has lost that mailbox, do not require them to confirm from that same mailbox to proceed.

OWASP describes the normal email-change workflow with re-authentication, pending new email, and notification or confirmation via the involved addresses. When the old mailbox is lost, a separate recovery branch with alternative basis is required; do not simply delete the old confirmation step while keeping the same trust level. Reference [OWASP — Changing a User's Registered Email Address](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#changing-a-users-registered-email-address).

For high-impact accounts or when anomalous signals appear, the design may require a waiting period or additional approval. During this time, the old email remains the active data; the new email must not yet be used to receive password resets.

### Step 6 — Re-evaluate and apply atomically

Before applying, re-check transaction expiry, evidence, eligible completion time, security version, and dispute signals. If security conditions have changed, do not mechanically apply an old decision.

Only when all conditions hold simultaneously should the system update the email, consume the confirmation authority, invalidate related old grants, and record the event. Mandatory data mutations must occur within an appropriate transaction unit; outbound email delivery is handled via a separate reliable delivery mechanism.

### Step 7 — Re-authenticate and harden the account

The email-change transaction finishes without automatically issuing a full session from the mailbox verification token. The user returns to a login flow matching the post-recovery credential state.

If they also lost their password or MFA, perform those recovery steps only when separately authorized by policy. After regaining access to the account, guide them to review login methods, set up backup methods, and obtain replacement recovery codes if needed.

## 8. State diagram and transition conditions

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> OWNER_VERIFIED: Evidence satisfies policy
    RECEIVED --> MANUAL_REVIEW: Further review needed
    MANUAL_REVIEW --> OWNER_VERIFIED: Evidence accepted
    MANUAL_REVIEW --> REJECTED: Insufficient basis
    OWNER_VERIFIED --> DESTINATION_PENDING: Attach new email
    DESTINATION_PENDING --> DESTINATION_VERIFIED: Verify exact destination
    DESTINATION_VERIFIED --> COOLDOWN: Policy requires waiting period
    DESTINATION_VERIFIED --> READY: No wait required
    COOLDOWN --> READY: Wait elapsed and re-evaluation passed
    READY --> COMPLETED: Apply atomically
    DESTINATION_VERIFIED --> DESTINATION_PENDING: Change proposed email
    COOLDOWN --> DESTINATION_PENDING: Change email and reset conditions
    READY --> DESTINATION_PENDING: Change email and revoke old authority
    RECEIVED --> CANCELLED
    OWNER_VERIFIED --> CANCELLED
    DESTINATION_PENDING --> CANCELLED
    DESTINATION_VERIFIED --> CANCELLED
    COOLDOWN --> CANCELLED
    READY --> CANCELLED
    RECEIVED --> EXPIRED
    OWNER_VERIFIED --> EXPIRED
    DESTINATION_PENDING --> EXPIRED
    DESTINATION_VERIFIED --> EXPIRED
    COOLDOWN --> EXPIRED
    READY --> EXPIRED
    READY --> MANUAL_REVIEW: Dispute or new risk detected
    COMPLETED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    REJECTED --> [*]
```

The diagram describes the primary transitions. Every non-terminal state, including `MANUAL_REVIEW`, has a lifetime limit and can be cancelled per policy. Expiry checks are enforced on every operation, regardless of whether a background job has already flipped the label to `EXPIRED`.

These states reside exclusively on the server. Public APIs must not return details indicating that a receipt ID corresponds to an account with MFA or revealing any address. Detailed endpoints serve only subjects holding an appropriate grant or authorized staff.

Even a `READY` state alone is not sufficient on its own to allow changing the email. The final condition is that all evidence and constraints remain valid at commit time. Significant account changes can require the transaction to re-verify or be cancelled.

## 9. Data model and constraints

### 9.1. Recovery transaction

```text
EmailRecoveryRequest
  id                         random identifier of the transaction
  tenant_id                  organization scope if applicable
  account_id                 attached only after identifying the right account
  state                      server-side state
  request_version            version to prevent concurrent overwrites
  account_security_epoch     snapshot of the account's security version
  owner_evidence_ref         reference to checked evidence
  owner_verified_at          timestamp of verification
  pending_email_original     new email for display and delivery
  pending_email_key          comparison value per policy
  destination_version        version of the destination
  destination_verified_at    timestamp when exact destination version was verified
  allowed_after              earliest time commit is allowed
  expires_at                 final expiration of the transaction
  policy_version             policy applied
  approved_scope             email change only or separately approved scopes
  completed_at / cancelled_at completion or cancellation timestamp
```

`owner_evidence_ref` references protected verification results and does not store passwords, raw TOTP, or document images in application logs. If storing supporting documents is necessary, use a separate store with access controls, encryption, and an appropriate retention period.

`request_version` coordinates updates to a single request. `account_security_epoch` reflects security changes across the entire account. They solve two different problems; do not use a single shared `verified` flag for both.

### 9.2. Challenge token

```text
RecoveryChallenge
  id
  request_id
  account_id
  purpose
  destination_version
  destination_key
  token_digest
  created_at / expires_at
  consumed_at / revoked_at
  failed_attempts
```

All critical binding fields reside in the server record. A random token containing no embedded data can still be tightly bound by looking up the right record and checking all conditions.

If choosing a signed self-contained token, the system still requires single-use tracking, revocation, and transaction state. A valid signature alone does not prove the token has not been used or that the target email has not changed.

### 9.3. Consistent email rules

Emails require a representation for display and a documented comparison form. The domain part is typically lowercased; do not strip dots or `+tag` suffixes for all providers automatically. Define a clear policy for local-part, Unicode, and internationalized domains, applied identically during registration, login, and recovery. Reference [OWASP Email Validation and Verification](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html).

In the illustrative model, the database enforces a unique constraint on `(tenant_id, email_key)` for active login emails. If a product allows multiple accounts to share one email, a different explicit account-selection model is needed; do not apply this constraint arbitrarily.

When the new email already belongs to another account, the workflow does not merge data and does not seize the email from that account. Inform the verified requester that this address cannot be used, while avoiding disclosing the identity of the other account.

## 10. Single-use tokens: generation, delivery, and consumption

### 10.1. Java example for generating a random token

The example uses Java 21, generating 32 random bytes and encoding them in URL-safe Base64. Storing a hash in the database applies to high-entropy server-generated tokens; it is not an example for hashing passwords or short PINs.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class RecoveryTokens {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder URL_ENCODER =
            Base64.getUrlEncoder().withoutPadding();

    private RecoveryTokens() {
    }

    public static String newToken() {
        byte[] value = new byte[32];
        RANDOM.nextBytes(value);
        return URL_ENCODER.encodeToString(value);
    }

    public static byte[] digest(String rawToken) {
        try {
            return MessageDigest.getInstance("SHA-256")
                    .digest(rawToken.getBytes(StandardCharsets.UTF_8));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
```

Conceptual usage:

```text
rawToken := RecoveryTokens.newToken()
digest   := RecoveryTokens.digest(rawToken)
store(digest, requestId, purpose, destinationVersion, expiresAt)
deliverThroughProtectedChannel(rawToken)
```

`SecureRandom` provides a cryptographically strong random number generator per [Java SE 21 — SecureRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html). Do not replace it with `Random`, timestamps, or sequential numbers. Do not manually seed it with predictable data.

The raw string only needs to exist in the mandatory delivery and verification components. Avoid printing tokens via `toString()`, request logs, telemetry, error messages, or support history. If the mail-sending queue must hold the raw token for retries, that payload is a secret: encrypt it, restrict read permissions, and purge it according to the delivery lifecycle. Storing only the digest in the challenge table does not protect a raw token copy lingering elsewhere.

### 10.2. Do not equate long tokens with short OTPs

A 32-byte random token has an entirely different search space than a six-digit code. Fast-hashing a six-digit code does not prevent exhaustive guessing if stored data is leaked.

If choosing a short manually entered code, design specifically for attempt limits, expiration, re-issuance, storage protection, and account-wide limits. Do not allow creating new transactions to reset an unlimited guessing budget. Parameters must match assurance requirements rather than blindly copying long-token storage.

### 10.3. One token, one purpose

For example, the same transaction may have separate grants:

| Purpose | What is permitted | What is prohibited |
| --- | --- | --- |
| `VERIFY_RECOVERY_DESTINATION` | Record control of the exact new mailbox | Logging in, removing MFA, or immediately changing the email |
| `COMMIT_EMAIL_RECOVERY` | Apply an eligible change with the matching grant and transaction | Changing to a different address or bypassing the waiting period |
| `REPORT_SUSPICIOUS_RECOVERY` | Report a suspicious request, triggering a review workflow | Automatically restoring the old email or taking admin control |

A grant cookie may be used instead of a separate commit token, but the scope and validation checks must remain equivalent. Do not reuse a single token across all rows of the table.

### 10.4. Email links must not modify the account via GET

Email security scanners may open links before the user does. In this design, `GET` only renders a screen without marking evidence complete or applying changes. The confirmation action uses `POST`, with appropriate protections, grant checks, and transaction bindings; scanners must not trigger a commit merely by loading the page.

The token-receiving page uses HTTPS, `Cache-Control: no-store`, `Referrer-Policy: no-referrer`, and avoids third-party resources. Configure proxies, access logs, and analytics tools not to log query strings or bodies containing tokens. Build URLs from a trusted configured origin, not from arbitrary `Host` headers; post-confirmation redirect targets must be restricted.

Cookie-based flows must protect state-changing requests against CSRF using appropriate framework mechanisms and architecture-appropriate origin checks. `SameSite` is an additional layer, and behavior when users open emails from outside the site must be considered. See [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

If the link is opened on another device without the grant, require continuing with a verified method or a specifically designed handoff mechanism. Do not strip account-owner binding solely to make cross-device operations more convenient.

## 11. Illustrative APIs and access control

| Endpoint | Authorized subject | Meaning |
| --- | --- | --- |
| `POST /recovery/email/requests` | Unauthenticated, with anti-abuse controls | Accept request; neutral response |
| `POST /recovery/email/requests/{id}/owner-proof` | Appropriate challenge context | Verify evidence; issue or update restricted grant |
| `PUT /recovery/email/requests/{id}/destination` | Appropriate recovery grant | Attach pending email; increment version when changing destination |
| `POST /recovery/email/requests/{id}/destination-confirmation` | Matching grant and purpose-bound token | Record control of new mailbox, consume token atomically |
| `POST /recovery/email/requests/{id}/commit` | Valid grant, commit scope, and satisfied conditions | Apply email change in an atomic transaction |
| `POST /recovery/email/requests/{id}/cancel` | Subject with cancellation authority | Terminate request, revoke related grants |
| `POST /recovery/email/reports` | Report token or appropriate intake channel | Accept suspicion report, do not auto-revert |

Having an ID in the URL path does not create access rights. On every request, the server verifies the relationship among grant, account, tenant, and transaction; do not rely on unguessable IDs in place of authorization checks.

The `commit` endpoint in this design does not accept a new target email from the request body. It only uses the verified pending email stored in the transaction record, thereby reducing the risk of last-second destination swapping.

Internal errors should be clear enough for operations, e.g., `STALE_SECURITY_EPOCH`, `DESTINATION_CHANGED`, `TOKEN_ALREADY_CONSUMED`. Client-facing responses are chosen based on the caller's verification level; do not expose all detailed codes at unauthenticated entry points.

## 12. Atomic application and preventing two requests from winning simultaneously

### 12.1. The check-then-update problem

The following approach has a race window:

```text
if token is unused:
    update email
    mark token as used
```

Two requests can simultaneously read "unused." If updating the email, consuming the grant, and invalidating sessions are not coordinated, the outcome can depend on last-write-wins ordering.

### 12.2. Commit transaction in pseudocode

This is pseudocode illustrating the invariants, not a copy-pasteable runnable service:

```text
commitEmailRecovery(callerGrant, requestId):
    validateRequestProtection()
    identity := verifyGrant(callerGrant)

    begin transaction
        # All security-modifying flows use the same lock order.
        account := lockAccount(identity.accountId)
        request := lockRecoveryRequest(requestId)
        now := trustedClock()

        require request.accountId == account.id
        require request.tenantId == identity.tenantId
        require identity.requestId == request.id
        require identity.scope allows COMMIT_EMAIL_RECOVERY
        require grantStillActiveInServerState(identity, now)
        require request.state == READY
        require now < request.expiresAt
        require now >= request.allowedAfter
        require ownerEvidenceStillSatisfiesPolicy(request, account, now)
        require destinationProofMatchesCurrentVersion(request)
        require account.securityEpoch == request.accountSecurityEpoch
        require policyAndRiskStillAllowCommit(account, request, now)
        require noUnresolvedDispute(request)
        require consumeCommitPermissionExactlyOnce(identity, request)

        # UNIQUE(tenant_id, email_key) is enforced by the DB on write.
        update account.loginEmail from request.pendingEmail
        increment account.securityEpoch
        mark request COMPLETED
        invalidateOutstandingRecoveryGrantsAndChallenges(account.id)
        invalidateSupersededEmailResetLinks(account.id)
        writeAuditEventWithoutSecrets(account.id, request.id)
        appendOutboxEvents(account.id, request.id, account.securityEpoch)
    commit transaction

    return completionReceiptWithoutLoginSession()
```

If there is a separate commit token, `consumeCommitPermissionExactlyOnce` checks the digest, purpose, expiration, and revocation status, then conditionally updates it within the same transaction. For a grant carrying commit authority, mark that authority as consumed using an equivalent mechanism. Confirming the new email in the preceding step also needs to consume the challenge and record proof within that step's transaction.

A uniqueness constraint violation or any error prior to commit must roll back the entire transaction. Do not partially change the email and leave the token reusable. If using optimistic locking instead of locks, check updated row counts and resolve conflicts for all related changes; merely adding a `version` column is not enough.

### 12.3. Two different requests for the same account

Suppose requests R1 and R2 both capture `security_epoch=17`, but propose two different emails. When R1 succeeds, the epoch becomes 18. R2 is no longer eligible because its security snapshot is stale, even if R2's token has not expired.

The system may limit an account to one active owner-verified request. However, **an unverified request must not cancel an already-verified request** merely because it is newer. Otherwise, outsiders could continuously submit requests to block a user from recovering.

### 12.4. Retries and idempotency

The network may drop after the DB commits but before the client receives the response. A repeated request from the same subject may receive a receipt of the recorded outcome instead of re-executing the change.

An idempotency key must be bound to the subject, transaction, and operation payload. Reusing a key with different content is rejected. Returning an existing receipt does not revive the token and does not bypass authorization checks when reading the result.

Notification emails sent via the outbox may be delivered multiple times. Consumers need deduplication keys by event and notification type. Repeated verification emails still carry the same authority that can be revoked or already consumed; receiving multiple copies of an email must not create additional confirmation rights.

## 13. Expirations, waiting periods, and disputes

### 13.1. Each timeframe serves a distinct goal

An illustrative configuration might use:

| Component | Example | Meaning |
| --- | --- | --- |
| New mailbox verification challenge | 15 minutes | Limits the window for using a leaked link |
| Re-authentication grant for final action | 5 minutes | Requires sufficiently fresh evidence at commit |
| Waiting period in high-risk branch | 24 hours | Creates an opportunity to detect and handle anomalous requests |
| Lifetime of a transaction with a wait | 48 hours | Bounds the lifecycle, including the waiting time |

These numbers illustrate timing relationships, not universal mandatory thresholds. If the waiting period exceeds the re-authentication grant, the user must re-authenticate after the wait ends. Do not silently extend short-lived tokens to match the waiting period.

`allowed_after` must be earlier than `expires_at`; all checks use a trusted server clock. Background jobs only assist cleanup and do not replace direct expiry checks at endpoints.

### 13.2. Silence is not confirmation

Receiving no response from the old email after 24 hours may happen because the mailbox was deleted, mail was blocked, or an attacker read and deleted the message. A waiting period does not turn a request lacking evidence into a valid request.

Objections must also be evaluated according to channel trustworthiness. A click from the old email may create a suspicious-activity case or hold the change for review per policy, but must not automatically transfer full control back to the old address. Abuse of reporting to cause denial of service must be controlled.

If providing cancellation via a bearer token in a notification, accept and mitigate the risk that whoever holds the mailbox can cancel. In this lesson's model, the report link only opens a review workflow; effective cancellation actions are controlled separately.

## 14. Sessions, credentials, and post-recovery notifications

### 14.1. Changing email does not automatically delete existing access

If an attacker still holds a refresh token or session cookie, they can continue accessing the account after the email is changed. The illustrative design for **recovery due to lost email channel** increments `security_epoch` and renders old sessions ineligible for continued use. This is a decision for this recovery flow; policies for normal email changes can be evaluated separately.

When using server-side sessions, check the security version and revocation status. When using JWT access tokens, deleting a refresh token does not make already-issued JWTs vanish. Enforcement is required where tokens are accepted, such as epoch checks, introspection, or an appropriate revocation list; if a residual validity window exists, it must be clearly defined.

In distributed systems, asynchronous revocation events may arrive late. Sensitive APIs need a reliable check gate so they do not continue allowing operations with an old epoch. If caching is used, explicitly design cache latency, invalidation, and behavior when status cannot be checked.

After the user logs back in, create a new session; do not upgrade a recovery grant cookie into a full session. OWASP notes regenerating the session ID on privilege level changes and invalidating the old session ID in the [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

### 14.2. Handling lost or suspected compromised factors

Losing a mailbox does not automatically mean all passkeys are compromised. Keep credentials with no evidence of compromise according to policy, and suspend or revoke those determined to be compromised.

If the incident includes a lost device, review credentials and sessions on that device. If enrolling a new factor is needed, use the approved recovery scope for factor attachment; do not let a newly verified email become permission to disable all MFA.

Review backup methods added or modified near the time of the incident. A newly appearing secondary email may be a trace left by an attacker, not independent evidence for recovery.

### 14.3. Stage-appropriate notifications

The design may issue distinct notifications upon valid intake, wait start, completion, and dispute detection. Contents include timestamp, change type, reporting instructions, and a safe access link. Do not put tokens, passwords, or identity documents into operational notifications.

Minimize sensitive details in emails sent to a mailbox reported as lost. Do not send the full new email if recipients at the old address do not need to know it. Notification policy must consider channel status and applicable assurance requirements rather than sending to a single address purely for convenience.

Successful email delivery does not prove the user read it. Delivery failure must also never skip verification steps or auto-rollback to an email that may be compromised. Record delivery status, apply bounded retries, and escalate to operations when needed.

## 15. Anti-abuse and manual support

### 15.1. Multi-dimensional rate limiting

An IP-only rate limit can hurt users sharing a network and is easily bypassed using multiple IPs. An account-only limit can be used to lock out a specific victim.

The design should allocate budgets for different operation types:

- Intake and case lookup: limit by source, device signals, provided identifier, and overall service traffic.
- Evidence attempts: limit by server-identified account or transaction and challenge type.
- Email sending: limit separately by account, recipient address, and time window; coalesce or drop reasonable duplicate requests.
- Manual handling: limit case creation, link related submissions, and control behavior that pressures staff.

Do not lock an account or revoke sessions solely because an unverified caller submitted a lost-email request. High-impact actions require proper justification to avoid turning recovery into a disruption tool.

CAPTCHA can assist against automation, but passing a CAPTCHA does not prove account ownership. Fallback methods must share security decisions so users or attackers cannot bypass controls via a less-protected endpoint.

### 15.2. Auditable support workflow

Support staff work on cases with clear states, permitted evidence types, and operation scopes. In this design, they do not directly edit the email column in the DB via a button that bypasses all checks.

A manual case must record:

1. How the target account was identified.
2. How the evidence relates to the account and from which source it was verified.
3. Remaining risks, such as the old email potentially being controlled by someone else.
4. Policy and scope of authority to be granted if approved.
5. Handler, additional approver if required by policy, and rationale for the decision.

For organizational admin accounts or high-value accounts, two independent approvers and a pre-established organizational governance process may be required. Having the requester provide a manager's name does not on its own establish a trusted recovery relationship.

Do not ask users to send passwords, private keys, TOTP seeds, or full sets of backup codes over support email. If a code is used as evidence, its submission and consumption must occur in a dedicated, controlled interface.

### 15.3. When evidence is insufficient

A pseudonymous account with no backup methods and no remaining credentials may have no way to reliably link the requester to the account owner. Documents the person just submitted prove they are a specific individual, but not necessarily that they own the pseudonym.

The appropriate outcome is to inform them that recovery is not possible with current evidence, offer acceptable supplemental paths if any exist, and keep the old account's data safe. Creating a new account per product policy does not mean transferring data or permissions from an account whose ownership has not been proven.

## 16. End-to-end examples

### 16.1. Has passkey, lost work mailbox

Lan registered with `lan@company.example` and already had a passkey on her personal device. After leaving her job, Lan can no longer receive mail at the company address.

1. Lan selects "No longer have access to email" and re-authenticates with her linked passkey.
2. The server identifies the right account, verifies the evidence, and issues a grant restricted to changing email.
3. Lan enters `lan.personal@example.net`; the system saves the pending destination and sends a verification challenge.
4. Lan confirms on the appropriate UI holding the grant; the token is consumed and evidence binds to the exact email version.
5. The server re-evaluates conditions; if policy requires a wait, it does not switch the address immediately.
6. Upon valid commit, the new email is applied, the epoch increments, old recovery authority is revoked, and a notification event is written to the outbox.
7. Lan logs back in with her passkey, checks backup methods, and reviews active sessions.

The message sent to the work address is an alert per policy, not a requirement for Lan to reopen a revoked mailbox. Lan also does not need to change her password if she did not lose it and there is no mandatory basis to change it.

### 16.2. Has password, lost both email and TOTP

Huy has the right password, but no longer has the old mailbox or the phone holding TOTP. Huy's account requires MFA.

The right password satisfies only part of the requirement. The system directs Huy to recovery codes or another established method. If none are available, the case may only proceed through a manual workflow satisfying policy; do not grant a new email and then use that new email to bypass the missing MFA factor.

If evidence suffices for a combined workflow, the server records the exact approved scopes, such as changing email and allowing re-enrollment of one factor. Each change still has corresponding conditions, audit, and notifications.

### 16.3. Old mailbox is controlled by someone else

Mai reports that her old address was compromised. An email-change request is pending, and a dispute report arrives from the old mailbox.

The system moves the dispute into review, checks independent evidence established prior to the incident, and restricts sensitive actions per policy. It neither infers that whoever clicked from the old email is definitely the account owner, nor assumes that the person requesting the email change is definitely legitimate.

After resolution, the system applies or rejects the request based on evidence. If recovery succeeds, review recent changes and remaining access rights to prevent whoever holds the old mailbox from using an unrevoked link to return.

## 17. Scenarios implementations must handle explicitly

| Scenario | Required behavior in the illustrative design |
| --- | --- |
| Unauthenticated user probes a non-existent account | Reveal no difference regarding profile or security methods |
| Only holds the new-email verification token | Cannot commit, log in, or remove MFA |
| Target email changes after verification | Prior destination evidence and related commit authority expire |
| Token resent or two confirmations race concurrently | Only one state transition takes effect |
| Two different requests race to commit for one account | Winning request invalidates the request based on the stale epoch |
| Client loses response after commit | Controlled retry, does not apply the change a second time |
| New email hits uniqueness constraint at write time | Entire transaction rolls back, does not merge accounts |
| Mail scanner opens link | GET does not consume authority or change email |
| Waiting period ends, but transaction also expired | Do not commit; requires continuation workflow or appropriate new request |
| Old session calls API after recovery | Rejected via revocation mechanism or published epoch |
| Unverified requests created continuously | Do not cancel valid transactions, do not lock the victim's account |
| Notification email delivery fails | Retry and record; do not skip verification or auto-revert |
| Staff asks for exception because requester claims urgency | Apply controlled exception workflow if any; do not lower evidence standards |

Operationally, track intake volume, step conversion rates, rejected requests, delivery failures, commit conflicts, and post-recovery takeover reports. Set targets for both legitimate user recovery rates and fraud incidents; boosting completion rates by reducing evidence requirements can make metrics look better while increasing risk.

Audit logs should contain internal identifiers, request ID, evidence types, policy version, state transitions, and actor. Operational logs avoid full emails when unnecessary; do not log secrets or identity documents. Access control and retention periods for audit logs are also part of the design.

## 18. Key takeaways

The lost-email workflow begins by identifying whether the user is missing a **login identifier**, **mailbox access**, or **account control**. All three issues may appear simultaneously, but a simplified shortcut must never be used to bypass missing security conditions.

The safe path keeps three outcomes separate: evidence of the account owner, evidence of control over the new email, and authority to execute a specific change. Only when all three remain valid and are bound to the same transaction does the system apply the email change, revoke related old authorities, and guide the user back into a protected login flow.

When sufficiently reliable evidence is unavailable, a "cannot recover yet" state protects the account owner far better than a shortcut that could grant access to the wrong person.

# Account Deletion — Secure Account Deletion

**Account deletion** is the process of terminating an account identity in a system and handling everything attached to it: sign-in capability, access sessions, credentials, identity provider links, personal data, and business relationships. This is a sensitive **account lifecycle** operation, not simply deleting a row from a `users` table.

Suppose An chooses **Delete account** in a shopping app. If the server deletes the `users` row while An's access token can still call APIs, the identity has not actually been disabled. If an account is deleted immediately upon a single HTTP request without verifying the requester, an attacker can destroy someone else's access. If the system allows re-registering with the same email and automatically attaches old orders, the new person can view data that does not belong to them.

Within the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, this lesson examines **account deletion from the perspective of authentication and trust boundaries**: who is authorized to request deletion, how intent is verified, how sessions and tokens are terminated, handling passwords/MFA/passkeys/certificates, preventing phishing and replay, and coordinating components so deletion leaves no vulnerabilities behind.

## 1. Distinguishing related operations

Products often use the word “delete” for several different states. Before designing, define the exact behavior the system commits to.

| Operation | Meaning | Sign-in Capability | Data |
| --- | --- | --- | --- |
| **Logout** | Ends one or more sessions | Can sign in again | Preserved |
| **Disable / suspend** | Prevents the account from continuing to operate for a period | Denied per policy | Typically preserved for possible reactivation |
| **Deletion request** | Subject or authorized actor initiates the deletion workflow | Should be restricted immediately per policy | May remain during pending/processing window |
| **Soft delete** | Marks account inactive, hidden from business workflows | Must not be used as an active account | Record may still exist |
| **Deletion completed** | Access revocation and related data processing have met completion criteria | No valid sessions or credentials remain for that identity | Data is deleted, anonymized, or retained with clear basis per policy |
| **Unlink IdP** | Removes one federated sign-in method | Can sign in via another method | Internal account still exists |

**Closing an account does not necessarily mean immediate deletion of all data.** For instance, invoice or transaction data may need to be retained under applicable obligations, while credentials and sign-in privileges must be handled early. Systems must publish retention period policies and retained data types, avoiding promises that “all data vanishes immediately” when backups or other systems have not finished processing.

### Account ID, email, and ownership

In good design, `account_id` is a stable internal identifier, typically never reused. Email, phone number, or username are attributes that can change hands and do not by themselves prove ownership of an old account. An `(issuer, subject)` pair from a federated login provider identifies a subject only within that issuer's scope; ownership of a deleted account must never be inferred from a matching email.

After deletion, if someone else registers again with the same email, the system must create a **new account ID**, never automatically attaching transaction history, old sessions, passkeys, tenant permissions, or assets of the deleted account to the new one.

## 2. Threat model: Who can request deletion?

Account deletion can be a **sensitive privilege**: it removes access and is sometimes irreversible. Relevant actors include the account owner, authorized administrators, lifecycle processing systems, and attackers holding a partial session or sign-in info.

| Trust Boundary | Risk | Control Principle |
| --- | --- | --- |
| Browser/app → deletion API | Client supplies someone else's `accountId`, CSRF, stolen session abuse | Derive principal from verified session; check permission on target account, protect CSRF |
| Current session → high-consequence action | Aged or hijacked session used to delete | Risk-based **re-authentication (step-up)**; check auth timestamp and method |
| Credential → confirmation proof | Confirmation code leaked, replayed, or used on wrong transaction | Short-lived, single-use token/challenge bound to account and operation |
| Deletion API → databases and services | Partially deleted while other parts still accept tokens or retain permissions | Consistent state, privilege revocation, reliable async processing |
| System → email, IdP, external systems | Notification channels or linked systems spoofed or out of sync | Verify source, distinguish notifications from auth proof, clear error handling |

Consider three request forms:

1. **User self-deletion:** requires an authenticated session, target account/tenant verification, sufficiently strong re-authentication, and explicit consent to consequences.
2. **Administrator deleting an account:** requires specific admin authority, org scope, reason, and audit logging; never implicitly allow out-of-tenant admins to execute it.
3. **Policy-driven automated deletion:** requires verified event source and service permissions, deterministic triggers, and auditability; never trust an unsigned webhook or unverified origin.

Never rely on a request sending `userId=42` or `email=an@example.com` to decide whom to delete. The API caller must be derived from server-side authentication results; the provided `accountId` is only the **requested target object** and must still undergo authorization.

## 3. Account deletion lifecycle

Design should use a **state machine** instead of a single `deleted=true` flag. The suggested states below can be adapted to your product.

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> DELETION_PENDING: Valid request + re-authentication
    DELETION_PENDING --> ACTIVE: Cancel per policy + re-authentication
    DELETION_PENDING --> DELETING: Grace period ends / immediate delete
    DELETING --> DELETED: Mandatory tasks complete
    DELETING --> DELETING: Retry failed tasks
    DELETED --> [*]
```

**Critical invariants:**

- Once in `DELETION_PENDING`, the account can no longer freely use business features as before. Depending on policy, allow only a restricted flow to view/cancel the deletion request, and require sufficiently strong authentication for that flow.
- Once in `DELETING`, it must not return to `ACTIVE` via normal sign-in. Deletion tasks must be **idempotent**: re-running must not recreate the account or restore credentials.
- When in `DELETED`, the system issues no new sessions/tokens, never reuses `account_id`, and never links new accounts to the deleted subject's data.
- All access-deciding services must recognize the account is inactive, even if old JWTs have not expired yet. If a service verifies only JWT signatures without checking revocation state, the system must adopt other measures meeting access-termination requirements, such as short-lived tokens combined with session/status checks or a denylist.

A **grace period** is a product choice, not a mandatory step. If present, state clearly until when users can cancel, what data remains during the wait, and how access is restricted. Recovery during the grace period must not be weaker than the identity verification requirements for sensitive operations.

## 4. End-to-end secure self-deletion flow

A sample flow comprises the following steps.

### Step 1 — Display scope and consequences

Before confirmation, the UI explains: which account will be deleted, impact on organizations/groups, exportable data beforehand, whether re-registering restores old data, whether there is a grace period, and which data may be retained by policy. Confirmation buttons should describe the action clearly (e.g., **“Confirm account deletion”**), never disguised inside an innocuous action.

If the user is the sole owner of an organization or shared asset, the system must handle ownership transfer or explicitly state consequences prior to deletion. Transferring ownership may require its own authenticated workflow.

### Step 2 — Re-authenticate and identify target account

The server checks the current session, principal, tenant, and **most recent authentication timestamp**. For sensitive actions like account deletion, require risk-based re-authentication: re-entering password, passkey authentication, or completing an appropriate MFA factor.

- **Password** sign-in users may be required to re-enter their password plus configured MFA; validate and rate-limit attempts server-side.
- **Passkey/WebAuthn** sign-in users can complete a fresh authentication challenge, verifying challenge, origin, RP ID, signature, and user verification level per policy. An assertion from another operation must not be accepted for deletion.
- **OIDC/SAML** sign-in users may need re-authentication at the identity provider using appropriate mechanisms, or a sufficiently strong internal auth factor. Auth time/method claims from an IdP are trustworthy only after properly validating the message and context.
- If the account has no remaining sign-in method, use a **recovery flow with commensurate assurance**; never allow deletion using only an email or easily discoverable personal info.

Crucially, the re-authentication outcome must bind to **the same account, same session/transaction, and exact action**, with a short validity window. Never accept a client-sent `mfaPassed=true` flag, nor use account A's re-authentication to delete account B.

### Step 3 — Confirm intent via a single-use transaction

The server should issue a random `deletion_transaction_id` or challenge bound to `account_id`, session, action type, expiration, and unused status. If sending a confirmation link, the token must be **unpredictable, short-lived, single-use**, stored hashed or via suitable protection; never treat opening an email link as sole sufficient proof in all cases.

Check **CSRF** defenses for cookie-based apps; `SameSite` helps but does not always replace CSRF tokens or proper origin checks. Actual deletion requires an intentional request (appropriate `POST`/`DELETE`), never triggered purely via `GET` because link scanners or email clients can fetch URLs without user confirmation.

### Step 4 — Record request and cut access

Inside a server transaction, re-verify account status, permissions, and re-authentication conditions; transition the account to `DELETION_PENDING` or `DELETING`, write an audit event, revoke refresh tokens, and invalidate related sessions per policy. If the system issues self-contained access tokens, establish status checks or corresponding revocation mechanisms so APIs stop granting access once the request is accepted.

Notifying via registered contact channels helps the owner spot unauthorized actions. Notifications should never include passwords, OTPs, access tokens, or links that auto-delete upon opening.

### Step 5 — Clean up data and report completion status

Steps deleting data, credentials, and external system links may run asynchronously. The server should distinguish **“request received”**, **“processing”**, and **“completed”**. Report completion only once mandatory criteria are verified, while explicitly noting policy-based data retention exceptions.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Account API
    participant S as Session & Token Store
    participant D as Account DB
    participant W as Deletion Worker
    U->>A: Delete request + authenticated session
    A->>A: Check owner/tenant + re-auth + CSRF
    A->>D: Transition ACTIVE -> DELETION_PENDING, write outbox
    A->>S: Invalidate sessions and refresh tokens
    A-->>U: Accepted; access restricted
    D-->>W: Deletion event committed
    W->>D: Transition to DELETING, purge credentials and data
    W->>D: Record DELETED status upon completion
```

The diagram depicts logical steps; in distributed implementations, design so **account status changes and access enforcement** leave no dangerous gap if the session service or worker temporarily fails. For example, APIs can treat `DELETION_PENDING` as immediately blocked at the authorization layer, independent of pending session cleanup.

## 5. Revoking credentials, sessions, and authentication links

An account identity can exist in many places. Deleting a database row does not automatically erase previously issued access rights.

| Component | What to Handle | Risk If Missed |
| --- | --- | --- |
| **Session cookie** | Invalidate session record, update access status; clear client cookie as a secondary step | Old session ID remains usable |
| **Refresh token** | Revoke token or token family; prevent issuing new access tokens | Attacker continues refreshing sessions |
| **Access token/JWT** | Control lifetime and account status; use denylist/token version or introspection when early revocation is needed | Unexpired token keeps calling APIs |
| **Password** | Stop accepting password, delete hash and login data per lifecycle | Old credential still authenticates via secondary paths |
| **Passkey/WebAuthn** | Unbind credential ID/public key and metadata on server; do not assume keys can be deleted from user authenticators | Old credential mistakenly links to a new account |
| **MFA/TOTP/recovery codes** | Invalidate seeds and backup codes; terminate related enrollments | Secondary auth path continues working |
| **OIDC/SAML/social login** | Remove mapping between external identity and internal account; revoke third-party tokens if supported and required by policy | Federated sign-in recreates unwanted access |
| **API keys/client certificates** | Revoke privileges at verifier/gateway/CA per architecture; rotate or disable keys | Apps or scripts keep acting under old identity |
| **Delegations and trusted devices** | Remove grants, remembered-device tokens, delegations, account links | Access persists beyond account lifecycle |

**For JWTs:** `exp` only bounds expiration time; checking signature, `iss`, and `aud` alone is insufficient to know an account was just deleted. Options include introspection per use, looking up account or session status, checking a security version (`auth_version`) against a trusted source, or a `jti` denylist for unexpired tokens. Each carries different latency, availability, and revocation-guarantees trade-offs. If caching status, define acceptable revocation delay; caching too long extends privileges of deleted accounts.

**For WebAuthn:** the server can delete credential registrations to stop accepting assertions, yet typically cannot instruct every user device to erase private keys. Never interpret deleting server records as physically erasing passkeys on devices.

**For federated login:** deleting an account in the application *does not mean* deleting the account at Google, Microsoft, or a corporate IdP. Delete only application-managed relationships and perform revocations supported by external systems within permitted authority. Matching `email` fields or a fresh OIDC login must never auto-restore a deleted account.

## 6. Data after deletion: a lifecycle view, not just one table

Accounts often appear across data in multiple services. Establish a **data map** and rules for every data category before implementing:

| Data Group | Common Handling | Questions to Resolve |
| --- | --- | --- |
| Profile, contact details | Delete or anonymize per policy | Are copies in search indexes, caches, analytics? |
| Credentials and MFA settings | Disable early, delete per workflow | Are any keys, seeds, or recovery codes still active? |
| Sessions, tokens, trusted devices | Revoke access and clean up records | Do other APIs still accept tokens? |
| User-generated content | Delete, anonymize, or handle per ownership | Is it tied to other accounts or shared assets? |
| Invoices, transactions, retained data | Retain minimal subset per obligation/policy, restrict access | What is the retention basis, period, and who may view? |
| Security/audit logs | Retain minimal set for investigation/fraud prevention per policy | Do they contain tokens or unnecessary PII? |
| Caches, queues, indexes, replicas | Delete via sync/async mechanisms | When is it considered complete? |
| Backups | Follow retention lifecycle; apply deletion process on restore | Will restoring “resurrect” deleted accounts? |

Avoid mechanical **cascade deletes** on shared-relationship data. If the account owns an organization, orders, or shared assets, decide whether to transfer ownership, keep minimal data, or delete per policy; direct deletion can wipe out someone else's data.

On the other hand, **soft delete** helps coordinate workflows or time-bound recovery, yet does not by itself fulfill data-deletion promises: records remain and can be queried unintentionally. Completion targets must cover relevant data stores, business access, and permitted exceptions.

### Preventing data “resurrection” from backups

When restoring a database from backup, accounts deleted after the backup timestamp can reappear. Therefore, a mechanism is needed to replay **deletion tombstones** or protected deletion logs against restored data before bringing services back online. Keep only the minimal info needed to prevent identity resurrection; these records must also have appropriate lifecycle and access policies.

## 7. Implementation sketch: state machine and reliable events

The example below is **Java pseudocode**, emphasizing correctness of the authentication flow. It is not production-ready code verbatim: WebAuthn/OIDC verification, rate limiting, CSRF, persistence, and authorization must use fully configured components.

```java
// Pseudocode: API deletes only the authenticated principal's account.
DeleteResult requestAccountDeletion(
    AuthenticatedPrincipal principal,
    StepUpProof proof,
    String confirmationTransactionId
) {
    AccountId accountId = principal.accountId(); // Never take from request body.
    TenantId tenantId = principal.tenantId();

    // verifyStepUp must check action, subject, session,
    // single-use challenge, expiration, and authentication method.
    if (!stepUpVerifier.verifyAndConsume(
            proof, confirmationTransactionId,
            accountId, principal.sessionId(), "DELETE_ACCOUNT")) {
        throw new ForbiddenException();
    }

    return transaction(() -> {
        Account account = accounts.lockForUpdate(tenantId, accountId);
        if (account == null || !policy.canSelfDelete(principal, account)) {
            throw new ForbiddenException();
        }
        if (account.status() == DELETED || account.status() == DELETING
                || account.status() == DELETION_PENDING) {
            return DeleteResult.alreadyRequested(); // Idempotency.
        }
        if (account.status() != ACTIVE) throw new ConflictException();

        account.setStatus(DELETION_PENDING);
        account.incrementAuthVersion(); // APIs must actually check this version.
        accounts.save(account);
        outbox.append("AccountDeletionRequested", account.id());
        audit.recordWithoutSecrets("DELETE_REQUESTED", account.id());
        return DeleteResult.accepted();
    });
}

// Post-commit: workers process outbox, revoke tokens/credentials,
// clean data stores, and record DELETED once completion criteria pass.
// Every API must reject account.status != ACTIVE.
```

**Mandatory implementation conditions for this sketch:**

- `verifyAndConsume` must be **atomic** so proofs cannot be reused or accidentally consumed for another account. In practice, design check ordering and transactions so re-authentication binds consistently with the status change.
- `lockForUpdate` or conditional updates must guard against competing delete/cancel requests. State transition rules must be enforced at the storage layer, not only in the UI.
- `DELETION_PENDING` status and auth version must be checked on the **actual access-decision path**. Incrementing `authVersion` without verifiers checking it offers no protection.
- **Transactional outbox** ensures deletion events emit only if the account update commits, allowing workers to retry. Consumers must be idempotent and track step-by-step progress; re-delivered events must never mistakenly delete another account.
- Steps outside the database (IdP, file stores, caches, search, email) can fail individually. Implement bounded retries, dead-letter queues or operational intervention, clear processing states, and never mark `DELETED` prematurely.

Note on ordering: if disabling the account and revoking sessions reside in different systems, define a reliable **access cutoff point**. One approach is having sensitive APIs check account status at the source or a latency-bounded cache while session/refresh-token revocation executes immediately. Simply emitting an async event while unconditionally continuing to accept old tokens means deletion has not truly terminated access.

## 8. Special situations and design flaws to avoid

### 8.1. Account compromised and then deleted

An attacker holding an old session cookie might try deleting the account to sabotage or cover tracks. **Strong re-authentication**, out-of-session notifications, anomaly detection, rate limiting, and dispute-handling support reduce this risk. Never fall back on asking an easily guessed security question; if using email confirmation, treat email as one factor per your threat model rather than automatically sufficient in every case.

If an account was compromised and the email itself was changed, notifications sent only to the new email may never reach the rightful owner. For high-risk auth method changes and deletion requests, consider notifying previously verified channels per policy and reducing the chance an attacker completes deletion quietly.

### 8.2. Deleting an account in a multi-tenant system

One person may belong to multiple organizations. Distinguish deleting the **entire user identity**, removing **membership in one tenant**, or merely closing a **workspace**. These three operations have different consequences. APIs must check `(tenant_id, account_id)` and permission scopes; a tenant A administrator must not deactivate membership in tenant B without matching authority.

### 8.3. Deleting a user who owns service accounts and delegations

A user may have created API keys, webhook credentials, OAuth grants, or service accounts acting on behalf of applications. Classify which credentials **belong to the individual** versus **belong to the organization**, with explicit transfer/revocation rules. Never let an API key created by a deleted user continue enjoying personal privileges; nor blindly delete critical organizational credentials without assessing ownership and impact.

### 8.4. Delete and then re-register

Suppose `account_id=U100` using email `an@example.com` was deleted. Later, account `U900` registers with that same email. All links to prior history must rely on **valid account ID/ownership relationships**, never on email; never attach `U100`'s passkeys, refresh tokens, or data to `U900`. Caches, search, and identity linking paths must follow the same rule.

### 8.5. User cancels deletion during the grace period

If a **Cancel deletion request** button exists, allow it only while the system still supports consistent restoration. Require an appropriate re-authentication flow to ensure the rightful subject; prevent race conditions between jobs transitioning to `DELETING` and the cancellation action. Upon valid cancellation, issue a fresh session via standard flows rather than silently reviving old revoked sessions.

### 8.6. Information leakage via APIs and logs

APIs should not help outsiders guess whether an email is registered through unnecessary response differences. Audit data should record action type, target account/tenant, authenticated actor, timestamp, outcome, correlation ID, and valid reason; **never log raw confirmation tokens, passwords, TOTP seeds, private keys, or session cookies**. Any identifier retained for investigation must follow explicit access and lifecycle policies.

## 9. Security and correctness test suite

Evaluating an account deletion design must include both **attack actions** and **operational failures**.

| Test Scenario | Expected Outcome |
| --- | --- |
| A signed in but sends B's `accountId` | Cannot delete B; target subject derived from session and authorized |
| Deletion request lacks valid re-authentication | Rejected, no state transition |
| Reusing confirmation token or consumed challenge | Replay rejected |
| Triggering deletion via GET/link preview or cross-site CSRF | Deletion action not executed |
| Account in `DELETION_PENDING` still uses old access token to call business APIs | Rejected per access-cutoff policy |
| Old refresh token requests new access token after deletion request | Rejected |
| Unexpired access token when account is already deleted | Rejected at access-decision layer |
| Deletion worker runs duplicate events or retries after network error | No cross-account deletion or recreation; safe, idempotent progress |
| Deletion concurrent with another request changing email/enrolling MFA | No new credential created for inactive account; consistent state |
| System restored from old backup | Deletion rules re-applied, no resurrection of accounts/credentials |
| Re-registering with previously deleted email | Receives new account ID, zero access to old data |
| Multi-tenant user or sole org owner | Deletion scoped accurately and ownership handled per policy |
| External system temporarily fails to delete data | Status remains processing, retries/investigation occur, never falsely reports complete |

### Case study exercise

A Java application uses Spring Security with self-contained 60-minute JWTs. The `DELETE /me` API runs `DELETE FROM users WHERE id = principal.id` and returns HTTP 200; business APIs validate only the JWT signature. Accounts also have passkey, refresh token, and order tables. After deletion, users may re-register using their old email.

**Question:** Which paths still allow the old identity to affect the system in the current design, and in what order would you fix them?

**Implementation hints:**

1. Separate the **deletion request** from physical deletion; identify the subject via the verified principal, enforce re-authentication and deliberate confirmation.
2. Move the account to an inactive state in a controlled transaction; make API authorization reject accounts pending deletion rather than trusting only the JWT signature.
3. Revoke sessions, refresh tokens, passkey/MFA credentials, and IdP links; enforce validity cutoffs for unexpired tokens via your chosen mechanism.
4. Use idempotent jobs and an outbox to process related data, ensuring orders of other subjects are never mistakenly deleted and completion is not reported prematurely.
5. Ensure re-registering an email creates a new subject; test replay, CSRF, concurrency, stale tokens, and backup restoration.

## 10. Self-check questions

1. **Why doesn't deleting a `users` row equal securely deleting an account?** Because sessions, tokens, credentials, IdP links, and dependent data may still exist or remain usable.
2. **Should account deletion be allowed solely with a valid session cookie?** For sensitive operations, risk-based re-authentication and intent verification are typically required alongside session auth, authorization, and CSRF protection.
3. **Is a JWT with a valid signature valid for calling business APIs if the account is `DELETED`?** No. Token verification is only part of the check; access decisions must respect account status and revocation policies.
4. **Why shouldn't email be used to connect a new account to old data after deletion?** Emails can be reused or changed; old internal subjects and ownership do not automatically transfer to new subjects.
5. **If the data-deletion worker fails midway, when may deletion be reported as complete?** Only when all mandatory criteria are met, data retention exceptions have been handled per policy, and final status is recorded accurately.

**Takeaway:** Account deletion is a security transaction spanning the entire identity lifecycle. The system must verify the **right person and right intent**, terminate access for the **right subject**, clean up credentials and data across multiple components, and prevent old tokens, recovery flows, identity links, or backups from bringing a deleted account back to life.

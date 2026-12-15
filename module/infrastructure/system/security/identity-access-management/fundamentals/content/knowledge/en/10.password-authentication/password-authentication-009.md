# Password recovery — Recovering Access When a Password Is Forgotten

A user forgets their password yet still controls their verified email address. The "Forgot Password" button lets them set a new secret without knowing the old one. This very capability makes the recovery flow a path that can lead to account control, even though it does not sit on the standard login screen.

In an Identity and Access Management (IAM) system, password recovery is part of the credential lifecycle: defining accepted evidence, granting narrowly scoped change authority, updating the password, and handling existing sessions. It must coordinate with MFA, SSO, auditing, and account status while preserving RBAC or ABAC authorization boundaries.

After this lesson, learners will be able to design a password-reset flow, manage single-use tokens, handle two concurrent requests, and explain why changing a password does not equate to recovering MFA or revoking all access rights.

## 1. Password Recovery Is Essentially Setting a New Password

Authentication systems should store password verifiers using an appropriate one-way transformation rather than keeping passwords in readable form. Spring Security's `PasswordEncoder` is an example interface serving this storage and comparison approach. The user enters a password, and the system verifies it against the verifier; there is no need to decrypt to retrieve the original secret. [Source: Spring Security — Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html)

Therefore, the feature often called "recovering a password" should be understood as **proving sufficient authority and then setting a different password**, not emailing the old password.

| Operation | Context | Evidence to Consider |
| --- | --- | --- |
| Password change | User currently has access to the account | Session, authentication recency, current password, or appropriate factor |
| Password reset when forgotten | User does not know current password | Alternative proof accepted by recovery policy |
| MFA recovery | User lost an MFA factor | Factor recovery or replacement policy, not merely password-setting authority |
| Account recovery | User lost required authentication capability | Process to regain account control per required assurance level |

According to NIST SP 800-63B-4, if a user forgets their password yet can still authenticate with another authenticator, replacing the password is treated as binding a new authenticator. Account recovery applies when required authentication capability is lost; recovery methods depend on assurance level and include notification requirements. One cannot conclude that a single email link automatically satisfies every AAL level. [Source: NIST — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

In this lesson, the email flow is an **illustrative design for local passwords**. Using it for privileged accounts or systems with specific assurance requirements must be checked against that system's policy.

## 2. What Risks Does the Recovery Path Create?

If the login endpoint has long passwords, MFA, and rate limiting, yet the helpdesk can reset credentials using only name and date of birth, attackers can choose the helpdesk path. Security of the primary path cannot compensate for a weak recovery path.

MITRE describes weak password recovery mechanisms in CWE-640, including issues like guessable security questions or flaws sending recovery info to the wrong address. [Source: CWE-640](https://cwe.mitre.org/data/definitions/640.html)

| Threat | Example | What Needs Protecting |
| --- | --- | --- |
| Account enumeration | Endpoint returns "email not registered" for an address | Whether an account exists |
| Token theft | Link appears in logs or analytics tools | The password-reset authority carried by the token |
| Guessing or replay | Trying many codes, reusing a completed link | Unpredictability, expiry, and single-use status |
| Redirecting recipient | Client submits a new email address with reset request | Binding between account and verified channel |
| Concurrent race | Two requests both pass token verification | A single valid credential-change decision |
| Bypassing MFA | Password reset simultaneously deletes MFA factors | Authority scope of the recovery flow |
| Retaining stolen sessions | Password changed yet old refresh token still works | Access capability after credential change |
| Causing denial of service | Sending continuous forgot-password requests for victim | Normal sign-in and mail-delivery capability |

Reset tokens generally act as privileged bearer secrets: a party holding a valid token can perform actions within its scope. A token does not need to carry an admin role to be sensitive; permission to change a password suffices to affect account control.

## 3. Separating the Recovery Request from the Reset Action

A basic flow has two phases: receiving the request and completing the change. Entering an email in the first phase is not proof authorizing a credential change.

```mermaid
sequenceDiagram
    participant U as User
    participant R as Recovery Service
    participant D as Credential Store
    participant E as Verified Email Channel
    U->>R: POST recovery request
    R-->>U: Generic acknowledgment message
    R->>D: Check eligibility and create scoped token
    R->>E: Send recovery link
    U->>R: GET reset page via link
    R-->>U: Display form, do not change password yet
    U->>R: POST token and new password
    R->>D: Re-verify, change credential, and consume token atomically
    D-->>R: Commit succeeded
    R-->>U: Complete, direct to sign-in
    R->>E: Notify of credential change
```

### Request Phase

Public API example:

```http
POST /password-recovery/requests
Content-Type: application/json

{"identifier":"nguoi-dung@example.invalid"}
```

A generic response could be:

> If the information matches an eligible account, recovery instructions will be sent via the registered channel.

OWASP recommends consistent messages and response times for existing and non-existent accounts, and sufficiently long random tokens stored securely with expiration and single use. Receiving a forgot-password request does not yet authorize altering the account. [Source: OWASP — Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

In the illustrative design, the API can return `202 Accepted` for both cases. However, using the same status code alone does not hide differences if body content, headers, latency, or rate-limiting behavior still visibly depend on whether the account exists.

Decoupling mail sending from the public request reduces differences caused by calling the email provider. Actual latency distributions must be observed; adding a fixed wait does not prove information-leakage channels have been eliminated.

### Link Delivery Phase

The recipient address must come from the account's established and verified recovery data. Never take a `newEmail` field supplied by an unauthenticated request and send the link there.

If a user loses both their password and access to their email, they need another pre-designed recovery method. The password-reset endpoint should not turn itself into an email-change endpoint based on the requester's claim.

Issuing a token does not invalidate the current password, delete MFA, reopen a disabled account, or grant a full application session.

## 4. Designing the Token and the Authority It Grants

### 4.1. One Token Serves Only One Purpose

A recovery record may contain the following fields. This is an illustrative data model, not a mandatory schema:

| Field | Role |
| --- | --- |
| `id` | Internal identifier of the record |
| `token_fingerprint` | Derived value used for lookup; not the token sent to the user |
| `user_id`, `tenant_id` | Account and organization scope for which the token was issued |
| `purpose` | For example `PASSWORD_RESET`, not usable for other features |
| `expires_at` | Expiration timestamp by server clock |
| `consumed_at`, `revoked_at` | Used or revoked state |
| `credential_version` | Credential version at issuance time |
| `recovery_channel_version` | Recovery channel version to control address changes |

The server determines the account from the record bound to the token. Do not let the request submit another `user_id` and use account A's valid token to change account B's password.

A `PASSWORD_RESET` token must also never be accepted as an access token, email verification code, phone-number change code, or proof permitting MFA removal. That is applying the principle of least privilege directly within the recovery flow.

### 4.2. Randomness and Lifetime

This lesson's example uses 32 bytes from a cryptographic random generator, equivalent to 256 bits of random input. Unpadded URL-safe Base64 represents those 32 bytes in 43 characters. Representation length does not mean entropy increased.

A 15-minute lifetime may be chosen for a specific product, yet this is an **illustrative parameter**. Lifetimes must account for mail-delivery latency, usage environment, and assurance requirements; do not treat 15 minutes as a standard number for every recovery method.

Tokens must be rejected if already expired at completion time. Opening the page before expiry does not implicitly extend reset authority past expiry. If the system exchanges the token for a separate recovery session, that session must have explicit scope, expiry, and revocation rules.

### 4.3. Storing a Fingerprint Instead of the Raw Token

For random tokens with a sufficiently large space, the SHA-256 of the token can be stored for lookup instead of storing the raw token in the recovery table. Someone able to read this table cannot immediately use the fingerprint as a reset link if the endpoint only accepts the raw token.

This does not mean plain SHA-256 is an appropriate choice for storing user passwords. Tokens here are randomly generated with high entropy; human-chosen passwords have a different distribution and require dedicated storage mechanisms. If a long token is replaced by a short numeric code, this offline-guessing argument cannot be kept.

### 4.4. Is a JWT Needed?

A signed JWT can prove content has not been tampered with, yet signatures do not automatically make a token single-use. To invalidate immediately after use or upon password change, the system still needs state such as a consumption record, credential version, or equivalent mechanism.

Signed-only JWTs also do not hide their payload. For a short-lived action needing state control, random opaque tokens often make boundaries and revocation easier to track. This is the example's design choice, not a ban on using JWTs.

## 5. Java Example: Generating Tokens and Fingerprints

`SecureRandom` provides a cryptographically strong random generator in Java. The sample below uses that API to generate bytes; never seed manually from timestamps or account details. [Source: Java SE 21 — SecureRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html)

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.regex.Pattern;

public final class ResetTokenFactory {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Pattern TOKEN_FORMAT =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    private ResetTokenFactory() {
    }

    public record IssuedToken(String rawToken, String fingerprint) {
        @Override
        public String toString() {
            return "IssuedToken[redacted]";
        }
    }

    public static IssuedToken issue() {
        byte[] randomBytes = new byte[32];
        RANDOM.nextBytes(randomBytes);
        try {
            String raw = Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString(randomBytes);
            return new IssuedToken(raw, fingerprint(raw));
        } finally {
            Arrays.fill(randomBytes, (byte) 0);
        }
    }

    public static String fingerprint(String raw) {
        if (raw == null || !TOKEN_FORMAT.matcher(raw).matches()) {
            throw new IllegalArgumentException("Invalid reset token.");
        }

        byte[] encoded = raw.getBytes(StandardCharsets.US_ASCII);
        byte[] digest = null;
        try {
            digest = MessageDigest.getInstance("SHA-256").digest(encoded);
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("Missing fingerprint algorithm", ex);
        } finally {
            Arrays.fill(encoded, (byte) 0);
            if (digest != null) {
                Arrays.fill(digest, (byte) 0);
            }
        }
    }
}
```

When issuing, the recovery store saves only `fingerprint` with metadata; `rawToken` is used to build the link sent to the user. Upon receiving the completion request, the server computes the fingerprint of the presented token and looks up the matching record.

The sample does not contain email sending, database access, expiration checks, or single-use enforcement. Obtaining a matching fingerprint is only part of the conditions permitting a reset.

Overriding `toString()` avoids having the record print the token if logged directly. It does not stop framework serialization, APM, or explicit log calls to `rawToken()`. Likewise, clearing byte arrays does not guarantee erasing every `String` copy from Java memory; where data travels must still be restricted.

If the service uses a queue for mail delivery, the sending component needs access to the raw token for some period. Tokens can be generated at the sending worker or delivery payloads protected with encryption, narrow read permissions, and short TTLs. Do not by default put tokens into a queue or outbox table read by many services like ordinary business data.

## 6. Single-Use Must Be Enforced Atomically

A common bug is checking token expiry, updating the password, and then marking the token used in separate operations:

```text
Request A: sees token unused
Request B: sees token unused
Request A: writes new password A
Request B: writes new password B
```

Both requests can pass the check even though the token is called "one-time." What must be guaranteed is that **only one state transition commits**, not merely one data read.

### Suggested Transaction Flow

To avoid holding locks while making network calls or computing heavy KDFs, an implementation can separate preparation and commit:

```text
Outside the write transaction:
    1. Bound request size, format, and rate limits.
    2. Compute fingerprint; find token record for preliminary check.
    3. Identify account from the record, not from client-chosen user_id.
    4. Check new-password policy and blocked-password data.
    5. Create new password verifier using the configured KDF.

Inside one transaction:
    6. Lock account record; read current state.
    7. Re-read/lock token record in a consistent lock order.
    8. Verify purpose, tenant, account, expiration, and unused status.
    9. Verify credential version and recovery channel still match.
   10. Verify account is still allowed to change password.
   11. Write new verifier; increment credential_version.
   12. Mark token used and invalidate remaining reset tokens.
   13. Apply session revocation state per design.
   14. Write notification/audit events without secrets to outbox.
   15. Commit.

After commit:
   16. Send notification and guide user to sign in normally.
```

Every credential-changing path competing with reset—including admin changes or changes from a signed-in session—must coordinate with this versioning and locking mechanism. If one path skips incrementing the version, old tokens can remain valid contrary to design.

Expiration must be re-checked in the final decision phase. A request that started while valid yet waited too long computing a KDF must not be considered valid solely on the preliminary check.

Conditional updates or an appropriate isolation level can be used instead of this exact locking sequence, provided the same invariant is proven. A standalone `UPDATE ... WHERE consumed_at IS NULL` is insufficient if the credential update is not part of the same transactional decision.

### Issuing Multiple Links

Allowing only the latest link makes the model easy to understand, yet unauthenticated actors can repeatedly request new links to render the victim's link useless. Another option is keeping a small set of unexpired tokens within an issuance limit; when one token succeeds, all tokens for the old credential version are invalidated.

Each choice has trade-offs. Issuance policy, rate limits, and re-request behavior must be designed together, rather than simply adding an old-token deletion query to a public endpoint.

## 7. Protecting the Reset Link and Page

### 7.1. Destination Address Must Be Server-Controlled

An illustrative link has the form:

```text
https://identity.example.invalid/password-reset?token=<opaque-token>
```

The origin comes from trusted configuration or a verified tenant list. Never construct URLs directly from request-supplied `Host`, `X-Forwarded-Host`, or arbitrary `redirect_uri`. If using a reverse proxy, clearly define which proxies are trusted and which headers they are permitted to set.

OWASP notes the risk of Host header injection when generating reset links and recommends HTTPS along with limiting referrer leakage. [Source: OWASP — URL Tokens](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#url-tokens)

### 7.2. GET Does Not Complete the Password-Change Action

RFC 9110 defines safe methods, including GET, with semantics that do not request altering business state. [Source: RFC 9110, section 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1)

Applied to this flow, opening the link should only lead to an appropriate page or check step. Never change the password, perform a full sign-in, or consume final reset authority simply upon receiving a GET: email scanners, link previews, and browsers can visit the link before the user.

The final change requires an intentional POST carrying the token or properly scoped recovery session along with the new password. If the form relies on cookies, CSRF protection and origin checks per deployment model are required; a reset token is not a reason to disable endpoint controls.

### 7.3. Reducing Places Where the Token Can Be Logged

The reset page may return:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
```

`no-referrer` instructs not sending referrer info on requests governed by that policy. It does not erase a token already in ingress logs or browser history. [Source: W3C — Referrer Policy](https://www.w3.org/TR/referrer-policy/#referrer-policy-no-referrer)

In page design, examine reverse proxies, CDNs, access logs, session-replay tools, analytics, and exception reports. Do not embed unnecessary third-party assets on pages carrying recovery authority. If the app reads the token and strips it from the address bar, that only partially reduces persistence; the initial request must still be handled and log-filtered properly.

Never store tokens in local storage for long-term reuse. When exchanging a token for a recovery cookie, the cookie must be properly protected with HTTPS, `HttpOnly`, `SameSite`, narrow path, and short lifetime. Permissions from this cookie serve only the recovery flow, with no access to call business APIs.

## 8. New Password, MFA, and Sessions After Recovery

### Password Policy Still Applies

The reset flow must use the same input definitions, length rules, and blocked-password screening enforced by the backend during credential setup. A secondary endpoint skipping policy creates a way to set weak passwords even when registration blocks them.

New-password error messages can explain what needs fixing after recovery proof is valid. Never echo the raw password or token in responses. When a token is missing, wrong, expired, or used, public messages should guide obtaining another link without leaking unnecessary account details.

### Password Reset Does Not Automatically Reset MFA

If a user successfully sets a new password yet still lacks an MFA factor, they may still not be eligible to sign in. This is a consequence of evidence scope, not a bug to "fix" by automatically deleting MFA.

Privileged accounts may require another remaining authenticator, recovery codes, or an appropriate verification procedure. Helpdesk authority also needs limits: permission to assist password reset does not implicitly include permission to change recovery channels, remove MFA, and restore admin privileges in one operation.

### Password Reset Does Not Automatically Destroy All Sessions

A new password verifier only changes password comparison. Issued session cookies, refresh tokens, and access tokens have their own validity mechanisms.

In this lesson's example, reset increments the credential version and requires revoking policy-covered sessions. Yet incrementing a database column only works if session-verification components actually check it.

| Access State Type | What Must Be Determined |
| --- | --- |
| Server-stored session | How to delete or mark invalid |
| Refresh token | How to revoke the grant or related token family |
| Self-contained access token | Which component checks revocation, version, or remaining lifetime |
| SSO application sessions | By what mechanism IdP and relying party coordinate session termination |
| API keys or workload credentials | Whether they fall under separate incident response scope |

Do not claim "signed out of all devices" if access tokens remain accepted until expiry without revocation checks. UI and operational procedures must accurately describe enforcement capability.

The illustrative design directs the user back to the normal sign-in flow after reset. Recovery authority ends; issuing a new session must pass through the authentication factors required by the account.

## 9. Boundaries with SSO, Permission Lifecycle, and Manual Support

For users authenticating solely via SSO, the identity-consuming application should not create a local password to "help them sign in again." Credentials belonging to the IdP must be recovered where they are managed. If local fallback accounts exist, they must be managed as a separate authentication path with clear permissions and policy.

In multi-tenant models, account lookup, token creation, and completion must preserve the exact tenant. Never let another domain or organization arbitrarily select a target account via a matching username.

Account status must also be re-checked before commit. If HR recently terminated an employee's access, an unexpired recovery link must not automatically reopen that account. Reset does not re-grant revoked roles, alter RBAC groups, or bypass ABAC conditions.

For manual support, processes should specify verifiable proof, authorized approvers, and additional control conditions. For instance, an organization may require dual approval when changing the recovery channel of an admin account. This is an organizational risk choice, not a mandatory number for every system.

Support staff do not need to know the current password or new password. They need tools to issue a bounded recovery action along with an audit trail of who approved and performed what.

## 10. Operations, Incidents, and Auditing

### Limiting Abuse Without Locking Out Users

Both instruction-delivery requests and token presentations must be controlled. Limits can combine traffic source, safely handled identifier, tenant, and system-wide load. IP-only limits may miss distributed sources; account-only limits can be weaponized to prevent others from receiving mail.

Never lock an account or invalidate the current password merely because someone submitted a forgot-password request. Monitoring heavy mail traffic must also be separated from concluding the account owner is compromised.

### Mail Delivery Errors and Post-Commit Errors

If sending instructions fails, public requests should not switch to a response exposing account existence. Internally, maintain delivery status, bounded retries, and a way to re-request.

If the password-change transaction committed yet the notification email failed, do not restore the old password or reopen the token merely to retry mail delivery. Outbox events without secrets can be reprocessed to send the notification later.

If the success response is lost on the network, repeated POSTs with the old token must avoid creating another credential change. The UI can guide users to try signing in or request another link. Never extend validity of a used token to mask network errors.

### Recording Evidence Without Creating a New Secret Store

An illustrative audit event:

```text
event_type: PASSWORD_RESET_COMPLETED
operation_id: internal-operation-reference
account_ref: internal-account-reference
recovery_method: VERIFIED_EMAIL_LINK
policy_version: recovery-policy-v2
credential_version: 18
session_action: REVOKE_POLICY_SCOPED_SESSIONS
```

Never log the new password, raw token, full reset URL, or fingerprint in routine diagnostic logs. Internal identifiers, network addresses, and device traces also need appropriate read permissions, purpose limits, and retention periods.

Useful metrics include delivery success rate, mail latency, tokens expired before use, rejection counts, and concurrent completion conflicts. Metrics should use bounded labels such as flow type and outcome; avoid putting accounts or tokens into labels.

## 11. Scenarios to Verify

The table below gives integration criteria when building the system, not a claim that the token-generation code in section 5 implements the full recovery flow.

| Scenario | Expected Behavior |
| --- | --- |
| Non-existent identifier | Public response reveals no account difference |
| Client supplies a new recipient address in request | Does not change the channel bound to the account |
| Malformed token or no matching record | Does not update credential or issue full session |
| Valid token yet expired, revoked, or already used | Rejects completion |
| Two concurrent POSTs using the same token | At most one credential change commits |
| Two different tokens for the same credential version | After one reset succeeds, remaining token cannot change password again |
| Password or recovery email changed after link issuance | Version check invalidates old token per design |
| Email scanner opens link via GET | Does not consume reset authority or change password |
| Forged Host or forwarded headers | Sent link still belongs to trusted origin |
| New password rejected by policy | Does not write new verifier or prematurely finalize token |
| Account disabled before commit | Not reopened by reset flow |
| Reset succeeds on an MFA-enabled account | MFA remains required per policy |
| Old cookie or refresh token reused | Verifying component enforces published revocation action |
| Post-reset notification fails | Committed credential retains true state; notification retries separately |
| SSO-only account | Not inadvertently given a new local password |
| Logs, traces, proxies, and analytics enabled | No recovery secrets or passwords exposed |

Specifically, concurrency tests must run against a real data store using the application's transaction mechanism. A unit test calling a function twice sequentially does not prove single-use behavior when two requests concurrently read the initial state.

## 12. Comprehensive Scenario

An employee forgets their admin-portal password, can still receive email, yet lost their MFA phone. Support staff receive the request: "send me a link and disable MFA for me."

The new-password flow can handle the password portion if evidence and policy permit, yet an email link does not by itself grant authority to remove MFA. The missing-factor portion must route to the corresponding recovery process. If the account is suspended or privileges were revoked, neither flow automatically restores those rights.

While the employee opens the link, an old session performs suspicious actions. Setting a new password is not enough to conclude that session has ended. Operations must verify revocation mechanisms for cookies, refresh tokens, and access tokens, preserve event evidence, and notify the account owner through a managed channel.

A complete design must answer: what evidence authorizes changing the credential, what exact authority does the token grant, when does that authority end, and what access state persists after completion. That is the link between password recovery and the entire IAM identity lifecycle.

## References

- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)
- [CWE-640 — Weak Password Recovery Mechanism for Forgotten Password](https://cwe.mitre.org/data/definitions/640.html)
- [Java SE 21 — SecureRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html)
- [Spring Security — Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html)
- [RFC 9110 — Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1)
- [W3C — Referrer Policy](https://www.w3.org/TR/referrer-policy/)

# Password reset — Password Reset in IAM Systems

## 1. Password Reset Is Re-issuing a Credential

Password reset is the process that allows an account owner to create a new password when they cannot use their current password. The system does not look up the old password: a properly designed password store holds only a hashed verifier, never plaintext to send back.

In an IAM platform, reset is a credential-changing operation. Whoever can complete it can create a password they know, so the reset path must be protected commensurately with account access. Knowing only an email address or username does not prove control of the identity.

After this lesson, learners will be able to design a reset token lifecycle, distinguish reset from MFA recovery, handle two concurrent password-change requests, and determine which sessions must be invalidated after a reset.

| Scenario | Evidence That Can Be Used | Operation Scope |
| --- | --- | --- |
| Changing password while still signed in | Re-authentication per policy, possibly requiring MFA | Replace current credential |
| Forgot password but still have a registered verification method | Token via verified channel or still-usable authenticator | Re-issue password per policy |
| Lost both password and required factors | Designed account recovery process | Recover account control |
| Administrator assisting user | Support authority and approved recovery evidence | Initiate an audited support process |

NIST distinguishes replacing a forgotten password when the user can still authenticate with another authenticator from account recovery when the user has lost required authentication capability. This classification affects the evidence and assurance level required. See [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

## 2. Threat Model and Trust Boundaries

Suppose a learning portal lets users enter an email on the "Forgot Password" page. An adversary who knows an instructor's address can submit requests on their behalf. This must not be allowed to change the instructor's password, lock the account, or disable MFA.

Scenarios to consider include:

- An adversary using responses to probe which emails have accounts.
- Bots sending many requests to flood mailboxes or exhaust the mail-sending service.
- Reset tokens leaking into logs, analytics tools, browser history, or a redirect URL.
- Two requests using the same token to set two different passwords.
- An old token remaining valid after the account owner has already changed their password or recovery address.
- Someone who hijacked a mailbox using the reset path to bypass MFA as well.
- Support staff having excessive privileges, changing recovery emails themselves, and taking over accounts.

A reset token is typically a **bearer secret**: whoever holds the token can exercise the permission the token represents, within the remaining conditions of the workflow. It must have a narrow scope—for example, only resetting the password of one account in one tenant—never calling business APIs or modifying roles.

Strictly binding a token to an IP address is not a default solution. Users may open the email on a phone and complete it on a computer; networks can also change mid-flow. IP and device signals are useful for risk evaluation, yet do not replace verifying the token and mandatory evidence.

## 3. Overall Flow: Request, Prove, Change, Re-Login

The example below uses a link sent to a verified recovery email. This is an illustrative design for a system with local passwords; privileged accounts or accounts with high assurance requirements may need additional evidence before changing credentials.

```mermaid
sequenceDiagram
    participant U as User
    participant I as IAM Service
    participant D as Credential Store
    participant M as Email Channel
    U->>I: Submit forgot-password request
    I-->>U: Generic response
    I->>D: Check conditions, store token digest
    I->>M: Send link to verified address
    M-->>U: Password reset instruction email
    U->>I: Open page and enter new password
    I->>D: Check token, versions, and expiration
    I->>D: Transaction to replace verifier and consume token
    I->>D: Invalidate credentials/sessions per policy
    I-->>U: Confirmation, require normal sign-in
    I->>M: Notify that password has been reset
```

### 3.1. Receiving the Request

After checking format and rate limits, return a message such as:

> If the information matches a recoverable account, we will send instructions to the registered channel.

This message applies to both emails with and without accounts. Do not return distinct messages like "email not registered," "account locked," or "user belongs to another tenant." Response timing and queue behavior must also be designed to limit information leakage, not merely changing the text wording.

### 3.2. Identifying the Right Account and Channel

Look up within the exact tenant or identity domain. Send only to an address already registered and verified according to the system's process. Do not accept an arbitrary `sendResetTo` field and use it instead of the address on file.

Token issuance must bind to the current state of the credential and recovery configuration. If the user later changes their recovery address, tokens issued for the old configuration must be re-evaluated or invalidated per policy.

### 3.3. Completing the Change

Only when proof is valid and account conditions are satisfied does the system create the new password verifier, consume the token, and update session state. Afterward, the user signs in via the normal flow, including MFA if the account requires it.

OWASP recommends time-limited, single-use tokens, consistent request responses, and normal re-login after reset. See [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

## 4. Reset Token Design

### 4.1. Randomness and Lifetime

An illustrative choice is generating 32 bytes from a cryptographic random source and encoding with URL-safe Base64 without padding. This token has 256 bits of randomness if the generation source and handling are proper. Never generate tokens from timestamps, account IDs, counters, or predictable strings.

A 15-minute lifetime may be chosen for a specific product after weighing email latency and risk. This is a policy example, not a mandatory lifetime for every system. The server decides expiration time; browser clocks are only for display.

Validity conditions can be expressed as follows:

```text
purpose == PASSWORD_RESET
AND token belongs to the right account and tenant
AND consumed_at IS NULL
AND revoked_at IS NULL
AND server_time < expires_at
AND issued_credential_version == account.credential_version
AND issued_recovery_version == account.recovery_version
AND additional proofs have been satisfied
```

Do not use an email verification token or login token as a reset token merely because they share a random-string shape. Intended purpose is part of authorization.

### 4.2. Storing Digests Instead of Plaintext Tokens

For long, random, hard-to-guess tokens, a SHA-256 digest of the token can be stored instead of plaintext. When the user submits the token, the server recomputes the digest to look up the record.

This differs from password hashing: human-chosen passwords typically have low entropy and need a password KDF with appropriate cost. A random 256-bit token does not have the same small guessing space, so a fast digest can be suitable for identifying the token without retaining a bearer secret in the reset table.

Do not apply this argument to a six-digit OTP code. Six digits have only one million possibilities; if only SHA-256 is stored, anyone with the database can exhaust that small space. Short codes require an appropriate storage protection model, expiry, and attempt limits, potentially using a keyed check managed by the server.

### 4.3. Minimal Data

| Field | Role |
| --- | --- |
| `id` | Internal identifier for auditing, does not replace token |
| `token_digest` | Digest with unique index for lookup |
| `tenant_id`, `account_id` | The sole subject allowed to change the password |
| `purpose` | Distinguishes reset from other actions |
| `issued_at`, `expires_at` | Lifecycle according to server time |
| `issued_credential_version` | Binding to credential version at issuance |
| `issued_recovery_version` | Binding to recovery channel/proof configuration |
| `consumed_at`, `revoked_at` | Used or revoked state |

If multiple unexpired links are allowed to coexist, cap the count and specify clearly which link may be used. When a reset succeeds, invalidate remaining requests for the same purpose. There is no need to change the password or revoke sessions merely because someone submitted a reset request.

### 4.4. Lifecycle States

```mermaid
stateDiagram-v2
    [*] --> Issued: Issued
    Issued --> Consumed: Reset completed in transaction
    Issued --> Expired: Past expiration
    Issued --> Revoked: Credential or condition revoked
    Consumed --> [*]
    Expired --> [*]
    Revoked --> [*]
```

`Expired` can be a time-derived state without requiring a job flipping flags to the exact second. Expiration checks must occur at the completion endpoint even if cleanup tasks have not yet run.

Signed JWTs do not by themselves solve the single-use requirement. If replay before expiration must be prevented, server-side state such as used token IDs or mutable credential versions is still needed. For straightforward flows, opaque tokens and server records are often easier to control.

## 5. Java Example: Generating Tokens and Computing Digests

The following snippet illustrates only the token portion. It does not send email, verify recovery authority, or change passwords. Base64 is merely a byte representation, not secret encryption.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;

public final class PasswordResetToken {
    private static final int TOKEN_BYTES = 32;
    private static final int TOKEN_TEXT_LENGTH = 43;
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DECODER = Base64.getUrlDecoder();
    private static final byte[] DOMAIN =
            "password-reset:v1:".getBytes(StandardCharsets.US_ASCII);

    private PasswordResetToken() {}

    public static String generate() {
        byte[] randomBytes = new byte[TOKEN_BYTES];
        RANDOM.nextBytes(randomBytes);
        try {
            return ENCODER.encodeToString(randomBytes);
        } finally {
            Arrays.fill(randomBytes, (byte) 0);
        }
    }

    public static byte[] digest(String token)
            throws GeneralSecurityException {
        if (token == null || token.length() != TOKEN_TEXT_LENGTH
                || !token.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Invalid token format");
        }

        byte[] decoded = DECODER.decode(token);
        try {
            if (decoded.length != TOKEN_BYTES
                    || !ENCODER.encodeToString(decoded).equals(token)) {
                throw new IllegalArgumentException("Non-canonical token");
            }
            MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
            sha256.update(DOMAIN);
            return sha256.digest(decoded);
        } finally {
            Arrays.fill(decoded, (byte) 0);
        }
    }
}
```

`SecureRandom` provides a cryptographic random generator, while `Base64.getUrlEncoder()` uses a URL-safe alphabet. See [Java SecureRandom](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/SecureRandom.html) and [Java Base64](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Base64.html).

Re-encoding to check canonical form ensures the same byte sequence is not accepted under multiple spellings. The prefix `password-reset:v1:` separates the digest's usage domain; it is not a pepper or secret. The data layer must still verify the `purpose` field and related subject.

When issuing, the application generates the token, saves the digest and metadata, and sends the plaintext to the proper receiving channel. Never log the token or include it in a shared object's `toString()`. If the email-sending system uses a queue requiring the token in the payload, that payload is secret data: restrict readers, protect storage, and retain briefly. Do not treat arbitrary queues or dead-letter queues as safe logging zones.

Checking string bounds before decoding avoids allocating for arbitrary input. Format errors are translated into an invalid-reset response at the service layer without returning stack traces to the client.

## 6. Single-Use Tokens Must Be Enforced Transactionally

### 6.1. Why Check-Then-Update Can Fail

Suppose requests A and B both carry token T:

```text
A: reads T → unused
B: reads T → unused
A: writes password P1
B: writes password P2
A and B: both mark T used, both return success
```

Both requests "checked the token," yet single-use is broken by the gap between reading and writing. Token consumption and credential replacement must succeed together or fail together.

### 6.2. A Controlled Processing Sequence

Before the write transaction, check input size, token format, rate limits, and new-password policy. A preliminary token lookup can reject invalid requests before running the costly password KDF. Create the new verifier outside long lock scopes, then **re-check all conditions** inside the transaction before updating.

Inside the transaction, one design may lock the account's credential row first, then conditionally consume the token. Every password-change path and recovery-configuration update must use compatible locking/versioning rules. This also prevents two different tokens from changing the password simultaneously in an uncontrolled way.

The SQL below illustrates the idea with PostgreSQL. Parameters come from the service having located the subject via the token; never take `account_id` from a client field and trust it unconditionally.

```sql
BEGIN;

SELECT credential_version, recovery_version, local_password_enabled
FROM account_credentials
WHERE tenant_id = :tenant_id AND account_id = :account_id
FOR UPDATE;

-- Service checks account eligibility and reads both locked versions.
UPDATE password_reset_requests
SET consumed_at = clock_timestamp()
WHERE token_digest = :token_digest
  AND tenant_id = :tenant_id
  AND account_id = :account_id
  AND purpose = 'PASSWORD_RESET'
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > clock_timestamp()
  AND issued_credential_version = :locked_credential_version
  AND issued_recovery_version = :locked_recovery_version
RETURNING id;

-- Must return exactly one row; otherwise ROLLBACK and reject.
UPDATE account_credentials
SET password_verifier = :new_password_verifier,
    credential_version = credential_version + 1,
    session_version = session_version + 1,
    password_changed_at = clock_timestamp()
WHERE tenant_id = :tenant_id AND account_id = :account_id
  AND credential_version = :locked_credential_version;

-- Must update exactly one row; failure at any step must ROLLBACK.
UPDATE password_reset_requests
SET revoked_at = clock_timestamp()
WHERE tenant_id = :tenant_id AND account_id = :account_id
  AND purpose = 'PASSWORD_RESET'
  AND consumed_at IS NULL AND revoked_at IS NULL;

INSERT INTO security_outbox (tenant_id, account_id, event_type)
VALUES (:tenant_id, :account_id, 'PASSWORD_RESET_COMPLETED');

COMMIT;
```

This is an illustrative snippet assuming checks performed by the service layer, not a standalone script runnable verbatim to yield a reset endpoint. Additional evidence, account status conditions, and data constraints must be verified in real implementations.

`FOR UPDATE` holds row locks until the transaction ends, serializing updates under the same convention. Correctness also depends on isolation level, error handling, and lock ordering; see [PostgreSQL — Row-Level Locks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS).

The example uses `clock_timestamp()` to check actual time at execution after waiting for locks. Avoid accidentally using the start time of a long-running transaction and accepting a token that expired while waiting.

If writing the verifier fails, marking the token used must also roll back. Return success only after commit. Notification emails can be sent from the outbox after commit, ensuring mail-sending errors do not drop the credential-change event.

### 6.3. When the Client Does Not Know Whether the Transaction Succeeded

If the network drops after commit, the user may hit submit again. The repeated request must fail per the used-token state and must not change the password a second time. The UI can guide signing in with the newly chosen password or requesting a new link, rather than encouraging continued submission of the old token.

If a more granular idempotent experience is needed, design an appropriate operation identifier and response. Never solve it by allowing a consumed token to be reused.

## 7. HTTP Design and Protecting Reset Links

An illustrative API may include:

```http
POST /auth/password-reset/requests
Content-Type: application/json

{"email":"an@example.test"}
```

```http
HTTP/1.1 202 Accepted
Cache-Control: no-store

{"message":"If the information matches, instructions will be sent via the registered channel."}
```

```http
POST /auth/password-reset/complete
Content-Type: application/json

{"token":"<reset-token>","newPassword":"<new-password>"}
```

Code `202` in the example indicates accepting the request, not proving an account exists or that email was sent successfully. Mail-infrastructure failures must be monitored internally without turning into an account-enumeration channel.

### 7.1. Constructing the Right URL

Use an HTTPS origin from trusted configuration or verified tenant domains. Never assemble links from request-supplied `Host`, `Forwarded`, or `X-Forwarded-Host` headers without trust controls. A valid link sent to a real email is still dangerous if it points to an adversary's server.

```text
https://identity.example.test/password-reset?token=<token>
```

Do not accept an arbitrary `returnUrl` to forward the user and token to another origin. If returning to the app is needed, use an allowlist of destinations and do not append the reset token to the destination URL. OWASP highlights the risk of constructing links from Host headers in [URL token guidance](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#url-tokens).

### 7.2. Opening a Link Does Not Mean Changing the Password

Email gateways may automatically open links for scanning. Therefore, a `GET` displaying the page must not change the password or consume the final reset right merely because the URL was visited. The change step must require an intentional action such as a `POST` form submission and satisfy related checks.

The link token may be exchanged for a short-lived recovery session scoped solely to password reset. In that case, token exchange and session creation must be designed against replay; a recovery session is not a regular login session. If the page uses cookies, CSRF, cookie attributes, and session fixation controls per deployment model are required.

### 7.3. Limiting Token Leakage Off the Page

The reset page should return appropriate headers, for example:

```http
Cache-Control: no-store
Referrer-Policy: no-referrer
```

Do not load analytics, ads, or unnecessary third-party content on pages containing the token. Audit URL logging across reverse proxies, CDNs, APM, and browser session-replay tools; moving the token into POST does not automatically erase copies in initial URL logs.

The frontend may remove the token from the address bar after safe ingestion using browser history APIs. This reduces some downstream traces yet does not revoke a token already logged by another component. Designs still need expiration, single use, and access controls.

## 8. Anti-Enumeration and Service Abuse Prevention

Generic responses solve only part of account enumeration. Differences in status codes, timing, response sizes, or quota application can also reveal accounts.

For example, an endpoint returning in 10 ms for non-existent emails while waiting 800 ms on the mail service for existing emails still leaks a signal despite identical text. One design decouples email processing from the HTTP response via a bounded queue. Do not treat adding a fixed sleep as proof that all timing channels have been eliminated.

Rate limiting must consider multiple dimensions:

- By traffic source and automation signals to curb bots.
- By requested identifier and receiving channel to avoid mail flooding.
- System-wide or per tenant to protect mail-service capacity.
- By token or recovery-code attempts to curb online guessing.

Never lock an account merely due to many "forgot password" requests: adversaries can cause denial of service for users. Likewise, always canceling all prior links upon every new request can prevent the account owner from ever using their email in time. Clear rate-limit/cooldown policies and link lifecycles are needed.

Do not run the password KDF for every junk token string. Validate format, rate limits, and token state first, then execute resource-heavy work. After computing the new verifier, still re-verify the token inside the transaction to handle expiration or concurrent updates.

CAPTCHA or additional challenges can serve risk-based anti-abuse, yet are not proof of account ownership. Anyone passing CAPTCHA must still provide valid reset proof.

## 9. New Password Policy and Completion Conditions

The new password passes through the same policy and encoder as during normal account creation or password change. Do not build a weaker validator solely for resets. Input limits must be consistent, without silent truncation, and support the system's chosen character input/encoding rules.

Every new verifier creation must use a fresh salt and current hashing configuration. Never store temporary passwords in the database or send new passwords via email for the user to "confirm again." Typing twice in the UI reduces typos and does not replace recovery proof.

If additional MFA verification or a waiting period is required for sensitive accounts, a valid email token only unlocks the next step. Authority to change the credential is exercised only when all mandatory proof is satisfied and bound to the same account, purpose, and operation.

Suspended accounts, deleted accounts, or accounts switched to SSO-only must not regain active status simply because a reset token is valid. Resetting a password and unlocking an account are distinct permissions.

## 10. Sessions, Refresh Tokens, and MFA After Reset

### 10.1. Changing a Password Does Not Automatically Revoke Every Session

A session cookie can still point to a valid session after the verifier is replaced. Signed JWT access tokens also do not lose their signature merely because a password hash changed. The system must decide and enforce a revocation policy.

In the transaction example, `session_version` is incremented. This mechanism only works if session/token verifiers actually check that version or an equivalent revocation state. If a resource server only verifies JWT signatures and does not read state, incrementing a version in the database does not immediately revoke existing access tokens.

One approach combines canceling server-side sessions, revoking refresh tokens, and bounding access token lifetimes. If immediate invalidation is required, appropriate state checks on the access path are needed. When caching is used, propagation delay and the acceptance window for stale tokens must be determined.

### 10.2. Do Not Turn Reset into an MFA Bypass

After reset, the user signs in through the normal process. Never automatically disable TOTP, remove passkeys, or issue a full-privilege session simply because the user clicked an email link.

If the user also lost their second factor, route them to the recovery flow for that authenticator with appropriate proof. A single password reset does not implicitly carry authority to re-enroll every factor.

Privileged accounts may need stronger proof, independent approval, or waiting periods per risk analysis. A single reset email is not grounds to claim all authentication assurance levels are satisfied; recovery requirements depend on the identity context and applicable AAL.

### 10.3. Do Not Alter Business Permissions

A successful reset changes the credential; it does not automatically grant extra RBAC roles, alter ABAC policies, or reactivate revoked administrative rights. Support paths must also obey least privilege: staff assisting recovery do not implicitly get to view verifiers or alter user permissions.

## 11. SSO Accounts, Recovery Emails, and Manual Support

### Accounts Authenticated at an IdP

If the application is only an OIDC/SSO relying party and does not manage local passwords, resets typically belong to the IdP. Never create a local password automatically merely because an OIDC email matches the email requesting recovery; doing so can open a login path outside organizational policy.

In multi-tenant environments, mapping email, issuer, and subject must be handled carefully. Email is a contact attribute, not always an immutable or globally unique identifier across providers.

### Changing Recovery Channels

Allowing a recovery email change right on the "Forgot Password" page and then sending the token to the new email inverts the trust relationship. A new channel must be established through an appropriately authenticated info-change flow with verification and notification.

One design uses `recovery_version` incremented when sensitive recovery configuration changes. Tokens issued under the old version no longer satisfy validity conditions. This policy must apply consistently to issuance, completion, and support actions.

### Help Desk and Workload Identities

Support staff should initiate an audited process rather than picking a password they know and sending it over chat. Questions like date of birth, school name, or public information are not strong proof merely because they are called "security questions."

Workload identities need separate credential re-issuance, key rotation, or re-federation mechanisms. Never use an employee's personal mailbox as the default reset path for privileged service accounts.

## 12. Notifications, Auditing, and Operations

After reset completes, send a notification to a trusted channel with the event timestamp and how to report if the user did not perform it. Never attach the new password, verifier, or an "undo" link that automatically restores the old credential with a single click.

Audit logs may contain:

```text
event_type=PASSWORD_RESET_COMPLETED
tenant_id=tenant-7
account_id=u-104
request_id=req-opaque-id
credential_version=18
result=SUCCESS
```

Never put tokens, token digests, passwords, or full request bodies into logs. Use separate internal IDs to correlate events. Audit logs require appropriate access permissions and retention periods because they still contain identity data and activity trails.

Useful operational metrics include request volume, email delivery success rate, completion count, expired token count, rate-limited ratio, and mail latency. Unusual shifts can indicate bots, mail-delivery failures, or users struggling in the flow.

An outbox for completion events decouples credential commit from sending notifications. Notification workers must deduplicate by event ID so retries do not generate floods of duplicate emails. However, notification retries must never repeat the password-change operation.

Cleanup jobs may delete expired token records after a chosen retention window. Cleanup does not replace expiration checks at the endpoint. If a token-exposure incident occurs, there must be a way to revoke affected tokens without waiting for them to expire naturally.

## 13. Scenario Analysis and Design Pitfalls

| Scenario | Required Outcome |
| --- | --- |
| An email with no account requests a reset | Generic response, no identity disclosure |
| Only an email gateway scanner opens the link first | Does not automatically change password or complete reset |
| Token expires while computing the password hash | Final transaction check rejects and does not change credential |
| Two requests concurrently use the same valid token | At most one credential-change transaction commits |
| Two different tokens concurrently reset one account | Versioning/locking rules prevent uncontrolled updates |
| Account owner changes password before old link is used | Old link is rejected by version check or revocation |
| Database errors after marking token used | Both token and credential changes roll back |
| Notification email fails after commit | Credential remains in changed state; notification retries separately |
| Valid email token yet missing required MFA | Do not skip missing proof |
| SSO-only application receives reset request | Follows IdP policy, does not create a local password path |
| Token sent to a role-change endpoint | Rejected for wrong purpose and permission scope |

Practical exercise: a platform currently allows 15-minute reset links, yet only marks the token used after updating the password in a separate transaction. The system also keeps old refresh tokens and automatically signs users in after reset.

Propose an alternative design specifying transaction boundaries, replay prevention, concurrent request handling, and session/MFA policy. The proposal must explain why someone knowing only the email cannot alter the credential, and why a completed token cannot be reused to change the password a second time.

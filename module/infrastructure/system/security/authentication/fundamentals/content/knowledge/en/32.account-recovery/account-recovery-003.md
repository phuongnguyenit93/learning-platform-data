# Recovery Codes

## 1. What Is a Recovery Code?

A **recovery code** is a pre-generated backup secret issued to users so they can regain access when they lose or can no longer use their primary authentication method. Codes are typically generated when users enroll MFA, passkeys, or another critical authentication mechanism.

For example, a user enables multi-factor authentication with a TOTP app and receives a set of multiple recovery codes. When their phone is lost, they can submit an unused code to prove access within a designed recovery workflow. Once accepted, that code must be consumed and never accepted again.

A recovery code is typically a **single-use bearer secret**: anyone holding a valid code who passes the remaining workflow checks can use it. Consequently, codes must be randomly generated with sufficient entropy, displayed safely upon issuance, stored as verifiers rather than plaintext, and revoked immediately after use.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, recovery codes are part of the credential and account recovery lifecycle. They prevent users from being locked out when losing an authenticator, but also introduce an alternative path attackers may target. Systems must safeguard code generation, storage, usage, revocation, and rotation.

## 2. What Problem Do Recovery Codes Solve?

An account may rely on passkeys, security keys, TOTP, or push approval. If all factors reside on a single device and that device is lost, the user may have no way left to sign in.

Recovery codes provide a backup method independent of the primary authenticator:

- Users can store codes in a secure location separate from their phone or security key.
- Each code is single-use, so using one does not create a long-lived reusable secret.
- Codes are generated before an incident occurs, avoiding the need to weaken identity checks while the user is locked out.
- A multi-code set supports recovery across multiple incidents until the user generates a new set.

Recovery codes do not solve every recovery problem on their own. If a user loses both their device and their backup codes, they still require a proofing or support workflow with appropriate assurance. Codes also do not prove civil identity; they only prove the requester controls a secret issued to that account.

## 3. Distinguishing Recovery Codes from Other Codes

The term "code" appears across many flows, but purposes and lifecycles differ:

| Code type | Purpose | Typical lifecycle |
| --- | --- | --- |
| **Recovery code** | Restore access when the primary authentication method is lost. | Pre-generated, usually single-use, persists until used or revoked. |
| **TOTP** | Authenticate using time-based codes derived from an enrolled secret. | Short-lived, typically rotates on a fixed interval. |
| **Email/SMS verification code** | Verify control over a contact channel or specific step. | Short-lived, bound to a single challenge. |
| **Password reset token** | Authorize setting a new password after passing a recovery flow. | Short-lived, single-use, bound to a reset request. |
| **Enrollment challenge** | Complete registration of a new authenticator. | Bound to an enrollment flow, expires, and single-use. |
| **Transaction approval code** | Confirm a specific operation or transaction. | Bound to transaction details and a single execution. |

Do not use recovery codes like time-limited OTPs unless explicitly designed to behave that way. Do not use recovery codes to confirm financial transactions or prove a user reviewed transaction details. They serve solely as backup evidence in an account recovery flow.

## 4. Recovery Codes Are Not Phishing-Resistant

A recovery code is a secret that can be copied and re-entered. It is not cryptographically bound to origin, RP ID, device, or request payload like WebAuthn/passkeys. If a user types a code into a spoofed site, an attacker can harvest and use it before the legitimate owner does.

Consumed codes are rejected on subsequent attempts, so single-use enforcement prevents replay after first use. However, an attacker can still steal and use a code ahead of the victim. Therefore:

- Do not market recovery codes as phishing-resistant.
- Enter codes only on the official website/app within a user-initiated recovery flow.
- Never send codes over email, chat, phone calls, or to support agents.
- Never ask users to read codes aloud to "verify their account."
- Protect recovery pages against phishing, open redirects, CSRF, and session substitution.
- When a code is used, notify the user via a verified contact channel.

If an organization requires a phishing-resistant backup, consider a second security key/passkey or an equivalent assurance method. Recovery codes can still serve as a last resort under strict policy.

## 5. Generating Secure Recovery Codes

Recovery codes must be generated using a **cryptographically secure pseudorandom number generator (CSPRNG)**. Never use timestamps, user IDs, sequential numbers, email addresses, weak PRNGs, or client-chosen values.

Reference design:

- Each code contains at least 128 bits of random entropy.
- Codes within the same set are independent and non-repeating.
- Codes are formatted for easy entry, such as Base64URL or Base32 per system convention.
- Codes may be grouped with separators for readability; separators are excluded from the secret after normalization.
- Each code has an individual identifier to track used or revoked state.

Example in Node.js generating 128-bit codes:

~~~ts
import { randomBytes } from "node:crypto";

function generateRecoveryCode(): string {
  return randomBytes(16).toString("base64url");
}

const recoveryCodes = Array.from({ length: 10 }, generateRecoveryCode);
~~~

16 random bytes correspond to 128 bits of entropy before encoding. This example illustrates generation; production systems must specify formatting, normalization, code count, uniqueness checks, and secure storage handling.

Never use `Math.random()`, UUIDs without sufficient cryptographic entropy, timestamps, or sequential values. If shorter codes are used for convenience, calculate actual entropy, enforce strict attempt limits, and assess online guessing risk. Never sacrifice unpredictability without compensating controls.

### 5.1. Code Count and Entropy

A set of multiple codes gives users backup coverage across multiple device-loss events. Every code must have independent entropy; never derive subsequent codes by incrementing from earlier ones.

The number of codes should balance recoverability against attack surface. More active codes mean more secrets that could be stolen. Systems can issue a moderate number, allow generating a fresh set after successful user authentication, and revoke old sets per policy.

### 5.2. Format Normalization

If users are allowed to enter codes with hyphens or lowercase letters, the server must normalize input using deterministic rules:

1. Strip only the specified separator characters.
2. Normalize case if the format is case-insensitive.
3. Reject characters outside the valid alphabet.
4. Validate length before querying verifiers.
5. Do not auto-correct ambiguous characters in multiple ways that could map different inputs to the same code.

Normalization must not reduce entropy or cause two distinct codes to collapse into the same value.

## 6. Displaying and Delivering Codes to Users

Recovery codes should generally be displayed only once immediately upon generation. Users should be instructed to store them somewhere accessible if their primary device is lost, yet protected from unauthorized access.

Appropriate storage options may include:

- A strongly protected password manager with secure sync.
- A printed copy locked in a safe location separate from the primary authenticator.
- An organization-managed encrypted vault, subject to appropriate policy and access controls.
- A physical backup medium protected against unauthorized access.

Avoid:

- Sending recovery codes over email or SMS as a convenient backup copy.
- Saving screenshots in an uncontrolled synced photo library.
- Placing codes into plaintext notes, support tickets, chat messages, or shared documents.
- Storing codes solely on the same device holding the primary authenticator without separate protection.
- Taking photos or screen recordings while codes are displayed.

The UI should clearly state that these are single-use secrets, must not be shared with anyone, and cannot be viewed again once closed. If a user fails to save them, allow generating a new set after reauthentication and revoking the previous set per policy.

### 6.1. Do Not Re-Send Old Codes

Because the server should not store plaintext recovery codes, it cannot re-send old codes if the user forgets where they saved them. If the user can still sign in with another strong method, they can reauthenticate and generate a new set. Otherwise, they must go through recovery proofing or approved support.

Never build a "show my recovery codes again" feature by storing plaintext or reversible encryption merely for support convenience. Doing so turns the recovery store into a high-value target.

## 7. Storing Verifiers Instead of Plaintext

The server must verify submitted codes without keeping plaintext in the database. It can store a verifier derived from each code, bound to the account and code set.

Because recovery codes are randomly generated with high entropy, a cryptographic hash or server-keyed HMAC may be appropriate. HMAC with a pepper/key held in a KMS or secret manager reduces the risk that a database dump can be used directly to test codes offline unless the key is compromised alongside the database.

Conceptual record schema:

| Field | Meaning |
| --- | --- |
| `codeId` | Identifier of a single recovery code record. |
| `principalId` / `tenantId` | Account owner and organization. |
| `setId` | Batch of recovery codes issued together. |
| `verifier` | HMAC/hash of the normalized code, not plaintext. |
| `keyVersion` | Pepper/KMS key version used to compute the verifier. |
| `createdAt` | Issuance timestamp. |
| `usedAt` | Timestamp when the code was consumed, if used. |
| `revokedAt` | Timestamp when the code or set was revoked. |

If HMAC is used, keys must be managed separately from the database, with rotation procedures and key versioning. If an unkeyed hash is used, ensure codes have high entropy and avoid short codes susceptible to offline brute force. For human-chosen or lower-entropy codes, use stronger verifier designs and carefully evaluate offline guessing risk.

Never write plaintext recovery codes to databases, caches, analytics, application logs, audit logs, or telemetry. Keep codes out of exception messages and tracing spans.

## 8. Verifying and Consuming Recovery Codes

A secure recovery flow can proceed as follows:

1. The user intentionally opens the official recovery page.
2. The server creates a short-lived recovery transaction bound to the principal/account hint, tenant, browser session, and purpose.
3. The user submits a recovery code.
4. The server normalizes the format, checks rate limits, and locates verifiers belonging to that account.
5. The server verifies the code against the stored verifier.
6. The server **atomically consumes the code**: only one request may transition the code from unused to used.
7. The server enforces recovery policy: evaluates risk, revokes sessions/tokens if needed, and requires re-enrolling authentication methods.
8. The server notifies the user and writes an audit event without the code.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant R as Recovery service
    participant D as Credential database
    participant P as Policy / risk engine
    U->>B: Open official recovery flow
    B->>R: Start recovery transaction
    R-->>B: Short-lived challenge
    U->>B: Enter recovery code
    B->>R: Code + transaction ID
    R->>R: Normalize, rate limit, and verify verifier
    R->>D: Consume code if unused (atomic)
    D-->>R: Success or already used
    R->>P: Evaluate recovery and next steps
    P-->>R: Allow per policy or escalate for review
    R-->>B: Result and safe instructions
~~~

A valid code is evidence to continue the recovery workflow, not necessarily sufficient to unlock the entire account unconditionally. For instance, privileged accounts or accounts showing signs of compromise may require additional verification, waiting periods, approvals, or security alerts.

## 9. One-Time Use and Atomicity

Recovery codes must be consumed exactly once. A common bug is checking whether a code is unused and updating it afterward in two separate operations:

~~~text
if code.used_at is null:
    verify(code)
    update code.used_at
    accept()
~~~

Two concurrent requests can both read `used_at = null` and both succeed, breaking single-use enforcement.

Instead, the server must use a transaction, row lock, compare-and-swap, or conditional update statement so only one request succeeds:

~~~sql
UPDATE recovery_codes
SET used_at = CURRENT_TIMESTAMP
WHERE code_id = :code_id
  AND principal_id = :principal_id
  AND used_at IS NULL
  AND revoked_at IS NULL;
~~~

Accept only if exactly one row was updated and the verifier matched. In distributed multi-node systems, this operation must rely on a state store with appropriate consistency guarantees; local caches are insufficient to guarantee global single-use enforcement.

If code consumption succeeds but creating the recovery session fails, do not resurrect the used code. Persist the recovery transaction state and allow idempotent continuation upon retry, or route to controlled support.

## 10. Rate Limiting and Guessing Prevention

Recovery endpoints are high-value targets because they can help attackers bypass MFA. Apply multi-dimensional limits:

- By principal/account, even when the account hint is unverified.
- By IP/network and device as risk signals.
- By recovery transaction and time window.
- By tenant or client when endpoints are shared.
- By regeneration frequency or requests for a new code set.

Do not rate-limit solely by IP, as attackers can distribute requests. Nor should you permanently lock an account after a few wrong attempts, as attackers could intentionally cause denial of service against victims. Use progressive cooldowns, additional challenges, risk reviews, and appropriate notifications.

Error responses should remain generic, such as "Unable to verify this code or it is no longer available." Do not reveal remaining code counts, whether a code exists, or whether an account hint matched before the user is appropriately verified.

## 11. Revoking and Rotating Recovery Code Sets

A set may contain multiple independent codes. When one code is used, at a minimum that code must be marked used. Policy may leave unused codes active for future recovery, but the risk that the set was copied must be evaluated.

Scenarios where the entire remaining set should be revoked and replaced after verification:

- The user suspects a printed copy or password manager was exposed.
- A device or account storing the codes was compromised.
- A recovery code was used during an anomalous event.
- The user just completed account recovery after losing a device.
- Administrators or security teams require rotation under incident policy.

When issuing a new set:

1. Verify the user via a currently trusted method or an approved recovery flow.
2. Generate a new `setId` and fresh random codes.
3. Store new verifiers without storing plaintext.
4. Revoke all remaining active codes from the old set within the same transaction or consistent workflow.
5. Display the new set once and instruct the user to store it safely.
6. Send a notification that the code set has been rotated.

Do not issue a new set while leaving multiple old sets active indefinitely unless policy explicitly justifies it and bounds the total number of valid codes.

## 12. Recovery Codes and Post-Recovery Steps

Using a recovery code should not end the workflow right at code verification. The system must determine the resulting account state and authentication methods.

A typical post-verification sequence includes:

1. Consume the recovery code.
2. Check account status, risk signals, and recent security events.
3. Revoke suspicious sessions, or all sessions if account compromise is possible.
4. Revoke related refresh tokens/grants as needed; inspect still-valid access tokens.
5. Require enrolling a new passkey/security key or authenticator.
6. Review and replace remaining recovery codes if the set might be exposed.
7. Review recovery email/phone numbers and newly added enrollments.
8. Notify via verified contact channels.
9. Record audit events and optionally enforce a waiting period before certain sensitive changes.

Recovery codes must never bypass account locks resulting from fraud, administrative action, or security investigations. If an account is suspended, that policy must still hold.

## 13. Privacy and Auditing

Audit events should record:

- Principal/tenant and recovery transaction ID.
- Internal `codeId` or `setId`, never the plaintext code.
- Attempt timestamp, outcome, and consumption status.
- Requesting actor or channel.
- Policy decision and downstream actions such as session revocation or new factor enrollment.
- Request/correlation ID for investigation.

Never record recovery codes in logs, URLs, query strings, analytics, crash reports, support tickets, or emails. Never store screenshots of codes in user profiles.

Notifications after code usage should state that recovery was started or completed and provide instructions to report unauthorized activity. Avoid disclosing how many codes remain or unverified details of other factors.

## 14. Design Example: User Loses Phone

A user had enabled passkey and TOTP on their phone. During MFA setup, they downloaded a set of recovery codes and saved them in a password manager. Later, their phone is lost.

**Recovery flow:**

1. The user opens the official website and selects "Lost access to authenticator."
2. The server creates a short-lived recovery transaction bound to the browser session.
3. The user retrieves a code from their password manager and enters it into the form.
4. The server checks the verifier, unused status, rate limits, and account policy.
5. The server consumes the code atomically.
6. The risk engine evaluates the lost-device event. Per policy, the system revokes the phone's passkey/TOTP and related sessions/tokens.
7. The user completes supplemental verification if required by policy, then enrolls a passkey on the new device.
8. The system generates a new set of recovery codes, revokes remaining codes from the old set, and displays the new set once.
9. The system sends a security notification to verified channels and writes an audit event without codes.

**If codes are also lost:** the system routes the user to identity proofing or an approved support workflow. Never allow support staff to bypass verification merely because the caller knows an email address, date of birth, or public details.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Generating codes with weak PRNG or predictable values | Attackers can guess recovery codes. | Use CSPRNG with sufficient entropy. |
| Storing plaintext recovery codes | Database/log leak exposes recovery paths. | Store verifiers; isolate pepper/keys if using HMAC. |
| Allowing codes to be reused | Stolen codes can be replayed. | Atomic one-time consumption. |
| Separate check-then-update state logic | Concurrent requests can both succeed. | Transactions, row locks, or conditional updates. |
| Sending codes via email/SMS/chat | Creates interceptable copies. | Display once through official channel; guide safe storage. |
| Allowing users to view old codes again | Requires storing plaintext or reversible data. | Generate a new set after auth and revoke the old set. |
| Treating recovery codes as phishing-resistant | Attackers can harvest codes on fake sites. | Warn clearly, protect recovery UI, and prefer phishing-resistant backups. |
| No attempt limits | Brute force and enumeration. | Multi-dimensional rate limits, cooldowns, and generic errors. |
| Permanently locking account after a few wrong tries | Attackers can trigger denial of service. | Controlled throttling/risk review. |
| Issuing new sets without revoking old sets | Increases active secret count and attack surface. | Track set IDs and rotate intentionally. |
| Allowing a valid code to bypass all policies | Locked or compromised accounts get unlocked improperly. | Enforce account status, risk, and approval checks. |
| Completing recovery while keeping compromised sessions | Attackers continue using old sessions. | Evaluate and revoke related sessions/tokens. |
| Logging codes into audit or support tickets | Creates a new secret exposure path. | Log only code ID, state, and correlation metadata. |

## 16. Recovery Code Implementation Checklist

Before deploying recovery codes to production, verify:

1. Are recovery codes generated via CSPRNG with sufficient and independent entropy per code?
2. Is the format easy to enter without significantly reducing unpredictability?
3. Are codes displayed once and are users instructed on safe storage?
4. Does the server store verifiers instead of plaintext, with peppers/keys managed separately?
5. Is code normalization deterministic, length-bounded, and strict about invalid characters?
6. Are recovery transactions short-lived and bound to the right principal/tenant/session and purpose?
7. Are codes verified and atomically consumed single-use across all nodes?
8. Is rate limiting enforced by account, IP/network, device, transaction, and tenant?
9. Do error responses avoid leaking code existence, remaining code count, or account data?
10. Are recovery codes treated as phishable bearer secrets rather than phishing-resistant factors?
11. Does post-recovery handling review sessions/tokens, lost credentials, recovery methods, and account status?
12. Is there a policy to rotate/revoke the entire set on suspected exposure or post-incident?
13. Is an alternative proofing/support workflow available when users lose both authenticators and recovery codes?
14. Do audits, logs, and analytics exclude plaintext codes and sensitive data?
15. Have duplicate codes, used codes, revoked codes, brute force, race conditions, replay, stale caches, and recovery from a new device been tested?

**Conclusion:** Recovery codes are backup secrets used to restore access when users lose their authenticators. Codes must be randomly generated with sufficient entropy, displayed once, stored as verifiers rather than plaintext, rate-limited, and consumed atomically. Because recovery codes can be phished or stolen prior to use, they do not replace phishing-resistant passkeys/security keys. After code use, the system must evaluate risk, revoke related sessions/tokens, re-establish authentication methods, and manage remaining codes under clear policy.

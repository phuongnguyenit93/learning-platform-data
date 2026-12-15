# Password reset: securing password reset and recovery workflows

Forgetting passwords is common, so applications need to let users regain access without requiring operations staff intervention in every case. However, password reset is also a critical entry point into the identity system. If an actor can request a password reset for someone else's account, guess or replay a token, compromise an email channel, or exploit a weak support workflow, they can take over an account without directly exploiting the login screen.

In **identity attack surface** management, the entire password reset process must be treated as an authentication flow authorized to re-grant access. This flow includes the reset request, verification of control over the contact channel, token issuance and redemption, password update, handling of active sessions, and post-change monitoring. Every step must have a clear purpose, trust conditions, limits, and evidence.

Within module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, this lesson focuses on identifying and reducing the identity system's attack surface. Password reset directly touches identities, account data, email/SMS, notification services, support systems, and existing application sessions. A sound design protects both users and operational continuity, avoiding creating new weaknesses when users encounter access issues.

## 1. Distinguishing password reset and account recovery

The two terms are often used interchangeably but have distinct scopes:

| Concept | Purpose | Verification level |
|---|---|---|
| **Password reset** | Setting a new password while the user still controls a registered verification channel, such as a recovery email | Verifying control of a channel or factor already linked to the account |
| **Account recovery** | Recovering an account when the user no longer has access to normal recovery factors or channels | May require multiple pieces of evidence, risk checks, or a controlled support workflow |
| **Password change** | Changing a password when the user is already logged in and can re-authenticate | Typically requires the current password or strong authentication before changing |

Password reset must not automatically become a path to bypass MFA, device verification, or account protection controls. If a user loses both their password and MFA factor, that is an account recovery scenario requiring a separate policy. Assess the risk of alternative channels and never lower assurance levels merely for workflow convenience.

Security questions or easily discoverable personal details are not reliable proof of identity. Birthdates, addresses, school names, or profile answers can be exposed via social media, data breaches, or public records. If a manual recovery workflow is necessary, use verification criteria with appropriate assurance and anti-fraud controls.

## 2. Password reset flow and trust boundaries

A typical flow includes the following steps:

1. The user opens the forgot-password feature and submits an account identifier, typically email or username.
2. The system receives the request, applies rate limiting, and returns a generic message.
3. If the account exists and is eligible, the system creates a reset token and sends a link to the previously verified channel.
4. The user opens the link, views the reset page, and enters a new password.
5. The server verifies the token, expiration, usage status, and password policy.
6. The system atomically consumes the token, updates credentials, and handles related sessions/credentials.
7. The system sends a password change notification and records a secure audit event.

```mermaid
flowchart TD
    User["User"] --> Request["Request password reset"]
    Request --> Rate["Rate limit and generic response"]
    Rate --> Lookup["Look up account"]
    Lookup -->|Valid account| Token["Generate random token\nStore hash + expiry"]
    Lookup -->|Invalid| Generic["Response without disclosing account"]
    Token --> Delivery["Send to verified channel"]
    Delivery --> Link["User opens link"]
    Link --> Form["New password page"]
    Form --> Verify["Verify token and password policy"]
    Verify -->|Valid| Consume["Consume token atomically"]
    Verify -->|Invalid| Reject["Reject securely"]
    Consume --> Update["Update password"]
    Update --> Revoke["Handle sessions and credentials"]
    Revoke --> Notify["Notify and audit"]
```

Key trust boundaries:

- **Browser to application:** reset requests and tokens can be observed or tampered with if HTTPS, headers, and URL handling are insecure.
- **Application to database:** reset tokens and usage state must be stored securely, updated consistently, and protected from broad read access.
- **Application to email/SMS services:** reset details are transmitted via external providers; manage credentials and data in transit.
- **User to recovery channel:** email or phone number serves as a recovery factor; the security of this channel directly impacts the account.
- **Application to session and MFA systems:** after a reset, determine which sessions, refresh tokens, API tokens, and authentication factors remain valid.
- **Support to account:** manual actions can re-grant access and require distinct authorization, verification, and logging.

Receiving a request at the reset endpoint must not be treated as proof that the sender owns the account. The initial request merely initiates the workflow; proof of channel control must be verified before allowing a password change.

## 3. Secure reset tokens

A reset token is a temporary bearer credential: anyone holding a valid token can complete the new-password step according to the token's authority. Thus, tokens must be unpredictable, short-lived, single-use, and bound to the right account and purpose.

### 3.1. Generate high-entropy random tokens

Use a cryptographically secure random number generator (CSPRNG); do not use timestamps, sequential numbers, unsuitable UUIDs, usernames, emails, or predictable values. Tokens need sufficient entropy to render online guessing infeasible, even if the endpoint receives high request volumes.

Example generating a token in Python:

```python
import secrets

reset_token = secrets.token_urlsafe(32)
```

This illustrates generating a random value using the standard library. In real applications, ensure the token is never written to logs, traces, or analytics systems; deliver it only through the verified recovery channel.

### 3.2. Store only a hash of the token

There is no need to store raw tokens in the database. Store a cryptographic hash of the token and compare hashes when the user submits it back. Because reset tokens are randomly generated with high entropy, a fast cryptographic hash function like SHA-256 is generally suitable for storing the reference digest; this differs from user passwords, which may be weak and require dedicated password hashing such as Argon2id, scrypt, or bcrypt with proper configuration.

Example:

```python
import hashlib

token_hash = hashlib.sha256(reset_token.encode("utf-8")).hexdigest()
```

Note: never use this example to store passwords. Token hashing and password hashing serve two different purposes. HMAC with a server-side key can be used if the architecture needs an extra layer of protection for reference data, though that key must also be managed as a secret.

### 3.3. Bind tokens to the exact purpose and account

Each token should bind to:

- Internal Account ID, not merely the email provided in the current request.
- Specific purpose: password reset, email verification, or another workflow.
- Issuance and expiration timestamps.
- Used, revoked, or active state.
- Credential version or account state at issuance if detecting stale tokens is needed.
- Necessary audit metadata, avoiding storing unneeded data.

Never share a single token across multiple accounts, purposes, or reset attempts. An email verification token must not automatically be accepted as a password reset token without explicit design and policy.

### 3.4. Expiration and single-use

Set a short expiration aligned with sensitivity and user experience. No single number fits every product; organizations must set durations based on risk, delivery channels, and support capacity. Expired tokens must be rejected server-side, even if the link still sits in the user's inbox.

Once a reset succeeds, the token must be consumed or revoked. Token verification and marking it used must occur atomically so two concurrent requests cannot both succeed. For example, conditionally update the token status within a transaction and update the password only if exactly one request transitions the token from `unused` to `used`.

When a user requests a new token, enforce a policy for old tokens: revoke previous tokens or strictly limit active tokens. Do not leave multiple old tokens active long-term without reason. Issuing a new token should not automatically lock the account or enable others to cause a denial of service by repeatedly requesting resets.

## 4. Preventing token leakage via URLs and browsers

Reset links often contain tokens in the URL so users can open them from email. This is a bearer secret, so URLs can become a leakage vector through browser history, proxies, access logs, analytics tools, screenshots, or the `Referer` header.

Recommended measures:

- Use HTTPS exclusively with a statically configured canonical hostname.
- Never construct reset URLs from unverified `Host` or `X-Forwarded-Host` headers; this prevents host-header poisoning from sending links to an attacker-controlled domain.
- Exclude tokens from logs, analytics, error reporting, telemetry, or request-replay tools.
- Set `Referrer-Policy: no-referrer` on the reset page and avoid loading third-party resources from pages containing the token.
- Minimize how long the token remains in the URL; upon receipt, exchange the token for short-lived reset state in a secure session and redirect to a clean URL, depending on architecture.
- Never forward tokens to user-supplied redirect URLs or domains outside an allowlist.
- Use `Cache-Control: no-store` for pages and responses containing sensitive reset information.
- Avoid keeping tokens in navigation history longer than necessary; implementation and guidance should account for browser behavior and email link scanners.

Some enterprise email systems or security tools automatically open links to scan for safety. Therefore, the initial GET request must not automatically complete the password change or consume the token. GET should display a confirmation/form page; state mutation must occur through an explicit POST action after the user enters a new password. This mitigates the risk of link scanners accidentally consuming the token before the user.

## 5. Preventing account enumeration

Account enumeration happens when an actor can determine if an email or username exists in the system by comparing responses from the reset feature. For instance, returning "account not found" for non-existent emails versus "email sent" for valid accounts. This information aids targeted phishing, credential stuffing, or user list harvesting.

To reduce risk:

- Use a generic message, such as: "If this information matches an account, recovery instructions will be sent to the registered channel."
- Keep response codes and structures consistent for existing and non-existing accounts.
- Avoid noticeable processing-time disparities; asynchronous processing and early responses can help.
- Do not disclose partial emails, phone numbers, or account statuses in public responses if doing so leaks information.
- Do not let token validation endpoints disclose account or internal information before the token is validated.

Generic messaging does not mean the system must send emails to every address. The system only sends when the account exists and satisfies policy; users still receive the same public message. General support instructions can be provided without revealing account existence.

## 6. Rate limiting and anti-abuse

Reset endpoints are publicly exposed and easily automated. Rate limiting must prevent token guessing, email/SMS spamming, endpoint scraping, and resource exhaustion, while preventing actors from locking out a victim's account via repeated reset requests.

Combine multiple limiting dimensions:

- By IP or network source, accounting for shared NAT and proxies.
- By normalized account identifier stored safely to avoid logging raw emails unnecessarily.
- By device or risky session where legal and privacy bases allow.
- By count of emails/SMS sent to a single address or phone number within a time window.
- System-wide and per notification provider to control cost, queues, and deliverability.
- By token verification endpoint to deter online guessing.

Do not rely solely on IP because many legitimate users share NAT, and actors can distribute sources. Do not permanently lock accounts solely for receiving many reset requests; this turns recovery into a denial-of-service tool. Delays, send caps, CAPTCHA, or step-up risk checks can be applied as needed, balanced against legitimate user accessibility.

Limits need alerting and tunability. Log throttling reasons safely to distinguish attacks, integration errors, and accidental user retries.

## 7. Protecting recovery channels

A reset link is only as strong as the security of the channel receiving it. If email is compromised, an actor can intercept the reset token. If a phone number is hijacked via SIM swap or SMS forwarding, SMS recovery codes can be stolen.

When designing recovery channels:

- Send only to email addresses or phone numbers previously verified and bound to the account.
- Disallow changing the token-receiving email/phone number within the same reset flow.
- When users change recovery channels, require appropriate authentication and notify the old channel if possible.
- Do not treat SMS as a strong factor for all account types; evaluate risks of SIM swap, number porting, and phone number hijacking.
- For privileged or high-risk accounts, require additional verification, approval workflows, or pre-issued recovery codes.
- Never disclose tokens or new passwords via email/SMS; send links or one-time codes as designed.
- Alert users to reset requests they did not initiate and provide official support contact channels.

Never automatically replace or remove MFA simply because a password reset succeeded. If a user loses MFA, a separate recovery workflow with commensurate verification is required. If policy mandates MFA re-enrollment after an incident, revoke old factors and notify clearly.

## 8. Validating new passwords and updating credentials

Even with a valid token, the new password must satisfy the application's authentication policy. Policies should favor long passwords, support password managers and pasting, check against common or breached passwords via suitable services, and avoid baseless character-composition rules.

Key principles:

- Never send new passwords via URLs, query strings, emails, or logs.
- Use POST over HTTPS to submit new passwords.
- Never silently truncate passwords; maximum length limits must be sufficiently large and clearly documented.
- Hash passwords using dedicated algorithms like Argon2id, scrypt, or bcrypt with proper cost parameters; use a unique salt per password.
- Never encrypt passwords reversibly.
- If password managers are supported, allow pasting and autofill.
- Include password confirmation if UX warrants it, but do not treat double entry as a primary security control.
- Return clear errors without disclosing token or account state to non-holders of the token.

Password changes should be recorded with timestamp and status for auditing. Never write passwords or reset tokens to event logs.

## 9. Handling sessions, refresh tokens, and MFA after reset

A successful password change does not automatically invalidate previously issued credentials. Applications need clear policies for:

- Session cookies and server-side sessions.
- Refresh tokens and long-lived access tokens.
- User-generated API keys or personal access tokens.
- Trusted devices and remember-me tokens.
- Recovery codes, passkeys, and MFA factors.
- Active sessions on mobile, desktop, or other devices.

For self-service forgotten-password resets, a safe option is revoking active sessions or requiring re-login across devices while letting the user know if they can retain their current session. For suspected account compromise, revoke aggressively: affected sessions, refresh tokens, and at-risk credentials, then require re-authentication and review anomalous activity.

If access tokens are self-contained JWTs without server-side revocation, old tokens remain valid until expiration. Consider short-lived access tokens, token version/security stamps, introspection, or denylists per architecture. Never assume changing a password invalidates already-issued JWTs.

Post-reset notifications should go to verified channels. Notifications should state the timestamp of the change, action steps if the user did not perform it, and official support links. Never include the new password or token in notifications.

## 10. Account recovery and support operations

Users may lose access to email, phone, or MFA. At this stage, support workflows can become a shortcut to account takeover. Support staff must not rely solely on public information, security answers, or urgent phone requests.

A controlled recovery workflow requires:

1. Classifying accounts by risk level: standard users, administrators, financial accounts, or accounts with sensitive data access.
2. Defining independent evidence and assurance levels required before modifying authentication channels.
3. Requiring additional approval for high-impact actions or MFA factor changes.
4. Separating requester, verifier, and approver roles when risk demands dual control.
5. Recording audit events detailing who acted, why, what evidence type was reviewed, and when; avoid retaining sensitive documents beyond necessity.
6. Sending notifications to both old and new channels when recovery details change.
7. Revoking at-risk sessions and credentials upon completion.
8. Enforcing cooling-off periods or additional verification steps for high-risk changes.

Support personnel must never ask users to read passwords, send reset tokens, or provide recovery codes via chat/email. Internal workflows must use officially provisioned verification tools and action permissions.

## 11. Monitoring and auditing password resets

Password reset requires telemetry to detect abuse and aid investigations, but logs must not become a store for tokens or authentication data.

Metadata events to record:

- Reset requests received, throttled, or rejected.
- Delivery channel used in masked form or internal identifier.
- Token issued, expired, revoked, redeemed, or rejected.
- Failed verification attempt counts and network source at needed granularity.
- Password change completion and timestamp.
- Revoked sessions/refresh tokens/API credentials.
- Changes to recovery email, phone number, or MFA factors.
- Support staff or admin recovery interventions.

Never log reset tokens, passwords, MFA codes, recovery codes, session cookies, or authentication headers. Use internal account IDs, event IDs, correlation IDs, and minimized source metadata to link events. Enforce access controls, retention periods, and export restrictions on logs.

Useful metrics and alerts:

- Reset request rate relative to total accounts and per source.
- Unusual email/SMS counts sent to the same address or phone number.
- Rate of invalid, expired, or replayed tokens.
- Multiple accounts targeted for reset from a single source or pattern.
- Successful reset followed by email change, MFA disablement, or new API key creation.
- Spikes in manual recovery requests or focus on privileged accounts.
- Off-hours or anomalous-location reset events combined with other risky behaviors.

A single metric is insufficient to conclude an account is under attack. Correlate signals with login history, device changes, MFA activity, and post-reset behavior to reduce false positives.

## 12. Example: customer portal reset workflow

Suppose a customer portal uses verified email as its recovery channel. A user enters their email on the "Forgot password" page. The system returns the exact same message for every address. For valid accounts, the backend generates a random token, stores its hash, binds it to the account ID and expiration, and emails the link to the registered address.

When the user opens the link, the application renders the reset page over HTTPS. GET only displays the form and does not consume the token. The page loads no third-party analytics or assets, and sets `Referrer-Policy: no-referrer` and `Cache-Control: no-store`. When the user submits a new password via POST, the server checks the token, expiration, usage state, and password policy.

Inside a transaction, the server marks the token used if still valid, updates the password hash, and increments the credential version. Old sessions and refresh tokens are revoked per policy. The system notifies the verified email and writes an audit event without tokens or passwords.

If the user no longer has email access, they are routed to account recovery with a separate verification workflow. Support staff are prohibited from changing the reset email based solely on a phone call or public personal details.

## 13. Controlled testing checklist

Test in approved environments and accounts, preferring staging with test emails and synthetic tokens. Never use real user accounts or send bulk emails/SMS for testing.

| Test case | Expected result |
|---|---|
| Existing vs. non-existing email | Public responses do not disclose any difference |
| Incorrect random token | Rejected, no account modification |
| Expired token | Rejected, requiring a new workflow |
| Already-used token | Cannot be redeemed a second time |
| Two concurrent requests using the same token | At most one request succeeds |
| Account A's token used for Account B | Rejected |
| Reset token used for another purpose | Rejected |
| GET link opened by email scanner | Does not change password or consume token |
| Anomalous Host header | Link still uses configured canonical hostname |
| User-supplied Redirect URL | Does not forward token or user to untrusted domain |
| Repeated continuous reset requests | Rate limiting takes effect without locking victim's account |
| Successful reset | Sessions and credentials handled per policy; user notified |
| Support-assisted reset | Appropriate verification, approval, and audit |
| Logs and telemetry | Contain no tokens, passwords, or recovery codes |

After testing, verify that business actions, notifications, and audit events are accurate. Retain redacted evidence and record scope, test accounts, timestamps, and results.

## 14. Common mistakes

- **Disclosing account existence:** differing messages or response times enable enumeration.
- **Using predictable tokens:** timestamps, sequential IDs, or structured values weaken resistance to guessing.
- **Storing raw tokens:** unauthorized database reads allow direct token use.
- **Long-lived or reusable tokens:** widen hijacking and replay windows.
- **Non-atomic token consumption:** two concurrent requests can both change the password.
- **Building links from untrusted Host headers:** emails may contain attacker-controlled domains.
- **Leaving tokens in logs or analytics:** creates extra leakage points for bearer credentials.
- **Letting GET complete the reset:** email scanners or browser prefetching can accidentally consume tokens.
- **IP-only rate limiting:** misses distributed abuse or impacts users behind shared NAT.
- **Locking accounts on high reset volume:** turns recovery into a denial-of-service mechanism against victims.
- **Emailing new passwords:** turns mailboxes into long-term credential stores.
- **Failing to revoke sessions and refresh tokens:** prior session hijackers retain access after password changes.
- **Using password reset to bypass MFA:** undermines the assurance of the entire identity system.
- **Uncontrolled support recovery:** turns staff or manual processes into easily manipulated entry points.

## 15. Self-check

1. Why must reset tokens be random, short-lived, and single-use?
2. Why can a SHA-256 hash of a random reset token be stored, whereas standalone SHA-256 should not be used to store user passwords?
3. How can reset messages avoid disclosing whether an email exists in the system?
4. Why should a GET request opening a reset link not automatically complete the password change?
5. What does a valid signature or reset token prove about account control, and what are the limits of that proof?
6. After a password change, which sessions, refresh tokens, and MFA factors need review?
7. Why does account recovery via support staff require separate verification levels and auditing?

When you can answer these questions, you can model password reset as an authentication flow with clear trust boundaries, control tokens from issuance to revocation, mitigate enumeration and automated abuse, protect recovery channels, handle post-change sessions, and maintain monitoring evidence. This is essential to inventorying and reducing the identity attack surface across the entire system.

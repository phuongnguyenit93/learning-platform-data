# Recovery Links — Designing Secure Account Recovery Links

A user forgets their password and requests a recovery link sent to their registered email address. The email arrives in their inbox, the user opens the link, confirms the request, and sets a new password. This flow looks simple, yet the link in the email is effectively a bearer credential: anyone who obtains the URL can attempt to exercise the recovery privilege it carries. If the token has low entropy, remains valid too long, is reusable, gets written to logs, or is consumed by an email scanner before the user opens it, an attacker can take over the account or the legitimate user can be locked out of the flow.

A **recovery link** is a URL carrying a token or secret reference to continue an account recovery workflow. It is typically sent via email, and occasionally via another verified channel. Opening the link only proves that the actor holds the link at that moment; it does not inherently prove legal identity, high-assurance account ownership, or phishing resistance of the email channel.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson teaches how to design recovery links around trust boundaries, manage single-use tokens, prevent enumeration and replay, handle link scanners, protect URLs from leakage, bind transactions to the rightful account, and enforce appropriate assurance. The goal is controlled access restoration followed by safeguarding existing sessions, authenticators, and credentials.

## 1. What Are Recovery Links Used For?

Recovery links are commonly used to:

- Reset a password when a user forgets it.
- Verify an email address during registration or an email-change workflow.
- Restore access when a user loses an authenticator, if policy allows.
- Continue an approved account recovery workflow.
- Confirm a sensitive operation initiated from another session.

The same token type should not be used across all purposes. Tokens for password reset, email verification, and email-change confirmation need distinct purposes so a token from one flow cannot be used in another.

| Link type | Purpose | Privileges to grant |
| --- | --- | --- |
| Password reset | Allow setting a new password | Only change the password of the exact account after transaction verification |
| Email verification | Verify control over an email address | Only verify the pending address; do not automatically sign in or elevate privileges |
| Email change confirmation | Confirm an email change | Only confirm the initiated change bound to the account |
| Account recovery continuation | Continue a previously checked recovery flow | Only complete steps permitted by policy |
| Sensitive action confirmation | Confirm a specific operation | Only confirm the exact action, object, and transaction |

A recovery link is not a general-purpose session cookie. When the token is accepted, the server should establish a scope-limited, time-bounded recovery transaction. The user may only execute the defined recovery operation and must not use the token to access ordinary APIs.

## 2. Threat Model and Assets to Protect

Recovery bypasses normal sign-in. If passwords, passkeys, or MFA are well-protected while recovery links are weak, attackers will target recovery rather than breaking primary credentials.

### Assets

- Account identity and personal data.
- Password verifiers, passkey public keys, MFA factors, and recovery codes.
- Verified email/phone and recovery channels.
- Recovery tokens, pending transactions, and one-time state.
- Active sessions, refresh tokens, and permissions.
- Audit trails, security notifications, and forensic evidence.

### What Attackers Can Do

1. Guess or collect emails/usernames to probe for existing accounts.
2. Send high volumes of recovery requests to spam inboxes or cause disruption.
3. Compromise the mailbox, email session, or a device signed in to email.
4. Extract links from browser history, proxy logs, analytics, screenshots, clipboards, or `Referer` headers.
5. Use malware, browser extensions, or phishing pages to steal the URL.
6. Replay an already used link or use an expired link if server checks are incomplete.
7. Exploit email security scanners or link previews that automatically fetch URLs.
8. Trick the helpdesk into changing email/phone numbers or bypassing checks.
9. Exploit open redirects, Host header poisoning, or hijacked subdomains to receive tokens.
10. Use forwarded links or links mistakenly sent to an email account no longer belonging to the user.

### Security Objectives

- Tokens are practically unguessable and disclose no account information.
- Tokens are bound to a specific account, purpose, and transaction.
- Tokens are short-lived, single-use, and consumed atomically.
- GET requests or link previews do not automatically complete recovery.
- Tokens are never sent to hosts outside the trust boundary or recorded in logs.
- Recovery grants minimal privileges and never bypasses MFA/assurance policies.
- Post-recovery, old credentials/sessions are handled per policy and the user is notified.

## 3. Secure Recovery Link Flow

A typical password reset flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant R as Recovery service
    participant M as Mail service
    participant D as Account / token store
    U->>B: Enter email on forgot-password page
    B->>R: POST recovery request
    R->>R: Validate, rate limit, and anti-enumeration
    R->>D: Create token hash bound to account/purpose/expiry
    R->>M: Send email containing recovery link
    R-->>B: Generic response without leaking account existence
    U->>B: Open link in email
    B->>R: GET landing URL with token
    R->>D: Validate token without consuming
    R-->>B: Landing page + temporary recovery transaction
    U->>B: Confirm continuation / submit new password
    B->>R: POST confirmation + CSRF + transaction
    R->>D: Atomically consume token and update credential
    R->>D: Revoke sessions/factors per policy
    R-->>B: Complete, prompt re-sign-in
    R->>M: Send security notification
~~~

The key principle is that **GET on the link only validates and prepares the page**, without consuming the token or changing the password. The user must perform an explicit confirmation action via POST. This mitigates the risk of scanners, preview bots, or crawlers inadvertently invalidating the link before the user opens it.

### Conceptual Steps

1. The user requests recovery from the official page.
2. The server validates the request, enforces rate limits, and returns a generic response.
3. If account and policy permit, the server generates a random token, stores its hash, and sends the link.
4. The browser opens the link; the server checks the token without completing the action.
5. The server creates a short-lived recovery transaction and redirects the browser to a clean URL.
6. The user confirms the recovery action via POST with CSRF protection.
7. The server re-validates transaction, token, purpose, expiry, and account status.
8. The server atomically consumes the single-use token and updates credentials.
9. The server revokes or re-evaluates sessions/authenticators per policy.
10. The server sends completion notification via a verified channel.

## 4. Generating Secure Recovery Tokens

Recovery tokens must be generated using a cryptographically secure pseudorandom number generator (CSPRNG). Never use timestamps, unsuitable UUID versions, usernames, email addresses, incrementing numbers, hashes of PII, or random values from non-cryptographic libraries.

### 4.1. Entropy and Format

Tokens must have sufficient entropy so brute-force attacks are infeasible within their validity window. A practical choice is generating 32 random bytes (256 bits) and encoding them as unpadded Base64url or hex. Input token length must be bounded upon receipt to reject oversized requests.

Illustrative format example:

~~~text
https://accounts.example.com/recovery/continue?token=<random-secret>
~~~

The token is a bearer secret. Never embed account IDs, emails, roles, or internal metadata in plaintext inside the token. If record lookup is needed, the random token itself can serve as the lookup secret; account, purpose, and expiry live server-side.

### 4.2. Hashing Tokens Before Storage

Unlike passwords, recovery tokens are randomly generated with high entropy. The server can store a fast cryptographic hash such as SHA-256 of the token instead of the raw token. When receiving a token, compute its hash and match against the stored record.

This limits impact if the token database is read: an attacker cannot directly use the stored hash as a recovery link. If lookups need extra protection against database correlation, HMAC with a server-side pepper/key stored in a secret manager can be used.

Slow password hashing such as Argon2 is unnecessary for hashing high-entropy random tokens; it adds verification overhead without commensurate benefit. However, tokens must still have high entropy, short TTLs, and rate limits.

### 4.3. Token Record

A server-side record may contain:

| Field | Purpose |
| --- | --- |
| `token_hash` | Hash/HMAC of the secret token |
| `account_id` | Account authorized for recovery |
| `purpose` | E.g., `PASSWORD_RESET`, not reusable across flows |
| `created_at` | Issuance timestamp |
| `expires_at` | Expiration timestamp |
| `consumed_at` | Timestamp of successful use |
| `revoked_at` | Timestamp of premature revocation |
| `request_id` | Correlation reference for auditing |
| `tenant_id` | Tenant/realm binding in multi-tenant systems |
| `delivery_channel` | Delivery channel and masked reference |
| `policy_version` | Recovery policy applied |

Never store the raw token in databases, logs, or telemetry. Never return the token hash to the client or place it in emails instead of the raw token.

## 5. Binding Tokens to Account and Purpose

A randomly generated token can still be dangerous if the server applies it to the wrong account or purpose. Tokens must be bound to:

- Internal account ID resolved at request time.
- Tenant/realm or account namespace.
- Single unique purpose.
- Specific operation, such as resetting a password or verifying a pending email.
- Expiration window.
- Unused and unrevoked status.
- Policy or assurance required for completion.

Never read an account ID from the final POST request and apply the token to that account. The target account must be read from the server-side token record. If the user enters an email on the final step, that input must not overwrite the bound subject.

### Never Reuse One Token Across Purposes

For example, an `EMAIL_VERIFY` token must not be accepted at a `PASSWORD_RESET` endpoint. If a system shares one token table, the `purpose` field must be strictly checked at every endpoint. Never rely on URL paths or client-side flow state to determine purpose.

### Tokens Do Not Grant Unlimited Recovery Rights

If policy requires MFA, supplemental proofing, or manual review for privileged accounts, an email token must not automatically mark the account as having satisfied those requirements. A recovery link is merely one piece of evidence in the workflow—typically proving mailbox control at receipt time.

## 6. Expiration, Single Use, and Revocation

Recovery links should have a short TTL balanced across risk, user experience, and operational reliability. No single duration suits every service. Password reset links typically remain valid only long enough for a user to open their email and finish the action.

### 6.1. Expiration

- Store `expires_at` server-side and check it at consumption time; never trust client clocks.
- Use UTC and synchronized system clocks.
- Do not extend an old token simply because the user opened the landing page.
- If a fresh link is needed, issue a new token and apply old-token revocation policy.
- Never allow tokens to live indefinitely or depend on whether the email remains in the inbox.

### 6.2. One-Time Use

A token may be used successfully only once. Verification and consumption must be atomic so two concurrent requests cannot both pass the unused check.

~~~sql
UPDATE recovery_token
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_hash = :tokenHash
  AND purpose = 'PASSWORD_RESET'
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP;
~~~

Only when exactly one row is updated may the request proceed. Within the same database transaction, the server updates the password verifier and related state. If the password update fails, the transaction must roll back or use an equivalent consistency mechanism so a token is not consumed without changing the password and without a valid retry path.

### 6.3. Multiple Active Links

When a user requests multiple links:

- Old tokens may be revoked when issuing a new token for the same purpose/account.
- Alternatively, allow only a small number of concurrent tokens per policy.
- Responses and emails should clarify that the newest link may invalidate prior links.
- Prevent attackers from spamming recovery requests to flood the victim with new links and cause them to click invalidated ones.
- Enforce cooldowns/rate limits and alert on anomalous behavior.

### 6.4. Premature Revocation

Tokens may be revoked when:

- The user cancels recovery.
- The password or email is changed via another channel.
- The account is locked, disabled, or under an incident.
- A newer token supersedes the old token.
- Risk policy flags a suspicious request.
- An administrator/reviewer cancels the workflow per approval.

Revocation must be checked at consumption time, not only on the GET landing page.

## 7. Email Scanners, Link Previews, and Safe GET Handling

Email gateways, antivirus tools, anti-phishing services, chat apps, and link previews may automatically fetch URLs for inspection before the user clicks. If the GET endpoint immediately consumes the token or resets the password, scanners can break the link.

### GET/POST Separation

- `GET /recovery/continue?token=...` performs only preliminary checks and renders a confirmation page; it does not alter passwords, emails, or authenticators.
- Never consume tokens on HTTP GET, HEAD, or prefetch requests.
- The landing page creates a short-lived recovery transaction bound to the browser context and a CSRF token.
- The user clicks confirm; the browser sends a POST request.
- POST validates the transaction, CSRF, token purpose, expiry, and single-use status, then consumes atomically.
- Do not auto-submit the form on page load; scanners can execute JavaScript.

Advanced scanners may interact with pages or issue various requests. Thus, GET/POST separation mitigates common issues without being an absolute guarantee. For high-impact accounts, require independent confirmation steps or stronger assurance.

### Browser Recovery Transaction

After GET validates the token, the server can create a temporary transaction and set a short-lived cookie:

~~~http
Set-Cookie: __Host-recovery-tx=<opaque-reference>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=600
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

This cookie references only the recovery transaction, not a login session. It should have a very short TTL, host-only scope, never be sent to other subdomains, and be accepted only at recovery endpoints. The final POST requires a CSRF token or suitable anti-CSRF protection.

Do not bind temporary transactions to existing signed-in sessions in ways that could overwrite login state. If a user opens the link on a different device, the transaction is created independently in that browser.

## 8. URL Leakage and Protecting the Landing Page

Tokens in query strings or paths can be recorded in:

- Browser history and history synchronization.
- Reverse proxies, CDNs, WAFs, and application access logs.
- Analytics, monitoring, error reporting, and session replay tools.
- HTTP `Referer` headers when the landing page loads third-party assets.
- Screenshots, clipboards, crash reports, or malicious browser extensions.
- Email gateways, link scanners, and support systems.

### Leakage Mitigations

1. Use HTTPS exclusively with a fixed recovery host and valid certificates.
2. Set `Referrer-Policy: no-referrer`.
3. Set `Cache-Control: no-store` and prevent CDN/proxy/browser caching of URLs containing tokens.
4. Load no third-party analytics, ads, fonts, images, or scripts on pages handling tokens.
5. Redact query/path tokens in access logs, tracing, APM, and error reporting.
6. After the server validates the token and creates a temporary recovery transaction, redirect to a clean URL without the token.
7. Never render the token in HTML, DOM, JavaScript console, or error messages.
8. Restrict scripts/extensions on the recovery page; enforce a strict CSP.
9. Never expose the token in `Referer` headers or navigation links to external hosts.

Example headers for the landing page:

~~~http
Cache-Control: no-store
Pragma: no-cache
Referrer-Policy: no-referrer
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'
~~~

Never write raw tokens to audit logs. Record non-secret token references, request IDs, and reason codes. When correlation is needed, use hashes/HMACs or controlled internal record IDs.

## 9. Host, Domain, and Redirect Trust

Never build recovery URLs from an arbitrary request `Host` header. Attackers can spoof `Host` headers or exploit proxy misconfigurations so recovery emails contain links pointing to attacker-controlled domains.

Incorrect example:

~~~java
String link = "https://" + request.getHeader("Host")
    + "/recovery?token=" + token;
~~~

Safer design:

- Read the origin from deployed server configuration, e.g., `https://accounts.example.com`.
- In multi-tenant systems, map tenants to verified, allowlisted domains; never use request-supplied domains.
- Use a URL builder to properly encode tokens.
- Never allow return URLs outside approved routes or domains.
- Never redirect to arbitrary query parameters after recovery.
- Verify cookie scope and host-only flags; avoid scoping recovery cookies to a parent `Domain` unless necessary.
- Protect recovery subdomains, DNS, and certificate lifecycles; do not leave stale hosts or dangling CNAMEs open to takeover.

Emails should inform users of the official domain to check. If the sending domain or link domain changes, communicate via trusted channels and apply anti-phishing controls.

## 10. Account Enumeration, Spam, and Abuse Controls

Recovery initiation endpoints must not leak whether an account exists. For any public input, responses should look uniform:

> If the information matches an account, recovery instructions will be sent to the registered channel.

Never return "email not registered," "account locked," or "phone number not found" if attackers can use the endpoint to enumerate accounts.

### Abuse Controls

- Rate-limit by normalized identifier, IP/network, device/session, tenant, and globally.
- Cap the number of emails sent within a time window.
- Enforce send cooldowns and protect victim inboxes from spam.
- Detect many identifiers from a single source or many sources targeting a single account.
- Use CAPTCHA/bot challenges when risk signals dictate, with accessible alternatives.
- Do not lock accounts solely due to high recovery request volumes; attackers can weaponize that for denial of service.
- Log suspicious requests and alert appropriately without leaking account status.
- Cap email provider spend and protect queues against flooding.

Rate-limit not only the public initiation endpoint—resend, verify, cancel, recovery status, and helpdesk endpoints can also be abused or used for enumeration.

## 11. Recovery Links and Assurance Levels

An email link only proves the actor can access the mailbox or URL at that moment. Mailboxes can be compromised, forwarded, synced on shared devices, or hijacked through weaker recovery. Therefore, recovery links are not universally sufficient for every account.

| Account / action | How to use recovery links |
| --- | --- |
| Low-risk personal account | May permit password reset if email is verified and abuse controls pass |
| Sensitive-data account | Consider extra factors, notifications, session revocation, and risk review |
| Financial or high-value transaction account | Email link may serve as one step; require supplemental assurance per policy |
| Admin/privileged account | Should not rely solely on email links; require backup credentials, independent approval, or stronger workflows |
| Account missing all authenticators | Use a dedicated recovery flow with proofing/step-up and auditing; email links do not directly restore MFA |

Policy should distinguish:

- **Mailbox control:** ability to open emails/links.
- **Account continuity:** evidence of continuous prior account control.
- **Identity proofing:** verification of the person against claimed identity.
- **Authentication assurance:** strength of the current authentication event.
- **Authorization:** permissions granted post-recovery.

Do not collapse these distinct concepts into a single `verified=true` flag.

## 12. Post-Recovery: Credentials, Sessions, and Notifications

Successfully resetting a password does not automatically invalidate all stolen credentials. The server needs clear policies:

### Passwords

- Store the new password using a proper password hashing scheme and unique salt.
- Never send new passwords via email.
- Never log passwords or retain them in telemetry.
- Consider requiring a fresh sign-in instead of auto-creating a session, especially when recovery assurance is low.

### Sessions and Tokens

- Revoke the current session or all sessions based on risk level.
- Revoke related refresh tokens and token families.
- For self-contained JWT access tokens, enforce revocation/versioning or short TTLs; changing a password does not automatically invalidate existing JWT signatures.
- Never allow a recovery transaction to become a general session.
- Require reauthentication on new devices before sensitive actions.

### Passkeys and MFA

- Do not automatically delete all passkeys/MFA unless policy requires it; users may still need credentials they control.
- If an attacker is suspected of adding an authenticator, revoke that credential and require re-enrollment via a trusted workflow.
- When MFA is lost, never use a standalone email link to silently disable MFA on privileged accounts.
- Send notifications when authenticators are added/removed, passwords change, or recovery channels change.

### Email and Auditing

Send completion notifications to verified channels stating the account was updated and how to report unauthorized changes. Notifications must contain no tokens or passwords. Audit records should capture request reference, token record ID, purpose, decision, timestamp, credential version, and revoked sessions/tokens.

## 13. Java/Spring: Generating and Consuming Recovery Tokens

The example below illustrates core principles. Production applications must use CSPRNGs, database transactions, secret managers, and supported security frameworks.

### 13.1. Generating Tokens

~~~java
String createRecoveryToken() {
    byte[] bytes = new byte[32]; // 256 bits
    secureRandom.nextBytes(bytes);
    return Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(bytes);
}

String tokenDigest(String rawToken) {
    return HexFormat.of().formatHex(
        MessageDigest.getInstance("SHA-256")
            .digest(rawToken.getBytes(StandardCharsets.US_ASCII))
    );
}
~~~

Once generated, store the digest alongside account, purpose, expiry, and state. Send the raw token once through the mail provider; never write it to logs or databases. If HMAC is used, keys must be managed separately with a rotation plan.

### 13.2. Non-Consuming GET Validation

~~~java
RecoveryLandingResult openRecoveryLink(String rawToken) {
    if (rawToken == null || rawToken.length() > MAX_TOKEN_LENGTH) {
        return RecoveryLandingResult.invalid();
    }

    String digest = tokenDigest(rawToken);
    RecoveryToken record = tokenRepository.findActive(
        digest,
        RecoveryPurpose.PASSWORD_RESET,
        clock.instant()
    );
    if (record == null) {
        return RecoveryLandingResult.invalidOrExpired();
    }

    // Create short-lived temporary transaction; do not consume original token yet.
    RecoveryBrowserTransaction browserTx =
        recoveryTransactions.create(record.id(), record.accountId());

    return RecoveryLandingResult.ready(browserTx.publicReference());
}
~~~

The landing response sets a transaction cookie with `Secure`, `HttpOnly`, appropriate `SameSite`, `Path=/`, host-only scope, and `Cache-Control: no-store`. It then redirects to a clean URL without exposing the raw token in HTML.

### 13.3. Atomic Consumption on User Confirmation

~~~java
RecoveryResult confirmPasswordReset(
        String browserTransactionId,
        String csrfToken,
        char[] newPassword) {

    RecoveryBrowserTransaction tx =
        recoveryTransactions.loadActive(browserTransactionId);
    if (tx == null || tx.isExpired()) {
        return RecoveryResult.restart();
    }

    csrfValidator.requireValid(tx, csrfToken);
    passwordPolicy.requireAcceptable(newPassword);

    return database.inTransaction(() -> {
        int consumed = tokenRepository.consumeIfActive(
            tx.recoveryTokenId(),
            RecoveryPurpose.PASSWORD_RESET,
            clock.instant()
        );
        if (consumed != 1) {
            return RecoveryResult.invalidOrExpired();
        }

        Account account = accountRepository.lockById(tx.accountId());
        if (account == null || !account.canRecover()) {
            throw new RecoveryRejectedException();
        }

        passwordService.replacePassword(account, newPassword);
        sessionService.revokeAccordingToRecoveryPolicy(account);
        recoveryTransactions.consume(tx.id());
        audit.recordPasswordRecovery(account.id(), tx.id());
        return RecoveryResult.completed();
    });
}
~~~

This is pseudocode, not a complete implementation. Ensure:

- Token records and browser transactions are bound to the same account and purpose.
- Token consumption, password update, state revocation, and browser transaction consumption remain consistent.
- Rollbacks, retries, and post-commit notification failures are properly handled.
- Account existence is never disclosed to clients.
- Password verifiers use Argon2id, scrypt, or a dedicated algorithm tuned per policy and benchmarks.
- Password buffers are cleared/overwritten where feasible; avoid retaining secrets longer than necessary.
- Account state and risk policy are re-evaluated at consumption time, not only when sending the email.

## 14. Common Recovery Link Mistakes

| Mistake | Consequence | Control |
| --- | --- | --- |
| Tokens based on timestamps or sequential IDs | Attackers guess links | CSPRNG, high entropy |
| Storing raw tokens in database | Database leak leads to account takeover | Store hash/HMAC |
| Tokens not bound to purpose | Email verification token resets passwords | Purpose-specific validation |
| Tokens not bound to account server-side | Token can be applied to client-chosen account | Read account ID from token record |
| Non-expiring tokens | Old links persist indefinitely | Server-side TTL |
| Reusable tokens | Replay and repeated credential changes | Atomic single-use consumption |
| GET immediately consumes token | Scanners/previews break the link | Non-consuming GET; POST confirmation |
| Token appears in access logs | Bearer credential exposure | Redaction at proxy, app, APM, and analytics |
| Recovery page loads third-party scripts | Token leaks via `Referer`/JS | `no-referrer`, CSP, no third-party resources |
| Building links from `Host` header | Emails can point to attacker domain | Origin from allowlisted configuration |
| Arbitrary return URLs | Open redirect/phishing | Internal route or exact allowlist |
| Responses distinguish existing accounts | Account enumeration | Generic responses, rate limits |
| IP-only rate limiting | NAT bypass or collateral lockouts | Multi-dimensional limits and risk policy |
| Email link auto-logs in with full privileges | Email channel becomes an MFA bypass | Minimal recovery scope, assurance policy |
| Password changed while keeping all sessions | Attacker sessions remain active | Revoke sessions/refresh tokens per policy |
| New link does not revoke old link | Multiple tokens remain active unexpectedly | Token replacement/revocation policy |
| Admin recovery relying solely on email | Privileged control bypass | Step-up, independent approval, or proofing |
| No post-recovery notification | Users fail to notice takeovers | Security notifications and incident path |

## 15. Recovery Link Testing Matrix

| Scenario | Expected outcome |
| --- | --- |
| Token generated via CSPRNG | High entropy; cannot be derived from account/time |
| Token database read | Contains only digests/HMACs; unusable directly as links |
| Invalid or nonexistent token | Generic response; does not disclose account |
| Valid token with wrong purpose | Rejected |
| Token belongs to account A, client submits account B | Ignore client account; process only bound subject or reject |
| Expired token | Rejected per server clock |
| Revoked token | Rejected |
| Already consumed token | Replay rejected |
| Two concurrent POST consumes | Only one succeeds |
| GET request from email scanner | Does not consume token or change credentials |
| HEAD or preview request | Causes no recovery state change |
| User clicks confirm and sends valid POST | Consumed once, credential updated |
| POST missing/invalid CSRF or browser transaction | Rejected |
| Token copied to external host | Host allowlist and browser transaction grant no access on foreign hosts |
| Spoofed `Host` header when triggering email | Link still uses trusted configured origin |
| URL with token appears in logs | Redaction tests detect and strip it |
| Landing page loads third-party assets | CSP/`no-referrer` prevents leakage |
| Return URL points to external domain | Rejected or defaults to internal route |
| Burst of recovery requests | Throttled/cooled down; no arbitrary account lockout |
| Privileged account with only an email link | Does not automatically bypass supplemental assurance |
| Successful recovery | Sessions/tokens revoked per policy and notification sent |
| Mail provider fails after token creation | Controlled queue/retry; raw token not logged |
| Account disabled between GET and POST | POST rechecks account state and rejects |
| User requests a new link | Old token replaced or handled per concurrency policy |

### Practical Case Exercise

An application sends password reset emails containing a link with a random token. The GET endpoint immediately marks the token as used and redirects to a password entry form. Users report that links expire the moment they open their email. Access logs record full query strings, and URLs are built from the request's `Host` header. After reset, sessions signed in on other devices stay active.

**Task:** Identify the flaws and redesign the flow.

**Solution Outline:**

1. Account for email gateways/link scanners; change GET to a non-consuming check that alters no credentials.
2. Create a short-lived browser recovery transaction with a host-only `Secure`, `HttpOnly`, appropriate `SameSite` cookie; require explicit user confirmation via POST with CSRF protection.
3. Store hashed tokens, bind account/purpose/expiry, and atomically consume on valid POST.
4. Redact tokens from access logs, proxies, APM, and analytics; set `no-store`, `no-referrer`, CSP, and redirect to a clean URL.
5. Build links from a fixed/allowlisted origin instead of `Host` headers; strictly control redirect targets.
6. After reset, revoke sessions and refresh tokens per policy; for JWT access tokens, apply suitable TTLs, versioning, denylists, or introspection.
7. Send security notifications, write audit logs, and monitor post-recovery activity; enforce higher assurance for privileged accounts.

## 16. Self-Check Questions

1. **What does a recovery link prove?** That the actor holds the link or mailbox at that moment; it does not prove legal identity or high assurance on its own.
2. **Why must tokens be hashed before storage?** To limit damage if the database is leaked; attackers cannot use digests as raw bearer tokens.
3. **Why shouldn't GET consume a token?** Email scanners, crawlers, and link previews can prefetch URLs ahead of the user.
4. **How is replay prevented?** Short TTL, single-use state, atomic consumption, purpose binding, and server-side verification at confirmation time.
5. **Why return generic responses for recovery requests?** So attackers cannot enumerate existing accounts through public endpoints.
6. **Why shouldn't recovery URLs take the host from request headers?** Spoofed `Host` headers or misconfigured proxies can make links point to attacker domains.
7. **Does a recovery link replace MFA?** Not by default. Its assurance depends on mailbox security and account policy; sensitive accounts require additional steps.
8. **What must happen to sessions after a password reset?** Revoke sessions/refresh tokens per policy, handle still-valid JWTs, notify, and audit.

**Key takeaway:** A recovery link is a highly sensitive bearer credential. Generate high-entropy tokens via CSPRNG, store only hashes, bind account/purpose/expiry, ensure GET never consumes the link, require CSRF-protected POST confirmation, and consume atomically. Shield URLs from logs and `Referer` headers, use fixed origins, avoid disclosing account existence, and handle post-recovery sessions, authenticators, and notifications commensurate with account assurance.

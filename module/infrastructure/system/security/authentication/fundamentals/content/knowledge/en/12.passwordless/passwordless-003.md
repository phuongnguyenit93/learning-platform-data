# Magic link — Passwordless sign-in with single-use links

> **Chapter:** Passwordless  
> **Topic:** Magic link  
> **Scope:** Lesson in the SECURITY_AUTHENTICATION_FUNDAMENTALS module covering identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson focuses on email-delivered sign-in links, mailbox trust boundaries, token protection, replay resistance, and secure session management.

## 1. What is a magic link?

A **magic link** is a link containing or referencing a token that can complete an authentication action without requiring the user to enter a password. The application typically sends the link to an email address provided by the user; when the user opens and confirms the link, the server validates the token and creates a login session or completes a defined task.

For example, a user enters `mai@example.org` on the sign-in screen. The server creates a short-lived sign-in request and sends an email with a "Sign in" button. The user opens the email on their device, clicks the link, and completes the confirmation step. If the token is valid, unexpired, matches the intended purpose, and has not been used, the server can identify the corresponding account and create a session.

Magic links are often called **passwordless sign-in**, but it is important to understand the exact proof being verified: the server relies on control of the mailbox or delivery channel at the time of use. It **does not by itself prove legal identity**, does not prove the person clicking the link is a specific individual, and is not automatically MFA.

### Learning objectives

After this lesson, learners can:

1. Explain what a magic link proves and the limits of that evidence.
2. Distinguish between sign-in links, email verification, account recovery, and identity linking.
3. Design random tokens with expiration, purpose, account binding, and single-use consumption.
4. Handle email scanners/link previews without accidentally consuming tokens on page load.
5. Prevent replay, enumeration, open redirects, token leakage, and email-sending abuse.
6. Establish sessions post-authentication and integrate magic links with MFA, passkeys, tenancy, and risk policies.

## 2. What does a magic link prove?

A sign-in link is usually a **bearer credential**: whoever holds the valid token can use it within its granted scope and lifetime. When a server accepts an email-delivered link, the reasonable conclusion is:

> The party completing the transaction controlled the token sent to the mailbox associated with the sign-in request, subject to the system's controls.

This conclusion depends on several assumptions: the email went to the right address, the mailbox has not been compromised, the token was not forwarded or stolen, the URL did not leak, and the server verified the transaction properly. If the mailbox is compromised, an attacker can grab the link and sign in without knowing an application password.

| What is checked | What cannot be inferred automatically |
| --- | --- |
| Token matches a server-generated request | The person clicking the link is the legal subject named in the profile. |
| Token is used within its allowed lifetime | The mailbox will always remain controlled by the same person. |
| Token is bound to a specific account or request | The user has proven a second independent factor. |
| Token has not been used or revoked | The current device is free of malware or is not shared. |
| The user could access the receiving email at that moment | The post-login session will stay safe forever. |

**A magic link is typically an authentication method based on email access**, not an independent MFA mechanism by default. If the mailbox itself is protected by a password and MFA, that strengthens the email channel, but the relying party application should not claim it verified those factors unless it has corresponding proof and trust relationships.

## 3. Distinguishing types of links sent via email

URLs can look similar while serving very different security purposes. The server must store an explicit **purpose** and never allow a token for one purpose to be used for another.

| Link type | Purpose | Outcome on completion |
| --- | --- | --- |
| **Magic link sign-in** | Prove ability to access the mailbox tied to a sign-in request | Creates a login session or completes authentication per policy. |
| **Email verification** | Confirm an email address can receive links | Marks the address verified; does not necessarily sign the user in. |
| **Password reset** | Allow replacing a forgotten password credential | Changes/resets password; may revoke sessions and require re-login. |
| **Account recovery** | Restore account control when authenticators are lost | Runs a recovery workflow with its own evidence standards. |
| **Identity linking** | Attach a new email/IdP/credential to an existing account | Creates an identity link after authenticating required parties. |
| **Invitation** | Invite someone to join a tenant or workspace | Creates membership per the approved invite, role, and policy. |

Do not issue a generic `valid=true` token and let endpoints interpret it arbitrarily. An email verification token must never act as a password reset token; a sign-in token must not be usable to add an IdP; an invitation must not grant permissions outside the invited tenant or role.

**Purpose binding** must be enforced server-side. Client-supplied URL or `purpose=login` parameters cannot override the purpose stored in the token record.

## 4. Magic link flow from request to login session

A typical flow has two phases: **requesting the link** and **completing the link**.

~~~mermaid
flowchart TD
    A["User enters email"] --> B["Server normalizes per policy and limits abuse"]
    B --> C["Create short-lived random token transaction"]
    C --> D["Send email via configured channel"]
    D --> E["User opens link"]
    E --> F["GET renders confirmation page without consuming token"]
    F --> G["User actively clicks Continue"]
    G --> H["POST token + confirmation transaction"]
    H --> I{"Token valid, unexpired, right purpose/account, unused?"}
    I -- "No" --> J["Reject safely"]
    I -- "Yes" --> K["Atomically consume token"]
    K --> L["Create principal and fresh session"]
    L --> M["Redirect to allowed destination"]
~~~

### Phase 1: requesting the link

1. The user supplies an identifier, usually an email address.
2. The server validates syntax and applies consistent email normalization rules.
3. The server applies rate limits and sending controls per account, address, IP, device, and global traffic.
4. If the account is eligible, the server generates a new token, stores verification details, and sends the email using a trusted origin.
5. The client receives a generic response that does not reveal whether the account exists.

### Phase 2: completing the link

1. The browser loads the landing page over HTTPS.
2. The server performs preliminary checks and renders a confirmation page; the GET request does not consume the token.
3. The user explicitly confirms the action.
4. The server receives the POST, verifies the token and transaction against account, purpose, expiry, and used state.
5. The server consumes the token atomically, creates the principal from the internal account ID, and issues a fresh session.
6. The server redirects to an allowed internal route rather than an arbitrary URL from a query string.

### Why shouldn't GET automatically sign in?

Email systems frequently run **link scanners, safe-link rewriting, preview bots, or proxies** to inspect URLs before users open them. Some browsers and apps also prefetch links. If a single GET consumes the token, a scanner can burn the link before the user clicks it, invalidating the link or even establishing a session in an unintended environment.

The design should use GET to render a confirmation page, followed by an intentional POST action to complete. This reduces prefetch/scanner risk, though it is not an absolute guarantee against advanced bots that simulate clicks. Higher-risk systems may need an extra confirmation step, secondary code, or appropriate transaction binding.

## 5. Token design: random, short-lived, single-use, and purpose-bound

Secure magic links begin with tokens of sufficient entropy and proper storage.

### 5.1. Generating tokens with a cryptographic RNG

Tokens must be generated by a CSPRNG (cryptographically secure pseudorandom number generator)—never timestamps, incrementing counters, usernames, unsuitable UUID versions, or `Math.random()`.

Conceptual example: generate 32 random bytes (256 bits) and encode them with unpadded Base64URL for safe URL transport. Token length must resist online guessing; the server must still enforce rate limits and validation.

~~~java
byte[] randomBytes = new byte[32];
secureRandom.nextBytes(randomBytes);

String token = Base64.getUrlEncoder()
    .withoutPadding()
    .encodeToString(randomBytes);
~~~

This is an illustrative Java snippet. In production applications, use the platform-provided CSPRNG or a vetted library.

### 5.2. Do not store raw tokens in the database

Because the token acts directly as a bearer credential, the database should not store it in plaintext unnecessarily. Store a digest of the token and compare digests when the user submits it. For high-entropy random tokens, SHA-256 is suitable for digest lookup/matching; HMAC with a server key can be considered when architecture requires an extra layer of protection.

~~~text
Raw token:    generated solely to include in email and receive from client
Stored value: SHA-256(raw token) or HMAC(server_key, raw token)

Never log:
  raw token
  full magic-link URL
  email body containing token
  post-login session cookie / bearer token
~~~

Do not confuse magic link tokens with user passwords: user passwords have far lower real-world entropy and require salted/costly password hashing like Argon2id; high-entropy random tokens can be stored via a fast digest for lookup.

### 5.3. Tokens must be bound to an account and purpose

A token record should contain fields equivalent to:

~~~json
{
  "tokenDigest": "digest-value",
  "accountId": "account-1742",
  "purpose": "MAGIC_LINK_SIGN_IN",
  "issuedAt": "2026-11-22T10:00:00Z",
  "expiresAt": "2026-11-22T10:10:00Z",
  "consumedAt": null,
  "revokedAt": null,
  "emailVersion": 4,
  "tenantId": "tenant-alpha",
  "redirectKey": "account-home"
}
~~~

This is an illustrative schema; not every system needs every field. Principles to preserve:

- **accountId:** the token is bound to the server-resolved account at issuance.
- **purpose:** permits only a single action type.
- **issuedAt / expiresAt:** explicit lifetime checked against server time.
- **consumedAt:** prevents reuse.
- **revokedAt:** allows invalidation when account, email, or policy changes.
- **emailVersion:** depending on design, invalidates pending tokens if the contact address changes.
- **tenantId:** if the sign-in flow selected a tenant or the token is scoped to a specific tenant, bind and re-verify it.
- **redirectKey:** references an allowed internal route instead of storing an arbitrary URL.

Never take an account ID or purpose from a POST body to override stored token data. The server must look up the token digest and rely on the trusted record for account, purpose, and scope.

### 5.4. Lifetime and number of active tokens

Sign-in links usually have short lifetimes, such as a few minutes to around fifteen minutes depending on risk and UX. This is a policy choice rather than a universal constant. Too long widens the window if an email or URL leaks; too short causes friction when email delivery lags or users switch devices.

When sending a new link, you can revoke older tokens for the same account and purpose or keep a small bounded count per policy. If multiple tokens may coexist, define clearly which tokens are accepted and how they are revoked. Do not allow an old link to keep signing in after the user requests a newer link if policy mandates keeping only the latest token.

## 6. Single-use consumption and replay protection

An expired or already-used token must be rejected. More importantly, consumption must be **atomic**: two nearly simultaneous requests must never both redeem the same token.

A conceptual SQL implementation:

~~~sql
UPDATE magic_link_tokens
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_digest = :digest
  AND purpose = 'MAGIC_LINK_SIGN_IN'
  AND expires_at > CURRENT_TIMESTAMP
  AND consumed_at IS NULL
  AND revoked_at IS NULL
RETURNING account_id, tenant_id, redirect_key;
~~~

If the statement returns exactly one row, that request won the right to consume the token. If no row is returned, the token is invalid, expired, already used, or revoked. Perform related steps in an appropriate transaction and guarantee only one request succeeds.

Do not do this:

1. SELECT token and see `consumed_at IS NULL`.
2. Create session.
3. UPDATE token to consumed.

Two parallel requests can both read the unused state and create two sessions. Use an atomic update, row lock, transaction, or equivalent database-enforced primitive.

### Conditions to verify

- Token exists and digest matches.
- Purpose matches the current endpoint.
- Unexpired according to server time.
- Neither consumed nor revoked.
- Account remains active and permitted to sign in.
- Email/account binding remains valid per policy.
- Tenant, if any, remains active and the account still holds membership.
- Transaction completes within the expected flow without tampering between steps.

**Replay** can happen when a token is copied from email, logs, browser history, proxies, or shared devices. Single-use and atomic consumption stop reuse after the first success, but they do not stop an attacker from redeeming a stolen token **before** the legitimate user does. You must protect the full delivery path and everywhere the token appears.

## 7. Link scanners, previews, and browsers: safe handling

Magic links are often scanned before the user opens them. Poor design turns email security tools into actors that burn tokens.

### 7.1. GET only displays a confirmation page

A safer pattern:

~~~text
GET /auth/magic/confirm?token=<opaque-token>
  - Do not create a session
  - Do not consume the token
  - Do not change email/account/credentials
  - Render a confirm button or guidance
  - Do not load analytics/third-party scripts that could receive the URL

POST /auth/magic/complete
  - Receive token from form or request body
  - Verify CSRF/origin and transaction
  - Atomically consume the token
  - Create a fresh session
  - Redirect to an allowed internal route
~~~

Never put tokens in request logs, analytics events, exception messages, tracing spans, or error messages. Configure reverse proxies/CDNs to strip sensitive query parameters from access logs. If your framework logs full URLs by default, adjust middleware or design token transport to avoid logging.

### 7.2. Protecting the confirmation page

- Use HTTPS and a fixed configured origin only.
- Set `Referrer-Policy: no-referrer` on pages holding tokens; avoid third-party content, tracking pixels, and unnecessary scripts.
- Apply an appropriate Content Security Policy and avoid embedding widgets/analytics that inspect URLs.
- After capturing the token into a confirmation transaction, you can transition to a clean URL to minimize token exposure in the address bar/history, ensuring the transition itself does not leak the token via logs or redirects.
- Do not auto-submit the form simply because the page loaded.
- Verify CSRF/origin according to your application model; since a magic link token is a bearer secret, the completion endpoint must be carefully designed so other sites cannot force a browser into executing an unwanted transaction.
- Never reflect the token into HTML, error pages, or response bodies.

GET without consumption mitigates common scanners, **but does not stop every bot**. Some scanners perform deeper interaction; where risk warrants, add a secondary confirmation code, explicit user interaction, or a stronger phishing-resistant method.

### 7.3. Link rewriting and modified URLs

Some email gateways wrap URLs through safe-link inspection services. Applications should test links across target email environments to ensure tokens are not truncated, mis-decoded, or broken by encoding changes. Base64URL tokens avoid certain query-string hazards, yet proper URL encoding and length limits still need verification.

## 8. Protecting email and the link delivery channel

Email is part of the trust boundary. A server may protect tokens well yet still send to the wrong address, leak via the email provider, or allow mass sending.

Controls:

- Send from a configured domain and address with proper SPF, DKIM, and DMARC to reduce sender spoofing.
- Use clear templates: service name, notice that a sign-in request was just made, lifetime, official button/link, and how to report if the user did not request it.
- Display a recognizable destination domain; avoid URL shorteners or redirects through unrelated domains.
- Never include passwords, OTPs, secondary tokens, or unnecessary personal data in the email.
- Enforce rate limits and quotas per email, account, IP, tenant, and globally; prevent attackers from sending hundreds of links to harass victims.
- Notify on unusual sign-in requests per policy, while avoiding revealing account existence to unauthenticated requesters.
- Handle bounces, invalid addresses, changed emails, and deliverability events; never treat "sent successfully" as "user received it."
- Enforce resend throttling and reasonable cooldowns, while avoiding letting attackers permanently lock out valid users via request flooding.

SPF/DKIM/DMARC help authenticate the sending domain under email standards, but they do not protect against a compromised real mailbox, forwarded tokens, or users tricked into clicking spoofed links. They protect the delivery channel and do not replace token security.

## 9. Phishing and the phishing-resistance limits of magic links

Magic links are convenient, **but not phishing-resistant by default**. An attacker can:

1. Send a spoofed email whose sign-in button points to a fake website.
2. Persuade the user to open a spoofed sign-in link or forward the real email.
3. Capture the token or token-bearing URL that the user copies and pastes.
4. Use the token before expiration if it has not yet been consumed.

A real link with a recognizable domain helps users spot fakes, but it cannot stop all social engineering. The token is a bearer credential; anyone holding it can redeem whatever scope it permits.

| Risk | Example | Control |
| --- | --- | --- |
| Spoofed email | Email crafted to look like the real service | SPF/DKIM/DMARC, clear template, recognizable domain, warnings. |
| Fake link | Button points to a lookalike domain | Show official domain, avoid shorteners, educate users. |
| Forwarded token | User forwards sign-in email to someone else | Warn against sharing; short-lived, single-use tokens; evaluate extra binding based on risk. |
| Mailbox takeover | Attacker controls the email account | Protect email account, strong recovery, offer passkeys or in-app MFA. |
| Token theft | URL leaked in logs/history/analytics | Redact logs, `no-referrer`, HTTPS, no third-party scripts, single-use consumption. |
| AiTM | Proxy harvests and relays tokens | Magic links do not inherently stop AiTM; prefer WebAuthn/passkeys when phishing resistance is required. |

When business requirements demand strong phishing resistance, **passkey/WebAuthn** is generally more suitable because signatures are bound to the RP ID/origin. Magic links can remain as a backup access option for low-risk groups, provided policy explicitly prevents using backup methods to bypass mandatory controls on sensitive accounts.

## 10. Same-device and cross-device behavior

Users may open the email on the same device where they started sign-in, or on a different device.

### Same device

The browser receives the token, renders the confirmation page, and finishes in the same environment. This provides a smooth experience and can be paired with a pending transaction in a short-lived cookie. However, a cookie is not independent proof if the device is already compromised.

### Cross-device

The user requests the link on a laptop and opens the email on a phone. If the token is a pure bearer token, the phone can complete sign-in for itself or for the requesting browser, depending on design. Never assume the IP or device opening the link matches the initiating device.

Some designs bind the sign-in request to the original browser using a transaction cookie or a secondary code displayed on screen. This reduces forwarded-token risk, but breaks seamless cross-device sign-in and is not always appropriate. If used, explain it clearly to users and provide a safe fallback.

**Do not bind tokens solely by IP address:** mobile networks, VPNs, and NAT cause legitimate IP changes; an IP address is not proof of account ownership.

### Risk-based selection

- Low-sensitivity content apps: cross-device flows with short-lived, single-use tokens, email protections, and session controls can be acceptable.
- Apps holding personal data: consider extra verification on new devices/contexts or before sensitive actions.
- Administrators or financial operations: do not rely on a standalone magic link if policy mandates phishing resistance; require passkeys, security keys, or stronger authentication.

## 11. Enumeration, rate limiting, and anti-abuse

When users enter an email address, differing responses based on whether an account exists let attackers enumerate users.

**Do not return:**

- "No account exists for this email" when absent.
- "Link sent" when present.
- "Account is locked" before the requester has authenticated.

Use a generic message such as:

> If this address is eligible to sign in, instructions will be sent to the inbox.

Generic messaging must be paired with balanced response timing, rate limits, and monitoring; it is not a standalone defense.

### Rate-limiting dimensions

| Scope | Purpose |
| --- | --- |
| Normalized email | Prevent spamming one recipient and email-based enumeration. |
| Account ID | Limit issuing many tokens for the same account. |
| IP/ASN or network source | Reduce automation from a single source, accounting for NAT/VPN. |
| Device/session/request | Throttle repeated requests from a single client. |
| Tenant | Prevent one tenant from exhausting shared email quotas. |
| Global system | Protect email provider reputation, cost, and deliverability. |

Rate-limit **link requests**, **email resends**, **invalid token completions**, and **account status switches**. Overly strict quotas can be abused to lock users out; use progressive throttling, cooldowns, and legitimate support paths.

## 12. Account binding, email changes, and identity linking

A magic link must bind to a server-determined account. Never accept an account ID from the client after token creation and treat it as the sign-in principal.

### Changing email addresses

Suppose a token is created for `mai@old.example`, and then the account changes its email to `mai@new.example`. The old token must not sign in unconditionally. Store an email version or identifier snapshot to invalidate pending tokens whenever the address changes. If a token is bound to an account ID and policy permits continuing, make that decision explicit and audit it; never let an old reassigned email become an entry path into the account.

### Duplicate emails across multiple tenants

In multi-tenant applications, the same email may belong to two tenants or two accounts per policy. Creating a magic link requires knowing the tenant context if the flow is tenant-scoped. Tokens can bind to a tenant ID and must re-verify active membership at completion. Never pick a tenant from an unverified query parameter and grant a privileged session in that tenant.

### Automatic account linking is dangerous

Signing in via magic link to an email matching an existing account is rarely sufficient to automatically merge external identities, especially when an account was created via SSO or holds sensitive data. Use a stable internal account ID; adding a new IdP or credential should require an active session on the existing account plus authentication of the new identity per policy. For OIDC, mapping should rely on a verified `issuer + subject` pair, not email alone.

## 13. Creating a session after magic link success

A magic link only completes **a single authentication event**. The application must create a dedicated session with proper protections.

Recommended steps:

1. Verify the account is active, not locked or suspended.
2. Verify the tenant and membership if the flow is tenant-scoped.
3. Establish the authentication context: magic link method, authentication timestamp, purpose, and policy assurance level.
4. Atomically consume the token.
5. Generate a fresh, random, unpredictable session ID; never reuse a pre-login client-chosen session ID.
6. Bind the session to the account ID, tenant context (if any), authentication timestamp, and revocation state.
7. Set `Secure`, `HttpOnly`, and appropriate `SameSite` cookies; enforce CSRF protection for state-changing operations.
8. Redirect to an allowlisted internal route.
9. Record an audit entry containing no tokens or secret cookies.

If issuing access tokens, APIs must verify signature/introspection, issuer, audience, expiry, scope, and required state. Newly issued tokens do not by themselves prove the user completed an additional authentication factor.

### Do not preserve pre-auth sessions across login boundaries

After magic link success, rotate the session ID to prevent session fixation. If the user had an unauthenticated or MFA-pending session, the server must never promote a session ID that an attacker may already know. Create a fresh session and revoke the temporary one.

### Magic links may be insufficient for step-up

If a signed-in user wants to change a password, remove MFA, or grant admin roles, sending a magic link to email does not necessarily meet step-up requirements. Policy may require a registered passkey or authenticator; never use the same email as a default bypass around a stronger factor.

## 14. Integrating MFA and passwordless

Magic links may be one of several sign-in methods in a product. Define clearly how they interact with other methods.

| Design | Meaning | Watch-outs |
| --- | --- | --- |
| Magic link as sole login method | Users sign in using email access | The mailbox is a critical failure point; protect email/recovery and tokens. |
| Magic link replacing passwords, passkey as stronger option | Users get convenience or phishing resistance | Policy must block weak fallbacks on operations requiring phishing resistance. |
| Magic link + second factor | Email link finishes step one; another authenticator verifies step two | Both factors must be genuinely independent in model and transaction. |
| Magic link for email verification only | Confirms address without issuing a session | Never let email verification turn into login or recovery. |
| Magic link for account recovery | Initiates recovery | Requires its own assurance policy; never treat recovery as ordinary login. |

Never call an email magic link plus an email OTP sent to the same mailbox two independent factors. Both rely on control of the same mailbox and can be compromised together.

**Passwordless does not mean phishing-resistant.** Passkey/WebAuthn provides RP ID/origin binding; a magic link is a bearer URL that can be relayed. Select methods based on your threat model, not marketing labels.

## 15. Redirects, URLs, and common implementation bugs

Magic links often end with a redirect. The destination parameter must never become an open redirect.

Dangerous example:

~~~text
https://app.example/auth/magic?token=...&next=https://attacker.example
~~~

If the server accepts arbitrary `next` values, an attacker can leverage the real domain to craft a trusted-looking link that bounces users to a fake domain after authentication. Use an internal route key or an allowlist of origins/paths; reject unexpected schemes, protocol-relative URLs, unlisted hostnames, and encoding bypasses.

Other common bugs:

| Bug | Consequence | Fix |
| --- | --- | --- |
| Predictable tokens | Brute-force sign-in | CSPRNG, high entropy, rate limits. |
| Plaintext tokens stored | Database/log leak grants login access | Store digest/HMAC, redact logs. |
| Reusable tokens | Replay | Atomic single-use consumption. |
| GET auto-consumes | Scanners/prefetch burn links | GET only renders; POST confirms. |
| No token purpose | Email verification token used for login/reset | Server-side purpose binding. |
| Token not account-bound | Token redeemed for a client-chosen account | Account binding in server record. |
| `Host` header decides link | Host poisoning sends email links to attacker domain | Use a fixed configured origin. |
| Arbitrary redirects | Open redirect/phishing | Allowlist internal routes. |
| URL logged or leaked via `Referer` | Bearer token exposure | Redact, `no-referrer`, no third-party scripts. |
| No send rate limit | Email bombing, cost, and DoS | Quotas/rate limits/cooldowns. |
| Different responses per account existence | Enumeration | Generic responses and monitoring. |
| No session rotation post-login | Session fixation | Issue new session ID and revoke temporary session. |

## 16. Token lifecycle and transaction states

A simple state model:

~~~text
CREATED
   |
   | email queued / sent
   v
PENDING
   |    |   expiry / revoke / email change / account lock
   |   v
   |  EXPIRED or REVOKED
   |
   | valid confirmation, atomic consume
   v
CONSUMED
   |
   | session creation succeeds
   v
COMPLETED
~~~

If a token is consumed but session creation fails due to an infrastructure error, the user may have to request a new link. This introduces minor friction, yet prevents reusing consumed tokens. If safe retries are desired, idempotency must bind strictly to that transaction without allowing one token to mint multiple unintended sessions.

Do not let `PENDING` records accumulate forever. Run cleanup jobs for expired records per policy while retaining appropriate minimal audit records. Never log raw tokens during cleanup or investigation.

### Revoking tokens on security events

Pending tokens can be revoked when:

- The user requests a newer link per policy.
- The contact email changes.
- The account is locked, suspended, or closed.
- The tenant is suspended or membership is revoked for tenant-scoped links.
- Suspicious login requests are detected or the user reports "not me."
- Security policy changes make older tokens ineligible.

## 17. Endpoint design example and pseudocode

Conceptual API example:

~~~http
POST /auth/magic/request
Content-Type: application/json

{"email":"mai@example.org"}
~~~

The server returns a generic response, e.g.:

~~~http
202 Accepted
{"message":"If this address is eligible, sign-in instructions will be sent."}
~~~

When the user opens the link, the confirmation page sends:

~~~http
POST /auth/magic/complete
Content-Type: application/json

{"token":"<opaque-token>"}
~~~

Java pseudocode:

~~~java
MagicResult completeMagicLink(String rawToken, RequestContext request) {
    String digest = tokenHasher.sha256(rawToken);

    // Atomic consume: returns record only when purpose matches,
    // unexpired, unused, and unrevoked.
    MagicTokenRecord record =
        tokenRepository.consumeOnce(digest, "MAGIC_LINK_SIGN_IN", clock.now())
            .orElseThrow(GenericInvalidLinkException::new);

    Account account = accountRepository.requireActive(record.accountId());

    if (record.tenantId() != null) {
        tenantService.requireActive(record.tenantId());
        membershipService.requireActive(record.tenantId(), account.id());
    }

    accountPolicy.requireMagicLinkAllowed(account, request);

    AuthenticationContext auth = AuthenticationContext.builder()
        .accountId(account.id())
        .method("EMAIL_MAGIC_LINK")
        .authenticatedAt(clock.now())
        .purpose("MAGIC_LINK_SIGN_IN")
        .build();

    // Create a fresh session ID; never promote an unauthenticated session.
    Session session = sessionService.createFreshSession(auth);

    return new MagicResult(session, redirectPolicy.resolve(record.redirectKey()));
}
~~~

This is illustrative pseudocode, not production code. Transaction ordering between consuming the token, checking account status, and creating the session must be designed carefully: if a token is consumed while the account is locked, no session may be granted; if session creation fails, a safe retry policy must exist. Transactions, outbox patterns, or idempotency may be used depending on architecture, without breaking single-use guarantees.

Another approach is locking/reading the record inside a transaction, verifying the account and membership, and then consuming and creating the session within one transaction or explicit state workflow. Never let two concurrent requests both complete.

## 18. Observability and security testing

Magic links must be tested across normal flows as well as scanners, replay, enumeration, redirects, and abuse.

| Test case | Expected result |
| --- | --- |
| Valid email, active account, fresh token | Completes after intentional confirmation. |
| Non-existent email | Public response does not reveal account existence. |
| Invalid or single-character modified token | Generic rejection; no session created. |
| Expired token | Rejected; prompt for a new link. |
| Already consumed token | Rejected; no second session created. |
| Two concurrent POSTs with same token | Only one request consumes successfully. |
| GET from email scanner | Does not consume token, create session, or alter state. |
| User actively POSTs confirmation | Atomically consumes token once and creates fresh session if policy permits. |
| `EMAIL_VERIFICATION` token sent to login endpoint | Rejected. |
| Account locked after link was sent | No session created. |
| Email changed after link was sent | Old token invalidated per policy/version. |
| Tenant suspended or membership revoked | Do not issue tenant-scoped session. |
| Client modifies `accountId` or `tenantId` in POST | Does not alter account/tenant bound to the token. |
| `next` redirect pointing to external domain | Rejected or defaults to safe route. |
| Spoofed `Host` header | Email link still uses trusted configured origin. |
| URL with token appears in access logs | Logging tests confirm token is redacted. |
| Confirmation page loads third-party analytics | CSP/`no-referrer` and network checks verify no URL/token leaks. |
| Repeated link requests | Rate limits/cooldowns engage; prevents email bombing. |
| Token used from another device | Handled per cross-device policy; IP is not treated as identity. |
| Pre-login session existed | Session ID rotated or old session revoked. |
| User requests new link | Old token revoked or handled per active-token limit rules. |

### Operational logs and metrics

Log fields can include: request ID, internal account ID once resolved, verified tenant ID, request timestamp, delivery status, generic reason codes, consume outcome, client type, and session creation outcome. Avoid logging full email addresses unnecessarily; use masked values or investigation IDs per policy.

Never log raw tokens, token-bearing URLs, cookies, secret session IDs, full email bodies, or recovery secrets. Useful metrics include request/completion rates, expired tokens, replayed tokens, scanner GET hits, resends, bounces, rate-limit hits, session creation failures, and phishing reports. Track false positives and completion times to balance security with usability.

## 19. Scenario exercise

A training platform supports magic link sign-in. Learners enter their email on a laptop, and the email goes to a corporate mailbox. The company's security gateway automatically opens every URL to scan it before delivering the email. The current system consumes tokens immediately upon GET. Some users report that links expire before they ever click them.

Another day, an attacker sends a spoofed email with a "Sign in again" button, tricking a user into pasting a real magic link into a chat. The attacker redeems the token before the user does. Some links also include a client-supplied `next` parameter that redirects to any domain.

**Tasks:**

1. Explain why the email scanner consumes tokens before the user does.
2. Propose a GET/POST flow to avoid common prefetch issues.
3. Point out why a one-time token does not stop an attacker from redeeming it before the user.
4. Design a token record including account, purpose, expiry, consumed/revoked state, and tenant binding where needed.
5. Propose redirect and logging protections so tokens do not leak.
6. Decide when magic links are insufficient and passkeys or step-up are required.

**Analysis guide:** GET should only display a confirmation page; only an intentional POST consumes the token. Tokens must be random, short-lived, stored as digests in the database, bound to account/purpose, and consumed atomically. Single-use only prevents reuse after the first success; it does not stop a thief from using a stolen token ahead of the owner. Reject arbitrary redirects; use route keys/allowlists. Redact URLs in proxies/logs, set `no-referrer`, and strip third-party scripts. For sensitive accounts or phishing-resistance requirements, prefer passkey/WebAuthn and restrict magic links to policy-approved scopes.

## 20. Review checklist

- [ ] Magic link is accurately described as proof of email channel control at time of use, not legal identity.
- [ ] Tokens are generated via CSPRNG with high entropy, explicit lifetime, and clear purpose.
- [ ] Database stores only appropriate digests/HMACs, never raw tokens.
- [ ] Tokens bind to account ID and tenant/purpose as needed; never trust client-submitted account IDs.
- [ ] Tokens are single-use, atomically consumed, and protected against replay.
- [ ] GET never consumes tokens or creates sessions; requires an active confirmation step.
- [ ] Token pages use HTTPS, `no-referrer`, CSP, and send no URLs to third-party analytics.
- [ ] Reverse proxies, CDNs, app logs, and tracing redact tokens/URLs.
- [ ] Email origin uses a fixed configuration; never relies on untrusted `Host` headers.
- [ ] Redirects are restricted to allowlisted routes/origins.
- [ ] Link-request responses do not leak account enumeration.
- [ ] Rate limits and quotas protect emails, accounts, IPs, tenants, and the overall system.
- [ ] Account, email version, tenant, and membership are re-verified before issuing a session.
- [ ] Session ID is regenerated post-authentication; cookies/tokens are protected and revocable.
- [ ] Recovery and step-up do not use weak magic links to bypass stronger assurance requirements.
- [ ] Tests cover scanner GETs, concurrent replay, redirects, log redaction, and token purpose.

## 21. Key takeaways

**A magic link is a convenient passwordless method built on a bearer token delivered over a channel such as email.** Secure design requires random, short-lived, account- and purpose-bound tokens stored as digests, intentional confirmation, atomic consumption, anti-enumeration, URL protection, and fresh session issuance. Systems must treat the mailbox as a potentially compromisable trust boundary, and never mistake a magic link for MFA or phishing-resistant authentication.

When reviewing a flow, ask: **What control does the token prove? Which account and purpose is it bound to? Can a scanner burn it before the user? Can someone steal or replay the token? Does the URL leak via logs or redirects? Does the resulting session carry enough assurance for subsequent actions?**

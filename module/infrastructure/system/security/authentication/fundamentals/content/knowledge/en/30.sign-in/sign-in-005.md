# Failed login — Handling failed logins securely

## 1. What is a failed login?

A **failed login** is an authentication attempt that does not meet the system's requirements. Causes may include an incorrect password, a non-existent account, a locked or disabled account, invalid MFA, an incomplete passkey flow, an expired credential, an invalid session, or an authentication service failure.

For example: an employee enters the wrong password multiple times on a corporate portal. The system needs to return a clear message so legitimate users can correct mistakes, while limiting mass password guessing, credential stuffing, and account enumeration. If the response explicitly states “this email exists, but the password is wrong”, attackers can harvest account lists. If the account locks immediately after a few tries, attackers can intentionally lock out other employees' accounts.

Within the **Sign-in** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, failed login connects directly to credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners need to design error handling that protects trust boundaries, mitigates phishing, replay, and login abuse, while helping legitimate users continue safely.

**A single failed login does not prove an attack is occurring.** Users may mistype, forget passwords, use a different keyboard layout, or hit network errors. Systems must evaluate behavior in context, keep sensitive details on the server, and avoid turning error messages into information-disclosure channels.

## 2. Types of failures in the sign-in flow

A sign-in flow spans multiple steps, so failures must be categorized by stage:

| Stage | Example failure | Handling |
| --- | --- | --- |
| **Account identification** | Malformed username, account not found. | Generic response, validate input, and limit probing. |
| **Credential check** | Wrong password, invalid or revoked credential. | Do not create session; rate-limit and audit safely. |
| **Account state** | Account disabled, suspended, or incomplete bootstrap. | Enforce policy; do not leak sensitive state via public responses. |
| **MFA/step-up** | Wrong/expired TOTP, push denied, incomplete passkey. | Maintain proper transaction state, limit attempts, and allow valid alternatives. |
| **Federation** | OIDC/SAML response with wrong issuer, audience, state, nonce, or signature. | Reject response; do not create RP session. |
| **Token/session** | Expired token, revoked session, or invalid cookie. | Require re-authentication per policy. |
| **Infrastructure** | IdP, database, HSM, or session store unavailable. | Return appropriate temporary error; do not treat system errors as invalid credentials. |

### Authentication errors vs. authorization errors

- **401 Unauthorized** generally indicates the request lacks valid authentication credentials or requires re-authentication.
- **403 Forbidden** generally indicates the principal is authenticated but lacks permission to perform the action.

Applications must use status codes and responses per API semantics—never use 403 to disclose that an account exists or 401 to mask authorization failures. On login UIs, public messages may be generalized to prevent account enumeration.

### User errors vs. system errors

Never record every error as “password incorrect”. If an IdP is unreachable, signing keys fail to load, or the session store suffers an outage, the system must classify it as an operational failure. Accurate internal classification aids investigation and alerting without leaking details to attackers.

## 3. Account enumeration and generic error messages

**Account enumeration** occurs when attackers determine which accounts exist through differences in login, registration, recovery, or MFA responses.

Examples of unsafe responses:

- “Email not found.”
- “Account exists, but password is incorrect.”
- “This account does not have MFA enabled.”
- “User is locked.”

These messages help attackers compile account lists or identify victims' security states.

A safer public message:

> Unable to sign in with the provided credentials. Please check and try again, or use the account recovery process.

For unactivated or disabled accounts, the UI can guide users to official support channels without disclosing specific internal states.

### More than just response text can reveal accounts

Attackers can distinguish accounts via:

- Different HTTP status codes.
- Different response bodies or sizes.
- Different redirects.
- Noticeably different response times.
- Different OTP send counts or notification behaviors.
- CAPTCHAs appearing only for existing accounts.
- “Email sent” messages appearing only when the address exists in the system.

Login, forgot-password, resend-activation, and username-check endpoints must be reviewed as a group. Do not fix only the login page while leaving the recovery endpoint exposing account lists.

### Balancing response times

Processing paths cannot be guaranteed to take the exact same time, yet exploitable differences can be reduced:

- Use a comparable-cost verification path in the non-existent-account branch where appropriate, such as running password-hash verification against a dummy hash with equivalent parameters.
- Avoid returning noticeably faster solely because a user was not found.
- Do not add large synchronous delays to “equalize timing”; this can cause DoS and degrade availability.
- Measure timing distributions in test and production environments to catch obvious discrepancies.

Generic messaging does not mean withholding useful help. Users authenticated through a separate channel or who passed an appropriate verification step can receive more specific guidance.

## 4. Credential stuffing, password spraying, and brute force

Three commonly confused attack types:

| Attack type | Method | Indicators |
| --- | --- | --- |
| **Brute force** | Trying many passwords against one account or a small set of accounts. | Rapid bursts of attempts, password-guessing patterns. |
| **Password spraying** | Trying a few common passwords across many accounts. | Few failures per account, yet many accounts targeted overall. |
| **Credential stuffing** | Using username/password pairs leaked from other services. | Many accounts targeted with plausible credentials; distributed across IPs/devices. |

Defenses:

- Multi-dimensional rate limits: account, IP/ASN, device, client, endpoint, and system-wide.
- Monitor distributed patterns rather than counting failures per username alone.
- Require long, unique passwords and check breached passwords in a privacy-preserving way.
- Encourage password managers and passkeys.
- Enforce phishing-resistant MFA for sensitive accounts.
- Detect bots and automation while keeping accessible options for legitimate users.
- Send anomalous login alerts and provide session/credential management.

Never rely solely on IP addresses: attackers use botnets, proxies, or residential networks; many legitimate users also share NATs.

## 5. Rate limiting, throttling, and backoff

Rate limiting caps the number of attempts within a time window. Throttling slows or restricts activity as risk rises. Backoff increases wait times after consecutive failures.

A policy can combine:

- Limits by normalized account identifier, even when the account does not exist.
- Limits by IP/ASN and subnet with environment-appropriate thresholds.
- Limits by device/session/client when trustworthy signals exist.
- Global limits to protect password and MFA verification resources.
- Capped exponential backoff with jitter and safe reset conditions.
- Alerts on password spraying or credential stuffing patterns.

Illustrative backoff example:

~~~text
delay = min(baseDelay * 2^consecutiveFailures, maximumDelay)
delay = addSmallRandomJitter(delay)
~~~

This is only an illustration, not recommended thresholds for every system. Delays should be implemented using queuing or rate-limiting mechanisms rather than blocking workers or threads with synchronous sleep. Bound both resource cost and user impact.

### Multi-dimensional failure counting

Do not count password failures only per account. If an attacker tries one password across 20,000 accounts, per-account counters may never trigger. Combining account, IP, subnet, ASN, client, device, velocity, and time signals detects distributed abuse.

Never treat browser fingerprints or IPs as hard identifiers. They are mutable/spoofable signals that must be evaluated alongside other data.

## 6. Account lockout and denial-of-service risk

Locking an account after several failed logins can curb brute force, yet it creates an **account lockout DoS** risk: attackers intentionally submit wrong guesses to lock victims' accounts.

Avoid permanent lockouts based solely on failed password counts from untrusted sources. Combine:

- Account- and source-based throttling.
- Temporary, capped, and recoverable backoff.
- Risk-based challenges or step-up when behavior is anomalous.
- Notifications to account owners about suspicious activity.
- Access recovery through verified channels.
- Stricter lock policies for privileged accounts, backed by support workflows.

### Temporary lock vs. administrative lock

Distinguish between:

- **Temporary throttling:** short-term rate restriction.
- **Risk hold:** temporarily holding a request for additional verification.
- **Administrative suspension:** account disabled by an administrator per process.
- **Compromise response:** revoking credentials/sessions when takeover is indicated.

Do not use the same message or mechanism for all of them. Internal states must be clear for operations; public interfaces must avoid leaking sensitive details.

## 7. Handling incorrect passwords safely

When a user enters a password, the server must:

1. Normalize username/email using consistent rules that avoid account confusion.
2. Look up the account from a trusted data source.
3. If no account exists, execute an equivalent response path per anti-enumeration design.
4. If the account exists, verify the password hash using a maintained library.
5. Apply rate limits and check account state.
6. Create a session only after all authentication requirements pass.

### Password storage

- Use dedicated password hashing such as Argon2id, scrypt, or bcrypt with proper configuration.
- Give every password a unique random salt.
- Optionally use a separately managed pepper if supported by the architecture.
- Never use raw SHA-256/MD5 as password hashes.
- Never store plaintext passwords, log passwords, or echo passwords in responses.
- Monitor hash configurations and upgrade upon successful login when rehashing is needed.

### Incorrect password messaging

Do not distinguish password validity before the username is verified. For non-existent accounts and wrong passwords, public responses should be equivalent. Never reveal internal password policies or another account's credential status.

If a password appears in known breach datasets, require a password change per policy. Avoid arbitrary periodic password rotation when no risk indicators exist; prioritize long, unique passwords, MFA, and breach detection.

## 8. MFA failures and defending against MFA fatigue

MFA can fail due to wrong/expired codes, unavailable devices, undelivered pushes, or user denial. Distinguish:

- **Invalid response:** invalid code or signature.
- **Expired challenge:** challenge timed out.
- **User denied:** user actively rejected the prompt.
- **Authenticator unavailable:** device/channel unusable.
- **Risk rejection:** policy denied due to risk signals.
- **Service error:** MFA system unavailable.

### TOTP

- Cap code entry attempts.
- Check a narrow time window sufficient for clock drift.
- Reject reuse of the same code/time-step when replay protection is required by policy.
- Never log OTPs or TOTP secrets.

### Push

- Enforce cooldowns and push limits.
- Display context, application, and requested action.
- Use number matching or explicit intent confirmation where appropriate.
- Allow denying/reporting uninitiated requests.
- Never send continuous pushes that trick users into accidentally tapping approve.

### Passkey/WebAuthn

- Verify challenge, origin, RP ID, signature, and credential status.
- Distinguish user cancellation from verification errors.
- Do not silently fall back to weaker methods if policy requires phishing resistance.

## 9. Failed logins in OIDC, SAML, and OAuth

Federated logins have multiple failure points:

- IdP rejects credentials or requires additional MFA.
- Authorization request has invalid client, redirect URI, or scope.
- State/nonce/PKCE mismatch.
- ID token has invalid signature, issuer, audience, nonce, or is expired.
- SAML assertion has wrong audience, destination, InResponseTo, or is replayed.
- Token endpoint unavailable or client authentication fails.

The RP must verify responses before creating a local session. If a callback fails, consume/cancel the transaction properly, clear temporary data appropriately, and show a safe message. Never redirect users to arbitrary redirect URIs or keep an authorization code for infinite retries.

### Do not turn federation errors into password errors

If the token endpoint times out or JWKS fails to load, that is an infrastructure/issuer-trust error. Do not show “wrong password” or record a user credential failure. Misclassification can lock out users erroneously and skew security telemetry.

## 10. Sessions and tokens after failed logins

Fundamental rule: **never create an authenticated session before authentication completes.**

- An anonymous session may exist for CSRF protection or transaction state, but it must remain distinct from an authenticated session.
- After successful login, rotate the session ID to prevent session fixation.
- When MFA is incomplete, store only a short-lived pending authentication state with restricted privileges.
- When a challenge expires or is denied, destroy the pending state appropriately.
- Never issue access tokens/refresh tokens before authentication and authorization grants pass.
- If tokens were issued and credential/session compromise is discovered, apply revocation policies to affected sessions/tokens.

A common bug is setting an authenticated cookie before MFA completes and enforcing MFA only in the frontend. The server must keep authentication incomplete and deny protected resource access until every required step passes.

## 11. Recovery after repeated failed logins

When users forget passwords or hit throttling, recovery must be secure and not become a bypass for attackers:

- Use a dedicated recovery flow with short-lived, purpose-bound, single-use tokens.
- Do not reveal account existence in public responses.
- Send notifications through previously verified channels.
- Never let a newly changed channel automatically prove ownership of the old account.
- After resetting a password or MFA, consider revoking old sessions/refresh tokens per policy.
- For privileged accounts, require stronger verification/approval workflows.
- Never ask users to send passwords, OTPs, or recovery codes to helpdesk staff.

If an attacker triggers throttling on an account, the legitimate user needs a recovery path that does not force lowering security. Support interventions must use independent verification and auditing.

## 12. Risk-based authentication and CAPTCHA

Systems can adapt responses based on risk:

- Sudden spikes in attempt velocity.
- Many accounts targeted from one source.
- One account targeted from many sources.
- New or unusual device/browser.
- Significant geography/ASN shift.
- Credentials appearing in known breach data.
- Repeated MFA denials or anomalous push activity.

These signals do not prove an attack with certainty. Combine them with context, minimize false positives, and avoid penalizing or blocking legitimate users on VPNs or mobile networks.

### CAPTCHA

CAPTCHA or bot challenges can raise automation costs, yet:

- They do not replace password hashing, MFA, or rate limits.
- They can create barriers for users with disabilities or assistive tools.
- They can be solved automatically or via solver services.
- They should not be triggered solely for existing accounts in ways that enable enumeration.
- Accessible alternatives and risk-triggered challenges are needed.

Never treat passing a CAPTCHA as proof of identity. It is merely an anti-automation signal/challenge.

## 13. Logging, auditing, and privacy

Failed-login logs must support investigations without becoming another credential leak source.

### Should log

- Timestamp and request/correlation ID.
- High-level outcome and internal reason code.
- Pseudonymized account reference or controlled internal identifier.
- Client/app, issuer, and tenant if relevant.
- Minimized IP/ASN/device signals per policy.
- Rate-limit counters/decisions and policy version.
- MFA/step-up outcomes at metadata level without secrets.

### Should not log

- Passwords, or password hashes if not needed operationally.
- OTPs, TOTP secrets, recovery codes, or QR provisioning data.
- Session cookies, access tokens, refresh tokens, or authorization codes.
- Private keys, client secrets, or certificate private material.
- Full request bodies containing unnecessary personal data.

Logs require access controls, retention, integrity, and alerting. Never use public logs or broadly accessible dashboards to display full emails, tokens, or sensitive identifiers.

### Audit events to distinguish

| Event | Meaning |
| --- | --- |
| login_failed_invalid_credential | Credential invalid per internal verification. |
| login_throttled | Request rate-limited. |
| login_challenge_required | Additional challenge/step-up required. |
| mfa_failed | MFA proof invalid or denied; log safe specific outcome. |
| federation_validation_failed | OIDC/SAML response failed validation. |
| login_service_unavailable | Authentication system unavailable. |
| account_recovery_started/completed | Recovery initiated/completed. |

Do not collapse all events into one generic code in internal observability systems; accurate classification enables incident detection and prevents misguided responses.

## 14. Pseudocode: handling failed logins

The pseudocode below illustrates verification flow and does not replace an authentication framework or password-hashing library:

~~~text
login(request):
    identifier = normalizeIdentifier(request.identifier)
    risk = evaluateRequestSignals(request, identifier)

    if globalAbuseLimitExceeded(risk):
        recordSafeEvent("login_throttled", risk)
        return genericLoginFailure()

    account = lookupAccount(identifier)

    if account is missing:
        verifyAgainstConfiguredDummyHash(request.password)
        applyIdentifierAndSourceLimits(identifier, risk)
        recordSafeEvent("login_failed", risk)
        return genericLoginFailure()

    if account.status != "active":
        performEquivalentSafeVerificationPath(request, account)
        applyAccountAndSourceLimits(account, risk)
        recordSafeEvent("login_failed", risk)
        return genericLoginFailure()

    if not verifyPasswordWithPasswordHashLibrary(
        request.password,
        account.passwordHash
    ):
        applyAccountAndSourceLimits(account, risk)
        recordSafeEvent("login_failed", risk)
        return genericLoginFailure()

    if policy.requiresMfa(account, risk):
        pending = createShortLivedPendingAuthentication(account)
        return requireMfa(pending)

    atomically:
        clearEligibleFailureCounters(account)
        createNewAuthenticatedSession(account)
        rotateSessionIdentifier()

    recordSafeEvent("login_succeeded", risk)
    return success()
~~~

Key considerations:

- Do not expose missing/disabled/wrong-password details in public responses.
- Do not pick an arbitrary dummy hash; configure matching algorithm/cost to minimize timing discrepancies.
- Counters must be updated safely in distributed environments.
- Do not reset risk counters solely on one successful request if other attack signals remain.
- Pending MFA state has none of the privileges of an authenticated session.
- Never write passwords or tokens into events.

## 15. Real-world scenario: password spraying on an employee portal

An attacker tests one common password across thousands of employee accounts. Each account receives only one or two attempts, so per-account lockouts after five failures fail to catch it early.

### Indicators

- Many account identifiers tried within a short window.
- Many requests arriving from several ASNs/proxies or a distributed source set.
- One password or error pattern repeating across many accounts.
- Failed login rate rising above baseline.
- A few accounts succeeding anomalously after the burst of attempts.

### Response

1. Apply global and source/account rate limits; avoid mass-locking accounts based solely on failure counts.
2. Escalate challenges/risk verification for anomalous traffic.
3. Protect privileged accounts with phishing-resistant passkeys/MFA.
4. Investigate successful logins emerging from suspicious patterns and inspect new sessions.
5. If compromised credentials are found, require resets per policy and revoke related sessions/tokens.
6. Notify affected users via verified channels.
7. Investigate minimized logs, tune rules, and evaluate false positives.

### Metrics to monitor

| Metric | Purpose |
| --- | --- |
| Failed login rate | Detect spikes relative to baseline. |
| Distinct accounts per source | Identify password spraying. |
| Distinct sources per account | Identify distributed brute force. |
| Credential stuffing signal | Detect patterns using leaked credentials. |
| MFA denial/push rate | Detect MFA fatigue or step-up abuse. |
| Successful login after failures | Prioritize reviewing new sessions and subsequent actions. |
| False positive / challenge rate | Ensure controls do not overly block legitimate users. |

## 16. Testing failed logins

| Scenario | Expected outcome |
| --- | --- |
| Non-existent username | Public message matches wrong credential; no session created. |
| Existing username, wrong password | Account status not disclosed; appropriate internal event recorded. |
| Account disabled | No session created; public response does not leak sensitive state. |
| Many attempts on one account | Throttling/backoff per policy, no permanent DoS-prone lockout. |
| One source trying many accounts | Password spraying detected at aggregate level. |
| Many sources trying one account | Distributed brute force detected and risk policy applied. |
| Credential stuffing | Rate limits, risk challenges, and alerts triggered by pattern. |
| Wrong/expired/replayed TOTP | Rejected, attempts limited, no authenticated session created. |
| Repeatedly denied push | Cooldown/alerting; no push spamming. |
| Wrong WebAuthn origin/challenge | Response rejected. |
| Wrong OIDC state/nonce/issuer/audience | No RP session created. |
| Expired or revoked token | Requires re-authentication per policy. |
| Session store unavailable | Does not fail-open for resources requiring session validation. |
| Password hash service failure | Appropriate service error reported; not classified as wrong password. |
| Logs and traces | Free of passwords, OTPs, cookies, tokens, or recovery secrets. |
| Recovery endpoint | Does not disclose account existence via status, body, or obvious timing. |
| CAPTCHA/challenge | Has accessible options and is not treated as identity authentication. |

### Load testing

Rate limiting, password hashing, and MFA verification all consume resources. Load test to ensure:

- Attackers cannot exhaust workers/CPU with expensive verification requests.
- Distributed throttling stays consistent across multiple instances.
- Dependency timeouts do not hang requests indefinitely.
- Counters and nonces/challenges are updated atomically.
- Legitimate users retain clear retry and recovery paths.

## 17. Failed login design checklist

- [ ] Categorize failures by stage: credential, account, MFA, federation, session, and infrastructure.
- [ ] Public messages do not disclose account existence or security state.
- [ ] Audit status codes, bodies, redirects, timing, and notifications to prevent enumeration.
- [ ] Use dedicated password hashing with unique salts and proper configuration.
- [ ] Rate limit by account, source, device/client, and globally.
- [ ] Detect distributed brute force, password spraying, and credential stuffing.
- [ ] Avoid permanent account lockouts easily exploited for DoS.
- [ ] MFA failures enforce attempt limits, replay protection, and push fatigue defenses.
- [ ] Never issue authenticated sessions/tokens before all authentication completes.
- [ ] Distinguish credential failures from service/issuer errors.
- [ ] Recovery flows enforce purpose binding, TTL, single-use, and independent notifications.
- [ ] Logs suffice for investigation without recording passwords, OTPs, tokens, cookies, or private keys.
- [ ] Alert on anomalous successful logins following repeated failures.
- [ ] Test timing, race conditions, distributed rate limits, and load resilience.
- [ ] Provide accessible options for CAPTCHAs/challenges and support legitimate users.

## 18. Self-check questions

**Q1.** Why should a login page not return “account does not exist”?

**Hint:** That response lets attackers harvest account lists. Use generic messages and audit status codes, timing, redirects, and notifications as well.

**Q2.** How does password spraying differ from brute force?

**Hint:** Spraying tries a few passwords across many accounts; brute force tries many passwords against one or a few accounts. Detect across multiple dimensions.

**Q3.** Why can locking accounts after a few wrong attempts create a DoS?

**Hint:** Attackers can deliberately fail logins to lock victims' accounts. Throttling/backoff and risk challenges are usually more resilient than hard lockouts.

**Q4.** If the password hash service fails, should we tell the user the password is wrong?

**Hint:** No. That is an infrastructure failure; misclassifying it can wrongly lock users out and mask outages.

**Q5.** Why must we not create an authenticated session before MFA completes?

**Hint:** Attackers could access protected resources with a session that has not met full policy; pending state must be separate and restricted.

**Q6.** Does a CAPTCHA prove the user owns the account?

**Hint:** No. CAPTCHA only raises automation cost; it is not an identity authentication factor.

**Q7.** Why monitor both distinct sources targeting one account and distinct accounts targeted by one source?

**Hint:** The two perspectives detect distributed brute force and password spraying that single-dimension counters can miss.

## 19. Key takeaways

**A failed login is an authentication outcome that must be handled both securely and resiliently.** Applications should use generic public responses to prevent account enumeration while logging precise internal error classifications; combine multi-dimensional rate limiting, throttling, backoff, and detection for brute force/password spraying/credential stuffing; and avoid hard account lockouts easily abused for DoS. Passwords must be verified with dedicated password hashing, MFA must enforce attempt limits and replay protection, and sessions/tokens must be issued only after all authentication policies complete. Recovery, logging, notifications, and monitoring must protect secrets and avoid creating bypasses that lower assurance.

# Generic error — Safe generic error messages in authentication systems

A user enters an email on a sign-in screen and receives the message "Incorrect password." An attacker can test many email addresses and observe the responses to learn which accounts exist. On a recovery screen, if the system returns "Account not found" for unregistered emails but "Link sent" for valid ones, the recovery endpoint becomes an account-probing tool. An error that seems helpful to users can inadvertently leak identity data and security state.

A **generic error** is a response designed to give the user or client sufficient guidance without disclosing internal details, personal data, or sensitive authentication state. In authentication systems, generic errors are commonly used so scenarios that should not be publicly distinguished—such as a non-existent account and an incorrect password—produce equivalent responses. The system still needs to record detailed causes in controlled internal diagnostic channels.

This lesson belongs to the **Error and privacy** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. It connects generic errors to credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners will understand how to model trust boundaries, prevent account enumeration, phishing, replay, and login abuse, and design error responses that protect privacy while still helping users resolve issues.

## 1. Learning outcomes

After this lesson, you will be able to:

- Explain generic errors and distinguish public messages from internal diagnostic details.
- Identify account enumeration across messages, HTTP statuses, response sizes, timing, headers, and side effects.
- Design consistent responses for login, registration, password reset, MFA, account recovery, and federation.
- Select appropriate HTTP statuses and response schemas without leaking account state.
- Use correlation IDs and structured logging to aid investigations without recording secrets or unnecessary PII.
- Mitigate timing side channels by balancing execution paths and testing latency distributions.
- Protect data across error pages, API responses, logs, traces, analytics, and support workflows.
- Balance helpful guidance, accessibility, localization, and phishing resistance.
- Handle rate limits, lockouts, upstream failures, and partial failures without misleading messages.
- Write acceptance criteria for enumeration, response parity, timing, privacy, and observability.

## 2. What is a generic error?

Every error has two perspectives:

- **Public response:** information that the user, browser, mobile app, or API client is permitted to see.
- **Internal diagnostic:** technical and security root cause used by operations teams to investigate.

These two perspectives do not need to match. A public response might say "Unable to complete sign-in with the provided information," while internal diagnostics record one of the following reason codes: `PRINCIPAL_NOT_FOUND`, `PASSWORD_MISMATCH`, `ACCOUNT_DISABLED`, `ACCOUNT_LOCKED`, `PASSWORD_VERIFIER_ERROR`, or `RISK_POLICY_DENIED`.

Generic error does not mean returning the exact same string for every failure or hiding all problems. It means stripping sensitive information at untrusted boundaries while preserving accurate diagnostics where authorized access exists.

### 2.1. Examples of public responses vs. internal diagnostics

| Internal case | Usable public response | Internal diagnostic |
| --- | --- | --- |
| Unregistered email | "Unable to complete sign-in with the provided information." | PRINCIPAL_NOT_FOUND |
| Wrong password | Same message as above | PASSWORD_MISMATCH |
| Account locked | Generic sign-in message; provide safe recovery path | ACCOUNT_LOCKED |
| Account disabled | Generic message prior to identity verification | ACCOUNT_DISABLED |
| Invalid or expired OTP | "Verification code is invalid or has expired." | MFA_CODE_INVALID or MFA_CHALLENGE_EXPIRED |
| Revoked refresh token | "Your session has expired. Please sign in again." | REFRESH_TOKEN_REVOKED |
| Identity provider failure | "Unable to complete sign-in right now. Please try again later." | UPSTREAM_IDP_TIMEOUT |

Reason codes in the internal column are strictly for controlled logs/metrics; do not return them verbatim to unauthenticated clients if they disclose account state or system internals.

### 2.2. Generic errors must not leave users stuck

A good response still points to a safe next action: double-checking credentials, trying another registered sign-in method, opening the official app for recovery, or trying again later. Avoid unhelpful strings like "Error 12345" or "Something went wrong" with no guidance.

Once the user is sufficiently authenticated, the UI can provide more specific information about sessions, MFA methods, or account status, provided it does not expose data to others sharing the same device or holding a weak session.

## 3. Why can authentication errors leak data?

A login or recovery endpoint typically accepts a client-supplied identifier such as an email, username, phone number, or tenant. If the response changes based on whether the principal exists, an attacker can test a list of identifiers and infer:

- Who holds an account on the service.
- Which email/phone number is linked to an account.
- Which accounts are locked, disabled, or unverified.
- Whether a user has enrolled MFA/passkeys.
- Which account an external identity is linked to.
- Which tenants, organizations, or customers use the system.
- Whether a reset token/challenge is valid or already consumed.

This information can aid targeted phishing, credential stuffing, social engineering, recovery channel probing, or attacks against an organization's employees.

### 3.1. Account enumeration goes beyond wording

Attackers can observe multiple signals:

- Message text, error codes, and JSON payloads.
- HTTP status codes, headers, and redirects.
- Response length, HTML templates, or presence/absence of JSON fields.
- Response time and number of processing steps.
- Whether an email, SMS, or push notification is sent.
- Differences in rate limits, CAPTCHAs, or lockouts.
- Discrepancies across endpoints or between web and mobile.

Changing the wording alone while still returning noticeably different statuses, response sizes, or timings is often insufficient against enumeration.

### 3.2. Privacy is a property of the entire flow

Generic errors must be applied consistently across login, registration, forgot password, MFA enrollment, account linking, invitations, SSO callbacks, and support tooling. If login hides account existence while registration returns "Email already in use," attackers can still enumerate identities via the registration endpoint.

## 4. Error response design principles

### 4.1. Minimal disclosure

Send only what the client needs to render UI and let the user pick the next action. Never return:

- Internal principal IDs, database keys, or table names.
- Password verifiers, tokens, cookies, OTPs, recovery codes, or private keys.
- Stack traces, exception classes, file paths, hostnames, internal IPs, or service topology.
- Sensitive account states before identity verification.
- Lists of authenticators, full emails/phone numbers, or tenant memberships if unauthorized.
- Internal reason codes that reveal detection logic or risk policies.

### 4.2. Consistency across equivalent cases

If two cases should not be publicly distinguished, keep the following consistent:

- Public message and error code.
- HTTP status per endpoint contract.
- Response shape and fields.
- Redirect/next step.
- Observable side effects, within practical limits.

Not every error across the entire system needs the exact same status. For example, malformed requests can return 400, unauthenticated requests 401, rate-limited requests 429, and upstream outages 503. The objective is to avoid differences that leak account state among cases that should stay private, without breaking HTTP semantics.

### 4.3. Separate public codes from internal reasons

Public codes should be stable, coarse-grained, and free of sensitive details. Internal reason codes should follow a clear taxonomy so operations can categorize failures. Never expose raw exception strings as public codes.

### 4.4. Never confirm success when an operation failed

Generic errors must not mask a failed action in a way that misleads users into believing credentials were changed, sessions were revoked, or recovery completed. Responses can be generic regarding account existence, yet must remain truthful about whether the system accepted, queued, or committed an operation.

## 5. Login: avoiding disclosing account existence

A login endpoint generally needs equivalent responses for non-existent principals, wrong passwords, ineligible accounts, or invalid credentials before sufficient identity verification.

### 5.1. Recommended responses

Example:

~~~text
Unable to complete sign-in with the provided information.
Please check your details or use the account recovery method
in the official application if you cannot sign in.
~~~

Avoid public messages such as:

- "This email is not registered."
- "Wrong password, though the email is valid."
- "Account locked due to 5 failed login attempts."
- "This user has TOTP enabled but no passkey registered."

Specific details may be appropriate after the user proves account control over a trusted channel. Until then, information should remain restricted.

### 5.2. Balancing execution paths

If a principal does not exist, the server might return immediately; if it exists with a wrong password, the server runs the password KDF. That gap creates a timing side channel. A common mitigation is running a dummy verifier with an equivalent KDF profile for non-existent principals and executing the same password verification path.

This must be paired with rate limiting and admission control because KDFs consume CPU/RAM. Do not add a long fixed delay to every request: that invites DoS and still fails to eliminate timing signals in all environments.

### 5.3. Lockouts and disabled accounts

Do not disclose locked or disabled states prior to verification. Once the user proves control using an eligible trusted method, the system can explain the state and offer a recovery or support path. Security notifications can be sent to verified contacts on state changes, but email alone should not serve as sole proof to unlock an account.

## 6. Registration and account recovery

Registration and recovery are frequent enumeration targets because users supply an email or phone number before authenticating.

### 6.1. Account registration

If the system aims to hide whether an email is already registered, the response can be neutral:

~~~text
If this information is eligible for registration or already associated with an account,
you will receive instructions through the appropriate channel.
Please check your inbox or open the official application.
~~~

Backend flows should avoid easily observable differences between new and existing accounts. Email verification or a safe sign-in/recovery flow allows legitimate users to proceed without publicly exposing principal state.

### 6.2. Forgot password

An appropriate response:

~~~text
If an account matches the information you provided,
recovery instructions will be sent to the registered channel.
If you do not receive them, open the official application or contact support.
~~~

The backend creates a reset challenge and dispatches a notification only when the principal exists and is eligible. The public response remains consistent. Dispatch email/SMS asynchronously via a queue/outbox to reduce timing gaps; rate limit by source and recipient reference to prevent email/SMS bombing.

### 6.3. Recovery tokens

Reset tokens must bind to:

- A specific principal.
- A specific purpose (password reset, email verification, MFA recovery, etc.).
- A short expiration window.
- One-time use or explicit consumption state.
- An appropriate transaction/audience.

Responses for invalid, expired, or already-used tokens can share the message "This link is invalid or has expired." Internal diagnostics distinguish the cause. Never expose tokens or detailed reasons in URLs or logs.

### 6.4. Recovery must not be weaker than login

If login requires passkeys or MFA while recovery requires only knowing an email, attackers can bypass strong authentication. Generic errors prevent enumeration, not weak recovery. Recovery requires proper proofing, risk checks, notifications to verified channels, delays/holds where appropriate, and auditing.

## 7. MFA, passkeys, certificates, and federation

Generic errors must stay consistent across authentication methods without stripping away necessary guidance.

### 7.1. MFA challenges

Public responses can say "Verification code is invalid or has expired" for wrong codes, expired challenges, or inactive challenges. Do not disclose:

- Whether the account has TOTP/SMS/push enrolled.
- Full phone numbers or recovery emails.
- Remaining attempt counts if they help attackers optimize guessing.
- Challenge IDs, seeds, OTPs, or recovery codes.

Once inside security settings, masked details of enrolled authenticators can be shown and managed per policy.

### 7.2. Passkeys/WebAuthn

Never return detailed errors that let attackers probe credential IDs, passkey counts, devices, or account bindings. Use a generic message such as "Unable to verify using this method. Please try again or choose another registered method."

Clients must handle user cancellation, unavailable authenticators, timeouts, and invalid assertions with appropriate UX without surfacing internal WebAuthn errors as public stack traces. When user cancellation can be distinguished from security failures without leaking account state, provide helpful guidance.

### 7.3. Certificates and client authentication

Do not return sensitive details about internal CAs, certificate subjects, serial numbers, trust bundles, key IDs, or client certificate policies to unauthenticated callers. Internal diagnostics can record reasons like invalid chain, expired, revoked, EKU mismatch, or untrusted issuer.

### 7.4. Federation and SSO

SSO failures can stem from untrusted issuers, audience mismatches, invalid state/nonce values, expired assertions, unlinked subjects, or temporary IdP outages. Public responses should advise retrying or using official support channels without leaking tenant/user mappings or identity linking state.

Never display raw SAML assertions, OIDC ID tokens, authorization codes, state, or nonce values on error pages. Those values can be replayed or leak sensitive data.

## 8. HTTP status and response schemas

Generic errors must still respect protocol semantics. Do not return HTTP 200 for every authentication error just to mask state; clients, gateways, and monitoring need to know where requests fail.

| Status | Common meaning | Security notes |
| --- | --- | --- |
| 400 Bad Request | Malformed request or missing required fields | Do not reflect account existence in the response |
| 401 Unauthorized | Missing or invalid authentication credentials | With HTTP authentication schemes, include an appropriate `WWW-Authenticate` header |
| 403 Forbidden | Caller is authenticated but not permitted | Return only after verifying identity; avoid leaking resource existence if required by policy |
| 404 Not Found | Resource does not exist or is intentionally hidden | Can prevent resource enumeration when permitted by the contract |
| 409 Conflict | Business state conflict | Do not use to reveal that an email/account already exists if public endpoints must hide it |
| 429 Too Many Requests | Rate limit exceeded | May include `Retry-After`; do not disclose detailed internal thresholds |
| 500 Internal Server Error | Unexpected error | Generic body; never return stack traces/exceptions |
| 503 Service Unavailable | Service temporarily unavailable | May include `Retry-After`; do not expose internal dependencies |

### 8.1. Problem Details

RFC 9457 defines Problem Details for HTTP APIs, typically using the `application/problem+json` media type. A response can include `type`, `title`, `status`, `detail`, and `instance`. For authentication endpoints, keep `detail` at a safe public level; a stable public error code can be added, but never put internal reasons or account states into extension fields.

Example:

~~~json
{
  "type": "https://api.example.com/problems/authentication-failed",
  "title": "Unable to complete sign-in",
  "status": 401,
  "detail": "Please check your information or use official recovery methods.",
  "instance": "/auth/login/requests/req_opaque_..."
}
~~~

This is an illustrative example. `instance`/correlation references must be opaque values containing no email, user ID, or token. Never return internal stacks, database queries, service names, or secrets in the body.

### 8.2. Public error codes

Public codes should:

- Remain stable across API versions.
- Contain no email, tenant ID, user ID, or sensitive state.
- Be documented so clients can display appropriate UX.
- Avoid exposing detailed internal reasons.
- Allow mapping multiple internal reasons to one public code.

For instance, multiple login failure causes can map to `AUTHENTICATION_FAILED`, and multiple invalid reset link reasons can map to `RECOVERY_LINK_INVALID`.

## 9. Timing side channels and response parity

If an unknown account is processed in 2 ms while an existing account with a wrong password takes 150 ms due to the KDF, an attacker can send batches of requests and classify principals by latency. Identical messages alone do not eliminate timing side channels.

### Mitigations

- Run a dummy KDF for non-existent principals using a profile matching the normal verification path.
- Balance execution branches before returning a response, within bounds that do not enable DoS.
- Process recovery email/SMS asynchronously rather than waiting on the provider only when the account exists.
- Avoid differing response bodies, headers, or redirects based on sensitive account state.
- Rate limit and monitor enumeration patterns.
- Test latency distributions across many runs rather than comparing a single request.
- Watch for gaps caused by caches, database lookups, KDF versions, and network paths.

### 9.1. Do not rely solely on random delays

Adding random sleeps can add measurement noise, but it does not remove the underlying timing cause. If two paths still have distinct timing distributions, attackers can collect enough samples to separate them. Long delays also tie up workers/connections and invite DoS.

Prioritize balancing real execution paths using dummy verifiers and asynchronous side effects. Randomization is at most a secondary measure if evaluated, never a substitute for proper design.

### 9.2. KDF migrations can introduce timing differences

Some accounts may hold legacy verifiers with lower cost while others use modern Argon2id. Timing could reveal account cohorts or migration state. Set upgrade deadlines, monitor legacy cohorts, and consider appropriate dummy work/normalization. Avoid making every request excessively expensive just to chase absolute timing equality.

## 10. Failures in distributed systems and upstream dependencies

Authentication often depends on identity providers, databases, KMS/HSM, message brokers, email/SMS providers, fraud/risk engines, and service meshes. Dependency failures should never be presented as user credential errors.

### 10.1. Internal classification

- **User/action error:** invalid input or expired challenge.
- **Authentication failure:** credential did not prove identity.
- **Authorization denial:** valid principal lacks permission.
- **Policy decision:** step-up, hold, or deny based on risk policy.
- **Dependency failure:** IdP timeout, KMS unavailable, database connection error.
- **Internal defect:** bug, invariant violation, or unexpected exception.

Public responses can use a generic temporary outage message for dependency failures, while internal diagnostics preserve the dependency category so operators do not confuse user errors with system outages.

### 10.2. Retries and side effects

Never blindly retry operations with side effects such as creating recovery challenges, sending SMS, creating sessions, or rotating refresh tokens. Use idempotency keys/operation IDs and explicit transaction states. If a response is lost after commit, retries must return the stored outcome per design rather than issuing duplicate tokens or challenges.

### 10.3. Fail open vs. fail closed

If a risk engine or revocation store is unavailable, policy must dictate which actions fail closed. Never skip MFA, revocation checks, or audience validation just to suppress error displays. Lower-sensitivity features might rely on valid cached data, provided expiry, tenant, and policy version are verified.

## 11. Internal diagnostics: recording enough to investigate

Generic public responses are safe only when the system retains strong internal diagnostic capability. Structured logging should capture at minimum:

- Timestamp and service/environment.
- Server-generated or verified correlation/request ID.
- Public error code and internal reason code.
- Authentication flow/endpoint and processing stage.
- Policy decision at the reason-category level.
- Pseudonymized principal reference or opaque ID if genuinely required.
- Dependency/status/latency and retry count.
- Event/operation reference for audit correlation.

### 11.1. Never log secrets

Never log:

- Passwords, or full password verifiers without an explicit purpose and approved controls.
- OTPs, TOTP seeds, recovery codes, or reset tokens.
- Access tokens, refresh tokens, ID tokens, authorization codes, or session cookies.
- Private keys, client secrets, API keys, or HMAC secrets.
- Full request bodies containing authentication data.
- Raw SAML assertions, OIDC tokens, or DPoP proofs unless strictly necessary.

Redaction should be enforced across multiple layers: application loggers, reverse proxies, API gateways, tracing SDKs, crash reporting, and analytics. Never rely solely on developers remembering to omit a header.

### 11.2. Correlation IDs

Correlation IDs give users a reference code when contacting support. IDs must be random/opaque, free of PII, and unusable as credentials. If a client supplies a correlation ID, the server must validate its format/length or issue a new one; never trust it to grant access to another user's logs or data.

Public responses may show "Reference ID: …". Support staff use that ID to locate authorized diagnostics. Never allow arbitrary user log lookups solely by ID.

### 11.3. Log access and retention

Authentication logs are sensitive data. Apply authorization, access auditing, integrity protection, purpose-bound retention, and timely deletion. Avoid exposing raw emails, IPs, or phone numbers on broad dashboards. Keyed hashes or pseudonymous references can support trend analysis; never treat hashed emails as truly anonymous data.

## 12. Privacy in error handling

Error messages can leak PII even without passwords. Echoing back a user's entered email, phone number, tenant name, IP address, device, or location can expose data on shared devices or in screenshots and support tickets.

### Data minimization principles

- Do not echo sensitive inputs in responses or HTML.
- Mask emails/phone numbers when displayed in authenticated areas; before authentication, avoid disclosing account state.
- Never place tokens, emails, or user IDs in URLs, query strings, or referrers.
- Set `Cache-Control: no-store` on sensitive authentication/recovery responses.
- Configure an appropriate `Referrer-Policy`, typically omitting referrers from pages carrying authentication data.
- Do not load unnecessary third-party analytics/scripts on login or recovery pages.
- Escape user data in HTML to prevent reflected XSS via error messages.
- Limit storage of IP/device signals strictly to defined security purposes.
- Enforce retention limits and access controls on error logs/traces.

### 12.1. Do not turn error pages into phishing surfaces

Error pages should avoid arbitrary external links, untrusted app-install buttons, or prompts to re-enter credentials on another domain. Use official domains, HTTPS, consistent wording, and advise users to open the known app or site directly for recovery.

### 12.2. Multi-tenant privacy

Never expose via public login errors whether a tenant exists, which tenant holds an email, or which organization a user belongs to. Authenticated, authorized admins can view details in admin consoles per audit policy. Public APIs must enforce tenant boundaries across lookups, error mapping, and caching.

## 13. UX, localization, and accessibility

Generic messages must still be helpful:

- Keep wording short, clear, and non-blaming.
- State safe next steps, such as retrying, using a registered method, or opening official recovery.
- Do not rely solely on color or icons to convey errors.
- Support screen readers, keyboard navigation, and text scaling.
- Do not auto-dismiss messages too quickly or lose focus context.
- Maintain consistent localization; ensure no translation leaks more account state than other languages.
- Display a copyable reference code if support is needed.
- Never instruct users to send passwords, OTPs, or recovery codes to support staff.

### 13.1. Conditional guidance

Once an account is authenticated, the system can show masked recovery methods such as `a***@example.com`. Before authentication, avoid returning specific masks if they still help attackers confirm registered emails or phone numbers. Tailor content to the current level of authentication.

### 13.2. Post-event security notifications

Generic errors do not replace security notifications. When a password is reset, MFA changes, a passkey is added/removed, or sessions are revoked, the system can alert verified contacts. Notifications must be sent only after the event commits and contain no secrets. If an email is suspected compromised, do not rely on it as sole proof for recovery.

## 14. Rate limiting, lockouts, and abuse prevention

Attackers can exploit login/reset endpoints to probe accounts, spam email/SMS, or lock out victims. Generic errors must work alongside abuse controls:

- Rate limit across multiple dimensions: account reference, source IP/network, device/session, tenant, and recipient.
- For non-existent principals, use keyed pseudonymous identifiers to enforce quotas without excessively storing raw input.
- Aggregate or delay failure notifications per policy; do not send an email for every password guess.
- Never permanently lock accounts based solely on unauthenticated requests; attackers can lock out victims on demand.
- Use bounded progressive delays or risk-based step-up challenges without creating clear timing oracles.
- CAPTCHAs/bot challenges are supplementary layers, not replacements for rate limits and password defenses.
- Enforce quotas/circuit breakers for email/SMS providers.
- Keep audit events even when public responses are normalized.

### 14.1. Rate limit responses

HTTP 429 may be returned when a client exceeds limits per contract, optionally with `Retry-After`. This reflects request/rate-control status and should omit secret thresholds, account lock details, or risk scores. Rate limits should avoid letting attackers infer account existence through starkly different quotas.

### 14.2. Account lockout

Lockouts protect against password guessing but can be abused to deny service to users. Consider progressive throttling, risk-based challenges, out-of-band alerts, and verified unlock mechanisms. Public pre-authentication errors should not reveal that an account is locked.

## 15. Error-mapping architecture

A sound architecture decouples internal exceptions from response serializers:

~~~mermaid
flowchart TD
    C[Client request] --> A[Authentication endpoint]
    A --> S[Service and dependency calls]
    S --> E[Internal error classifier]
    E --> P[Public error mapping policy]
    E --> L[(Structured diagnostic log)]
    P --> R[Safe response serializer]
    R --> C
    L --> O[Restricted observability]
    O --> I[Incident and support workflow]
~~~

### 15.1. Error classifier

The classifier maps exceptions/decisions to stable internal categories. Never let individual controllers write ad-hoc messages. A mapping table might include:

| Internal category | Public category | Diagnostic |
| --- | --- | --- |
| Invalid credentials | AUTHENTICATION_FAILED | PASSWORD_MISMATCH |
| Principal missing | AUTHENTICATION_FAILED | PRINCIPAL_NOT_FOUND |
| Account restricted | AUTHENTICATION_FAILED or ACCOUNT_ACTION_REQUIRED depending on auth state | ACCOUNT_DISABLED |
| Invalid/expired MFA | MFA_VERIFICATION_FAILED | MFA_CHALLENGE_INVALID |
| Token invalid/revoked | SESSION_INVALID | TOKEN_REVOKED |
| Policy denied | ACCESS_DENIED or STEP_UP_REQUIRED | RISK_POLICY_DENY |
| Upstream unavailable | TEMPORARY_FAILURE | IDP_UNAVAILABLE |
| Unexpected exception | INTERNAL_ERROR | EXCEPTION_FINGERPRINT |

Public mapping must depend on the endpoint, authentication state, and privacy policy. Do not mechanically map every reason to the same message if the user is already authenticated and needs specific remediation steps.

### 15.2. Response contract

An API error contract may include:

- Semantically accurate HTTP status.
- Stable public code.
- Localized message or message key.
- Opaque correlation/reference ID.
- Optional retry guidance revealing no internal policy.

Never return internal reasons, stack traces, raw exceptions, queries, service hostnames, or tokens. Clients should drive UX off public codes rather than parsing free-form messages.

## 16. Pseudocode: enumeration-resistant login response

Conceptual example for password login. KDF libraries, storage, and rate limits must be implemented with vetted components:

~~~ts
async function login(identifier, password, requestContext) {
  await rateLimiter.check({
    source: requestContext.sourceKey,
    identifierKey: keyedPseudonym(identifier)
  });

  const principal = await principalStore.findByNormalizedIdentifier(identifier);
  const verifier = principal?.passwordVerifier ?? configuredDummyVerifier();

  // Use an equivalent KDF profile whether or not the principal exists.
  const passwordMatches = await passwordVerifier.verify(password, verifier);
  const accountEligible = Boolean(
    principal &&
    principal.status === "ACTIVE" &&
    !principal.loginRestricted
  );

  if (!principal || !passwordMatches || !accountEligible) {
    await securityAudit.record({
      event: "LOGIN_FAILURE",
      reason: classifyInternalLoginFailure(principal, passwordMatches),
      principalRef: principal?.safeReference ?? null,
      sourceRef: requestContext.safeSourceReference
    });

    return publicError({
      status: 401,
      code: "AUTHENTICATION_FAILED",
      message: "Unable to complete sign-in with the provided information."
    });
  }

  return continueWithMfaOrSession(principal, requestContext);
}
~~~

This is pseudocode, not a production API. Key considerations:

- Rate limiting/admission control must guard before KDF work.
- The dummy verifier must match the active algorithm/parameters; multi-algorithm migrations require separate timing evaluation.
- Never log raw identifiers/passwords; `keyedPseudonym` requires a protected secret key.
- Internal audits distinguish causes inside authorized systems; public responses stay generic.
- Account status/risk policies must be rechecked before creating a session.
- Never create a session while MFA/step-up remains incomplete.
- Never return account state or internal reasons in responses.

## 17. Scenario: password reset and account enumeration

A service exposes `POST /password/forgot` accepting an email. The initial version returns:

- Unregistered email: 404 with body "User not found."
- Existing email: 200 with body "Reset link sent."

Attackers can submit email lists and classify accounts by status/body. A safer version:

1. Normalize input and enforce rate limits by source/recipient reference.
2. Generate an opaque operation reference.
3. Look up the principal on the backend.
4. If the principal is eligible, create a reset challenge with purpose, expiry, and one-time consumption, then write to an outbox to deliver to the verified contact.
5. If the principal does not exist, create no challenge yet return the exact same public response.
6. Responses for both cases share the same status, shape, and message: "If a matching account exists, instructions will be sent to the registered channel."
7. A worker sends notifications asynchronously; do not wait on the email provider only when a principal exists.
8. Audit records the internal outcome under access control without storing plaintext reset tokens in logs.
9. Users open the official app/site and complete recovery; stale or consumed tokens are rejected with a generic message.

### Verification points

- Are response body, status, and headers consistent?
- Is there a measurable timing gap between existing and non-existent emails?
- Are emails/SMS messages dispatched only when the principal is eligible?
- Do rate limits curb spam without creating an account-existence oracle?
- Do reset tokens enforce purpose binding, expiry, and one-time consumption?
- Are logs, traces, and queues free of unnecessary tokens and PII?

## 18. Acceptance criteria and testing

| Scenario | Expected result |
| --- | --- |
| Login with non-existent email | Public response matches invalid credentials; internal reason logged separately |
| Login with wrong password | Does not reveal whether email is valid |
| Login with locked/disabled account | Status hidden before verification; safe recovery path available |
| Forgot password for existing/non-existent email | Identical public status, shape, and message |
| Registration with used/unused email | No account enumeration if policy requires hiding |
| Invalid/expired MFA code | Generic message; no factor inventory or challenge state leaked |
| Invalid passkey assertion | No credential IDs or authenticator counts exposed |
| Unlinked SSO subject | Mapping/tenant state hidden from unauthenticated callers |
| Revoked refresh token | Generic public session error; internal reason distinguished |
| Malformed API input | 400 per contract without echoing secrets/PII |
| Rate limit exceeded | 429/Retry-After per contract; internal thresholds/risk scores hidden |
| Identity provider timeout | Temporary failure message; internal diagnostic records dependency failure |
| Unexpected exception | No stack trace, hostname, or query in response |
| Unknown account vs. wrong password | Timing distribution tested; dummy KDF minimizes gap |
| Legacy KDF password verifier | Timing/migration monitored without easy oracle |
| Reset email dispatched | Sent asynchronously after challenge commit; response does not reveal principal |
| Client-supplied correlation ID | Validated or replaced with opaque server ID; grants no lookup access |
| Error response with user input | No raw reflection; HTML escaped to prevent reflected XSS |
| Cached authentication response | `Cache-Control: no-store` enforced for sensitive content |
| Logs/tracing receive Authorization header | Redaction strips tokens/cookies/OTPs/secrets |
| Support correlation ID lookup | Only authorized staff view needed diagnostics; access audited |
| Sufficiently authenticated user | Can receive more specific policy-allowed guidance without leaking to weak sessions |
| Localization switched | No language exposes more account state than others |

### Operational metrics

Monitor public error counts by category, internal reason distributions, login failure rates, reset requests, rate limits, upstream failures, p50/p95/p99 response latencies, timing deltas across test groups, email/SMS delivery rates, secret redaction findings, and support correlation lookups. Never include emails, phone numbers, tokens, or raw user IDs in metric labels.

## 19. Self-check exercise

A system supports password login, passkeys, TOTP, SSO, and password recovery. The security team discovers that the forgot-password endpoint returns 404 for unregistered emails and 200 for registered ones. The login endpoint also returns "Wrong password" when the account exists versus "User not found" when it does not.

Tasks:

1. List signals beyond message text that can be used to enumerate accounts.
2. Design public responses and internal reason codes for login, registration, reset, MFA, and SSO.
3. Choose appropriate HTTP statuses and explain why returning 200 for every error is wrong.
4. Describe how to use a dummy verifier and test for timing side channels.
5. Design outbox/asynchronous email delivery so reset responses do not depend on account existence.
6. Identify data that must never enter logs, traces, support tickets, and error pages.
7. Design a correlation ID that supports investigation without acting as a credential.
8. Write test cases for response parity, rate limits, localization, caching, and secret redaction.

**Grading hints:** A strong solution separates public responses from internal diagnostics, keeps hidden states consistent, balances timing, preserves HTTP semantics, protects PII/secrets, and still provides actionable recovery guidance to users.

---

**Key takeaway:** Generic errors protect users by exposing only necessary information at public boundaries. Across login and recovery, never let messages, statuses, response shapes, timings, or side effects disclose whether an account or authenticator exists. Keep detailed reason codes in controlled structured logs; never record passwords, OTPs, tokens, cookies, or recovery secrets. Use consistent response contracts, accurate HTTP semantics, opaque correlation IDs, rate limiting, and enumeration testing. Uniform messages still must point to safe next steps—privacy does not mean abandoning the user.

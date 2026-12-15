# Re-authentication

## 1. What is re-authentication?

**Re-authentication** is the practice of requiring a user to prove control of a credential again after a login session has already been established. The system performs this step when fresher authentication evidence is needed, such as before changing security information, viewing sensitive data, adding a passkey, modifying recovery methods, or executing a high-impact operation.

During initial login, an application typically creates a session so the user does not have to enter credentials on every request. A session may persist for minutes or hours. During that window, a device might be left unattended, a session cookie could be stolen, or the person using the machine might no longer be the account owner. Re-authentication establishes a fresh checkpoint before continuing sensitive operations.

Example: an employee logged into a corporate portal using a passkey earlier in the morning. In the afternoon, they want to change their payroll deposit account. The application requires re-authentication with a passkey or an organization-approved step-up method before allowing the change.

Re-authentication does not necessarily mean logging out and logging back into the entire application. It can be a fresh challenge within the current session, a fresh authentication at an Identity Provider (IdP), or an additional verification step. What matters is that the server verifies the new evidence, binds it to the exact session and operation, and then enforces the corresponding permission policy.

## 2. How do re-authentication, initial authentication, and step-up differ?

These terms are related but not synonymous:

| Concept | Goal | Example |
| --- | --- | --- |
| **Initial authentication** | Create login evidence to start a session. | Logging in with a passkey. |
| **Re-authentication** | Re-verify the user after some time or before an action. | Requiring a new passkey assertion before changing recovery email. |
| **Step-up authentication** | Elevate the assurance level of authentication/session to meet a higher policy. | A session initially authenticated with a password is required to add a security key. |
| **Authorization** | Decide whether a principal is permitted to perform an action on a specific resource. | Checking whether the user has permission to edit the payroll account. |
| **Session renewal** | Extend or reissue a session/token per system mechanism. | Refreshing an access token. |

Re-authentication can use the same method used at login or a stronger method. If only proving the user still controls the credential is needed, re-authenticating with the same passkey may suffice. If the action demands a higher assurance level, policy requires step-up via a stronger method or authentication context.

**Token refresh does not prove the user just re-authenticated.** Issuing a new access token from a refresh token usually involves no user interaction and does not refresh the original authentication timestamp. Similarly, reopening a page, entering a password only in the UI, or clicking a confirmation button is not evidence of re-authentication unless the server verifies a fresh challenge.

## 3. Why is re-authentication needed?

Sessions provide a convenient experience but create a window during which the application relies on past authentication evidence. Re-authentication narrows that window for high-risk actions.

Primary objectives:

- **Reduce session hijacking risk:** someone who acquires a session cookie does not necessarily hold the credential needed to re-authenticate.
- **Verify principal presence:** require fresh interaction prior to a sensitive action.
- **Elevate assurance:** require phishing-resistant methods or local user verification when policy demands it.
- **Mitigate shared-device exposure:** an open session does not guarantee the person sitting at the device is still the account owner.
- **Produce timely evidence:** support control over critical operations, even though plain re-authentication alone does not prove the user understood or agreed to every transaction detail.
- **Policy compliance:** satisfy requirements regarding maximum authentication age, separation of duties, or privileged access controls.

Re-authentication does not eliminate XSS, malware, or session theft. If an attacker controls a browser holding an active session, they may trigger many actions on the user's behalf. If an attacker also controls the credential or recovery channel, the re-authentication step could be bypassed. Therefore, it must be combined with session security, authorization, phishing protection, monitoring, and revocation.

## 4. When should re-authentication be required?

Policies should be based on the sensitivity and consequences of the action, not merely a generic timer.

| Action | Applicable policy options |
| --- | --- |
| Viewing routine information pages | Use current session within normal lifetime. |
| Viewing sensitive personal or financial information | Require recent authentication or step-up by risk level. |
| Changing password, recovery email, or recovery phone | Re-authentication via independent factor, followed by change notification. |
| Adding or removing a passkey/security key | Strong re-authentication; evaluate removal of the last factor. |
| Creating a new API key or certificate | Step-up, scope limits, and auditing. |
| Modifying admin privileges or user roles | Step-up and potentially independent approval. |
| Transferring funds or confirming high-value transactions | Re-authentication/step-up plus transaction confirmation per policy. |
| Revoking all sessions or changing recovery | Strong authentication, potentially adding out-of-band controls. |

Other triggers may include an aged session, significant device changes, anomalous login indicators, actions from unusual locations/risk contexts, or detection of potential credential/session exposure.

Do not require re-authentication for every minor operation. If users must constantly re-verify, they may seek workarounds, approve prompts mechanically, or fall back to weaker methods. Every trigger needs a specific rationale and assurance requirement.

## 5. Freshness and assurance are two distinct dimensions

A re-authentication policy typically evaluates at least two questions:

1. **Freshness:** how recent is the authentication evidence?
2. **Assurance:** do the authentication method and context meet the required level of confidence?

Someone might have authenticated with a password 30 seconds ago. That evidence is fresh, yet may be insufficient for an action requiring phishing resistance. Conversely, a strong passkey used the day before may carry good assurance but is no longer fresh enough for a privileged operation.

| Scenario | Freshness | Assurance | Possible outcome |
| --- | --- | --- | --- |
| Password just entered | High | Depends on password and policy; more phishable than passkeys. | Sufficient for some actions, not necessarily for privileged ones. |
| Passkey with user verification just completed | High | Can be high and phishing-resistant per WebAuthn. | Suitable for many sensitive actions if accepted by policy. |
| Session refreshed via refresh token | Does not refresh user authentication | Does not increase assurance | Does not satisfy re-authentication via refresh alone. |
| Passkey used long ago | Low relative to time limit | Method may still be strong | May require a new assertion. |
| OTP just entered | High | Depends on OTP type and phishing/relay risk | May be insufficient for actions needing phishing resistance. |

Policies should represent maximum authentication age and required assurance separately. Do not use a single `last_activity_at` field to represent both.

## 6. Designing a freshness policy

A common approach is setting a **maximum authentication age**: the maximum elapsed time since the last genuine authentication for which an action may proceed.

Illustrative example:

~~~text
Reading profile information:
  max_auth_age = 8 hours

Changing recovery method:
  max_auth_age = 5 minutes
  required_assurance = phishing-resistant

Modifying admin permissions:
  max_auth_age = 2 minutes
  required_assurance = hardware-backed or policy equivalent
~~~

These numbers are examples, not mandatory thresholds. Organizations must choose according to risk, sensitivity, device type, and applicable standards.

The server should store at least:

- `auth_time`: timestamp when user authentication actually occurred and was verified.
- `last_reauth_at`: timestamp when the server accepted a re-authentication for the session.
- `auth_method` or `amr`: method used if trustworthy data is available.
- `acr`/assurance level: context or assurance level confirmed by the issuer, if available.
- `session_created_at` and `last_activity_at`: session creation and most recent activity timestamps.
- `credential_id` or authentication event ID if factor traceability is needed.

Timestamps must be verified by the server or derived from verified tokens/assertions. Never trust `auth_time`, `last_reauth_at`, or assurance levels submitted by the browser in a request body.

## 7. Re-authentication via OpenID Connect

For applications using OpenID Connect (OIDC), a Relying Party (RP) can ask an OpenID Provider (OP) to re-authenticate the user rather than simply reusing an existing SSO session.

### 7.1. The `max_age` parameter

OIDC defines the `max_age` parameter in the Authentication Request. Its value is the maximum number of seconds since the user's last active authentication. If the elapsed time exceeds `max_age`, the OP must actively re-authenticate the user. When the RP requests `max_age`, the ID Token must include the `auth_time` claim so the RP can evaluate the authentication timestamp.

Example requesting authentication no older than 5 minutes:

~~~http
GET /authorize?
  response_type=code&
  client_id=payroll-portal&
  redirect_uri=https%3A%2F%2Fpayroll.example.test%2Fcallback&
  scope=openid%20profile&
  max_age=300&
  state=random-state&
  nonce=random-nonce&
  code_challenge=BASE64URL_CHALLENGE&
  code_challenge_method=S256
~~~

`max_age=0` is equivalent to requesting immediate authentication per OIDC rules. The RP must still verify the ID Token and check `auth_time`; do not merely trust that the browser was routed through a login page.

### 7.2. The `prompt=login` parameter

`prompt=login` instructs the OP to display the login flow and actively authenticate the user, even if the OP holds an active SSO session. This signals a request for fresh authentication interaction.

However, displaying a prompt does not inherently prove the user used a sufficiently strong method. The RP must check the authentication outcome, `auth_time`, and assurance context if the action has specific requirements. If the OP only asks to re-enter a phishable password, the result may be fresh yet fail a phishing-resistant policy.

### 7.3. Verifying `auth_time`, `acr`, and `amr`

After the callback, the RP must verify the ID Token per OIDC: signature, issuer, audience, expiration, nonce, and related checks. When using `max_age`, the RP reads the verified `auth_time` and compares it against server clock:

~~~text
now = server_time()
auth_age = now - verified_id_token.auth_time

accept only if:
  auth_age >= -allowed_clock_skew
  auth_age <= required_max_age + allowed_clock_skew
~~~

`acr` (Authentication Context Class Reference) can indicate the authentication context/level asserted by the OP. The RP can request a value via `acr_values`, but must verify whether the actually returned `acr` falls within acceptable levels.

`amr` (Authentication Methods References) can describe methods used, such as password, OTP, or others depending on the system. Values and interpretation must follow the agreed profile/issuer; do not infer an assurance level solely from an unverified `amr` string.

Not all OPs support the same `acr` or `amr` levels. If the OP cannot satisfy the required level, the RP should deny the sensitive action or offer a policy-approved option, rather than silently lowering requirements.

### 7.4. OIDC re-authentication flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant RP as Application / RP
    participant OP as OpenID Provider
    U->>RP: Select sensitive operation
    RP->>RP: Check current auth_time and assurance
    RP-->>U: Redirect to OP with max_age / prompt=login
    U->>OP: Re-authenticate per OP policy
    OP-->>RP: Authorization response / code
    RP->>OP: Exchange code with PKCE
    OP-->>RP: Token response + ID Token
    RP->>RP: Verify ID Token, auth_time, and acr/amr
    RP->>RP: Bind result to session and pending action
    RP-->>U: Continue or deny operation
~~~

The RP must maintain `state` and bind the callback to the initiated session/flow. Use PKCE for Authorization Code Flow and `nonce` when applying OIDC authentication. Never accept a callback simply because `code` or `state` is valid while skipping token verification.

## 8. Re-authentication in SAML 2.0

In SAML 2.0, a Service Provider (SP) can send an `AuthnRequest` with `ForceAuthn="true"` to instruct the Identity Provider to perform direct authentication rather than relying on an existing login session.

The SP can also request an authentication context via `RequestedAuthnContext` and `AuthnContextClassRef`, subject to agreement between SP and IdP. Upon receiving the `Response`, the SP must verify signature, issuer, audience, destination, timestamps, `InResponseTo`, and validity conditions. If policy relies on freshness, the SP must check `AuthnInstant` in `AuthnStatement`; if relying on assurance level, it must check the actual `AuthnContext` returned.

`ForceAuthn` instructs the IdP to re-authenticate per protocol, but does not guarantee the method used was a passkey, MFA, or phishing-resistant. The SP and IdP must agree on `AuthnContext` semantics and verification procedures.

## 9. Direct re-authentication with passkey/WebAuthn

An application can request a fresh WebAuthn assertion within the current session. The browser calls `navigator.credentials.get()` with a new challenge; the authenticator uses a registered credential to generate an assertion.

For operations requiring local user verification, the server can set `userVerification: "required"` in request options. When verifying the response, the server must check:

- New challenge matches the pending flow and session.
- Origin and RP ID hash are correct.
- Credential ID belongs to the right account and remains Active.
- Assertion signature is valid against the registered public key.
- UP/UV flags meet policy.
- Challenge is unexpired, unused, and consumed exactly once.

UV (User Verification) indicates the authenticator performed its local user verification mechanism, such as PIN or biometrics. The RP does not receive raw biometric data and must not extrapolate UV into identity proofing or proof of intent toward transaction contents.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Authenticator
    participant S as Server
    U->>S: Request sensitive operation
    S->>S: Create challenge bound to session and action
    S-->>B: PublicKeyCredentialRequestOptions (UV required)
    B->>A: navigator.credentials.get()
    A->>A: Verify user and sign assertion
    A-->>B: Assertion
    B->>S: Assertion + challenge context
    S->>S: Verify challenge, origin, RP ID, signature, UP/UV
    S->>S: Record new re-authentication
    S-->>U: Allow to continue per policy
~~~

A fresh assertion proves the credential was used in that flow. It does not inherently bind the user to business content they have not seen. For transactions requiring confirmation of recipient/amount, the UI must clearly present the details and the server must bind the decision to the exact transaction record; if transaction-signing proof is required, an appropriate transaction confirmation design must be used rather than just swapping WebAuthn challenges arbitrarily.

## 10. Secure re-authentication flow in applications

A general flow:

~~~mermaid
flowchart TD
    A["User requests action"] --> B["Server loads session and policy"]
    B --> C{"Auth time fresh and assurance sufficient?"}
    C -->|Yes| H["Check authorization on resource"]
    C -->|No| D["Create re-auth flow bound to session + action"]
    D --> E["Request appropriate credential"]
    E --> F{"New evidence valid?"}
    F -->|No| G["Deny / rate-limit / approved fallback"]
    F -->|Yes| I["Update auth context and rotate session ID"]
    I --> J["Re-check policy and authorization"]
    J --> H
    H --> K["Execute action"]
~~~

Implementation sequence:

1. Receive request for sensitive action and identify resource/action.
2. Load session from trusted store; check account, tenant, session status, and current permissions.
3. Evaluate freshness and assurance against the action's policy.
4. If insufficient, create a re-authentication transaction with a random ID, short TTL, and bindings to session, principal, tenant, and action.
5. Require an appropriate method; do not let the client select a weaker assurance level.
6. Verify evidence on the server and verify the challenge is unused.
7. Update auth context, re-auth timestamp, and verified assurance.
8. Rotate session ID or issue a dedicated step-up context; invalidate the old ID per session design.
9. Re-check authorization on the resource and current state.
10. Execute the action and record an audit event.

Do not execute the action simply because a re-authentication endpoint returned success. The business endpoint must still verify session/step-up context, permissions, tenant, transaction state, and required conditions.

## 11. Binding re-authentication to the session

The server should store auth context server-side or inside verified tokens, depending on architecture. An illustrative session record:

~~~json
{
  "sessionId": "opaque-random-session-id",
  "principalId": "user-42",
  "tenantId": "tenant-a",
  "authTime": "2026-11-22T10:00:00Z",
  "lastReauthAt": "2026-11-22T11:45:00Z",
  "assurance": "phishing-resistant",
  "amr": ["webauthn"],
  "credentialRef": "credential-record-9",
  "stepUpUntil": "2026-11-22T11:50:00Z",
  "sessionVersion": 12
}
~~~

This is an illustrative application structure, not a standard schema. Distinguish:

- `authTime`: timestamp of actual authentication verified by the issuer or application.
- `lastReauthAt`: timestamp when the server accepted a re-authentication.
- `stepUpUntil`: timestamp when temporary privilege elevation expires.
- `sessionVersion`: supports revoking or invalidating old sessions.

Never update `authTime` merely because the user has activity, refreshes a token, loads a page, or extends a cookie. Update only when new authentication evidence has been verified.

### 11.1. Rotating session ID after re-authentication

Upon successful re-authentication or privilege level change, consider generating a new session ID and invalidating the old one. This helps reduce session fixation risk and prevents an attacker from continuing to use a session ID created before assurance changed.

If the system uses a separate step-up context, bind it to the current session, principal, action or resource, expiration, and single-use when appropriate. Do not store a long-lived `isReauthenticated=true` flag and reuse it across all future actions.

### 11.2. Step-up scope and duration

One re-authentication may suffice only for a single action or a short window. For example, re-authenticating to change email should not automatically allow creating an admin API key for 30 minutes if the policies for the two actions differ.

Step-up context can be designed to:

- Bind to a specific action or group of actions.
- Limit validity duration.
- Restrict tenant and resource.
- Record verified assurance/factor.
- Consume once for special operations.
- Revoke when the session or account is revoked.

## 12. Re-authentication and transaction confirmation

Re-authentication verifies the user just proved control of a credential. **Transaction confirmation** confirms the user approves specific business contents. The two must be distinguished.

For example, a user re-authenticates with a passkey before transferring money. If the amount or recipient changes after authentication, the server must not use the old re-auth result to permit the new transaction.

A secure design needs to:

1. Create a server-side transaction record with recipient, amount, currency, and status.
2. Clearly display transaction details to the user before confirmation.
3. Bind challenge/approval to transaction ID and transaction content version.
4. Verify content did not change between display, authentication, and execution.
5. Use a confirmation mechanism commensurate with risk; if transaction signing is needed, design must support content verification under an evaluated trust model.
6. Prevent replay and handle idempotency to avoid duplicate transactions.

Simply asking to re-enter a password and then executing a transaction does not solve whether the user saw or approved the exact contents.

## 13. Risk-based re-authentication

Not every session requires the exact same policy. A risk engine can consider multiple signals:

- Time elapsed since genuine authentication.
- Credential type and verified assurance level.
- Whether the device is managed or registered.
- Location and network as risk signals, without treating IP as proof of identity.
- Anomalous behavior, operation velocity, or usage pattern changes.
- Recent changes to password, recovery method, factor, or account state.
- Resource and consequences of the requested action.

Sample decisions:

| Situation | Action |
| --- | --- |
| Fresh session, UV passkey, low-risk operation | Proceed if authorization permits. |
| Stale session, sensitive operation | Require fresh re-authentication. |
| Fresh session but password-only, action needs phishing resistance | Require step-up with appropriate method. |
| New device and recovery change | Strong step-up, notification, and possible review. |
| Signs of session hijacking | Pause operation, revoke session, or route to incident response. |
| Lacking appropriate factor | Deny action or route to approved recovery/proofing flow. |

Do not automatically lower assurance simply because the user lacks an appropriate device. For high-risk actions, temporary denial can be safer than a weak fallback.

## 14. User experience and backup methods

Re-authentication should be understandable and timely:

- Clearly explain why re-authentication is required, e.g., "Re-verify before changing recovery information".
- Keep the user within the right flow and website; never ask for credentials on an untrusted origin.
- Prefer passkeys or security keys when policy requires phishing resistance.
- Allow canceling the operation without unintentionally losing the normal session.
- Inform the user if authentication did not meet requirements, without leaking details that help attackers probe policy.
- Limit attempts and apply appropriate cooldowns against brute force.
- Provide backup methods with commensurate assurance; do not default SMS or security questions as equivalents.

If a user loses a strong factor, fallback should go through controlled recovery/identity proofing. Support agents must not have permission to bypass step-up based solely on easily discoverable info or an unverified phone call.

Do not log passwords, OTPs, assertions, private keys, or session tokens for debugging. Logs should only record flow IDs, outcomes, factor types, policy IDs, and information required for audit.

## 15. Threats and mitigations

| Threat | Impact | Mitigation |
| --- | --- | --- |
| Session theft | Attacker uses stale session to perform operation. | Re-authentication for sensitive actions, session protection, and revocation. |
| Session fixation | Attacker retains old session ID after privilege elevation. | Rotate session ID after authentication/step-up and invalidate old ID. |
| Re-authentication phishing | User re-enters password/OTP on spoofed site. | Prefer passkey/WebAuthn or phishing-resistant factors. |
| Challenge/assertion replay | Old evidence is resubmitted. | Random, short-lived, flow/session-bound, single-use challenges. |
| Callback substitution | Auth result bound to another session or action. | State, nonce, PKCE, session binding, and transaction ID. |
| Fallback downgrade | Attacker forces user to weaker method. | Server-side policy, assurance allowlist, and fallback auditing. |
| CSRF on sensitive endpoints | Another site triggers re-auth or action. | CSRF protection, SameSite, Origin checks, and POST for state changes. |
| XSS | Malicious script drives active session. | CSP, output encoding, dependency hygiene, HttpOnly, and per-action step-up. |
| Stale assurance | Old strong-auth flag reused indefinitely. | Freshness policy and scoped/expiring step-up context. |
| Recovery bypass | Attacker uses weak recovery channel to skip re-auth. | Proofing, approval, notification, and exception controls. |

### 15.1. Do not turn re-authentication into an oracle

Overly detailed error messages can reveal which factors an account holds, whether a session is still valid, or whether a user has registered a passkey. Client responses should tell the user enough to take the next step without exposing unnecessary internal details.

### 15.2. Preventing replay and race conditions

Challenges must be consumed atomically. If two concurrent requests submit the same assertion, only one may complete the flow. When re-auth succeeds, the pending action must also be handled idempotently so retries do not duplicate business side effects.

## 16. Server-side pseudocode example

Conceptual snippet illustrating freshness and assurance checks before an operation:

~~~ts
async function authorizeSensitiveAction(sessionId, action, resource) {
  const session = await sessionStore.load(sessionId);
  if (!session || session.status !== "active") {
    throw new UnauthorizedError();
  }

  const policy = await policyEngine.getPolicy(action, resource);
  const now = Date.now();
  const authAgeMs = now - session.authTime;

  const freshEnough =
    authAgeMs >= -policy.clockSkewMs &&
    authAgeMs <= policy.maxAuthAgeMs + policy.clockSkewMs;

  const assuranceEnough =
    policy.acceptedAssurance.includes(session.assurance);

  if (!freshEnough || !assuranceEnough) {
    return createBoundReauthChallenge({
      principalId: session.principalId,
      tenantId: session.tenantId,
      sessionId: session.id,
      action,
      resourceId: resource.id,
      expiresInSeconds: 180
    });
  }

  return executeWithAuthorization(session, action, resource);
}
~~~

Once the challenge completes, the server must verify the evidence per protocol, ensure the challenge is unused, update the auth context, and rotate the session ID. The pseudocode above does not replace signature verification, OIDC/SAML token validation, WebAuthn assertion verification, or actual authorization.

## 17. Example: changing recovery email

A user logged into the application with a password earlier in the day. In the afternoon, they want to change their recovery email.

**Policy:**

- Changing recovery email requires authentication within 5 minutes.
- Method must achieve policy-accepted assurance.
- After the change, the system notifies both old and new emails through verified workflows.

**Flow:**

1. Server checks the session and finds `auth_time` is older than 5 minutes.
2. Server creates a re-auth transaction bound to principal, session, and action `change-recovery-email`.
3. Application requests a fresh passkey assertion with user verification per policy.
4. Server verifies challenge, origin, RP ID, signature, UP/UV, and credential status.
5. Server records `last_reauth_at`, rotates session ID, and creates a step-up context usable only for changing email.
6. Server re-checks permissions and verifies the new email per workflow.
7. Upon successful email change, an audit event and security notification are emitted.

If the user lacks a passkey, the system routes to an approved recovery flow or temporarily denies. Do not automatically downgrade to security questions just to complete the operation.

## 18. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating token refresh as re-authentication | Authentication timestamp is not refreshed. | Update auth time only after verifying new user evidence. |
| Relying on `last_activity_at` | Ordinary activity mistaken for recent authentication. | Store auth time and activity time separately. |
| Sending `prompt=login` without checking result | May accept token failing freshness/assurance. | Verify ID Token, `auth_time`, `acr`/`amr` per policy. |
| Assuming `acr_values` was honored just because requested | OP may return a different context or not support it. | Check actual `acr` and reject if unmet. |
| Re-auth with weak password for all operations | Remains vulnerable to phishing or credential stuffing. | Choose factor by risk; prefer phishing-resistant methods. |
| Indefinite `reauthenticated=true` flag | Stale assurance reused without limit. | Bind step-up context to expiry, action/resource, and session. |
| Not rotating session ID | Session fixation or old session stays usable post-step-up. | Rotate ID and invalidate prior ID. |
| Hiding buttons only in frontend | API can still be invoked directly. | Check freshness, assurance, and authorization server-side. |
| Weaker fallback without policy | Attacker forces downgrade. | Define assurance allowlists and separate recovery flow. |
| Treating re-auth as transaction content confirmation | User may authenticate without approving actual contents. | Bind confirmation to transaction details/version. |
| Unlimited challenges and attempts | Brute force, replay, or endpoint abuse. | Short-lived, one-time challenges, rate limits, and audits. |
| Missing concurrency handling | Same challenge usable multiple times. | Consume challenge atomically and enforce action idempotency. |

## 19. Re-authentication design checklist

Before shipping re-authentication to production, verify:

1. Which actions require re-authentication and what are the consequences if an attacker succeeds?
2. Does policy separate freshness from assurance?
3. Are `auth_time`, `last_reauth_at`, session activity, and token issue time stored separately?
4. Do authentication timestamps come from verified evidence/tokens rather than client claims?
5. Does OIDC use `max_age`/`prompt=login` appropriately and verify actual `auth_time`, `acr`/`amr`?
6. Does SAML use `ForceAuthn`/`RequestedAuthnContext` when appropriate and verify returned `AuthnInstant`/`AuthnContext`?
7. Does WebAuthn enforce fresh challenges, session binding, origin/RP ID validation, signature verification, and UV per policy?
8. Are challenges short-lived, single-use, and atomically consumed?
9. Is the re-auth result bound to the exact principal, tenant, session, action, and resource?
10. Is the session ID rotated after re-authentication or privilege elevation?
11. Does the step-up context have explicit scope and expiry, avoiding indefinite reuse?
12. Do business APIs re-check authorization and resource state on the server?
13. Do sensitive transactions have separate content confirmation rather than confusing re-auth with transaction approval?
14. Do fallback/recovery paths have appropriate assurance, anti-downgrade controls, and auditing?
15. Are rate limiting, CSRF protection, replay prevention, safe logging, and security notifications in place?
16. Have stale sessions, token refreshes, clock skew, tokens missing `auth_time`, unmet `acr`, mismatched callbacks, replays, and race conditions been tested?

**Conclusion:** Re-authentication produces fresh authentication evidence before continuing a sensitive action; step-up elevates assurance when policy demands a stronger method. Systems must evaluate freshness and assurance independently, verify results on the server, bind challenges to session/action, and limit result lifetimes. OIDC `max_age`/`prompt=login`, SAML `ForceAuthn`, and fresh WebAuthn assertions are mechanisms that support this flow when verified properly. Re-authentication must still be paired with authorization, session/token management, transaction confirmation, and secure recovery.

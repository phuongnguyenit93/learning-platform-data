# Successful login

## 1. What is a successful login?

A **successful login** is the outcome of a workflow in which the system has verified a user's authentication proof, identified the correct principal, enforced required state and policy checks, and established or continued a clearly scoped session.

Merely displaying “Login successful” on a screen is insufficient to prove the system completed the workflow properly. On the server side, success must mean the credential or authentication response has been verified, the account is permitted to sign in, the result is bound to the right client/session, and session state was created securely.

For example: a user signs into an enterprise portal using a passkey. The server verifies the challenge, origin, RP ID, signature, and credential status; checks that the account is active; generates a fresh session ID; stores the auth context; issues a secure session cookie; and redirects the user to a validated destination page. Only after these steps may the application treat the login as successful.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, successful login bridges credentials, MFA/passkeys, identity, sessions, tokens, and authorization. Authentication outcomes must be managed as security events that are traceable, expirable, and revocable.

## 2. Distinguishing successful authentication from permitted access

Authentication and authorization answer two different questions:

| Stage | Question | Example |
| --- | --- | --- |
| **Authentication** | Has the presenter of the credential proven control over the registered method? | Valid passkey assertion for the account. |
| **Account/policy checks** | Are the account and context permitted to establish a session? | Account not locked, tenant still active. |
| **Session establishment** | Has the server created secure session state? | Fresh session ID, Secure/HttpOnly cookie. |
| **Authorization** | Is the principal permitted to perform the action on a specific resource? | Permitted to view reports for the current tenant. |

A user can sign in successfully yet lack permission to access a particular feature. For instance, an employee authenticates properly but lacks the role or scope to manage users. Conversely, hiding an admin button in the UI does not mean the API enforces authorization.

**Never grant administrative privileges solely because login succeeded.** The system must evaluate roles, scopes, tenants, resource ownership, and policies on every protected operation.

## 3. Conditions for concluding a login succeeded

A sign-in workflow typically needs to verify:

1. **Valid authentication proof:** matching password hash, valid OTP, valid passkey assertion, trusted certificate, or verified IdP authentication response.
2. **Proper flow binding:** challenge, nonce, state, PKCE, or request correlation bound to the pending sign-in flow.
3. **Correct principal:** credential linked to the right account, issuer, subject, and tenant.
4. **Valid credential:** not revoked, expired, suspended, or superseded.
5. **Eligible account:** not disabled, suspended, or requiring additional remediation steps.
6. **Policy satisfied:** required assurance level, MFA, device, risk, and recency requirements met.
7. **Session securely created:** fresh session ID, server-side state persisted, and cookie/token issued via the proper mechanism.
8. **Outcome recorded:** audit event free of secrets, tokens, or raw authentication material.

Not every application runs the exact same checks, yet the success decision must be made on the server based on verified proof. The client cannot set an `authenticated=true` flag in a request to establish a session.

## 4. General successful login flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Browser / Client
    participant A as Authentication service
    participant P as Policy / Account service
    participant S as Session store
    U->>C: Submit credential or complete challenge
    C->>A: Authentication response
    A->>A: Verify credential, challenge, and flow
    A->>P: Check principal, account, and policy
    P-->>A: Allow session creation
    A->>S: Create fresh session ID + auth context
    S-->>A: Session persisted
    A-->>C: Set-Cookie or token response
    C-->>U: Navigate to valid destination page
~~~

Actual flows vary across password login, WebAuthn, OIDC, SAML, or native clients. Nevertheless, the universal rule is to issue sessions/tokens only after verifying proof and mandatory conditions.

If the session store fails to write or the policy service cannot return a required decision, the system should not display success and let the client proceed in an inconsistent state. For sensitive systems, fail closed and let the user retry once services recover.

## 5. Verifying credentials before creating a session

### 5.1. Password

For passwords, the server looks up the account using the policy-normalized identifier, retrieves the password verifier, and compares via an appropriate password hashing scheme such as Argon2id, scrypt, or a maintained bcrypt configuration. Never store plaintext passwords and never compare using custom-written hash logic.

When the password is correct, the server must still verify:

- Whether the account is active.
- Whether MFA or step-up is required.
- Whether a password change is required due to policy or an incident.
- Whether there are signs of credential stuffing, brute force, or anomalous sign-in.
- Whether the login flow originated from a valid browser/session.

A correct password only proves one knowledge factor. If policy requires MFA, the login cannot be considered successful until the additional factor is also verified.

### 5.2. OTP/MFA

For TOTP, the server validates the code against the registered secret and allowed time window. For push approvals or security keys, the server verifies the response per the corresponding protocol.

OTP codes need replay protection: once a code is accepted, it should not be accepted again within the same window per policy. Push challenges must be bound to the exact login attempt to prevent mistaken prompt approvals or fatigue attacks.

MFA succeeds only when all mandatory factors are verified. Record the exact method used and assurance level; do not lump all OTPs, pushes, passkeys, and security keys into one identical assurance level.

### 5.3. Passkey/WebAuthn

For passkeys, the server must verify the challenge, origin, RP ID hash, credential ID, assertion signature, and user presence/user verification flags per policy. The credential must belong to the right account and remain Active.

Do not treat the browser returning a WebAuthn object as proof of success. The server must verify the signed data against the registered public key and ensure the challenge is unused, unexpired, and bound to the right flow.

### 5.4. Federation

For OIDC or SAML, the application must not blindly trust that the browser was redirected back to the callback. The RP/SP must verify signature, issuer, audience, expiry, nonce/state or request correlation, and protocol conditions before creating a local session.

An OIDC ID Token is authentication proof intended for the client per OIDC; access tokens are for resource servers. Never use an ID Token in place of an access token to call APIs.

## 6. Resolving the principal and identity linking

Once credentials are verified, the system must map the outcome to a stable internal principal. In federation, the safe identifier is generally the `issuer` and `subject` pair, not merely email or display name.

Checkpoints:

- Credential belongs to the right account record.
- Issuer is a configured trusted identity source.
- Subject is linked to the correct internal account and tenant.
- Do not automatically merge two accounts solely because emails match without a secure account-linking workflow.
- Account is not deleted, locked, or flagged for remediation.
- Profile info is updated per data-source policy; never treat profile claims as access permissions.

Example: the same email address can appear across two IdPs or two tenants. If the system uses only email to resolve the principal, users may be linked to the wrong account. The `issuer/subject` pair and clear linking rules prevent identity confusion.

## 7. Creating a fresh session after login

Upon successful verification, web applications typically create a new server-side session and issue a session cookie to the browser.

Essential requirements:

- Generate the session ID randomly using a CSPRNG with sufficient entropy, never derived from user ID or timestamp.
- **Rotate the session ID after authentication** to mitigate session fixation.
- Invalidate the pre-login session ID if the flow requires replacement.
- Store sessions in a server-side store or use a properly designed token mechanism.
- Attach principal, tenant, authentication time, assurance, and factors used to the auth context.
- Set idle and absolute timeouts commensurate with risk.
- Support session revocation on logout, credential changes, or detected takeover.

Example session cookie:

~~~http
Set-Cookie: __Host-SessionID=opaque-random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`Secure` instructs the browser to send the cookie only over secure channels; `HttpOnly` prevents ordinary JavaScript from reading it; `SameSite` restricts certain cross-site requests. Cookies need appropriate host-only scoping; the `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute in supporting browsers.

Never place session IDs in URLs, query strings, logs, or analytics. The cookie is merely a carrier for the session identifier; the server must still validate session state on every protected request.

## 8. Auth context: recording how the user signed in

A successful login needs to know more than just who the principal is. The system also needs to know when authentication occurred and by what method in order to enforce freshness and assurance policies.

Example session context:

~~~json
{
  "principalId": "user-42",
  "tenantId": "tenant-a",
  "authTime": "2026-11-22T10:00:00Z",
  "amr": ["webauthn"],
  "assurance": "phishing-resistant",
  "credentialRef": "credential-9",
  "sessionCreatedAt": "2026-11-22T10:00:02Z",
  "sessionVersion": 4
}
~~~

This is an illustrative application schema, not a standard format. Store only attributes from trusted sources needed for policy:

- `authTime`: timestamp when authentication was genuinely verified.
- `amr`: authentication methods used per profile/issuer.
- `acr` or assurance: authentication level/context attested by the issuer or system.
- `credentialRef`: reference to the credential used for investigation/revocation.
- `sessionVersion`: supports invalidating older sessions.

Do not update `authTime` simply on token refresh, page load, cookie renewal, or ordinary user activity. Those events do not prove the user just re-authenticated.

## 9. Returning the success result to the client

Responses must match the client type:

### 9.1. Browser session

For web apps using session cookies, the server sets `Set-Cookie` and redirects to a validated destination page. Never send the session ID in the response body or URL.

~~~http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-SessionID=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Pragma: no-cache
~~~

`Location` must come from an internal route or an allowlisted redirect URI. Never reflect an arbitrary `returnUrl` parameter from the request, as it can introduce an open redirect.

### 9.2. OAuth/OIDC client

In the Authorization Code Flow, login at the OP typically returns an authorization code to the registered redirect URI. The client exchanges the code for tokens at the token endpoint, verifies the ID Token per OIDC, and establishes a local session if it is a confidential web client.

Never return access tokens or refresh tokens in URL fragments/queries of ordinary web pages. For public clients, use Authorization Code + PKCE; protect tokens per platform and never embed client secrets in native/browser apps.

### 9.3. API or native client

APIs may return tokens per the agreed protocol. Native clients must store tokens in platform secure storage, bound lifetimes, and protect refresh tokens. Never write tokens to console logs, crash reports, clipboards, or HTTP logs.

## 10. Post-login navigation

Upon success, applications commonly direct users to their previously requested page or a default page. Redirects must be controlled:

- Accept only internal paths or registered URIs.
- Normalize and validate host, scheme, and path against an allowlist.
- Disallow unexpected schemes or unlisted hosts.
- Bind the return target to the login transaction/state to prevent tampering between steps.
- Never use redirect data to determine principal or permissions.

If a user opens a page requiring login, the application can store the target path inside the login transaction session. After authentication succeeds, the server re-validates the route and authorization before redirecting. Users must not automatically gain permissions just because they requested a URL.

## 11. Error responses and preventing account enumeration

Login messages should give users enough guidance to recover without disclosing account states to attackers.

For instance, when a username does not exist or a password is wrong, use a generic response like “Invalid login credentials.” Avoid distinguishing “email does not exist”, “wrong password”, or “account has MFA” if those differences allow enumeration.

However, once identity is verified over a trusted channel, the application can display more specific guidance, such as requiring a password change or contacting an administrator. Distinguish pre-authentication and post-authentication responses.

Failures such as invalid credential, account disabled, factor revoked, expired challenge, or policy denial should be logged internally with appropriate reason codes, without exposing sensitive details to the client.

## 12. Controls after successful authentication

A successful login does not mean skipping monitoring. Immediately after creating a session, the system can:

- Send a new-login notification if required by policy.
- Record device and location as risk signals, without treating IP as proof of identity.
- Check for anomalous logins or credential stuffing behavior.
- Require a password change if there is evidence the password was breached.
- Apply temporary restrictions or step-up before sensitive actions.
- Update `lastLoginAt` or login history per policy.
- Assign session assurance matching the actual factors used.

Do not automatically trust a device merely because it just completed a successful login. Device trust requires separate enrollment and evaluation.

## 13. Audit events for successful login

Audit events should answer: who signed in, when, via which method, into which tenant/client, and under which policy decision.

Conceptual event example:

~~~json
{
  "event": "authentication.succeeded",
  "eventId": "evt-7f2a",
  "principalId": "user-42",
  "tenantId": "tenant-a",
  "clientId": "employee-portal",
  "authMethod": "webauthn",
  "assurance": "phishing-resistant",
  "credentialRef": "credential-9",
  "occurredAt": "2026-11-22T10:00:00Z",
  "sessionRef": "session-record-12",
  "policyId": "employee-login-v4"
}
~~~

Never log passwords, OTPs, private keys, raw assertions, session cookies, access tokens, or refresh tokens. IP addresses, user agents, and device details must also be limited by purpose, access control, and retention policy.

Separate audit events from application debug logs. Audit logs require integrity controls, access controls, retention periods, and queryability during incident investigations.

## 14. Post-login threats and defenses

| Threat | Impact | Control |
| --- | --- | --- |
| Session fixation | Attacker continues using a session ID known before login. | Rotate session ID after authentication and invalidate old ID. |
| Session theft | Attacker uses stolen cookie/token. | TLS, Secure/HttpOnly, device protection, session expiry/revocation, and anomaly detection. |
| Login CSRF | Victim is logged into the attacker's account. | State/CSRF protection, login transaction binding, and flow validation. |
| Open redirect | User is redirected to a phishing site after login. | Redirect allowlist and scheme/host/path validation. |
| Account enumeration | Attacker determines whether an account exists. | Generic messages, rate limits, and reasonable timing behavior. |
| Token leakage | Tokens exposed via URLs, logs, or weak storage. | Keep tokens out of URLs/logs; secure storage and proper TTL. |
| Stale authentication context | Old session treated as fresh or stronger than reality. | Store auth time/assurance separately; re-authentication and step-up. |
| Account linking confusion | Identity from another issuer linked to wrong account. | Use `issuer + subject` and verified linking flows. |
| Race condition | Two flows concurrently create or overwrite sessions inconsistently. | Transactions, versioning, idempotency, and clear session state. |

## 15. Login transactions and preventing flow confusion

A login transaction should have a random identifier, short lifetime, and explicit state. It links the browser/session that started login with the final callback or credential response.

Conceptual fields:

- Transaction ID.
- Browser/session binding.
- Principal or account hint if already known.
- Client ID, redirect target, and tenant.
- State, nonce, PKCE verifier/challenge when required by the protocol.
- WebAuthn challenge or MFA flow ID.
- Creation time, expiry, and consumed status.

Each callback may complete its corresponding transaction only once. If a transaction is expired or already consumed, reject it and require starting a new flow. Never allow a response from flow A to create a session for browser/session B.

In OIDC, `state` protects authorization response correlation; `nonce` binds the ID Token to the authentication request; PKCE binds the authorization code to the client holding the code verifier. They address different goals and must not be dropped simply because another value is present.

## 16. Pseudocode example for session creation

The following snippet illustrates server-side steps after credentials are verified:

~~~ts
async function completeLogin(input) {
  const transaction = await loginTransactions.consumeOnce(input.transactionId);
  if (!transaction || transaction.expiresAt < new Date()) {
    throw new AuthenticationError();
  }

  const verified = await verifyAuthenticationEvidence(input.evidence, transaction);
  if (!verified.ok) throw new AuthenticationError();

  const principal = await resolvePrincipal(verified.issuer, verified.subject);
  if (!principal || principal.status !== "active") {
    throw new AuthenticationError();
  }

  const decision = await policyEngine.evaluateLogin({
    principal,
    tenantId: transaction.tenantId,
    clientId: transaction.clientId,
    assurance: verified.assurance,
    authMethod: verified.authMethod
  });
  if (!decision.allow) throw new AuthenticationError();

  const sessionId = generateCryptographicallyRandomSessionId();
  await sessionStore.create({
    sessionId,
    principalId: principal.id,
    tenantId: transaction.tenantId,
    authTime: verified.authTime,
    authMethod: verified.authMethod,
    assurance: verified.assurance,
    credentialRef: verified.credentialRef
  });

  await audit.write({
    event: "authentication.succeeded",
    principalId: principal.id,
    clientId: transaction.clientId,
    authMethod: verified.authMethod
  });

  return {
    sessionId,
    redirectTo: validateAllowedReturnTarget(transaction.returnTarget)
  };
}
~~~

This is pseudocode, not a drop-in implementation. `consumeOnce` must be atomic; `verifyAuthenticationEvidence` must use the proper verifier for password, WebAuthn, MFA, OIDC, or SAML; `sessionId` must be generated by a CSPRNG; cookies must be issued over HTTPS with proper attributes. Never write session IDs or raw evidence into audits.

## 17. Example: employee login with passkey

An employee accesses the internal portal:

1. The browser opens the login page and the server creates a login transaction with a random, time-limited WebAuthn challenge.
2. The browser invokes the authenticator via `navigator.credentials.get()`.
3. The authenticator verifies the user locally per policy and signs the assertion.
4. The browser sends the assertion and transaction ID back to the server.
5. The server checks that the transaction is valid, the challenge is unused, origin/RP ID match, the credential belongs to the employee, the signature is valid, and UP/UV flags meet policy.
6. The server checks that the account is active, matches the tenant, and login policy permits access.
7. The server generates a fresh session ID, saves principal and auth context, and issues a `Secure; HttpOnly; SameSite=Lax` cookie.
8. The server writes an audit event and redirects the user to an allowlisted internal page.

If the credential was just revoked or the account is disabled, the server refuses to create a session even though the assertion signature is cryptographically valid. Credential and account state are part of the login decision.

## 18. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Trusting client claims of login success | Attackers can forge authenticated state. | Server verifies proof and decides independently. |
| Creating session before completing MFA | Single-factor session can access resources. | Issue full session only after all required factors; use restricted pre-auth session if needed. |
| Not rotating session ID after login | Session fixation. | Generate a new ID and invalidate the old ID. |
| Using email as sole principal in federation | Mis-linked across issuers/tenants or breaks on email change. | Use stable `issuer + subject` and verified account linking. |
| Treating successful login as access to all features | Authorization bypassed. | Enforce scope, role, tenant, and resource checks on the server. |
| Treating token refresh as fresh authentication | Auth time and assurance falsely elevated. | Preserve original auth context unless genuine re-authentication occurs. |
| Redirecting to arbitrary URLs | Open redirect/phishing. | Allowlist and bind return target to login transaction. |
| Logging credentials or tokens | Creates new secret exposure path. | Redact and log only needed metadata. |
| Skipping credential/account status checks | Revoked credentials or locked accounts still sign in. | Check registry and account state prior to session creation. |
| Using one generic error across stages without audit | Hard to investigate attacks and ops issues. | Generic client response, detailed internal reason codes in controlled audits. |
| Not handling repeated callbacks | One response can create multiple sessions or side effects. | One-time login transactions, idempotency, and clear state machine. |
| Treating cookie presence as valid session | Revoked sessions remain accepted. | Check session store/version/status on the server. |

## 19. Successful login verification checklist

Before shipping a sign-in flow to production, verify:

1. Are credentials or authentication responses verified server-side with protocol-appropriate verifiers?
2. Are challenge, state, nonce, PKCE, and request correlation bound to the right login transaction?
3. Is the principal mapped using a stable identifier, correct issuer, and tenant?
4. Is the credential still Active and the account permitted to sign in?
5. Are MFA/step-up checks fully completed per policy before issuing a session?
6. Are freshness and assurance recorded from verified evidence?
7. Is the session ID freshly generated with a CSPRNG and rotated after authentication?
8. Do cookies have Secure, HttpOnly, SameSite, and appropriate host/path scoping?
9. Are tokens of the right type, audience, lifetime, and stored securely?
10. Are post-login redirects allowlisted and bound to the transaction?
11. Is authorization still enforced on every API/resource?
12. Are login transactions single-use, timed out, replay-protected, and safe against duplicate callbacks?
13. Do audit events capture sufficient investigative data without logging secrets/tokens/raw evidence?
14. Are new-login notifications, anomaly monitoring, rate limiting, and session revocation workflows in place?
15. Have wrong password, missing MFA, revoked credential, disabled account, wrong issuer, callback replay, session fixation, and open redirect been tested?

**Conclusion:** A successful login occurs only when the server verifies proof, maps the right principal, validates credential/account/policy checks, and creates a secure session or token. Successful authentication does not grant unrestricted permissions; authorization must still be enforced per resource. Sessions require fresh IDs, trusted auth context, lifetimes, and revocation capabilities. Login outcomes should be audited without storing secrets, while callbacks and redirects must be bound to the right transaction to prevent replay, session fixation, and flow confusion.

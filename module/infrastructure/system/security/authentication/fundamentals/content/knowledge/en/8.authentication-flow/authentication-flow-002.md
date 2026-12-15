# Request Authentication — Initiating an Authentication Request

A customer opens the billing history page without being logged in. The application needs to know **whether to require authentication, where to prompt for it, what assurance level is required, and how to bind the authentication result back to the original request**. These decisions happen before the system can trust that the current user is the account owner. If initiated improperly, the application can suffer login CSRF, malicious redirects, login result swapping, request replay, or bypassing a sensitive operation simply because an old session exists.

This lesson belongs to the **Authentication flow** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. It focuses on the **request authentication** step: from recognizing when a request requires login, issuing a challenge or redirecting to an identity provider, to protecting the authentication transaction and receiving the result. The material connects to credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery; learners need to grasp trust boundaries and how to mitigate phishing, replay, and login abuse.

## 1. Learning outcomes

After this lesson, learners will be able to:

- Distinguish among a **resource request**, an **authentication request**, an **authentication challenge**, and an **authentication response**.
- Determine when a service must initiate login, when it may use the current session, and when it must require re-authentication or step-up authentication.
- Describe local login flows and redirect flows via OpenID Connect (OIDC), including the roles of `state`, PKCE, and `nonce` where applicable.
- Bind the authentication result to the right session, application, issuer, action, and initiated request; avoid conflating identification with authorization.
- Properly handle missing credentials, expired sessions, invalid tokens, authentication denials, invalid callbacks, and multi-tab logins.
- Design test criteria for login CSRF, replay, open redirect, phishing, account enumeration, credential stuffing, and assurance-level downgrades.

## 2. Where does "request authentication" appear?

In practice, the phrase **request authentication** has two related meanings with different roles:

1. **Requiring a resource request to be authenticated:** a browser or client calls a protected resource, and the service decides the request requires a logged-in principal—for instance, `GET /me/orders` without a valid session.
2. **Initiating an authentication transaction:** the application starts a specific authentication transaction with an internal login handler or an Identity Provider (IdP)—for instance, navigating to the OIDC `/authorize` endpoint.

These two steps often follow one another, though they can exist independently: a user may explicitly click "Log in" before accessing a resource, or an API may reject an unauthenticated request without opening a login screen.

| Component / artifact | Role in the flow |
| --- | --- |
| **User agent / client** | Browser, mobile app, or API caller; originates requests, but is not inherently trusted regarding identity or permissions. |
| **Relying Party (RP) / application** | Decides whether authentication is needed, stores the login transaction, verifies the result, and establishes the application session. |
| **Identity Provider (IdP) / Authorization Server (AS)** | Authenticates the user per policy and issues protocol-defined results/tokens. |
| **Resource Server (API)** | Verifies access proof, validates scopes and resource permissions before serving the request. |
| **Authentication request** | Describes the transaction: which client, which callback, required freshness/assurance level, and anti-tampering/anti-replay data. |
| **Authentication response** | Success, denial, or error result; must be matched against the initiated transaction before establishing a session. |

**Key point:** a request sent to the IdP does not prove the user has authenticated. Likewise, receiving a `code` or token string at the callback is not enough to trust it; the recipient must verify the protocol, issuer, binding to the original request, and expiration.

## 3. Determining when authentication is required

Upon receiving a resource request, the server must decide based on asset sensitivity and business risk, rather than whether the UI displays a username.

| Scenario | Typical behavior | Questions to answer |
| --- | --- | --- |
| Viewing a public page | Allow unauthenticated access if product rules permit | Is there any genuine business reason requiring identification? |
| Viewing a personal profile | Require a valid session or access token | Whose session is it, for which app/API, and is it still valid? |
| Sending an API request with a valid token | Verify caller identity/eligibility and resource permissions | Does the token have the right issuer, audience, type, and scope? Is the caller authorized for this object? |
| Expired or revoked session | Require fresh authentication; do not silently rely on stale UI state | Can the context be safely preserved so the user can resume their work? |
| Changing password, adding a passkey, updating recovery email | Require sufficiently recent re-authentication or step-up, plus authorization checks | Does the current method meet assurance requirements? Is there a session hijacking risk? |
| Financial or sensitive admin transaction | Enforce step-up policy and optionally confirm exact transaction details | What assurance is needed to reduce takeover, abuse, and accidental actions? |
| Machine-to-machine | Authenticate client/workload and verify permissions | Is the principal an app or a user? Which workload owns the key/certificate/token? |

A well-designed application distinguishes:

- **Authentication required:** no suitable authentication proof is present → initiate login or return a challenge.
- **Reauthentication required:** a session exists, but the authentication event is too old or no longer sufficiently trustworthy → require fresh authentication.
- **Step-up required:** the action demands a higher assurance level (e.g., phishing-resistant auth or an additional factor), even though the regular session remains valid.
- **Authorization denied:** authenticated, yet **lacks permission**; never assume logging in again grants extra permissions.

The system should not decide step-up based on a single easily spoofed signal like User-Agent, IP address, or a browser-sent `mfa=true` flag. Assurance level and authentication timestamp must come from trusted verification outputs combined with server-side policy.

## 4. Overview flow: from protected resource to valid session

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant RP as Application/RP
    participant IdP as IdP/AS
    participant API as API
    U->>B: Open private resource
    B->>RP: GET /account/orders
    RP->>RP: Check session and policy
    alt Unauthenticated
        RP->>RP: Create login transaction, state, PKCE
        RP-->>B: Redirect to IdP
        B->>IdP: Authorization request
        IdP->>U: Request credential/MFA/passkey per policy
        U->>IdP: Complete authentication
        IdP-->>B: Redirect code + state
        B->>RP: Callback to RP
        RP->>IdP: Exchange code, verify result
        RP->>RP: Bind correct user and establish new session
    end
    B->>RP: Resend request with valid session
    RP->>API: Request with permitted context/token
    API->>API: Verify token, scope, resource permissions
    API-->>RP: Authorized result
    RP-->>B: Return content
```

The diagram illustrates a **backend/BFF** pattern and the OIDC Authorization Code Flow. Not every system uses an external IdP: an application may verify passwords/passkeys directly on its own backend and issue a local session. Mobile apps or SPAs differ in how they store login results and exchange codes, yet the principle of **binding each response to an initiated transaction and verifying on the trusted side** remains the same.

Step-by-step explanation:

1. A resource is requested; the service determines authentication is required based on policy.
2. The application creates a time-limited, random **login transaction** usable only within the stored context.
3. The client is directed to the designated authentication method. For OIDC, the request includes appropriate protocol parameters.
4. The IdP or authentication service interacts with the user to collect evidence, potentially including MFA or passkeys.
5. The RP receives the callback/result, matches it against the transaction, and validates all conditions before establishing identity.
6. The RP creates/rotates the session identifier per policy; the API continues to **check authorization on every request**, rather than treating a single login as granting blanket access.

If the user fails to complete login (closes the tab, declines MFA, times out, or encounters an error), the application must terminate the transaction appropriately and keep the protected resource inaccessible.

## 5. Safely initiating an OIDC authentication request

With the OIDC Authorization Code Flow, the RP typically sends a request to the configured IdP's **authorization endpoint**. The example below is a shortened HTTP illustration; the random values and placeholder URLs are not active credentials:

```http
GET /authorize?response_type=code&client_id=web-client
    &redirect_uri=https%3A%2F%2Fapp.example.test%2Fauth%2Fcallback
    &scope=openid%20profile
    &state=<random_state>
    &code_challenge=<pkce_challenge>
    &code_challenge_method=S256
    &nonce=<random_nonce> HTTP/1.1
Host: login.example.test
```

When actually sent, the URL is a single line with properly encoded parameters. `<...>` marks placeholders; state and PKCE secrets must be generated from a cryptographically secure random number generator, stored/bound properly, and never use static or predictable strings.

| Parameter | Purpose | Practical rule |
| --- | --- | --- |
| `response_type=code` | Requests an authorization code to exchange for tokens in the next step | Use flows registered and supported by both IdP and client; do not treat the code as an access token. |
| `client_id` | Identifies the requesting application | Read from trusted configuration; **client ID is not a secret**. |
| `redirect_uri` | Destination receiving the flow result | Pre-registered and matched per provider rules; never accept arbitrary callback URLs from the user. |
| `scope=openid ...` | Signals an OIDC authentication request and needed claims/scopes | Request only needed scopes; avoid over-requesting data merely for "convenience". |
| `state` | Correlates response with the initiated transaction, defending against login CSRF/flow swapping | Random, time-limited, single-use, bound to the appropriate session/context. |
| PKCE: `code_challenge`, `S256` | Binds the code to the request holding the matching secret `code_verifier` | Use PKCE per protocol; protect `code_verifier`, never put the verifier in the authorize URL. |
| `nonce` (when used) | Binds the ID token to the OIDC authentication request | Strictly verify ID token `nonce` according to the applicable flow/profile. |
| `max_age`, `acr_values`, `prompt` (if needed) | Expresses freshness, assurance level, or interaction requirements | These are only **requests**; the RP must verify actual `auth_time`, `acr`, and conditions per agreement with the IdP. |

**Never put** passwords, OTPs, access tokens, refresh tokens, client secrets, or sensitive user information in the authorize URL. Values in URLs can persist in browser history, proxy logs, analytics tools, or leak via referrers if poorly designed.

### Server-side transaction state storage

An initiated transaction may store the following fields:

```text
transaction_id:        internal identifier
intent:                LOGIN or STEP_UP
bound_browser_session: pre-login session / existing session
selected_idp:          verified IdP configuration
expected_issuer:       accepted issuer
redirect_uri:          registered callback
state:                 random correlation value
nonce:                 nonce value if using OIDC
pkce_verifier:         stored only on the component exchanging the code
created_at/expires_at: time bounds
return_path:           normalized internal path, if needed
required_assurance:    authentication level/freshness required by policy
consumed:              prevents callback replay
```

State can be persisted via a server-side store, protected transaction cookie, or equivalent mechanism depending on architecture, while ensuring **integrity, replay protection, and binding to the correct session/intent**. For IdP callbacks, cookie `SameSite` settings must match the redirect pattern and callback HTTP method; do not weaken cookie settings globally just to mask a design flaw.

A user may open multiple tabs simultaneously. If only a single `state` is stored and overwritten on each start, a valid callback from an earlier tab will fail. Multiple independent transactions with TTLs and count caps can be supported, processing each callback by its stored `state` and context. **Never relax state verification** to fix multi-tab issues.

## 6. What must the callback prove?

A successful OIDC authorization code response typically returns with `code` and `state`. Before creating a session, the RP must:

1. Match `state` against a **pending transaction** and its associated session/context; reject if mismatched, expired, or already consumed.
2. Confirm the transaction targets the exact IdP/authorization server originally selected, preventing **issuer mix-up** when integrating multiple providers.
3. Exchange `code` at the trusted token endpoint using the exact configured client and redirect URI, together with the PKCE `code_verifier`; authenticate the client if it is a confidential client.
4. Verify the ID token per OIDC: signature, allowed algorithms/keys, `iss`, `aud`, `exp`, required claims, and `nonce` if requested; validate `azp`, `auth_time`, and `acr` when relevant.
5. Map the verified **issuer + subject** identifier pair to an internal account per policy. **Never auto-merge accounts solely on matching email.**
6. Check that the account is still permitted to sign in and meets the original assurance requirement; if not, keep sensitive tasks pending and handle step-up safely.
7. Create or rotate the application session to prevent session fixation, set appropriate cookie attributes, close the transaction once, and redirect to a safe internal path.

When the callback returns errors such as `access_denied`, `login_required`, or missing parameters, the RP must verify transaction correlation, close/mark the outcome appropriately, and show a controlled error. Never create a "temporary" session to proceed with a denied operation.

**Trust boundary:** The IdP attests something about **identity** under its policies. The RP remains responsible for selecting the right application account, managing sessions, checking tenant and user status, and enforcing authorization. APIs remain responsible for validating tokens and per-resource access permissions. An ID token is not a general-purpose access token for calling APIs.

## 7. Local login: authentication requests and challenges

Not every application uses OIDC. If the backend authenticates credentials directly:

1. The client requests starting a login flow; the server issues a transaction with a TTL and appropriate CSRF protection.
2. The service receives evidence via supported methods: password, passkey/WebAuthn, MFA code, or certificate in suitable environments.
3. The service verifies **on the trusted side**, enforcing login abuse protections, attempt limits, and risk policies. Never rely on the frontend reporting `authenticated=true`.
4. If multiple factors are required, mark completion only after **all** authentication requirements are met; one successful step is insufficient to issue a full session.
5. On success, rotate the session/session ID, set expiration, log security events, and return the user to the requested safe resource.

With passkeys, the server must generate a **random challenge**, time-limited and bound to the transaction; the WebAuthn assertion must be verified for matching challenge, RP ID, origin, signature, credential, user presence/user verification flags per policy, and other protocol checks. Never accept a valid assertion belonging to a **stale challenge** or a different RP. Passkeys offer stronger origin-bound phishing resistance than manually entered OTPs, though sessions/tokens issued afterward can still be stolen if session management is weak.

With passwords, the service must handle verification results securely, rate-limit abuse, and avoid leaking account existence via error messages or obvious behavioral differences. With MFA, distinguish methods: OTP/SMS can be phished in real time, whereas origin/key-bound methods offer stronger phishing resistance. Recovery methods must never become an unconditional bypass when a user fails MFA.

### Authentication challenge vs. authorization challenge

An **authentication challenge** asks the principal to prove identity or credential possession; **authorization** decides whether the principal is permitted to perform an action. For example, prompting for a passkey when changing a recovery email increases authentication assurance. Allowing the email change afterward still depends on account permissions, cooldown policies, risk detection, and operation controls.

## 8. HTTP: what to return when a request is unauthenticated?

Interactive web applications and APIs generally respond differently. **An API should not redirect to an HTML login page** if the API contract expects JSON responses and standard challenges.

| Scenario | Common response pattern | Notes |
| --- | --- | --- |
| API missing or invalid credential | `401 Unauthorized`, with `WWW-Authenticate` for the corresponding HTTP auth scheme | 401 fundamentally means missing/insufficient authentication; do not leak secret details or account identifiers. |
| API authenticated but lacks required scope | `403 Forbidden` where appropriate; with Bearer may include a challenge indicating `insufficient_scope` per spec | Distinguish 403 from 401; enforce object-level authorization at the API. |
| Resource whose existence must stay hidden | May return `404 Not Found` per policy | Do not rely on this in place of permission checks. |
| Interactive protected web page | Controlled navigation to login flow, typically via redirect | `return_path` must be a safe internal path, never an open redirect. |
| Valid session requiring step-up | Return explicit step-up status per API contract | Never execute the sensitive operation before supplemental authentication completes. |

Bearer API example:

```http
GET /api/me/orders HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/json

{"error":"authentication_required"}
```

Once a valid token is presented, the API must still check permissions and account status. Do not misread "401 Unauthorized" literally as a final **authorization** decision; in HTTP, 401 is an authentication challenge/requirement, whereas 403 usually indicates the action is forbidden given an authenticated context.

## 9. Risk-based and step-up authentication

An authentication request may require a specific **assurance level** or **freshness**. For example:

| Activity | Recommended conditions |
| --- | --- |
| Reading routine personal profile data | Authenticated, unexpired session, matching tenant, and no revocation signals. |
| Changing recovery information | Sufficiently fresh re-authentication with an accepted credential; notify on change and check for account takeover. |
| Adding a passkey or linking an IdP | Prove control of the current account and the new credential/external IdP; prevent attacker account linking. |
| Approving a large payment | Risk-based step-up; if business rules require, bind confirmation to the exact transaction and check approver permissions. |
| Sensitive administrative access | Prefer phishing-resistant methods, suitable session/device controls, and audit logging. |

In OIDC, the RP can pass `max_age` to request freshness, or use `acr_values` per agreement with the IdP to express the desired authentication class. However, **sending the request does not guarantee the IdP fulfilled it**: the RP must inspect actual results (`auth_time`, `acr`, `amr` when applicable and reliably defined). Never assume "MFA just completed" simply because an access token or session cookie exists.

When step-up fails, the application must leave the state unchanged without executing the operation. For state-changing requests, guard against duplicate or race-condition execution after returning from authentication: re-verify data, permissions, and business preconditions **right at execution time**, using idempotency or concurrency guards where needed.

## 10. Threats during the request authentication stage

| Risk | How it arises | Design control |
| --- | --- | --- |
| **Login CSRF / session swapping** | Attacker causes victim's browser to receive a callback from another login session | Random, single-use `state` bound to session and transaction; rotate session after login. |
| **OAuth authorization code injection** | Attacker swaps or injects a code from another transaction | PKCE, `state` verification, pinned redirect URI and IdP. |
| **Issuer mix-up / token substitution** | Multi-IdP app accepts results from the wrong issuer/client | Record selected IdP in transaction, verify issuer, audience, and token type. |
| **Open redirect** | Client-supplied `returnUrl` or redirect URI sends user to a phishing domain | Fixed/registered callbacks; allow only internal return paths or an explicit allowlist. |
| **Replay** | Resubmitting stale state, code, nonce, challenge, or authentication response | Single-use transactions, TTL, nonce/challenge verification, reject once consumed. |
| **Credential stuffing / password spraying** | Bots initiate flows and test passwords at scale | Multi-signal bot mitigation, contextual rate limiting, monitoring, and MFA/passkeys. |
| **Account enumeration** | Login or recovery errors reveal which emails are registered | Careful error messages, timing/flow parity where needed, attempt limits. |
| **Phishing / MFA phishing** | User tricked into entering password/OTP on a spoofed page | Phishing-resistant methods like passkeys, origin awareness, strict redirect and channel controls. |
| **Session fixation / hijacking** | Pre-login session retains privileges, or cookies are stolen | Rotate session ID after auth, secure cookies, expiration/revocation, step-up on sensitive actions. |
| **Assurance downgrade** | Strong auth required, yet RP accepts a weaker result | Verify freshness and assurance from trusted claims, reject if insufficient. |
| **CSRF on sensitive actions** | Browser automatically attaches cookies to state-changing requests | CSRF protection, proper `SameSite`, authorization checks, and contextual step-up. |

No single control solves everything. For example, HTTPS protects transport but does not prevent phishing, code injection, or replay of a stolen bearer token. Attempt limits deter password guessing, yet locking accounts too aggressively can become a denial-of-service vector for attackers.

### Logging without exposing credentials

Log login initiation events, IdP used, success/failure outcomes, reason categories, step-up prompts, timestamps, and correlation IDs **without secrets**. Never log passwords, OTPs, authorization codes, ID/access/refresh tokens, `code_verifier`, private keys, or URLs containing secrets. Minimize identity exposure in logs; restrict read access and retention per policy.

## 11. Pseudocode: initiating and completing a login transaction

The example below illustrates a backend/BFF application using vetted OIDC and session libraries. The functions express **security invariants**, not a copy-paste production library:

```ts
async function startAuthentication(req) {
  const safeReturnPath = validateLocalPath(req.query.returnTo) ?? "/home";
  const idp = trustedProviderFor(req.tenantContext);
  const tx = {
    id: secureRandomId(),
    intent: "LOGIN",
    browserBinding: req.session.binding,
    providerId: idp.id,
    expectedIssuer: idp.issuer,
    state: secureRandomValue(),
    nonce: secureRandomValue(),
    pkceVerifier: createSecurePkceVerifier(),
    returnPath: safeReturnPath,
    expiresAt: nowPlusShortTTL()
  };

  await pendingLoginStore.save(tx); // TTL, max pending transactions cap
  return redirectToTrustedAuthorizationEndpoint({
    provider: idp,
    clientId: idp.clientId,
    redirectUri: idp.registeredRedirectUri,
    responseType: "code",
    scope: ["openid"],
    state: tx.state,
    nonce: tx.nonce,
    codeChallenge: pkceS256Challenge(tx.pkceVerifier)
  });
}

async function completeAuthentication(req) {
  const tx = await pendingLoginStore.consumeOnce(req.query.state);
  if (!tx || tx.intent !== "LOGIN") return rejectLogin();
  if (tx.browserBinding !== req.session.binding) return rejectLogin();
  if (isExpired(tx.expiresAt)) return rejectLogin();

  const idp = trustedProviderById(tx.providerId);
  if (idp.issuer !== tx.expectedIssuer) return rejectLogin();

  const tokens = await trustedOidcClient.exchangeCodeAndValidate({
    provider: idp,
    authorizationCode: req.query.code,
    redirectUri: idp.registeredRedirectUri,
    pkceVerifier: tx.pkceVerifier,
    expectedNonce: tx.nonce,
    expectedIssuer: tx.expectedIssuer,
    expectedAudience: idp.clientId
  });
  if (!tokens?.verifiedIdToken) return rejectLogin();

  const identity = {
    issuer: tokens.verifiedIdToken.iss,
    subject: tokens.verifiedIdToken.sub
  };
  const user = await findLinkedActiveUser(identity);
  if (!user) return handleUnlinkedIdentityAccordingToPolicy();

  await rotateAndEstablishSession(req, user.id);
  return redirect(tx.returnPath); // Verified internal path only
}
```

A complete implementation must handle error callbacks, ensure `consumeOnce` is atomic, manage transaction quotas for multiple tabs, preserve state binding if pre-login session IDs change, and check `auth_time`/`acr` requirements when performing step-up. Never use a `user_id` from an untrusted callback to determine the target account; for **identity linking**, use a dedicated LINK flow and independently authenticate the currently logged-in account.

At the API layer, requesting authentication can be simpler:

```ts
async function protectedEndpoint(req) {
  const credential = readConfiguredCredential(req);
  const principal = await verifyCredentialForThisApi(credential);
  if (!principal) return challenge401();

  const resource = await loadRequestedResource(req.params.id);
  if (!mayAccess(principal, resource)) return forbidden403();
  return success(resource);
}
```

`verifyCredentialForThisApi` must verify the expected format/token type, issuer, audience, signature or introspection, expiration, sender constraint if applicable, and required status. This distinguishes **requiring each request to be authenticated** from **initiating a new login session**.

## 12. Real-world scenario: changing a payout bank account

An e-commerce service has a user logged in via a web session. They want to change their payout bank account. Security policy requires sufficiently recent authentication with a high-assurance method before saving the change.

**Safe flow:**

1. The user submits the update request. The backend identifies the account, permissions, and tenant, and checks the session's freshness/assurance level.
2. If insufficient, the backend **does not write the change**, creates a step-up transaction bound to the session and the intent "change payout account", and preserves the proposed change with integrity and an expiration window.
3. The user completes a passkey or policy-compliant step-up method, directly or via a trusted IdP.
4. The backend verifies the result matches the exact transaction, principal, and assurance level, then re-displays/verifies the details needing confirmation.
5. Immediately before writing, the backend re-checks permissions, account status, and data validity; saves the change with idempotency protection and logs a security audit event.

**Common bugs:**

- The frontend sends `mfaPassed: true` and the backend accepts it.
- A step-up callback belonging to user B is used to complete user A's action.
- After step-up, the backend executes a change **different** from what the user confirmed.
- An already-consumed callback is processed a second time to write duplicate transactions.
- The backend treats a non-expired ID token or access token as proof of MFA **freshness** without verifying actual authentication claims.

Step-up requirements are part of business preconditions. If authentication fails, the sensitive operation must fail safely and the user must have a clear path back to the application.

## 13. Acceptance criteria and testing

| Scenario | Expected outcome |
| --- | --- |
| Unauthenticated user opens a private page | Application initiates an appropriate auth flow or challenge; no data leaked. |
| Valid session opens a resource without permission | API denies based on authorization; re-authenticating does not grant extra privileges. |
| Valid authorization request; IdP returns matching code and state | RP verifies transaction, exchanges code with PKCE, validates tokens, and establishes the proper session. |
| `state` tampered, expired, missing, or already used | Callback rejected, no session established. |
| Swapped code or mismatched `code_verifier` | Code exchange fails, no session established. |
| ID token with wrong issuer, audience, signature, nonce (if used), or expired | Login result rejected. |
| Two tabs initiate two separate transactions | Each callback matches its own transaction; `state` validation is never bypassed. |
| `returnTo` contains an external domain URL | No redirect to foreign domain; falls back to safe default path. |
| User declines MFA or closes tab | No session established with missing assurance; resource stays protected. |
| Stale WebAuthn challenge replayed | Rejected; fresh challenge must match RP and transaction. |
| API missing Bearer token | Returns protocol-compliant 401 challenge, not an arbitrary HTML redirect. |
| API receives validly signed access token with wrong audience | Reject authentication for this API. |
| Session sufficient to view profile but not fresh enough to change recovery email | Step-up required; change not executed yet. |
| Step-up callback succeeds but belongs to another user | Rejected; sensitive action not executed. |
| Account disabled after login started | Disallow establishing a valid session upon completion. |
| Mass failed login attempts from bots | Rate limiting and monitoring active; error messages do not enumerate accounts. |

Monitor authentication start and completion rates, abandonment rates by IdP/method, p50/p95 latency, callback errors by cause, retries after transaction expiration, step-up success rates, false rejections, and attack indicators. Segment metrics by device/accessibility groups while preserving privacy; never store raw credentials or tokens for analytics.

## 14. Self-check exercise

An invoicing SaaS supports two login methods: local accounts with passkeys and enterprise customer SSO. The invoice list page requires a valid session; the "change payout recipient" action requires sufficiently recent authentication.

Design:

1. The step sequence from `GET /invoices` without a session until the user views invoices after SSO login. Which step generates `state` and PKCE? Which step verifies `iss`, `aud`, `sub`, and `nonce`?
2. Handling the case where the same user opens two login tabs, the first tab succeeds, and the second tab returns its callback late.
3. Distinguishing `401`, `403`, and step-up requirements when calling `POST /payout-account`.
4. Three replay/callback-swapping or open-redirect cases the system must reject.
5. Ensuring the step-up result unlocks **only the exact action for the exact user**, without granting permission to modify another tenant's data.

**Self-evaluation hint:** a solid answer clearly names the **initiator, challenge issuer, verifier, pending transaction, authentication evidence, session/token, trust boundaries, and resource permissions**. Specify failure conditions for every step, rather than just drawing a "login → success" diagram.

---

**Key takeaway:** request authentication is the step that transitions a request from **insufficient identity proof** into a controlled authentication transaction. Security depends on **choosing the right moment to require auth, pinning the right provider and account, generating single-use random transactions, thoroughly validating responses, binding the correct session/context, and enforcing post-login authorization**. High-risk operations also require checking authentication freshness and assurance level before execution.

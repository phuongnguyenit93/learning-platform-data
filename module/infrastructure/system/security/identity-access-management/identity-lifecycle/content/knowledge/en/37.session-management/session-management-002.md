# Session Creation in Session Management and the IAM Identity Lifecycle

## 1. What is Session Creation?

**Session creation** is the process of establishing a **verifiable session context** after the system authenticates a subject and applies policies permitting a session to begin. For human users, a session typically helps the application recognize them across multiple HTTP requests without requiring a password on every page load. For machines and workloads, a session may be an mTLS connection or a scoped access context; not all machines use browser cookies.

For example, employee Lan opens the HR administration portal. The application redirects Lan to the **Identity Provider (IdP)** to log in with a passkey/MFA; after receiving and verifying the OIDC response, the **Relying Party (RP)** creates an **application session** with a random session identifier, binds the session record to Lan's `identityId`, and sends a secure cookie back to the browser. On subsequent requests, the application uses the cookie to look up the session, **evaluates Lan's current validity and permissions**, and only then decides whether the action is allowed.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, this lesson sits in the **Session management** chapter and connects to the **Joiner–Mover–Leaver (JML)** lifecycle: identity proofing, account creation, entitlement provisioning via **IdP/SSO, SCIM, RBAC/ABAC**, updating roles on Mover, and blocking sessions on Leaver or security risk. Session creation is the bridge between **authentication** and **runtime authorization**; if handled improperly, a disabled account or one with revoked roles could still use an old session.

After this lesson, you will be able to:
- Distinguish between **session, authentication transaction, access token, ID token, refresh token, and credential**.
- Design session creation flows in local apps, OIDC, or SAML SSO with trust boundary checks.
- Choose session identifiers, cookies, storage, lifetimes, and rotation safely.
- Defend against **session fixation, hijacking, replay, CSRF, XSS, and cross-tenant authorization bypass**.
- Connect sessions with **MFA/step-up, JML states, deprovisioning, service identities, auditing, and reconciliation**.
- Test both **valid session creation** and **preventing invalid sessions and actions**.

> **Principle:** successful authentication is an important prerequisite for creating a session, but it **does not mean all permissions have been granted**; moreover, successfully creating a session **does not guarantee the session disappears immediately when roles, accounts, or IdP sessions change** unless the system has appropriate checking and revocation mechanisms.

## 2. Session, Authentication, and Authorization Are Distinct Layers

| Concept | Question | Example | Common Reasoning Error |
| --- | --- | --- | --- |
| **Identity** | Which subject is being referred to? | `identityId=id-1042` | Email is an immutable identifier key |
| **Account** | Which systems does the identity have accounts on? | IdP user, SaaS local user | One person only ever has one account |
| **Credential** | What does the subject prove themselves with? | Passkey, password, certificate, signed token | Having a credential means having permission |
| **Authentication event** | When did authentication occur and at what level? | WebAuthn + MFA at 09:00 | Log in once and trust forever |
| **Authentication transaction** | What is the pending authentication flow waiting for? | OIDC `state`/`nonce`/PKCE verifier | A transaction cookie is an already-logged-in session |
| **Application session** | How does the app maintain authenticated context? | Server-side session + cookie | IdP and RP sessions are always the same |
| **Access token** | How does the resource server receive authorization? | OAuth token for a specific API | An ID token is an access token for APIs |
| **Refresh token** | Under what conditions can the client obtain new tokens? | Refresh token issued to an eligible client | Deleting an RP cookie auto-revokes the IdP refresh token |
| **Authorization** | Which action on which resource is the actor allowed? | `user:read` in tenant VN | Successful SSO login means admin |
| **Provisioning/SCIM** | How are Users/Groups/entitlements granted or removed? | SCIM disables account / removes Group | SCIM PATCH auto-closes all existing sessions |

**Authentication** proves identity; **session creation** stores a context to recognize later requests; **authorization** determines permissions at a specific resource. For IAM control, these three activities must have clear boundaries.

A session can exist with **no business permissions** in the application. Conversely, a service principal with permissions but **no valid credential/token** must not be allowed to call the API. Every critical request must check both a **valid session or token context** and the **corresponding permission policy**.

## 3. Common Session Models and Login Contexts

| Model | What Does the Client Use to Maintain the Session? | System Check | Notes |
| --- | --- | --- | --- |
| **Web server-side session** | Cookie containing a random session ID | Backend queries the session store | Easy to revoke centrally with a reliable store |
| **BFF (Backend for Frontend)** | Browser cookie to the BFF | BFF holds tokens server-side and calls APIs | Limits exposing OAuth tokens to browser JavaScript |
| **Stateless signed session token** | Signed cookie/token with claims and expiry | Verifier checks signature, claims, and policy | Immediate revocation is hard with signature-only checks |
| **OIDC RP session** | Cookie/session issued by the RP app | RP after validating the IdP response | Separate from the browser SSO session at the IdP |
| **SAML SP session** | Cookie/session issued by the Service Provider | SP after validating the SAML assertion | A SAML assertion is not a session cookie |
| **Mobile application session** | Tokens/session across app and API | Backend/authorization server | Separate secure storage, refresh, and device lifecycle |
| **Machine-to-machine access** | mTLS, OAuth token, or workload credential | API gateway/resource server | Should not imitate user browser sessions needlessly |
| **Long-lived WebSocket** | Authenticated handshake + connection context | Server and policy during connection lifecycle | Revocation may require closing open connections |

**Do not assume every model must share the same `sessions` table.** For cookie-based web apps, server-side sessions usually simplify centralized revocation. For OAuth APIs, access tokens may carry authorization context. For services using mTLS, a "session" may be a secure connection requiring identity/permission checks at connection or operation time.

**Do not treat "stateless" as "requiring no security state"**: revocation decisions, role changes, refresh token rotation, or replay detection may still require state on the server.

## 4. Trust Boundaries in the Session Creation Flow

An SSO flow involves multiple independent components; no component may trust a claim asserted solely by the browser.

```mermaid
flowchart LR
    B["Browser / Mobile Client"] --> RP["Relying Party / Application"]
    RP --> IDP["IdP / Authorization Server"]
    IDP --> AUTH["Credential + MFA verification"]
    IDP --> RP
    RP --> MAP["Identity correlation + lifecycle source"]
    MAP --> SS["Session store / policy"]
    RP --> SS
    B -->|"Cookie or token"| PEP["App API / Policy Enforcement Point"]
    PEP --> SS
    PEP --> PDP["RBAC / ABAC / PBAC decision"]
    PDP --> RES["Protected tenant resource"]
    RES --> AUD["Audit and reconciliation"]
```

The boundaries:

1. **Client → RP:** browser inputs, cookies, or HTTP headers from the client are untrusted until verified.
2. **RP → IdP:** the RP trusts authentication results only from **configured issuers and client registrations**, not arbitrary callback URLs or tokens.
3. **IdP → identity registry:** the `(issuer, subject)` pair must be mapped accurately to an identity/account; do not match solely by email or display name.
4. **Identity → session store:** create the session after checking lifecycle, risk, and login policy.
5. **Session → API/PEP:** the session only proves the actor; each action/resource still requires authorization.
6. **JML/IGA → RP/API:** changes to account status and permissions must be **fed into runtime/revocation decisions**, not only updated in an admin DB.

### IdP Session vs. Application Session

An IdP may maintain an SSO session for Lan; applications A and B each create **two separate RP sessions**. Lan logging out of application A does not necessarily log out of the IdP or application B. Conversely, when the IdP session ends, RP sessions **are not automatically revoked immediately** without logout propagation, back-channel logout, session checks, or corresponding validity conditions.

## 5. Preconditions Before Issuing an Authenticated Session

Before issuing an application session capable of identifying a user, the backend must enforce conditions aligned with policy:

- **Real authentication completed:** never create an `AUTHENTICATED` session merely because the user opened the login page or visited the callback URL.
- **Valid issuer/protocol:** local authenticator, OIDC, or SAML responses must be validated against standards and configuration.
- **Clear identity correlation:** map the proven principal to `identityId`/`accountId` in the right tenant; do not merge two people with duplicate emails.
- **Valid lifecycle:** the account is not disabled/Leaver, and contract/guest status has not expired per authoritative source.
- **Policy/risk satisfied:** MFA, device posture, step-up, or anti-bot requirements per risk level and platform capabilities.
- **Not locked or requiring reset:** blocked accounts, credentials suspected of compromise, or accounts requiring re-enrollment must not receive normal full-authentication sessions.
- **Explicit session scope:** tenant, application, authentication method/assurance, creation time, and expiration.
- **Session fixation prevented:** after login, issue a **new session identifier**, do not reuse the ID from an anonymous session.
- **Traceable auditing:** log identifying events and session creation outcomes **without storing session secrets**.

Some applications allow an **anonymous session** before login to hold a shopping cart, locale, or CSRF token. When the user logs in, **upgrade the state and issue a new ID safely**, avoiding keeping the pre-authentication identifier.

## 6. State Machine for Session Creation and Lifecycle

Session creation is not a single operation with two values `true/false`. There are pending states, additional verification, active, locked, expired, and revoked states.

```mermaid
stateDiagram-v2
    [*] --> ANONYMOUS
    ANONYMOUS --> AUTH_PENDING: Start authentication
    AUTH_PENDING --> AUTH_FAILED: Invalid response or cancelled
    AUTH_PENDING --> STEP_UP_REQUIRED: Higher assurance needed
    AUTH_PENDING --> ACTIVE: Verified authentication + policy
    STEP_UP_REQUIRED --> ACTIVE: Verified step-up
    AUTH_FAILED --> ANONYMOUS: Retry under policy
    ACTIVE --> STEP_UP_REQUIRED: Sensitive action
    ACTIVE --> EXPIRED_IDLE: Idle timeout
    ACTIVE --> EXPIRED_ABSOLUTE: Absolute timeout
    ACTIVE --> REVOKED: Logout / JML / security event
    ACTIVE --> SUSPENDED: Risk / verification pending
    SUSPENDED --> REVOKED: Policy or incident
    SUSPENDED --> ACTIVE: New proof + policy allows
    EXPIRED_IDLE --> [*]
    EXPIRED_ABSOLUTE --> [*]
    REVOKED --> [*]
```

**The model above is illustrative**, not a standard enum that every framework must use. A real system may only store `ACTIVE/REVOKED` and compute expiry from timestamps; it must still guarantee security-meaningful state transitions.

### No "Partial Login" Treated as Full Login

If a user has entered a valid password but MFA is not yet complete, the backend may maintain a **temporary authentication transaction**. This transaction **must not be used to call business APIs like a fully authenticated session**. Likewise, an OIDC state cookie or password-reset ticket must never be treated as an access session.

### Session State vs. Authorization State

An `ACTIVE` session only means session checks passed; if a Mover employee loses the `finance-admin` role, the API must Deny administrative actions even while the session remains `ACTIVE`, or revoke the session per risk policy. **Do not store permanent Permit decisions inside the session object**.

## 7. Session Identifier: Entropy, Secrecy, and Predictability

In the **server-side session** model, the browser typically holds an **opaque session ID** that acts as a bearer secret. Anyone possessing a valid ID can represent the session if no additional safeguards exist.

Design requirements:

1. **Practically unguessable:** generated by a **CSPRNG**; not derived from time, username, IP, counters, or predictable UUID structures.
2. **Sufficient randomness:** for example, generating **32 random bytes (256 bits)** encoded in base64url; this is a strong implementation choice, **not a mandatory standard for every framework**.
3. **No PII or roles:** the session ID is not a place to encode email, tenant, or permissions.
4. **Secret handling:** transmit only over TLS, secure cookies, or valid client mechanisms; never place in URLs/query strings.
5. **Rotate after authentication/privilege boundaries:** do not keep the anonymous ID once login completes; consider rotating on significant reauthentication/step-up.
6. **Revocable:** session lookup must support invalidation; self-contained tokens require separate expiration and revocation strategies.
7. **Never log raw values:** internal session record IDs or suitable digests/references may be logged for audit correlation.

### Distinguishing Session ID and Record ID

A design may store the **raw session token only in the cookie**, look up the DB using a **protected HMAC/digest of the token**, and keep a non-secret `sessionRecordId` for auditing. When HMAC keys or session stores change, plan rotation/migration; never equate a public `sessionRecordId` with a bearer token.

**Do not use a hash of an email or password as a session ID.** Hashing predictable data does not produce a sufficiently secure bearer secret.

## 8. Session Fixation: Why Create a New ID After Login?

**Session fixation** occurs when an attacker knows or controls a session ID before the victim authenticates, and the system retains that same ID after login. The attacker can use the known ID to access the upgraded session.

An incorrect flow:

```text
1. Client receives anonymousSessionId = known-to-attacker
2. User authenticates successfully
3. Backend keeps the same anonymousSessionId and attaches identityId
4. Attacker uses the old anonymousSessionId for access
```

Correct design:

```text
1. Anonymous state has its own ID and minimal privileges
2. Authentication/MFA completes
3. Backend issues a new authenticatedSessionId using CSPRNG
4. Permitted anonymous data is transferred safely
5. Invalidate old ID, save new session with policy/expiration
6. Send new cookie; requests using the old ID receive no login privileges
```

ID rotation must be implemented **consistently and safely under concurrent requests**. If a grace period is kept to avoid dropping requests, **the old ID must not gain new authentication privileges** or open a window for fixation/hijack. At high-privilege elevation steps, prioritize strict control over convenience.

## 9. Session Storage Schema: Which Fields Should Be Included?

A useful session record needs enough data to validate **subject, lifecycle, expiration, assurance level, and revocation**. This is an **illustrative** application schema, not an OIDC/SCIM standard.

```json
{
  "sessionRecordId": "sessrec-8c71",
  "sessionTokenLookupKey": "HMAC_LOOKUP_VALUE_NOT_RAW_TOKEN",
  "identityId": "id-1042",
  "accountId": "idp-account-1042",
  "issuer": "https://idp.example.test",
  "subject": "idp-subject-1042",
  "tenantId": "tenant-vn",
  "clientId": "hr-portal",
  "createdAt": "2026-11-23T02:00:00Z",
  "authenticatedAt": "2026-11-23T02:00:00Z",
  "lastActivityAt": "2026-11-23T02:12:00Z",
  "idleExpiresAt": "2026-11-23T02:42:00Z",
  "absoluteExpiresAt": "2026-11-23T10:00:00Z",
  "authentication": {
    "assurance": "MFA_VERIFIED",
    "methods": ["passkey"],
    "sourceEventRef": "auth-event-442"
  },
  "sourceState": {
    "lifecycleGeneration": 17,
    "identityStatusVersion": 42
  },
  "status": "ACTIVE",
  "revokedAt": null,
  "revocationReason": null
}
```

**Note:** the 30-minute idle / 8-hour absolute values in the example are only illustrative to explain the two timeout types, **not an organization-wide expiration recommendation**. Depending on risk—especially for admin sessions—requirements may be stricter.

Do not embed **raw passwords, MFA OTPs, private keys, raw access tokens, refresh tokens, or session cookie secrets** in audit records or JSON exported to reviewers. If the RP retains refresh tokens server-side, protect them with secret storage/encryption, least privilege, and separate rotation policies.

## 10. Secure Cookies for Browser Sessions

Browsers normally send cookies automatically to matching origins/paths. Because a cookie can serve as a **bearer credential**, cookie attributes and HTTPS are critical.

Example response creating an application session:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Set-Cookie: __Host-app_session=<OPAQUE_RANDOM_VALUE>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

**Meaning of attributes:**

| Attribute | Role | Notes |
| --- | --- | --- |
| `Secure` | Cookie is only sent over HTTPS in standard compliant contexts | Use end-to-end TLS; protect reverse proxies too |
| `HttpOnly` | JavaScript cannot read cookie value via `document.cookie` | Does not automatically prevent XSS from making same-origin requests |
| `SameSite=Lax` | Restricts certain cross-site cookie sending behaviors | Does not replace CSRF tokens / origin checks |
| `SameSite=Strict` | Stronger cross-site restriction | May affect SSO journeys / deep links |
| `SameSite=None; Secure` | Required in certain valid cross-site scenarios | Increases CSRF protection needs and third-party cookie considerations |
| `Path=/` | Cookie path scope | `__Host-` prefix requires `Path=/` |
| **No `Domain`** | Host-only cookie | Mandatory if using the `__Host-` prefix |
| `Max-Age`/`Expires` | Client storage duration | Does not replace server-side lifetime and revocation |

**The `__Host-` prefix** mitigates certain cookie scoping/overwrite scenarios when `Secure`, `Path=/`, and **no `Domain`** are used. Other prefixes like `__Secure-` have different rules. Do not issue bearer cookies for the entire parent domain when unnecessary, as less trusted subdomains increase risk.

### Does a Cookie Persist Across Restarts?

Omitting `Max-Age`/`Expires` typically creates a **browser session cookie**, though browsers may restore sessions after restart depending on settings. **Do not assume closing a tab/browser revokes a login.** Absolute/idle expiration and invalidation must be enforced server-side.

## 11. CSRF, XSS, HTTPS, and Additional Defense Layers

**Cross-Site Request Forgery (CSRF)** exploits browsers automatically attaching cookies to requests. **Cross-Site Scripting (XSS)** can execute untrusted code inside the origin and perform actions with the user's permissions.

| Risk | Example | Defense |
| --- | --- | --- |
| **CSRF** | External site triggers email change while browser has an active session | Session-bound CSRF tokens, Origin/Referer checks, `SameSite`, and endpoint design |
| **XSS** | Injected code calls APIs on user's behalf | Output encoding, sanitization, appropriate CSP; `HttpOnly` reduces cookie reading |
| **Cookie theft** | Cookie exposed via network or logs | TLS, `Secure`, no URL session IDs, redaction |
| **Session fixation** | Anonymous ID is upgraded | Regenerate ID after login/step-up |
| **Subdomain cookie injection** | Untrusted subdomain sets wide-scope cookie | Host-only cookie, `__Host-`, domain segmentation |
| **Mixed content** | HTTPS app loads insecure resources | HTTPS everywhere relevant, HSTS where appropriate |
| **Clickjacking** | Dangerous action UI is framed | CSP `frame-ancestors` / `X-Frame-Options` as appropriate |
| **Login CSRF / account confusion** | Browser is bound to someone else's session | OIDC `state` binding, transaction correlation, session handling |
| **Open redirect** | `returnUrl` leads to attacker domain | Allowlists/internal paths, no arbitrary redirects |

**`SameSite` is not a standalone CSRF defense**, and certain requests or same-site subdomains may still pose risks. Cookie-based applications need tokens or origin checks aligned with risk and framework contracts. `HttpOnly` also **does not stop same-origin XSS code from calling APIs**, as the browser still attaches cookies.

### Never Send Session Tokens in URLs

URLs easily end up in browser history, analytics, referrers, proxy logs, and screenshots. Do not use `?sessionId=...` to share sessions. One-time tokens for resets/invites need **their own scope, TTL, and replay controls**, not direct use as session cookies.

## 12. Session Creation Flow with Local Login

When an application authenticates users directly (without an external IdP), separate **credential verification** from **session creation**. Do not copy raw credentials into the session store.

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant A as Application / Auth backend
    participant DB as Identity / Account source
    participant S as Session store
    participant P as Protected API
    U->>A: Login request over HTTPS
    A->>DB: Verify credential, account and risk policy
    DB-->>A: Valid / invalid + lifecycle state
    opt MFA or step-up is required
        A->>U: Challenge under temporary auth transaction
        U->>A: Complete MFA
        A->>A: Verify challenge and freshness
    end
    A->>S: Create new opaque authenticated session
    S-->>A: Stored record and expiration
    A-->>U: Set-Cookie Secure HttpOnly SameSite
    U->>P: Request with cookie
    P->>S: Lookup active session and current policy
    S-->>P: identityId, assurance and status
    P->>P: Authorize action on resource
    P-->>U: Permit or Deny
```

### Order That Should Not Be Inverted

- **Do not** issue an authenticated session immediately upon a correct password if policy requires MFA.
- **Do not** issue an `ACTIVE` session for a disabled/Leaver account just because the password hash still matches.
- **Do not** copy passwords or OTPs into session records or logs.
- **Do not** grant an admin role from the login request body; permissions must come from authoritative policies/entitlements.
- **Do not** retain the pre-login session ID after authentication succeeds.
- **Do not** rely on stale responses from the account source when status could have changed in a high-risk window; apply version/freshness policies.

## 13. OIDC Authorization Code Flow: Creating an RP Session After SSO

**OpenID Connect (OIDC)** enables a Relying Party to authenticate identities via an OpenID Provider (OP). For modern web applications, the **Authorization Code Flow** combined with **PKCE** and transaction protections is the common pattern.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant RP as Relying Party
    participant OP as OpenID Provider
    participant SS as RP Session store
    B->>RP: Open protected page
    RP->>RP: Generate state, nonce, PKCE verifier
    RP-->>B: Redirect to OP with challenge and state
    B->>OP: Authorization request
    OP->>B: Authenticate + MFA per policy
    OP-->>B: Redirect to RP callback with code and state
    B->>RP: Callback(code, state)
    RP->>RP: Validate state against original transaction
    RP->>OP: Exchange code using verifier / client authentication
    OP-->>RP: Token response (incl. ID token as appropriate)
    RP->>RP: Validate issuer/audience/signature/nonce/time
    RP->>RP: Resolve subject, tenant, lifecycle, session policy
    RP->>SS: Create new application session ID
    RP-->>B: Secure cookie + redirect to app
```

### Key Verification Steps

1. **`state`**: randomly generated, bound to the initiating browser's transaction/session, single-use, preventing CSRF/account confusion in the callback flow.
2. **PKCE `code_verifier`/`code_challenge`**: RP retains the verifier per transaction and presents it on code exchange; prevents authorization code misuse by others.
3. **Issuer/endpoint binding**: the responding OP must match the configured issuer and client registration; prevents mix-ups across multiple IdPs.
4. **ID token validation**: verify signature/trusted keys, `iss`, `aud`, `exp` expiration, and flow-required claims; `azp` where applicable.
5. **`nonce`**: when `nonce` was sent in the authorization request, verify the matching `nonce` in the ID token; mitigates replay/mix-up of authentication evidence.
6. **Subject mapping**: use a stable `(iss, sub)`; email is merely an attribute that may change or remain unverified depending on policy.
7. **Authentication assurance**: inspect `auth_time`, `acr`, `amr` per contract if the application requires reauthentication/step-up.
8. **Account/lifecycle**: even if the OP authenticates successfully, the RP may still refuse session creation if the user is ineligible to access the application.
9. **New RP session**: once tokens are validated, create a separate cookie/session; do not arbitrarily use `id_token` as the session cookie.

**Do not treat an OAuth access token as login proof solely because decoding it yields a person's name.** OIDC uses ID tokens and client-bound authentication validation; access tokens have separate audiences/resources intended for resource servers.

### Transaction Data Must Be Protected

`state`, `nonce`, PKCE verifier, and redirect URI must be bound to a **specific login attempt** with short TTLs and single-use semantics. Avoid writing login-completing values into application logs or unintended URLs. Callbacks must prevent code reuse or matching responses against already-completed transactions.

## 14. SAML SSO: From Assertion to Service Provider Session

With **SAML 2.0**, the Service Provider (SP) receives a **SAML Response/Assertion** after the IdP authenticates the user. The SP must validate the assertion and create an application session only when trust conditions are met.

Key checks per profile/flow:

- **Issuer and metadata trust:** the issuing IdP must be a configured partner with trusted signing keys/certificates valid for the purpose.
- **Signature validation:** verify signatures on required elements per profile to prevent **XML Signature Wrapping**; the application must use the exact assertion that was verified.
- **Destination/Recipient/ACS:** the response arrives at the SP's proper Assertion Consumer Service endpoint.
- **`AudienceRestriction`:** the assertion is intended only for the permitted SP/audience.
- **`SubjectConfirmationData`:** `Recipient`, `InResponseTo`, and time bounds per flow.
- **`Conditions`:** `NotBefore`, `NotOnOrAfter`, and related constraints checked with reasonable clock skew.
- **Replay prevention:** track used assertion/response IDs within their validity window.
- **Identity mapping:** proper Subject/NameID format, stable mapping; never assume an email is an immutable ID.
- **JML/authorization:** is the account still permitted to use the application, and are entitlements still valid?
- **New SP session:** after validation, the SP issues a new application session ID; a SAML assertion is not a cookie sent on every request.

### Do Not Confuse IdP and SP Sessions

A SAML response can log the user into an SP without re-entering a password if the user already has an IdP session. **The SP session has its own TTL/revocation.** SAML Single Logout (SLO) should only be treated as an integration flow requiring testing against both sides' capabilities; **do not assume deploying SAML automatically synchronizes logout across all SPs**.

## 15. IdP SSO Sessions, RP Sessions, and Logout Propagation

In a multi-application environment, each party may manage sessions differently:

| Layer | Who Issues/Manages It? | Used For | Must Not Infer |
| --- | --- | --- | --- |
| **IdP session** | IdP | Enabling SSO/reauth at the IdP | RP logout automatically logs out the IdP |
| **RP/SP application session** | Each application | Maintaining the application's login context | IdP logout automatically revokes all RP sessions immediately |
| **OAuth access token** | Authorization Server | Accessing APIs with appropriate audience/scopes | Deleting the RP cookie automatically invalidates issued tokens |
| **Refresh token** | Authorization Server | Requesting new tokens under policy | UI logout always revokes every refresh token |
| **Privileged session** | PAM/PIM or admin app | Controlling privileged activity | Web user logout ends the PAM session |
| **Machine session/connection** | API gateway/mesh/DB | Authenticating workloads | Browser SSO governs mTLS clients |

A system may support **OIDC RP-Initiated Logout**, **Front-Channel/Back-Channel Logout**, or custom mechanisms to propagate logout events. Assurance depends on **actual integration, event delivery, mapped session identifiers, and SP/RP handling**.

### Back-Channel Logout Requires Accurate Correlation

If an RP receives a logout token/event from the OP, it must validate issuer, audience, signature, event type/claims, and match `sid` or subject per contract; revoke only RP sessions belonging to the right target. **Do not accept an unauthenticated HTTP request saying "logout user X"**, as that could become a tool to terminate other users' sessions.

## 16. MFA, Passkeys, Assurance, and Step-Up in Session Creation

**Multi-Factor Authentication (MFA)** and passkeys/WebAuthn typically raise authentication assurance. Applications must distinguish **proof of authentication level** from **permissions**.

A session may store `authenticatedAt`, authentication method indicators, and assurance from trusted sources. With OIDC, an RP may use `auth_time`, `acr`, or `amr` if the OP supports the contract accurately. **Do not fabricate `acr=MFA`** merely because the user visited a login page.

### Step-Up for Sensitive Operations

For example, a user has been logged in to the HR portal for 3 hours; when attempting bulk payroll export or granting admin roles, policy may require **recent reauthentication** or a stronger verification step. Flow:

1. API identifies a high-risk action/resource.
2. Check current authentication assurance level and freshness.
3. If insufficient, require step-up at the IdP or auth backend.
4. Verify the step-up result is **bound to the exact identity, session, and transaction**.
5. Update assurance/`auth_time` or issue a new session per policy.
6. Allow the operation only after additional authorization also Permits.

**Do not unlock all admin permissions just because a user completed MFA.** Step-up satisfies authentication conditions, while RBAC/ABAC/PBAC entitlements determine whether the operation is valid.

## 17. Session Lifetimes: Idle, Absolute, and Reauthentication

**Session expiration** has multiple layers that should not be conflated:

| Mechanism | Meaning | What Must Be Checked |
| --- | --- | --- |
| **Idle timeout** | Expires after a backend-defined period of inactivity | Which activities reset the idle clock? |
| **Absolute timeout** | Expires relative to session start or authentication | Never extended indefinitely by activity |
| **Authentication freshness** | Recency of identity verification | Step-up for sensitive operations |
| **Cookie expiration** | How long the client retains the cookie | Does not replace server-side expiration |
| **Access-token expiry** | Until when the token remains valid | Does not equate to RP session lifetime |
| **Refresh token lifetime** | Ability to continue obtaining tokens | Rotation/revocation and client storage |
| **PAM activation TTL** | How long elevated privilege stays active | Separate role/session from web session |
| **Workload credential TTL** | Validity of M2M token/certificate | Distinct from browser idle timeout |

**Illustrative** example: a portal has a 30-minute idle timeout, an 8-hour absolute timeout, and requires fresh authentication within 5 minutes before granting admin roles. These numbers **are not default policy**; risk levels, compliance obligations, and application UX may lead to different lifetimes.

### Sliding Expiration and Long-Running Requests

If sliding idle expiration is used, only **validly authenticated requests classified as genuine activity** should renew it. Do not let background polling or bot requests keep an admin session alive indefinitely beyond intent. For a long-running request, define **session/permission checks before starting, at sensitive milestones, and at commit** per policy.

## 18. Session Creation and RBAC/ABAC/PBAC Authorization

When an application creates a session, it may record a permission snapshot for optimization, but **must never treat that snapshot as immutable**. Permissions can change on Mover, Leaver, SoD review, role edit, or resource tenant transfer.

```text
authenticated session:
  identityId = id-1042
  tenantId = tenant-vn
  authnAssurance = MFA_VERIFIED
  createdAt = ...
  state = ACTIVE

request to API:
  action = payroll:export
  resource = payroll-report-2026-11
  resourceTenant = tenant-vn

PDP/PEP:
  validate session + lifecycle state
  evaluate role/ABAC policy for action/resource/tenant
  Permit or Deny
```

**RBAC** manages permission sets through roles; **ABAC** evaluates subject, resource, and environment attributes; **PBAC** organizes these rules into enforceable policies. Systems may combine these models.

### Tenant Isolation

A session bound to `tenant-vn` must not permit downloading `/tenants/tenant-sg/reports/42`. **The resource server must fetch the resource's real tenant from a trusted source**, compare it against the tenant authorized for the subject, and never trust a `tenantId` from URL/query or client-supplied role claims.

### Permissions Can Change Mid-Session

Someone holds the `FINANCE_APPROVER` role at login, then it is revoked at 10:00. If the server caches roles until the session expires 8 hours later, sensitive operations could continue being Permitted wrongly. Select **authorization freshness**, entitlement versioning/refresh, runtime policy evaluation, revocation events, or session invalidation depending on risk and platform capability.

## 19. Joiner: First Session Bound to Valid Account and Permissions

For a **Joiner**, the business sequence typically includes verifying employment/contract relationship, identity proofing/enrollment, account creation, entitlement provisioning, and permitting login at the right time.

Before creating the first session, the application/IdP must verify:

- Has the identity passed appropriate proofing and is the account active per start date?
- Is credential/MFA/passkey enrollment complete and are recovery methods protected?
- Has the account at the RP been provisioned, or is JIT account creation permitted by policy?
- Has the user been assigned tenant, roles, and application access per IGA/SCIM sources?
- Is self-signup or email-based account mapping prevented from matching the wrong person?
- Is `PENDING_START` blocked from full access until `effectiveAt`?

**JIT provisioning at login** can create a local user record if the RP supports it, but that is **account provisioning** and requires separate authorization/approval. **Do not grant high roles solely because the OIDC claim `email_verified=true` is present**; verifying email does not prove employment, entitlement, or tenant relationship.

### Cancelled Joiner

If HRIS cancels onboarding before the start date, scheduled account grants, pending invitations, and login transactions must be invalidated per the authoritative source. Do not issue a session simply because an invitation/reset link remains in email.

## 20. Mover: Old Sessions and Privilege Creep

**Mover** covers changing role, team, project, tenant, or legal entity. Sessions may already exist from before the change; old permissions must not persist merely because the user has not logged out.

Example:

```text
08:50  User logs in with role SALES_EXPORTER
09:00  HRIS Mover to Finance takes effect
09:02  IGA revokes SALES_EXPORTER, grants FINANCE_READER
09:05  Browser still holds RP session created at 08:50
09:06  User attempts API /sales/export
Expected: Deny even though session is still ACTIVE
```

Mechanisms that must coordinate:

1. Sync HRIS/identity lifecycle events carrying `sourceVersion` and `effectiveAt`.
2. Compute desired entitlements `toGrant/toRevoke/toKeep` based on the new role and SoD.
3. Remove SCIM Groups/direct grants/PAM eligibility on corresponding targets.
4. Update or invalidate authorization caches, session role snapshots, and JWT claims per platform capabilities.
5. Re-evaluate surviving sessions; optionally **revoke entire sessions** if permissions are very sensitive or tenant mappings changed.
6. Run negative tests on old APIs and read back effective permissions.

**Changing departments in HRIS does not automatically close all RP sessions.** Nor is logging out everywhere always required if application authorization checks current permission state properly; policy must choose the response level based on risk.

## 21. Leaver: New Session Creation Blocked, Old Sessions Handled

When someone becomes a **Leaver**, the goal is to **prevent new authentication and block use of existing sessions/credentials** within the policy-accepted remediation window.

| Layer | Action to Consider | Limitations |
| --- | --- | --- |
| **HRIS/contract** | Emit Leaver event with identity ID, version, and `effectiveAt` | Does not automatically update all apps immediately |
| **IdP account** | Disable account, block new logins, revoke IdP sessions/refresh tokens where supported | RP sessions may remain |
| **RP application** | Revoke local session IDs, login transactions, and RP-held refresh tokens | Requires locating by identity/account ID |
| **SCIM/Directory** | Disable User, remove Groups and entitlements per provider | Does not automatically invalidate self-contained tokens |
| **PAM** | Terminate privileged sessions, remove eligible/active assignments | Direct cloud grants may exist separately |
| **API/Resource server** | Check lifecycle/deny, token revocation, or TTL strategy | Depends on token semantics and PEP |
| **Service/account ownership** | Transfer ownership of creator-owned service identities | Do not accidentally delete valid production workloads |
| **Audit/reconciliation** | Verify no unauthorized active access remains | Never report complete solely from connector HTTP 200 |

**Do not wait for an access review campaign to approve a Leaver before blocking sessions.** Once the authoritative HRIS/contract source confirms the event, the deprovisioning workflow must execute per SLA.

### Stale JML Events and Rehire

A late-arriving old Mover/Joiner event **must not recreate sessions or permissions** after a newer-version Leaver. Rehire requires a new lifecycle generation/relationship, new policy, and proper credential enrollment; an old-generation session record must not be "resurrected" merely due to matching email.

## 22. Concurrent Sessions, Devices, and Session Management

A user may be logged in concurrently on a laptop, phone, and admin workstation. Session creation policy must address **whether multiple sessions are permitted**, count limits if needed, how sessions are displayed, and how to revoke one or all.

| Feature | Benefit | What Must Be Protected |
| --- | --- | --- |
| **Session inventory** | Users/security inspect active sessions | Never expose raw session secrets or overly sensitive fingerprints |
| **Revoke one session** | Sign out a lost device | Verify user owns the session or operator has authority |
| **Revoke all sessions** | Credential change / Leaver / incident | Not merely clearing the current browser cookie |
| **Concurrent session limits** | Reduce account exposure surface | Avoid races and breaking legitimate sessions arbitrarily |
| **Device metadata** | Identify suspicious sessions | User-Agent/IP are signals, not absolute identity proof |
| **Risk-based challenge** | Step-up when device/location/risk changes | Do not make decisions on IP alone |
| **Idle/absolute expiration** | Bound session window | Synchronize across nodes and cleanup |
| **Session anomaly alert** | Detect replay or unusual behavior | Respect privacy and manage false positives |

**Hard-binding sessions to IP** can cause unexpected logouts when users switch mobile networks, NAT, or proxies; if using IP/device signals, apply **risk-based policies** rather than treating them as absolute identity proof.

### Do Not Expose Bearer Tokens When Listing Sessions

A session management API should return metadata such as `sessionRecordId`, creation time, activity, status, and appropriate device info; **never return raw cookie values**. Knowing a session record ID must not default to permission to act on the user's behalf or revoke someone else's session.

## 23. Logout, Revoke, and Expire: Three Different Actions

**Logout** is ending a session initiated by the subject/application. **Revoke** is invalidating a session/credential by an authoritative decision. **Expire** is a session or token reaching its policy time limit.

```http
POST /api/session/logout HTTP/1.1
Cookie: __Host-app_session=<OPAQUE_RANDOM_VALUE>
X-CSRF-Token: <SESSION_BOUND_CSRF_TOKEN>
Content-Type: application/json

{}
```

The example is a **hypothetical application API**, not an OIDC/SAML standard endpoint. In cookie-based applications, logout mutates state and therefore needs CSRF defense per the system's mechanism. The backend must **revoke the server-side session**, then send an expired cookie with matching name/path:

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-app_session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

**Deleting the cookie in the browser is not equivalent to revoking the session on the server**; an attacker who stole the cookie still holds the secret. Conversely, revoking the server session is a stronger control, though independently issued access tokens or IdP/PAM sessions may still persist.

### Preventing Accidental Cross-Session Logout

`DELETE /sessions/{id}` or `revokeAll` APIs must enforce **actor–session object** authorization to prevent BOLA. When supporting logout across all devices after a password change or incident, clarify which RPs/IdPs/refresh tokens the action actually reaches, recording limitations and outcomes.

## 24. JWT Sessions vs. Server-Side Sessions: Choosing the Right Semantics

Some systems place claims into a **signed JWT** and use it as a self-contained session token. This avoids querying a session store on every request, at the cost of trade-offs.

| Criterion | Server-Side Opaque Session | Self-Contained Signed Session |
| --- | --- | --- |
| **Client holds** | Opaque random bearer ID | Token containing claims/signature |
| **Verification** | Lookup session store | Verify signature/issuer/audience/expiry |
| **Per-session revocation** | Change store state and deny at lookup | Requires denylist/version/introspection or waiting for expiry |
| **Role/lifecycle freshness** | Can read fresh policy per request | Claims may be stale until token expires |
| **State/scale** | Store HA, cleanup, caching must be managed | Key management, size, replay/revocation must be managed |
| **Client exposure risk** | Opaque ID is still a bearer secret | JWT is also a bearer secret; payload is usually readable |
| **Key changes** | Rotate session secrets/store independently | Signing key rollover/JWKS/certificate trust |
| **Debuggability** | Metadata stored server-side | Claims are easy to inspect but risk PII leakage if over-embedded |

**JWT payloads are typically only base64url-encoded rather than encrypted for confidentiality** in standard JWS; do not place passwords, other tokens, secrets, or unnecessary PII inside JWTs. Signing a token does not prevent reuse if stolen.

If an app needs **near-instant Leaver revocation**, relying solely on a long JWT `exp` is insufficient. You can use short-lived tokens paired with controlled refresh, entitlement/session version checks, denylists, or risk-based session lookups. Decisions must reflect real limitations rather than promising "instant revocation of all tokens" while verifiers still accept signatures until `exp`.

## 25. Browser SPA, BFF, and Mobile Applications

### Browser Single-Page Application (SPA)

An SPA can be viewed as a **public OAuth client** using Authorization Code + PKCE per configuration. If access tokens reside in the JavaScript runtime, **XSS can steal or abuse the token**; `localStorage`/`sessionStorage` lack `HttpOnly` protection. Architectures such as a **BFF keeping tokens server-side and issuing protected session cookies** can reduce exposure of bearer tokens in JavaScript.

**No architecture alone defeats all XSS/CSRF.** A BFF must protect cookies and CSRF while handling tokens server-side; an SPA using tokens directly needs an appropriate threat model, storage, and token lifetimes. Avoid tokens in URLs except required protocol parameters during callbacks, handled according to best practices.

### Mobile/Native Applications

Native apps typically store tokens or credentials in **OS secure storage** appropriate to the platform (Keychain/Keystore), using Authorization Code + PKCE and proper redirect URI/binding per security contract. Never embed a static client secret in a publicly distributed app and treat it as a trusted secret.

When a user logs out or is revoked on mobile, clean up local tokens and revoke server/refresh tokens; offline devices may only receive updates upon reconnecting. **Do not treat clearing app storage as proof that issued tokens are invalidated at the API.**

## 26. Distributed Session Stores, HA, and Consistency

When an RP runs multiple instances, session creation and lookup must operate consistently across **load balancers, regions, and failovers**.

Common options:

- **Centralized shared session store** (e.g., distributed cache/DB) with HA, TTL, and restricted access control.
- **Sticky sessions** with local state: simple, but loses sessions on instance restart and is hard to revoke cluster-wide.
- **Replicated session store**: requires understanding replication lag and the possibility of reading recently revoked sessions.
- **Signed/encrypted cookie sessions**: reduces server state, but requires key rotation and revocation design.
- **Hybrid**: signed token + central session generation/status or policy service.

### Races to Consider

1. User logs in at node A; the immediate next request hits node B **before the session record replicates**.
2. Logout/revoke at region A while region B reads stale cache.
3. Two requests refresh idle expiry simultaneously, overwriting newer state.
4. Reauthentication issues a new ID while an in-flight request with the old ID is still processing.
5. Leaver event reaches IGA first while the RP has not yet received the revocation notification.
6. Cleanup job deletes a new session record due to unsynchronized clocks or versions.
7. Older deployments use outdated signing or cookie encryption keys no longer accepted.

For sensitive operations, **sufficiently fresh state checks** or revocation fences are needed rather than long-lived caches. Eventual consistency limits must be measured by SLAs and tested, not masked with a UI `loggedOut=true` flag.

### Session Store Availability

If the backend cannot query the session store, **do not allow sensitive requests based on a "last known good session" indefinitely**. Fail-closed or fallback strategies must be designed and approved; users may need to log in again once the store recovers.

## 27. Service Identities, mTLS, and Workload Sessions

**Service accounts/machine identities** do not necessarily have browser sessions or `Set-Cookie`. A service may use:

- OAuth 2.0 **client credentials** to obtain an API-scoped access token.
- **mTLS client certificate** to prove workload identity over the TLS handshake.
- **Workload identity federation** to exchange a signed assertion for short-lived credentials/tokens.
- **Managed identity** provided by the platform.
- Database credentials/connection contexts governed separately per target capability.

In these cases, "session creation" may mean **establishing a connection context** or **issuing a token** after authenticating the service principal, rather than creating a human user session. Govern **issuer, audience, subject/SAN, tenant, environment, role, token TTL, and revocation** per protocol.

### Human Owner Leaver vs. Workload Leaver

An engineer who owns a service account leaving the company **does not automatically mean the workload must stop immediately** if the service retains a valid business duty; transfer ownership, review credentials, and audit operational permissions. When a **service is Retired**, remove trust, roles, tokens/credentials, and block new sessions/connections, even if a controller continues auto-rotating credentials.

### Avoid Using User Sessions for Backend Automation

Do not borrow an employee's cookie or refresh token to run long-lived batch jobs. When the employee becomes a Leaver or changes roles, the job can break or create attribution gaps. Use a **dedicated service principal with minimal scope, an owner, and an independent lifecycle**.

## 28. Delegation and Confused Deputy: User Session Is Insufficient for Downstream APIs

A backend sometimes calls another API **on behalf of a user**, such as a sales portal calling a report-export service. If the backend holds broad application permissions and checks only **the backend's own permissions**, it can become a **confused deputy**: an unauthorized user tricks the backend into performing an over-privileged action.

Distinguish between:

| Call Pattern | Trusted Identity | Required Controls |
| --- | --- | --- |
| **User session → RP** | Logged-in user's identity | Valid session + user action/resource authorization |
| **RP → downstream on behalf of user** | User/actor context + client/service identity | Delegation/token exchange with proper audience/scope and user authorization |
| **Service-to-service application permission** | Service principal | Service/resource, tenant, and action policy |
| **Privileged impersonation** | Authorized service acting as another principal | Approval/SoD, target principal scope, audit, and time limit |

**Never forward raw browser session cookies to downstream APIs** as a "universal access token." Each layer should have proper credentials and trust boundaries; downstream services need verified actor and scope per contract.

A valid employee session in tenant A must not cause a backend with broad cloud permissions to export data from tenant B. The PEP must enforce object-level authorization and trusted resource ownership sources.

## 29. Pseudocode: Creating a Server-Side Session After Authentication Completes

The pseudocode below emphasizes **new session IDs, lifecycle policy, TTLs, and auditing**; it is not framework-specific code.

```text
createAuthenticatedSession(authResult, clientContext):
    require authResult.verifiedByTrustedAuthenticator()
    require authResult.isFinalNotPartial()
    require authResult.identityAndTransactionAreBound()
    require authResult.notExpiredAndNotReplayed()

    identity = identityRegistry.resolveStableIdentity(
        authResult.issuer, authResult.subject
    )
    if identity == MISSING_OR_AMBIGUOUS:
        return DENY_IDENTITY_MAPPING

    current = authoritativeAccountState.read(identity.id)
    if current.lifecycleStatus in [LEAVER, DISABLED, BLOCKED]:
        return DENY_INELIGIBLE_IDENTITY
    if not sessionPolicy.allowsLogin(current, clientContext, authResult):
        return DENY_POLICY

    if sessionPolicy.requiresAdditionalMFA(authResult, clientContext):
        return STEP_UP_REQUIRED_WITH_TEMP_TRANSACTION

    newSecret = cryptoSecureRandomBytes(32)
    lookupKey = hmacProtectedLookup(newSecret)
    record = newSessionRecord(
        identityId=identity.id,
        accountId=current.accountId,
        tenantId=sessionPolicy.authorizedTenant(current),
        status=ACTIVE,
        authenticatedAt=authResult.authenticatedAt,
        createdAt=serverNow(),
        idleExpiresAt=sessionPolicy.initialIdleExpiry(),
        absoluteExpiresAt=sessionPolicy.absoluteExpiry(),
        assurance=authResult.verifiedAssurance,
        lifecycleGeneration=current.lifecycleGeneration
    )

    transaction:
        sessionStore.insertUnique(lookupKey, record)
        authenticationTransaction.markConsumed(authResult.transactionId)
        priorAnonymousSession.invalidateAuthenticationCapability()
        audit.appendWithoutSecrets("SESSION_CREATED", record.id, identity.id)

    return setSecureHostOnlyHttpOnlyCookie(
        name="__Host-app_session",
        value=base64Url(newSecret),
        path="/",
        secure=true,
        httpOnly=true,
        sameSite="Lax"
    )
```

### Implementation Details to Address

- **Atomic consumption:** login transactions must not be reusable; concurrent callbacks must handle idempotency/replay safely.
- **Session ID handling:** the cookie holds the secret; the store may retain a digest/HMAC with protected keys; never log secrets.
- **Trust mapping:** never auto-create local admin roles from email or cookie bodies.
- **Time source:** use trusted server time with a consistent clock policy.
- **CSRF token:** bind to the session/trusted CSRF mechanism, especially when state-changing APIs accept cookies.
- **Concurrent logins:** limit session counts and manage session inventory if required by policy.
- **Failure cleanup:** if the DB/audit transaction fails, never send a "logged-in" cookie when the session has not been validly saved.

**This is pseudocode**: an application does not necessarily share a single DB transaction between its audit log and session store. In real implementations, a transactional outbox and error handling can prevent issuing success before mandatory preconditions are met.

## 30. Pseudocode: Checking a Request After Session Creation

Proper session creation does not guarantee every API uses the session properly. Each request must pass **session validation** and **appropriate authorization**.

```text
authorizeRequest(rawCookie, action, resourceId, requestContext):
    sessionSecret = parseExpectedCookie(rawCookie)
    if not sessionSecret.hasValidEncodingAndLength():
        return UNAUTHENTICATED

    lookupKey = hmacProtectedLookup(sessionSecret)
    session = sessionStore.load(lookupKey)
    if session == NOT_FOUND or session.status != ACTIVE:
        return UNAUTHENTICATED

    now = serverNow()
    if now >= session.absoluteExpiresAt or now >= session.idleExpiresAt:
        sessionStore.revokeOrExpire(session.id)
        return UNAUTHENTICATED

    identity = identityRegistry.loadCurrent(session.identityId)
    if identity.lifecycleGeneration != session.lifecycleGeneration:
        return UNAUTHENTICATED_OR_REAUTH_REQUIRED
    if identity.status in [LEAVER, DISABLED, BLOCKED]:
        sessionStore.revoke(session.id)
        return UNAUTHENTICATED

    resource = trustedResourceStore.load(resourceId)
    if resource == NOT_FOUND:
        return NOT_FOUND

    if actionIsStateChanging(action):
        require verifiedCSRFProtection(requestContext, session)

    decision = authorizationEngine.evaluate(
        subject=identity.id,
        action=action,
        resource=resource,
        tenantScope=identity.currentEntitlements,
        authenticationAssurance=session.assurance,
        policyVersion=authorizationEngine.currentVersion()
    )
    if decision.effect != PERMIT:
        return FORBIDDEN
    if not canEnforceRequiredObligations(decision):
        return FORBIDDEN
    if not applyRequiredPreActionControls(decision, requestContext):
        return FORBIDDEN

    outcome = executeAuthorizedActionWithRequiredControls(resource, decision)
    if outcome.failedOrRequiresCompensation():
        audit.recordFailureAndEscalateSafely(outcome)
        return ERROR_AND_REMEDIATION_REQUIRED

    sessionStore.updateActivitySafely(session.id, now, session.absoluteExpiresAt)
    return outcome.response
```

**Note:** for actions with side effects, authorization and mandatory obligations must be checked and enforced **before or within the transaction executing the action**. If a post-action obligation fails, the backend must record the error and coordinate **compensation or incident handling**—it cannot "undo" external changes simply by returning `FORBIDDEN`. The pseudocode expresses general logic; real implementations require suitable execution ordering and atomicity.

**Do not rely on a single role check at login** if privilege creep or Leavers must be stopped during long sessions. Action–resource–tenant checks must occur on the backend or a trusted control plane.

## 31. Threat Model and Common Session Creation Mistakes

| Mistake / Risk | Example | Control |
| --- | --- | --- |
| **Session fixation** | Pre-login ID still accepted after login | Regenerate authenticated session ID |
| **Predictable session ID** | ID built from timestamp + username | CSPRNG and high-entropy secret |
| **Session hijacking** | Cookie leaked via XSS/proxy/logs | TLS, `HttpOnly`, `Secure`, redaction, anomaly detection |
| **Login CSRF** | SSO callback binds victim's browser to another account | OIDC `state` binding, `nonce`/PKCE, and transaction checks |
| **SAML replay/wrapping** | Reusing old assertions or unsigned assertions | Signature/profile/ID/replay validation |
| **OIDC token confusion** | Using ID token as API access token | Token purpose, issuer/audience validation |
| **Cross-tenant session** | Tenant A reads Tenant B resource | Object-level authorization and resource owner check |
| **MFA bypass** | Password-only transaction gets full session | Separate partial auth and verified step-up |
| **Stale role cache** | Admin role removed yet session still Permits | Entitlement version/cache invalidation/runtime policy |
| **Leaver residual session** | HR disables IdP yet app session remains | RP revocation and deny at PEP |
| **CSRF** | Browser auto-sends cookie to mutate data | CSRF token, Origin/`SameSite`, and safe endpoints |
| **XSS** | Same-origin script executes actions | Output encoding/CSP; `HttpOnly` reduces cookie theft |
| **JWT replay** | Stolen token used until `exp` | Short TTL, revocation strategy, replay/anomaly controls |
| **Weak cookie scope** | Wide `Domain` cookie affected by another subdomain | `__Host-`/host-only, `Secure`, `Path=/` |
| **Session store fail-open** | Cache error still grants admin rights | Fail-closed for protected operations |
| **Stale logout message** | IdP event with wrong subject logs out wrong user | Verify logout event/`sid` binding |
| **Unbounded sessions** | One account creates thousands of sessions | Rate limits, inventory, concurrency/risk policy |
| **Credential logging** | Raw cookie/session ID appears in audit | Secret redaction, restricted logs, and retention |
| **Shared machine/user session** | Batch job reuses an employee's cookie long-term | Dedicated service principal, credential lifecycle |
| **Clock/version race** | Old Mover re-grants permissions after Leaver | Source version, lifecycle generation, idempotency |

### Session Security Is Not Only in the Login Form

A system can create sessions securely yet still fail in **session lookup, API authorization, logout, refresh token storage, back-channel events, multi-region caches, or PAM sessions**. The threat model must cover the entire lifecycle, especially when identity status changes.

## 32. Session Creation Testing Matrix

Use synthetic identities/tenants in a sandbox and test negative paths; do not attempt to capture real user sessions.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| SC-01 | ACTIVE user authenticates validly, policy passes | New session ID and secure cookie created |
| SC-02 | Wrong password | No authenticated session created |
| SC-03 | Password right but MFA incomplete | Only restricted auth transaction exists; cannot call business APIs |
| SC-04 | Leaver/disabled user with still-valid credential | Refuse session creation |
| SC-05 | Account before Joiner effective date | Do not open permissions before `effectiveAt` |
| SC-06 | Pre-login cookie already exists | Rotate ID after login; old ID has no permissions |
| SC-07 | Session ID generated from predictable data | Tests/lint reject it |
| SC-08 | Cookie missing `Secure`/`HttpOnly` when required | Configuration test fails |
| SC-09 | `__Host-` cookie sets `Domain` or lacks `Path=/` | Configuration fails prefix requirements |
| SC-10 | `SameSite` cookie unsuitable for SSO callbacks | Test actual flow and CSRF controls |
| SC-11 | CSRF request to change email | Rejected |
| SC-12 | OIDC callback with wrong `state` | Do not create session |
| SC-13 | OIDC callback reusing code/transaction | Do not create new session from replay |
| SC-14 | ID token with wrong issuer/audience/signature | Do not create session |
| SC-15 | ID token `nonce` mismatch | Do not create session |
| SC-16 | Expired token or missing required claim | Do not create session |
| SC-17 | Duplicate email with different `(iss,sub)` | Do not merge identities/tenants |
| SC-18 | SAML assertion with wrong Audience/Recipient | Do not create session |
| SC-19 | Invalidly signed or replayed SAML assertion | Rejected |
| SC-20 | Session from unregistered IdP | Rejected per issuer policy |
| SC-21 | Regular user login calls admin API | Deny if lacking role/assurance |
| SC-22 | Valid step-up for right actor/session | Updates assurance in scope; does not grant out-of-policy roles |
| SC-23 | Session idle timeout elapsed | No longer accepted |
| SC-24 | Session absolute timeout elapsed despite activity | No longer accepted |
| SC-25 | Browser cookie remains but backend revoked | No longer accepted |
| SC-26 | Logout request missing CSRF protection | No state change when required by policy |
| SC-27 | Tenant A user tries Tenant B item | Deny without data leakage |
| SC-28 | Mover revokes export permission, old session alive | Export Denied |
| SC-29 | Leaver while RP session still active | Block APIs per SLA and revoke |
| SC-30 | Rehire with same email and new generation | Do not restore historical session/roles |
| SC-31 | IdP logout when RP lacks propagation support | Document limitation; do not claim full logout |
| SC-32 | Forged back-channel logout or wrong `sid` | Do not mis-revoke or accept forgery |
| SC-33 | Node A creates session, node B looks up | Succeeds per consistency design |
| SC-34 | Multi-region revocation with slow cache | Residual access detected and bounded |
| SC-35 | Session store unavailable | Protected actions do not fail-open |
| SC-36 | Stale JWT role claim after revoke | Apply runtime strategy; do not treat long `exp` as immediate revoke |
| SC-37 | Mobile app clears local token before backend revoke | Test detects residual token |
| SC-38 | Valid service mTLS cert without role | API Denies |
| SC-39 | Concurrent login/logout/renew | No orphaned sessions or resurrected revoked sessions |
| SC-40 | Raw session secret written to log | Security log test FAILS and triggers redaction |
| SC-41 | Admin session step-up freshness expired | Additional verification required |
| SC-42 | Reviewer/IdP group changes while user is logged in | Current role entitlements enforced properly |

**Test results must separate:** **authentication/transaction**, **session creation/cookie/store**, and **authorization/JML revocation**. A login test returning `200` cannot prove Session Management is secure. Cases where a target does not support immediate revocation must be marked **UNVERIFIED/RESIDUAL_RISK**, not auto-marked `PASS`.

## 33. Real-World Scenario: Mover and Leaver in a Multi-App SSO System

Suppose Company B operates an OIDC IdP, an HR portal `HR Portal`, a financial app `Finance SaaS`, IGA/SCIM, and PAM. Employee **Lan** has `identityId=id-1042`, `iss=https://idp.example.test`, and `sub=idp-subject-1042`; the system uses opaque RP sessions in cookies.

### Phase A — Joiner and First Login

HRIS confirms Lan joined Finance and the effective date has arrived. SCIM/IGA creates the account and groups per policy. Lan visits HR Portal, is redirected to the IdP, authenticates with a passkey, and satisfies required MFA conditions. The RP verifies OIDC `state`, PKCE, ID token (`iss`, `aud`, signature, expiry, `nonce` per flow), then maps `(iss,sub)` to `id-1042`.

HR Portal generates a new random session ID, saves it in the session store with idle/absolute expiry, and sends cookie `__Host-app_session` with `Secure; HttpOnly; SameSite=Lax; Path=/`. Lan opens the dashboard; the PEP checks the session and action/resource before returning data. **The SSO session at the IdP and the HR Portal session are two separate states.**

### Phase B — Logging Into an Additional Application

Lan opens Finance SaaS. Because an IdP SSO session already exists, the IdP can authenticate Lan without re-entering credentials, subject to assurance/freshness policies. Finance SaaS creates its **own separate session** after validating the SSO response. Logging out of HR Portal does not automatically guarantee Finance SaaS logs out.

### Phase C — Mover to Reporting Team

HRIS emits a Mover event with `sourceVersion=42`: Lan moves from payment processing to read-only reporting. IGA computes desired roles and removes `payment-approver`. Lan still holds the earlier HR Portal session. When the `payment:approve` API is called, the resource server checks current entitlements and **Denies**, even though the session remains `ACTIVE`. For high-risk privileges, policy may also revoke privileged sessions in PAM/Finance SaaS and require reauthentication.

If an application simply keeps old roles in an 8-hour JWT without state checking, that creates a **residual access window** that must be identified and reduced via token TTLs, revocation, or PEP policy.

### Phase D — Leaver

Lan leaves the company. HRIS emits a new-version Leaver event; the IdP disables the account/blocks new logins, while RP/SSO/PAM sessions and refresh tokens must be processed per integration. HR Portal revokes server-side sessions associated with `identityId=id-1042`. Finance SaaS receives provisioning/notifications to remove roles and handle sessions per provider capabilities.

**Do not wait for Lan to click Logout in every application.** Reconciliation verifies old APIs no longer Permit; tokens that cannot be revoked immediately are documented with **residual risk** and a clear SLA.

### Phase E — Rehire and Auditing

If Lan is rehired, the identity registry may link the historical person while incrementing `lifecycleGeneration` and requiring new policies/roles. The RP must not restore session records from the previous generation; stale JML events must not re-grant permissions. Auditing records **authentication event → RP session → authorization events → Mover/Leaver → revoke/readback → runtime denial**, without storing raw cookies.

**Conclusion:** proper session creation is not just successful login; it must verify **authentication source, IdP/RP boundaries, account state, and current permissions**, while providing mechanisms to terminate session validity when JML changes.

## 34. Common Mistakes When Designing Session Creation

**1. "With SSO, applications don't need session management."** RPs/SPs still typically maintain their own sessions, timeouts, and revocation.

**2. "An OIDC ID token can call any API."** ID tokens are for client authentication under OIDC, not access tokens for resource servers.

**3. "A valid password allows issuing a full session before MFA."** Keep a restricted transaction until authentication policy completes.

**4. "A session ID based on user ID is convenient and safe enough."** Use CSPRNG and an unguessable bearer secret.

**5. "Keeping the anonymous session ID after login is fine."** Easily introduces session fixation.

**6. "`HttpOnly` stops all XSS."** `HttpOnly` prevents direct cookie reads via JavaScript, not XSS making same-origin API calls.

**7. "`SameSite` is enough to drop CSRF protection."** `SameSite` is only one layer, dependent on cross-site context and browsers.

**8. "Cookie expiration means the backend auto-revokes all tokens."** Server-side sessions, access/refresh tokens, and IdP/PAM must be managed separately.

**9. "SSO logout means all applications log out instantly."** Requires back/front-channel/session integration and testing.

**10. "A validly signed JWT guarantees roles are always right."** Claims can be stale after Mover/Leaver.

**11. "Logging in gives admin because the IdP sent the admin group."** Map claims authoritatively and enforce action/resource, SoD, and tenant checks.

**12. "Disabling a Leaver account at the IdP is enough."** RP sessions, SaaS local sessions, API keys, and tokens may remain.

**13. "One shared session ID across all tenants is convenient for admins."** Prevent cross-tenant access and check resource ownership.

**14. "Only testing successful login is needed."** Negative tests are essential: bad tokens, fixation, replay, CSRF, revocation, and runtime denial.

**15. "Clearing cookies in the browser invalidates stolen cookies too."** Must revoke server-side or apply appropriate expiry/deny strategies.

**16. "Service accounts should keep browser cookies to call APIs."** Use workload identities/M2M tokens or scoped mTLS with dedicated owners.

## 35. Session Creation Implementation Checklist in the IAM Lifecycle

1. **Scope:** Have user logins, RP/IdP sessions, browser/mobile/API/M2M, and trust boundaries been identified?
2. **Authentication:** Are authenticated sessions created only after credential/MFA/SSO validation passes policy?
3. **Partial state:** Are pending login/step-up states separated from full sessions and blocked from calling business APIs?
4. **Identity mapping:** Are `(issuer,sub)`/stable IDs and tenant bindings used instead of relying on email as the sole key?
5. **JML gate:** Are Joiner effective dates, disabled/Leaver accounts, contract expiry, and lifecycle generations checked before login?
6. **OIDC:** Are `state`, PKCE, `nonce`, ID-token signature/issuer/audience/expiry, and transaction binding correct per flow?
7. **SAML:** Are signature, Destination/Recipient/Audience, time conditions, `InResponseTo`, and replay protection checked?
8. **Session secret:** Is the ID generated via CSPRNG with sufficient entropy, free of PII, and excluded from URLs/logs?
9. **Fixation:** Is the old anonymous session ID invalidated and a new ID issued after authentication?
10. **Cookies:** Are TLS, `Secure`, `HttpOnly`, appropriate `SameSite`, and host-only/`__Host-` used where suitable?
11. **CSRF/XSS:** Are CSRF token/origin checks, output encoding, CSP, and state-changing request controls in place?
12. **Session store:** Does it track record ID, identity, timestamps, assurance, status, revocation, HA, and TTL properly?
13. **Lifetimes:** Are idle, absolute, auth freshness, and token/refresh TTLs distinguished and server-enforced?
14. **Step-up:** Do admin/sensitive actions verify fresh authentication assurance and still-valid roles?
15. **Authorization:** Do all APIs check subject/action/resource/tenant at the PEP rather than relying solely on `ACTIVE` session state?
16. **Role freshness:** Do Mover/role revocations invalidate entitlement caches/role snapshots or sessions per risk?
17. **Leaver:** Is new session creation blocked, and are RP/IdP/PAM sessions and access tokens revoked per capability/SLA?
18. **SSO logout:** Is it clear which front/back-channel integrations exist, without promising global logout if missing?
19. **Multiple sessions:** Are session inventory, per-device management, and properly authorized revoke-all available?
20. **Session management API:** Is object-level authorization enforced against BOLA for viewing/revoking sessions?
21. **JWT:** Are signature/issuer/audience/`exp`, key rotation, and revocation strategies in place for self-contained sessions?
22. **Browser SPA/BFF:** Are tokens kept from unnecessary JavaScript exposure, with CSRF/XSS handled per architecture?
23. **Mobile:** Are tokens stored in OS secure storage, using PKCE, with backend revocation verified?
24. **Distributed state:** Are races, cache freshness, multi-region revocation, and fail-closed on store outages handled?
25. **Machine identity:** Are M2M OAuth/mTLS/federation used instead of employee session cookies for workloads?
26. **Delegation:** Do backends acting on behalf of users verify actor and service permissions to prevent confused deputy?
27. **Audit:** Are session record IDs and state-change events logged without raw cookies, tokens, or credentials?
28. **Monitoring:** Are login rate limits, session anomaly alerts, stale access, and Leaver active sessions monitored?
29. **Testing:** Are fixation, CSRF, replay, SSO token confusion, cross-tenant, Mover/Leaver, and residual tokens tested?
30. **Completion:** Do session creation, session usage, logout/revocation, and end-to-end JML each have separate evidence?

**Session creation is the step that establishes a controllable authentication context, not a decision granting all permissions.** By combining **secure session IDs, OIDC/SAML/IdP SSO with proper trust boundaries, cookie/CSRF/XSS protections, time limits, MFA/step-up, and action–resource authorization**, applications can serve legitimate requests without sacrificing revocability. Integrating with **Joiner–Mover–Leaver, SCIM, RBAC/ABAC, PAM, service identities, auditing, and reconciliation** ensures sessions are **created for the right subject, maintained under the right conditions, and cease opening permissions when the basis for access changes**.

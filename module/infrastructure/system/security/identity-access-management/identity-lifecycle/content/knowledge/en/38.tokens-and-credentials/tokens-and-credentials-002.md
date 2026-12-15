# Refresh Token Lifecycle in IAM Identity Lifecycle Management

## 1. What Is the Refresh Token Lifecycle?

**Refresh token lifecycle** is the end-to-end process of **issuing, storing, using, rotating, extending authorization sessions per policy, expiring, revoking, and verifying the status** of a refresh token in an OAuth 2.0/OIDC ecosystem.

A **refresh token** is a credential that an OAuth **authorization server (AS)** may issue to a client to request a **new access token** when the old access token expires or is no longer suitable, **without requiring the user to directly participate again in every token exchange**. Whether a refresh token is issued, how long it lasts, and whether it is rotated depend on the **client type, issuer policy, and applied protocol**.

For example: Linh logs into a task management application and grants the `tasks.read` permission. The application receives a short-lived access token and a protected refresh token. When the access token expires, the client sends the refresh token to the **token endpoint**; the AS validates the authorization session alongside current status and may issue a new access token.

A healthy lifecycle must answer:

- Who was issued the refresh token: which **subject, client, tenant, device/session, or grant**?
- Was the refresh token issued and stored appropriately for the client type?
- Is the refresh attempt valid with respect to **client binding, scope, risk, expiration, and current privileges**?
- If rotated, was the old token invalidated and how is the new token stored?
- Are **stolen-token replay** or legitimate request races detected?
- After Logout, Mover, Leaver, or account disable, are refresh token usage paths actually blocked?

**Core principle:** *Refresh success* does not mean the user is still permitted to perform every previous action; *revoking a refresh token* does not automatically invalidate all active access tokens or open application sessions immediately.

## 2. Distinguishing Refresh Tokens, Access Tokens, ID Tokens, and Sessions

| Artifact | Where Used? | Purpose | Key Point to Remember |
|---|---|---|---|
| **Access token** | Client sends to resource server/API | Proves granted access rights to an API | API must validate the token and authorization against the resource |
| **Refresh token** | Client sends to authorization server token endpoint | Requests a new access token under an eligible grant | **Never send refresh tokens to resource APIs** |
| **OIDC ID token** | OIDC client | Conveys end-user authentication details to the client | Do not use as an API bearer access token |
| **Authorization code** | Client exchanges at token endpoint | Proves one-time completion of authorization flow | Short-lived, single-use, typically paired with PKCE |
| **IdP browser session** | Browser and IdP | Maintains login state at the IdP/SSO | Not a refresh token |
| **Application session** | Browser and application | Maintains login state within the application | May have its own independent lifecycle |
| **Device session/grant** | AS/client by design | Binds granted permissions to a device or instance | May hold its own refresh token |
| **Service credential** | Machine/workload | Authenticates workload to issuer/target | Not a refresh token by default |

### 2.1. Access Tokens Typically Have Shorter Lifetimes

Access tokens are usually configured to be short-lived to limit the abuse window if leaked. Refresh tokens may live longer to preserve user experience, making **the sensitivity of a refresh token typically very high**: an attacker could request multiple access tokens while the grant remains valid.

### 2.2. Refresh Tokens Are Not Necessarily JWTs

An AS may use an **opaque random token**, a JWT, or an internal format. Clients should **treat refresh tokens as opaque strings**, rather than inferring permissions, expiration dates, or subject by decoding them client-side. Exact behavior is governed by the issuer and protocol contract.

## 3. Role of Refresh Tokens in IAM and JML

In an IAM system, refresh tokens sit between the **initial entitlement decision** and **continued privilege usage**.

- **Joiner:** After proofing, account creation, and entitlement approval, a user can log in and receive appropriate grants.
- **Mover:** Changing department, role, or project must affect the privileges of **subsequently issued access tokens**; if the entitlement source has ended, maintaining grants against policy must be blocked.
- **Leaver:** When a relationship ends, disabling the ability to obtain new access tokens via refresh tokens is part of offboarding.
- **Access request/recertification:** A REVOKE decision must result in actual privileges and affected tokens/sessions being handled per policy.
- **IdP/SSO:** IdP login, app session, access token, and refresh token have **related but non-identical** lifecycles.
- **SCIM:** Synchronizes Users/Groups and account status; not a standard protocol for revoking refresh tokens.
- **RBAC/ABAC/PBAC:** Roles and policies must be re-applied when issuing or enforcing privileges depending on architecture, avoiding privilege creep.

**Do not treat the continued existence of a refresh token as proof that employment or business privileges remain valid.**

## 4. Architectural Components of a Refresh Token Flow

```mermaid
flowchart TD
    USER["End user"] --> CLIENT["OAuth/OIDC Client: Web, BFF, Mobile"]
    CLIENT -->|"Authorization + PKCE"| AS["Authorization Server / IdP"]
    AS -->|"Access token + optional refresh token"| CLIENT
    CLIENT -->|"Access token"| API["Resource Server / API"]
    CLIENT -->|"Refresh token at token endpoint"| AS
    AS --> GRANT["Grant/session + refresh token state"]
    HR["HRIS / Joiner-Mover-Leaver"] --> IAM["IAM / IGA / Policy"]
    IAM --> GRANT
    IAM --> API
    AS --> AUD["Issuance / rotation / revocation audit"]
    API --> AUD
    GRANT --> REC["Token/session reconciliation"]
    REC --> AUD
```

Each actor has distinct responsibilities:

| Component | Responsibility |
|---|---|
| **Resource owner / end-user** | Owns the privileges and may consent per flow/policy |
| **OAuth client** | Uses access tokens and protects refresh tokens |
| **Authorization server** | Authenticates clients/grants, issues and revokes tokens |
| **Resource server** | Verifies access tokens, checks API authorization |
| **IAM/IGA** | Computes desired entitlements, lifecycle, and policies |
| **HRIS/VMS** | Authoritative source of employment/sponsor relationships |
| **Session/token store** | Stores grant state, token families, and expiry per design |
| **Security/Audit** | Detects risk, traces activity, and drives incident response |

**Do not assume the AS and API share the same database or that every API call queries the refresh token store.** Resource servers typically never see refresh tokens.

## 5. Where Are Refresh Tokens Issued in Authorization Code + PKCE?

In a modern user-facing flow, the client uses the **Authorization Code flow with PKCE** to prove that the code exchange matches whoever initiated the request.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as OAuth Client / BFF
    participant AS as IdP / Authorization Server
    participant API as Resource API
    U->>C: Open application
    C->>AS: Authorization request + PKCE challenge
    AS->>U: Authenticate + policy/consent if required
    U-->>AS: Complete authentication
    AS-->>C: Authorization code
    C->>AS: Code + PKCE verifier (+ client authentication if confidential)
    AS->>AS: Validate code, PKCE, client, redirect and grant
    AS-->>C: Access token + optional refresh token
    C->>API: Access token
    API-->>C: Authorized response
    Note over C,AS: Later, when access token needs renewal
    C->>AS: Refresh grant with protected refresh token
    AS-->>C: New access token (+ rotated refresh token if issued)
```

### 5.1. Does PKCE Protect the Refresh Token After Issuance?

**PKCE protects the authorization code exchange**, which is especially helpful for public clients. PKCE **does not protect the refresh token after the client receives it**. The refresh token still requires secure storage, binding, rotation/replay detection, or sender-constraining by design.

### 5.2. Not Every Login Receives a Refresh Token

The AS may **decline to issue a refresh token** based on policy, grant type, application, duration, risk level, or unmet conditions. Clients must handle the absence of a refresh token by re-requesting authorization when needed, rather than assuming every `token response` includes this field.

## 6. Issuance Conditions and Consent

A refresh token issuance policy needs to define:

1. Valid **client registration** and permitted grant types.
2. Client type: public or confidential.
3. User/account/grant remains active and permitted access.
4. Scopes/resources granted to the subject.
5. Authentication assurance and MFA/step-up requirements.
6. Consent or authorization basis per application and policy.
7. Trust of device, application, or client instance if applicable.
8. TTL, inactivity timeout, and maximum session duration.
9. Rotation, reuse-detection, or sender-constraining strategy.
10. Revocation conditions on logout, risk events, and lifecycle transitions.

### 6.1. OIDC `offline_access`

In OIDC, the `offline_access` scope relates to requesting access when the end-user is not present, but **is not a guarantee** that every provider will issue a refresh token. Consent and specific conditions must follow the OIDC specification and the issuer's policy.

### 6.2. Consent Differs from Current Authorization

That a user consented in the past does not mean today's policy must continue granting `admin`. The AS must enforce current grant limits and active policies; the Resource API still checks actual permissions.

## 7. Public Clients, Confidential Clients, and Protection Models

| Client Type | Example | Refresh Token Custody Characteristics |
|---|---|---|
| **Confidential server-side client** | Web backend/BFF | Can keep refresh tokens in a server-side secure store |
| **Public browser client** | JavaScript SPA | Has no truly secret client secret; must address XSS, rotation/binding, and browser policy |
| **Public native client** | Mobile/desktop app | Can use OS secure storage/key binding; never embed static client secrets |
| **Device app** | Smart TV/user CLI | Needs credential protection on device, separate lifecycle |
| **Service-to-service client** | Daemon/workload | Typically uses client credentials or workload identity; does not receive refresh tokens by default |

### 7.1. Confidential Clients Must Authenticate on Refresh

The authorization server must enforce client authentication suited to the registered client, such as `client_secret_basic`, `private_key_jwt`, or mTLS. Never accept client A's refresh token submitted with client B's credentials.

### 7.2. Public Clients Cannot Hold Long-Lived Shared Client Secrets

A client secret hardcoded in an SPA or mobile binary **does not become a trusted secret**. Public clients must be designed using issuer-supported options such as PKCE, refresh token rotation, or sender-constraining, along with appropriate storage.

## 8. Refresh Token and Token Family State Machine

```mermaid
stateDiagram-v2
    [*] --> NOT_ISSUED
    NOT_ISSUED --> ISSUED: Grant authorized
    ISSUED --> ACTIVE: Stored and accepted
    ACTIVE --> ROTATION_PENDING: Valid refresh presented
    ROTATION_PENDING --> ROTATED: New refresh token issued
    ROTATED --> INVALIDATED: Old token no longer usable
    ROTATED --> ACTIVE: New token becomes active
    ACTIVE --> IDLE_EXPIRED: Inactivity limit exceeded
    ACTIVE --> ABSOLUTE_EXPIRED: Absolute grant/token limit reached
    ACTIVE --> REVOKED: Logout / lifecycle / risk action
    INVALIDATED --> REUSE_DETECTED: Old token replayed
    REUSE_DETECTED --> FAMILY_REVOKED: Policy revokes token family/grant
    IDLE_EXPIRED --> [*]
    ABSOLUTE_EXPIRED --> [*]
    REVOKED --> [*]
    FAMILY_REVOKED --> [*]
```

This is a **conceptual model**: in implementations with rotation, the `ACTIVE` state after exchange represents the **new token**, not the old token coming back to life. Reuse handling, grace windows, and family revocation depend on policy/provider.

### 8.1. Three Distinct State Levels

- **Individual token:** a specific token that is valid, used, revoked, or expired.
- **Token family/grant:** the rotation chain belonging to one authorization grant/client/subject.
- **User/application session:** an SSO or app session that may exist independently of tokens.

Do not store a single boolean `isLoggedIn` to infer all three.

## 9. Refresh Token Binding: Who Does the Token Belong To?

An AS should bind a refresh token to **the grant and client it was issued for**, along with necessary policy context.

| Binding | Meaning |
|---|---|
| `issuer_id` | Authorization server that issued the token |
| `subject_id` | User/principal granted access |
| `client_id` | Client that received the refresh token |
| `grant_id` | Specific authorization grant |
| `tenant_id` | Organizational/data scope if applicable |
| `device_or_instance_id` | Session/device binding when platform supports it |
| `approved_scopes` | Consented/approved scopes |
| `resource_indicators` | Permitted resource servers if applicable |
| `created_at` / `last_used_at` | Grant timestamps |
| `absolute_expires_at` / `idle_expires_at` | Lifecycle limits |
| `family_id` / `generation` | Rotation/reuse tracking |
| `sender_key_binding` | DPoP/mTLS when sender-constraining is enabled |

### 9.1. Do Not Rely Solely on Email or Username

Emails can change or be reused. Tokens must bind to a **stable ID and specific grant**, not just a display name. Accounts across different tenants must be distinguished.

### 9.2. New Scopes Must Not Exceed Granted Privileges

A refresh token is not a mechanism to automatically add `payments.write` to a grant simply because the client sent a broader scope. The AS must verify that requested scopes fit the grant and policy, typically allowing only scopes equal to or **narrower than** the initially granted scopes per protocol rules.

## 10. Secure Token Issuance

A refresh token should be difficult to guess or forge, with a governed lifecycle.

- Token value has sufficient entropy if it is a random bearer token.
- Issue only over a TLS-protected token endpoint.
- Do not put tokens into query strings, URLs, redirects, or analytics.
- Bind tokens to the client and grant.
- Use rotation or sender-constraining suited to client type and risk.
- Store state/token family to handle revocation and reuse if using rotation.
- Enforce inactivity and absolute lifetimes per policy.
- Do not write raw tokens into audits/logs.
- Do not issue refresh tokens when the current grant is invalid.
- Apply rate/abuse limits at the token endpoint.

### 10.1. Storing Tokens at the Authorization Server

The AS can store a **hash/HMAC of opaque tokens** instead of plaintext values to verify tokens presented by clients. Index design, HMAC key protection, server key rotation, and timing-leak-resistant comparison must be implemented properly.

**Do not treat using JWTs for refresh tokens as a reason to drop all server-side state** if the system needs to revoke a grant, detect reuse, or disable accounts immediately.

## 11. Storing Refresh Tokens in Confidential Server-Side Clients

For web backends/BFFs, a common approach is storing refresh tokens in a **server-side secret/session store**, so the browser never directly holds long-lived bearer credentials.

### 11.1. Key Requirements

1. Only trusted backend components can access refresh tokens.
2. Secret stores are encrypted and permissioned by app/tenant/session.
3. Tokens do not appear in HTML, URLs, logs, traces, or exceptions.
4. The browser holds only a protected session cookie by design.
5. Cookies should use `Secure`, `HttpOnly`, appropriate `SameSite`, and narrow cookie scope.
6. Implement **CSRF protection** when the application relies on cookies for sensitive actions.
7. The backend serializes/synchronizes refreshes across multiple requests sharing a session.
8. Logout and session expiry are linked to refresh-token revocation per policy.
9. Provide mechanisms to detect/revoke hijacked sessions.
10. Store token/rotation metadata without exposing plaintext to support staff.

### 11.2. HttpOnly Cookies Do Not Neutralize XSS

`HttpOnly` stops JavaScript from directly reading the cookie, yet malicious code running within the origin can still **send authenticated requests** or act on the user's behalf unless the application prevents XSS and enforces authorization checks. Proper CSP, output encoding, input validation, CSRF design, and backend checks are required.

## 12. Refresh Tokens in SPA/Browser Clients

A browser-only SPA is a **public client** and cannot hold a long-term confidential client secret. Refresh token management must account for JavaScript risks and actual authorization server support.

### 12.1. Three Commonly Considered Architectures

| Architecture | Where Is the Token? | Trade-offs |
|---|---|---|
| **Backend for Frontend (BFF)** | Refresh token at the backend | Reduces token exposure in JS; adds server/session/cookie security |
| **SPA directly holds tokens** | Browser memory or browser storage | Simpler deployment, but must defend against XSS and token theft |
| **Token-mediating backend** | Backend holds refresh token; frontend receives access token by design | Requires controlling frontend exposure and backend trust |

There is no advice that “just storing in localStorage is enough.” `localStorage` and `sessionStorage` are accessible by same-origin JavaScript; XSS payloads can read tokens stored there.

### 12.2. Controls When the Browser Receives Refresh Tokens

- Public-client security requirements and aligned AS policies.
- Rotation or sender-constraining per trust model.
- Clear absolute/inactivity expiry.
- Mitigate XSS via CSP, Trusted Types where supported, and avoid untrusted code.
- Do not put tokens into URLs or transmit via `postMessage` without origin validation.
- Do not log tokens in analytics/error monitoring.
- Handle multiple tabs/concurrent refreshes.
- Provide a way to revoke grants and force re-auth on reuse/expiry.

**DPoP does not fully protect if an attacker can execute JavaScript in the same origin and use the signing key within the runtime.** It helps curb external replay of stolen tokens, but does not replace XSS controls.

## 13. Native/Mobile/Desktop Clients

For native apps, use an appropriate flow such as **Authorization Code + PKCE** via the browser/OS authorization session, without embedding a shared client secret inside the binary.

### 13.1. Storing and Binding Refresh Tokens

- Prefer OS secure storage (Keychain/Keystore or equivalent).
- Isolate by user profile and app installation where possible.
- Do not sync tokens to unauthorized backups/cloud storage.
- Do not store in plaintext preferences, clipboard, or debug logs.
- Scope tokens to client, audience, scopes, and grant.
- Consider hardware-backed keys or sender-constraining when supported by issuer/client.
- Handle lost devices, OS resets, app uninstalls, and remote session revocation.
- Avoid assuming app uninstall means the issuer revoked the token.

### 13.2. Re-Authentication Must Be a Normal Path

When a refresh token is expired/revoked or device binding is invalid, the client must **clear local credentials and redirect to a valid authorization flow**, rather than retrying indefinitely with the old token.

## 14. Refresh Grant: HTTP Request and Response

An OAuth 2.0 refresh request uses the token endpoint with `grant_type=refresh_token`, typically sending parameters as `application/x-www-form-urlencoded`.

Example with a confidential client using client authentication (credentials redacted):

```http
POST /oauth2/token HTTP/1.1
Host: login.example.org
Authorization: Basic <redacted-client-authentication>
Content-Type: application/x-www-form-urlencoded
Accept: application/json
Cache-Control: no-store

grant_type=refresh_token&refresh_token=<redacted-refresh-token>
```

Illustrative AS response with **refresh token rotation**:

```json
{
  "access_token": "<redacted-new-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "tasks.read",
  "refresh_token": "<redacted-new-refresh-token>"
}
```

### 14.1. Points That Must Not Be Overlooked

- Send refresh tokens only to the **correct AS token endpoint**, never to resource APIs.
- Enforce TLS and client authentication according to the registered client type.
- Never log raw request bodies because they contain refresh tokens.
- Validate response status, token type, expiry, and relevant metadata.
- Upon receiving a new refresh token, the client must **durably replace the old token**, avoiding parallel retention outside policy.
- Some ASs issue a new access token **without issuing a new refresh token**; the client keeps the current token per contract rather than assuming every refresh rotates.
- Clients must not artificially extend grants if the AS returns `invalid_grant` or requires re-login.

### 14.2. Refresh Is Not an Authorization Request

Refresh grants usually occur at the token endpoint **without requiring a browser redirect** at that moment. If new MFA/consent is required, the AS may reject the refresh or require another flow depending on product/policy; the client must handle this with interactive authorization when needed.

## 15. What Does the Authorization Server Check on Refresh?

An AS may evaluate logic in this conceptual order:

1. Authenticate the client if required by client type.
2. Look up and validate the presented refresh token.
3. Verify the token belongs to the **right client and grant**.
4. Verify it is not revoked, expired, reused, or past limits.
5. Verify sender-binding (mTLS/DPoP) if applied.
6. Verify user/client/grant remains eligible.
7. Check lifecycle, tenant, session, policy, and relevant risk events.
8. Do not issue beyond permitted scopes/resources.
9. Mint a new access token with valid permissions per design.
10. If rotating, **atomically** replace the refresh token and invalidate the old one.
11. Log audit metadata events and return a response without sensitive caching.

### 15.1. Do Not Re-Issue Revoked Roles

If Linh's account once held `finance.export` yet she moved to another team, the AS/API must not let refresh preserve the old permission against policy. In particular, clearly design **whether role claims are recomputed from current sources or cached up to a certain boundary**.

### 15.2. Authorization Checks Do Not Stop at the AS

Even when the AS issues an access token with valid claims, the API must enforce **resource-level authorization**. A `tasks.read` scope does not automatically permit reading tasks of another tenant or project.

## 16. What Is Refresh Token Rotation?

**Refresh token rotation** is the mechanism of issuing a **new refresh token** when a client successfully uses the current refresh token, and rendering the **just-used refresh token invalid**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant DB as Grant / Token-family Store
    C->>AS: Refresh using R0
    AS->>DB: Check R0 active and bound to grant/client
    DB-->>AS: Valid generation 0
    AS->>DB: Atomically invalidate R0; register R1
    DB-->>AS: Committed generation 1
    AS-->>C: Access token A1 + refresh token R1
    C->>C: Persist R1 securely, replace R0
    C->>AS: Refresh using R1 later
    AS->>DB: Invalidate R1; register R2
    AS-->>C: Access token A2 + refresh token R2
```

### 16.1. Why Is Rotation Useful?

If R0 is stolen and **two parties use the same R0**, or an attacker uses R0 after the client has exchanged it for R1, the AS can detect **reuse of an invalidated token**. This is a signal of suspected token theft/replay.

### 16.2. Rotation Does Not Prevent All Exposure

If an attacker steals R1 **before** the client uses it or compromises the entire app session, the attacker can use R1 first. Rotation helps **reduce replay and detect anomalies**, but does not guarantee immunity against hijacking.

## 17. Token Family, Generation, and Reuse Detection

An AS may group a sequence of refresh tokens into a **token family** belonging to the same authorization grant/device/client. Each rotation creates a new generation.

```text
Grant G-201 / Client C-10 / Subject I-1042
    R0 --rotate--> R1 --rotate--> R2 --rotate--> R3
    X              X              X              ACTIVE

X = used token, no longer accepted
```

### 17.1. When R1 Is Re-Presented After R2 Was Issued

The AS can detect `REUSE_DETECTED`. Per protective policy, the AS may **revoke the entire token family or grant**, forcing the client/user to re-authorize, because the AS typically cannot know for certain which request came from the legitimate client versus the attacker.

### 17.2. Detecting Reuse Does Not Prove an Attack with Certainty

Other sources of `reuse`:

- Two browser tabs refreshing simultaneously.
- Two server instances sharing a session store without locking.
- Losing the response after the AS already rotated R0 to R1.
- Automatic HTTP retries resending R0.
- A mobile app restoring old state from a backup.

You must **design concurrency and recovery** to reduce false positives, without weakening replay detection by accepting old tokens indefinitely.

## 18. Race Condition: Two Requests Refreshing Simultaneously

Suppose a user opens two tabs A/B, both detect the access token is about to expire, and both read refresh token R0.

```mermaid
sequenceDiagram
    autonumber
    participant A as Tab A
    participant B as Tab B
    participant AS as Authorization Server
    participant S as Client state / Coordination
    A->>S: Read R0
    B->>S: Read R0
    A->>AS: Refresh R0
    AS-->>A: A1 + R1 (R0 invalid)
    B->>AS: Refresh R0
    AS-->>B: invalid_grant / reuse detected
    Note over A,B: Without coordination, legitimate app can appear to replay old R0
    A->>S: Persist R1
    B->>S: Observe session refresh result or re-authenticate
```

### 18.1. Ways to Reduce Client-Side Races

- **Single-flight:** multiple requests needing a new token wait on a single refresh operation.
- **Per-session lock:** BFF/server cluster allows only one refresh per grant at a time.
- **Atomic compare-and-swap:** update the refresh token only if the version still matches.
- **Cross-tab coordination:** browser clients need safe coordination across tabs when applicable.
- **Persist new token before releasing waiters:** do not signal completion until R1 is safely saved.
- **No blind retry of old token:** avoid turning a timeout into a reuse event.

### 18.2. Grace Window: Security Trade-Off

Some providers may support a **brief tolerance window** for network/race conditions. It must have strict bounds, replay protection, and not turn old tokens into long-lived reusable credentials. **Never assume every authorization server has a grace window.**

## 19. Response Lost After AS Already Rotated: How to Handle?

A difficult failure mode is:

```text
Client sends R0 -> AS validates -> AS invalidates R0 and issues R1
                                      |
                                      +--> Network response lost
Client only has R0; AS considers R0 used
```

### 19.1. Why Are Blind Retries Dangerous?

If the client resends R0, the AS may treat it as **reuse** and revoke the family. If the client retries infinitely, it both increases load and fails to recover R1.

### 19.2. Strategies Based on System Capabilities

- Use an **idempotent refresh protocol/transaction identifier** if securely supported by the issuer.
- Use a BFF/session coordinator to reduce duplicate requests.
- Persist R1 immediately upon successful response.
- On ambiguous outcomes, check session/token status via issuer-provided APIs, if available.
- When safe recovery is impossible, **re-authenticate** rather than reusing R0 indefinitely.
- Monitor abnormal `invalid_grant` rates and distinguish attacks from network failures.

**Do not self-design a mechanism that returns a new refresh token from an old request** without strict client/grant binding and anti-replay guarantees.

## 20. Absolute Lifetime, Idle Lifetime, and Session Lifetime

A refresh token may be subject to multiple time limits:

| Limit | Meaning |
|---|---|
| **Token expiration** | A specific token value becomes invalid after its deadline |
| **Absolute grant lifetime** | An authorization grant/token family cannot extend past a fixed cap |
| **Idle/inactivity timeout** | Expires if no valid refresh occurs within a given interval |
| **Device/session lifetime** | Session bound to a device or client instance has its own limit |
| **SSO session lifetime** | IdP login session may terminate under an independent policy |
| **Access token lifetime** | Issued access token is no longer accepted after its deadline |

### 20.1. Can Rotation Extend Lifetime?

Depends on issuer policy. Some systems **reset idle expiry** on valid refresh while keeping **absolute expiration fixed**. If every rotation resets the absolute limit unboundedly, a user could keep a grant indefinitely; this must be evaluated against risk and policy.

### 20.2. Do Not Pick One Universal TTL for Every Context

A payroll app, a typical mobile app, and a production admin session carry different risks. TTL, reauthentication, step-up, and session duration must be defined by **IAM risk policy**, rather than claiming every refresh token “must live 30 days.”

### 20.3. Unsynchronized Clocks

The AS requires reliable time, and resource servers must handle clock skew per policy. Clients should use `expires_in` and AS metadata to refresh proactively, rather than deciding a token remains valid forever due to an inaccurate local clock.

## 21. SSO Sessions, Application Sessions, and Refresh Tokens Are Not Identical

A user may:

- Have logged out of the portal while the IdP SSO session remains alive.
- Have an expired IdP session while the app still holds a valid refresh token per policy.
- Have a revoked refresh token while the current access token has not yet expired.
- Have cleared the app cookie session while tokens remain on another device.
- Have multiple device sessions and multiple token families for the same account.

### 21.1. Logging Out of One Application

Depending on architecture, logout may:

1. Clear the app session and cookies.
2. Revoke associated refresh tokens/grants.
3. Invalidate access tokens or shorten continued usability.
4. Invoke OIDC logout mechanisms if supported and needed.
5. Block new app sessions via policy.
6. Avoid logging out all devices if only current-device logout was requested.

### 21.2. Global Logout vs. Single Logout

**Global sign-out** is a different operation from **logging out of a single app/device**. IdPs, OIDC front-channel/back-channel logout, and SaaS local sessions have varying implementations and limitations. Define **exact scope**, never claiming a single action terminated every session beyond what can be verified.

## 22. Which Events Require Revoking or Re-Evaluating Refresh Tokens?

| Event | Action to Consider |
|---|---|
| User logs out | Revoke family/current grant per logout scope |
| User selects “logout all devices” | Revoke associated grants/device sessions |
| Password reset after incident | Revoke/re-auth per security policy; do not assume all issuers behave identically |
| MFA reset or assurance downgrade | Evaluate grants requiring MFA/step-up |
| User account disabled | Block new refreshes; handle access/sessions per risk |
| HRIS Leaver | Revoke applicable grants and target privileges upon effective time |
| Mover changes role/project | Re-evaluate scopes/claims; revoke grants lacking basis |
| Access review decides REVOKE | Link remediation to dependent grants/tokens |
| Device lost/compromised | Revoke device-bound grants, sessions, and credentials |
| Refresh token reuse detected | Revoke family and alert per policy |
| OAuth client secret compromise | Protect client auth; evaluate issued grants/tokens |
| Client disabled/decommissioned | Block refresh/issuance and revoke grants |
| Consent withdrawn | Revoke or reduce grant per policy |
| Risk anomaly | Enforce reauthentication/step-up, restrict token issuance |

### 22.1. Selectivity Matters

If Linh only leaves project P1 while staying with the company and keeping P2 permissions, logging her out of every app is unnecessary. However, grants with P1 scope must stop issuing access tokens with P1 privileges.

### 22.2. Revocation Must Target the Right Tenant and Grant

A user may use the same client across multiple tenants or devices. Accurately identify **grant/device/tenant** to avoid over-revoking or missing targets.

## 23. Sender-Constrained Refresh Tokens: mTLS and DPoP

Traditional bearer refresh tokens carry a risk: **anyone holding the token can use it** unless otherwise bound. One way to reduce replay is **sender-constraining**, requiring the presenter to prove possession of a bound key/credential.

### 23.1. Two Typical Models

- **mTLS sender-constrained tokens:** the client proves possession of the bound certificate's private key; the issuer/resource server enforces binding per protocol/configuration.
- **DPoP (Demonstrating Proof of Possession):** the client signs a DPoP proof with a private key so the AS/API checks that the token binds to the public-key thumbprint and appropriate request context.

### 23.2. Items to Verify

| Control | Rationale |
|---|---|
| Issuer and client/grant | Token cannot be used at another AS/client |
| Proof signature and public-key binding | Proves possession of the right key |
| Method/URI binding | Reduces using proofs for other target requests |
| Time/`jti`/nonce per protocol | Reduces proof replay |
| Scope/audience | Prevents expanding rights to other resources |
| TLS/transport trust | Never transmit tokens over unprotected channels |
| Key storage/lifecycle | Attacker cannot extract both token and private key |

### 23.3. Limitations

- Neither DPoP nor mTLS **replaces authorization** at the API.
- If an attacker compromises the device/runtime or can invoke the key signer, tokens can still be abused.
- Losing/rotating the DPoP key may render old bound refresh tokens unusable and require re-auth.
- Refresh token rotation may still be helpful, though exact requirements depend on the security profile and provider.

## 24. How Do Refresh Token Rotation and Sender-Constraining Work Together?

There are two common approaches to mitigating replay for public clients:

1. **Refresh token rotation:** single-use/family chain, detects reuse.
2. **Sender-constrained refresh token:** only the holder of the corresponding key can present a valid token.

Under modern OAuth security requirements, **public clients need a mechanism to detect or prevent refresh token replay**, using rotation or sender-constraining suited to the deployment.

### 24.1. Do Not Treat Both Mechanisms as Identical

- Rotation detects **reuse of the same old token**, yet does not prove which side is the attacker.
- Sender-constraining reduces usage of copied tokens where the private key is absent.
- Both can be combined when policy/issuer supports it and benefits align with risk.
- Neither fixes **XSS, compromised endpoints, or overly broad privilege policies**.

### 24.2. Provider Compatibility

Not every issuer supports DPoP, mTLS, or rotation with identical semantics. Implementation docs must specify **error codes, binding data, key lifecycles, and grace policies**, avoiding client code built on false assumptions.

## 25. Revoking Refresh Tokens Differs from Revoking Access Tokens

When the AS revokes a refresh token:

- **Prevents issuing new access tokens** from that refresh token within scope.
- May revoke the entire grant/token family per policy.
- Does not guarantee **every issued access token** is rejected immediately by APIs if they verify JWTs locally without checking revocation.
- Does not automatically close all app sessions, WebSockets, or long-running jobs.
- Does not automatically remove local SaaS groups/roles.

### 25.1. Mechanisms to Curb Old Access Token Privileges

Depending on the system:

- Short access token TTLs.
- Token introspection at the resource server (for opaque tokens or matching profiles).
- Revocation/denylist/authorization version if designed.
- Backend checks of current entitlements for critical actions.
- Logout/risk event notifications to apps if supported.
- Closing sensitive sessions/connections at targets.
- SCIM/API role revocation or account disabling.

### 25.2. Scope Verification

Do not mark `OFFBOARDING_VERIFIED` merely because the revoke endpoint returned `200`. Explicitly state **which grants were invalidated**, **which APIs still accept tokens**, and **which sessions/roles remain unverified**.

## 26. Revocation via the OAuth Token Revocation Endpoint

OAuth Token Revocation (RFC 7009) defines a mechanism for clients to submit tokens to request revocation at the authorization server when supported by the provider.

Illustrative example:

```http
POST /oauth2/revoke HTTP/1.1
Host: login.example.org
Authorization: Basic <redacted-client-authentication>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<redacted-refresh-token>&token_type_hint=refresh_token
```

### 26.1. Key Points

- Use the endpoint published/configured by the AS, over TLS with client authentication per policy.
- `token_type_hint` is a hint, **not a guarantee** that the AS will process the token strictly as that type.
- Per the revocation contract, a success response may be returned even if the token **is already invalid**, limiting token-state disclosure.
- Therefore, HTTP success **is not sufficient proof that all sessions/API access have ended**.
- Clients must delete local tokens after logout/revocation within scope.
- Distinguish revocation of a **refresh token** from an **access token** and its effect on the associated grant per issuer policy.

## 27. Refresh Token Lifecycle in Joiner

A user Joiner workflow may include:

1. HRIS/VMS confirms relationship and start date.
2. Identity proofing verifies identity; IAM/IdP creates the account.
3. RBAC/ABAC computes baseline roles and special approvals.
4. MFA/step-up is enrolled based on risk.
5. Client uses Authorization Code + PKCE; AS authenticates user and consent/policy.
6. AS issues an access token and **may** issue a refresh token to eligible clients.
7. Client stores the refresh token via the appropriate protection mechanism.
8. Resource API verifies the token and target permissions.
9. IAM/audit monitors grants/sessions and refresh activity.
10. If onboarding is canceled, issuer/IGA must block the appropriate grant or account.

### 27.1. Pre-Provisioned Account Differs from Active Authorization Grant

An account created before the start date to prepare devices/SSO **is not automatically allowed to be issued refresh tokens with production data scopes** if policy does not permit it yet. Effective dates and current grant policies must be verified.

### 27.2. Login Success Does Not Replace Entitlement Verification

A user may authenticate successfully yet not have been granted `finance.read`. Refresh tokens maintain the ability to request access tokens within **permitted scope**, not turn an unentitled account into an entitled one.

## 28. Refresh Token Lifecycle on Mover

**Mover** is when an employee changes role, department, manager, tenant, or project. The risk is that **the refresh token continues requesting access tokens carrying old privileges** after entitlements lose their basis.

Example:

```text
Before Mover:
  department = SALES
  role = sales_exporter
  scope = sales.export

After Mover:
  department = FINANCE
  role = finance_reader
  desired scope = finance.read

Risk:
  Old refresh grant still able to mint access tokens
  with sales.export -> RESIDUAL ACCESS
```

### 28.1. Policy-Compliant Strategies

- Revoke old refresh grants and require re-authorization for new scopes/tenants.
- Reduce/update grant scopes per policy and ensure new tokens **do not carry old roles**.
- Use current entitlement checks at the AS/resource server to drop lost permissions.
- Handle already-issued access tokens/sessions according to risk level.
- Verify role removal in applications via SCIM/APIs and reconciliation.

### 28.2. Do Not Delete Privileges Still Backed by Another Basis

Linh may work concurrently on projects P1 and P2. When P1 ends, policy must evaluate **all valid assignments**, blocking only P1 scopes that lost their basis; do not disable the entire identity if P2 remains valid.

### 28.3. Mandatory Test

After Mover, refreshed tokens must not carry `sales.export` permission if policy revoked it. An API must not permit Sales exports simply because an **old JWT or stale role mapping** persisted past the allowed control window.

## 29. Refresh Token Lifecycle on Leaver

**Leaver** is a high-risk event because an active refresh token could mint new access tokens after the user leaves the organization.

### 29.1. Offboarding Scenario

1. Authoritative HRIS/VMS/sponsor emits Leaver with effective time.
2. IAM/IdP marks the relevant relationship/account disabled/suspended.
3. AS blocks usage of associated refresh tokens/grants per policy.
4. Revoke or terminate IdP sessions and app sessions where mechanisms exist.
5. Revoke/constrain valid access tokens depending on architecture.
6. SCIM/API disables/deprovisions accounts and removes target groups/roles.
7. Handle PATs, API keys, SSH keys, PAM sessions, and local credentials separately.
8. Reconciliation reads actual state at applications and token services.
9. Record `REVOKED_VERIFIED` across verified paths; unobservable paths must be `UNVERIFIED` with an owner.
10. Audit correlation from the source Leaver event to tokens/grants/sessions/tasks at each target.

### 29.2. Is Disabling the User in the IdP Alone Enough?

**Not necessarily.** An AS might still accept refresh tokens from an old session if it does not check account state; a SaaS app might maintain local sessions; an API might accept unexpired JWTs. Actual testing and lifecycle hooks are required.

### 29.3. Do Not Wait for Access Review Campaigns

A valid Leaver must trigger revocation at the business effective time, **not wait for a recertification cycle** for managers to re-decide privileges that have already lost their basis.

## 30. Refresh Tokens with Non-Human Accounts and Service Clients

With the **OAuth Client Credentials grant**, the client acts **on its own behalf**, with no interactive end-user grant. Per OAuth 2.0, **refresh tokens should generally not be issued** for client credentials; the service typically requests a new access token when needed by re-authenticating to the AS.

### 30.1. Why Does This Differ from User Refresh Tokens?

- Workloads can obtain new tokens via **client authentication, mTLS, `private_key_jwt`, or workload identity**.
- There is no need to store a long-lived bearer refresh token just to request the next token.
- Govern **service credentials/issuer trust/roles** separately under the non-human identity lifecycle.
- If a specific provider does issue refresh tokens to service clients, inspect its profile/contract specifically rather than assuming it behaves like an end-user flow.

### 30.2. Service Owner Leaver

Engineer An resigning does not mean deleting a still-valid `svc-report-sync`. IAM must revoke **An's personal privileges**, transfer ownership, evaluate rotating keys An knew, and ensure the workload identity is not used outside its purpose.

### 30.3. Service Decommission

When a workload is retired, block **new token issuance**, revoke relevant credentials/grants, and remove resource entitlements. Old token/role provisioning jobs must not retry and restore the access path.

## 31. Java/Spring: Handling Refresh Safely in the Backend

In Java, prefer using **supported OAuth client SDKs/Spring Security integrations** instead of implementing the OAuth protocol manually. Still, applications must understand orchestration flows to avoid concurrency bugs and log leaks.

### 31.1. Per-Session Orchestration Pseudocode

```java
// PSEUDOCODE: interfaces below are named for illustration.
public final class RefreshCoordinator {
    private final SessionTokenStore store;
    private final OAuthTokenClient tokenClient;
    private final PerSessionLock lock;

    public AccessToken getUsableToken(String sessionId) {
        return lock.withLock(sessionId, () -> {
            TokenRecord record = store.load(sessionId);

            if (record.isRevoked() || record.isPastAbsoluteExpiry()) {
                throw new ReauthenticationRequired();
            }

            if (record.accessTokenStillUsable()) {
                return record.protectedAccessToken();
            }

            RefreshResult refreshed = tokenClient.refresh(
                record.protectedRefreshToken(),
                record.issuer(),
                record.clientId()
            );

            // Compare-and-swap prevents overwriting R1 with R0 from another worker.
            boolean saved = store.compareAndSwap(
                sessionId,
                record.version(),
                refreshed.toNewEncryptedRecord()
            );
            if (!saved) {
                throw new ConcurrentRefreshConflict();
            }

            return refreshed.protectedAccessToken();
        });
    }
}
```

**Not compilable Java code as written.** In real deployments:

- Use distributed coordination when multiple backend instances share sessions.
- Account for transaction boundaries between AS rotation and client storage; there is no automatic cross-HTTP transaction.
- Handle lost responses and `invalid_grant` via re-auth or issuer-supported recovery.
- Protect secrets, token store keys, and database backups.
- Do not return refresh tokens to the frontend if using a BFF.
- Do not retry refresh with an old token after the AS has already rotated it.

### 31.2. Never Use Raw Tokens as Log Keys

Incorrect:

```text
logger.error("Refresh failed for token={}", refreshToken)
```

Right direction:

```text
logger.warn(
  "Refresh denied: sessionRef={}, clientId={}, reasonCode={}",
  sessionReference, clientId, sanitizedReason
)
```

## 32. Token Endpoint Errors and Client Behavior

| Error/Scenario | What It May Mean | Safe Response |
|---|---|---|
| `invalid_grant` | Token invalid/expired/revoked, wrong client, or reuse depending on issuer | Delete local token, re-auth; do not retry infinitely |
| `invalid_client` | Client authentication failed | Check client config/secret/key lifecycle, alert |
| `invalid_scope` | Requested scope invalid | Do not self-elevate; fix request/policy |
| `temporarily_unavailable` | AS temporarily unavailable | Bounded retries with backoff |
| HTTP `429` | Rate limited | Honor `Retry-After` if present, curb refresh storm |
| Network timeout | Unknown whether AS rotated | Avoid blind R0 retry; appropriate recovery/re-auth |
| New refresh token missing | AS did not rotate or did not issue per policy | Follow issuer contract; do not assume error |
| Sender proof mismatch | DPoP/mTLS key binding mismatch | Do not bypass; recover key/re-authorize |
| Account disabled | Grant no longer usable | Block refresh, lifecycle remediation |
| Clock skew / token expired | Time or session policy | Check clocks; do not disable expiry checks |
| Token family reuse detected | Potential compromise or legitimate race | Revoke family per policy, audit/risk response |

### 32.1. Distinguishing Authentication and Authorization Errors

A `401` at an API may relate to an invalid/expired access token; `403` usually relates to insufficient API permissions. **Do not refresh infinitely to “fix” a `403` caused by a missing role.** Resource APIs must emit errors per contract and clients must handle state appropriately.

### 32.2. Refresh Storms

When many instances simultaneously observe token expiry, the AS can be overwhelmed. Use **single-flight, per-session caching, jittered proactive refresh, backoff, and rate limits**, rather than disabling token expiry.

## 33. Threat Model: Stolen Refresh Tokens

Common attack vectors:

| Scenario | Risk | Controls |
|---|---|---|
| XSS in SPA | Tokens/calls abused via origin | CSP, secure design, BFF where appropriate |
| Malware on mobile/desktop | Reads storage or hijacks runtime | OS secure storage, device response |
| Token in logs/analytics | Attacker extracts bearer credential | Redaction, secret scanning |
| Token in URL/query | Exposed via history, referer, proxies | Use only appropriate token endpoint/body |
| Backups containing tokens | Token restored unexpectedly | Encryption, retention, and revocation |
| Compromised backend | Attacker accesses session token store | App isolation, KMS, audit, incident response |
| Replaying R0 after rotation | Token family hijacking | Reuse detection, family revocation |
| Client impersonation | Client A's refresh token used at B | Bind to exact client, client authentication |
| DPoP/mTLS key theft | Both token and key compromised | Key protection, device isolation |
| Consent phishing | User approves overly broad grants | Consent policy, verified apps, scopes |
| Stale role claims | Old rights continue after Mover | Current-policy evaluation, API enforcement |
| Offline grant surviving Leaver | Unauthorized minting of new access tokens | Lifecycle-triggered revocation |

### 33.1. Rotation and Storage Must Work Together

Rotation detects reuse, yet if an app writes R1 to a debug file, the attacker still gets the live credential. **No rotation mechanism compensates for broken secret handling.**

## 34. Incident Response for Refresh Token Compromise

Suppose the security team discovers Linh's refresh token in production error logs.

### 34.1. Illustrative Runbook

1. **Triage:** identify client, subject, grant/device/session, tenant, scope, and exposure timestamp.
2. **Contain:** revoke the applicable token family/grant at the AS—do not just delete logs.
3. **Re-authentication:** require the user/device to re-authorize after appropriate verification.
4. **Access-token containment:** assess issued access tokens, TTLs, introspection/denylist, and API sessions.
5. **App sessions:** terminate or isolate at-risk sessions where possible.
6. **Incident investigation:** inspect anomalous token issuance/refresh and API access using those rights.
7. **Patch leak:** fix logging, exception handlers, telemetry, and retention.
8. **Source check:** check whether tokens appear in Git, tickets, screenshots, crash reports, or backups.
9. **Reconciliation:** verify the grant can no longer mint new tokens and remaining API access is controlled.
10. **Post-incident:** archive audit evidence and fix storage, rotation, monitoring, or device binding designs.

### 34.2. Do Not Re-Print Tokens to “Inspect” Them

Never copy refresh tokens into chat, tickets, analytics queries, or unauthorized debug tools. Record **grant/session references, client ID, token family ID, or non-authenticating fingerprints** when investigating.

## 35. Data Model for Token Families and Grants

A system implementing refresh token rotation may need a logical structure:

| Entity | Suggested Attributes |
|---|---|
| **OAuthClient** | client ID, auth method, allowed grants, owner |
| **AuthorizationGrant** | grant ID, subject, client, tenant, scopes, resources |
| **DeviceSession** | session/device ref, login time, idle/absolute expiry |
| **RefreshTokenFamily** | family ID, grant ID, current generation, status |
| **RefreshTokenRecord** | token digest/reference, generation, issued/used/expired/revoked timestamps |
| **AccessTokenRecord** | token ref/`jti`, audience, scope, expiry if stateful |
| **SecurityEvent** | reuse, compromised device, Leaver, policy change |
| **RevocationTask** | cause, owner, scope, status, verified evidence |
| **AuditEvent** | actor, transition, correlation, policy version |

### 35.1. Metadata Example (Without Real Tokens)

```json
{
  "grant_id": "G-201",
  "family_id": "F-201-A",
  "subject_id": "I-1042",
  "client_id": "tasks-web-bff",
  "tenant_id": "tenant-company",
  "approved_scopes": ["tasks.read"],
  "current_generation": 5,
  "current_token_ref": "opaque-token-digest-ref",
  "family_status": "ACTIVE",
  "issued_at": "2026-11-23T02:00:00Z",
  "last_refresh_at": "2026-11-23T02:15:00Z",
  "idle_expires_at": "2026-12-01T02:15:00Z",
  "absolute_expires_at": "2026-12-23T02:00:00Z",
  "policy_version": "OAUTH-SESSION-V4"
}
```

**This is a design example**, not standard OAuth JSON. Never store raw refresh tokens in audits or expose `token_digest` if it can act as a verifier in an unprotected system.

### 35.2. Transactions and Replay

The server can use **atomic consume-and-replace** so only one refresh succeeds for the current token generation. If two requests arrive concurrently, one must be handled under a **clear replay/race policy** rather than issuing two conflicting successor tokens.

## 36. Auditing: Proving Tokens Were Issued, Rotated, and Revoked

Audits must link **authorization grant → refresh events → access token issuance → user lifecycle → revocation**.

### 36.1. Recommended Fields

| Field | Rationale |
|---|---|
| `event_id` / `correlation_id` | Trace a single transaction |
| `subject_id` / `client_id` | Identify user and client |
| `grant_id` / `family_id` | Group rotation and revocation |
| `device_session_ref` | Device/session scope if applicable |
| `event_type` | `ISSUED`, `ROTATED`, `REUSED`, `REVOKED`, `EXPIRED` |
| `token_generation` | Token version within family |
| `issuer_id` / `tenant_id` | Prevent source confusion |
| `scope_summary` / `policy_version` | Grant scope |
| `source_jml_event_id` | Link to Joiner/Mover/Leaver |
| `event_time` | Processing timestamp |
| `result` / `reason_code` | Sanitized error details |
| `verification_ref` | Proof grant is no longer usable |

### 36.2. Audit Event JSON

```json
{
  "event_id": "TE-2026-0811",
  "event_type": "REFRESH_TOKEN_FAMILY_REVOKED",
  "subject_id": "I-1042",
  "client_id": "tasks-web-bff",
  "grant_id": "G-201",
  "family_id": "F-201-A",
  "tenant_id": "tenant-company",
  "reason_code": "HRIS_LEAVER",
  "source_event_id": "HR-LEAVER-551",
  "policy_version": "OAUTH-SESSION-V4",
  "occurred_at": "2026-11-23T10:00:00Z",
  "result": "GRANT_REVOKED",
  "access_token_followup": "PENDING_TARGET_VERIFICATION"
}
```

### 36.3. Never Log Raw Credentials

Do not log refresh/access tokens, authorization codes, client secrets, DPoP private keys, cookies, or full `Authorization` headers. Minimize PII and protect audit logs with access control, retention, and integrity controls.

## 37. Reconciliation and Token Lifecycle Metrics

An IAM program must check **desired session/grant state** against **observed issuance and target access state**.

### 37.1. Useful KPIs

| KPI | What It Measures |
|---|---|
| **Active refresh grants by risk tier** | How many grants still exist, belonging to which clients |
| **Rotation success rate** | Share of refreshes updating token state properly |
| **Reuse detection rate** | Frequency of old tokens being re-presented |
| **Suspected false-reuse rate** | Legitimate races/retries flagged as replay |
| **Invalid-grant rate** | Refresh failure levels broken down by cause |
| **Token endpoint latency** | Availability impact |
| **Revocation request-to-effective lag** | From decision to blocking new refreshes |
| **Leaver active-grant count** | How many Leavers still have unhandled grants |
| **Residual access-token window** | How long API access persists after grant revocation |
| **SSO/application session lag** | Sessions remaining alive after logout/Leaver |
| **High-privilege offline grant count** | Privileges usable non-interactively |
| **Unknown client/device grant count** | Grants lacking owner/trust mapping |
| **Token leak incidents** | Refresh tokens appearing in logs/artifacts |
| **Reauthentication failure rate** | UX quality after revocation/expiry |
| **Revocation verification coverage** | Share of grants/APIs/sessions verified |

### 37.2. Do Not Optimize by Extending TTL Indefinitely

Reducing re-logins by making refresh tokens live forever may temporarily improve UX, yet **widens the hijacking window**. Balance security, reliability, operational overhead, and UX.

### 37.3. Verification Coverage

If the AS can block refresh yet a SaaS app lacks an API to inspect local sessions, report **partial/UNVERIFIED** for that session scope; never assert “logout all devices” completed absolutely.

## 38. End-to-End Walkthrough: Login, Mover, and Leaver

Suppose an organization runs HRIS, IdP/OIDC, IAM/IGA, a BFF for a task application, and SaaS integrated via SCIM.

### 38.1. Joiner and Initial Grant

Employee Linh is confirmed active by HRIS and granted `tasks.read` by IAM. Linh logs in via browser using OIDC Authorization Code + PKCE. The BFF stores refresh token R0 in a server-side encrypted store; the browser holds only a secure session cookie.

The AS issues short-lived access token A0. The API verifies audience, expiry, scope, and tenant before returning tasks.

### 38.2. Refresh Token Rotation

When A0 is about to expire, two API requests simultaneously need a refresh. The BFF uses **per-session single-flight** and sends R0 only once. The AS issues A1/R1 and invalidates R0. The BFF atomically persists R1 before serving the waiting requests.

### 38.3. Mover Role Change

Linh moves from project P1 to P2. IAM removes `tasks.export:p1` and grants `tasks.read:p2` per policy. The AS/API refuses to let refresh keep carrying P1 permissions, and if the old grant must be revoked, requires re-authorization for the new scope. SCIM/API updates roles at the target.

### 38.4. Leaver

HRIS confirms Leaver effective at 17:00. IAM disables the account, AS revokes associated refresh token families, BFF terminates scoped sessions, and operations handles surviving access tokens/local SaaS sessions per capability.

A legacy API still accepts JWT A2 until its TTL ends. Offboarding explicitly records **AS grant revoked** but **legacy API effective access still under observation**, rather than reporting full VERIFIED.

### 38.5. Lessons Learned

- Refresh tokens enable seamless UX but **are not permanent access licenses**.
- Coordinated rotation and single-flight prevent unnecessary replay/races.
- Mover requires re-evaluating current privileges when issuing/checking tokens.
- Leaver requires revoking grants **and** controlling access tokens, sessions, and target entitlements.
- Audits and reconciliation must show what was blocked and what remains unproven.

## 39. Refresh Token Lifecycle Test Matrix

| Scenario | Expected Result |
|---|---|
| Client not permitted to receive refresh tokens | AS does not issue token |
| Authorization Code with wrong PKCE verifier | Token exchange rejected |
| Public SPA pretending via hardcoded client secret | Not treated as confidential client |
| Confidential client fails auth on refresh | `invalid_client` or equivalent error |
| Refresh token R0 of client A sent by client B | Rejected |
| Refresh token past absolute lifetime | `invalid_grant`, re-auth required |
| Refresh token past inactivity limit | Rejected per policy |
| Refresh scope broader than grant | Rejected or constrained appropriately; no elevation |
| Tenant/resource outside grant | No access granted out of scope |
| Refresh token sent to resource API | API rejects it as an access token |
| ID token used to call API | API rejects per authz contract |
| Rotation R0 → R1 | R0 invalid, R1 is current token |
| Replay R0 after R1 | Reuse signal and handling per issuer policy |
| Two tabs use R0 concurrently | Single-flight/cross-tab logic reduces races |
| Two BFF replicas use R0 | Locking/atomic store prevents duplicate processing |
| AS rotates successfully yet response lost | No infinite blind retries of R0 |
| Client crashes before saving R1 | Recovery/reauth per issuer policy |
| Provider returns no new refresh token | Client follows contract; does not assume rotation |
| Logout one device | Revoke exact grant/device scope |
| Global logout | Revoke grants and track associated app sessions |
| IdP session expired while refresh grant active | Handle per policy; do not assume automatic sync |
| Refresh grant revoked while JWT access token unexpired | API behavior and residual window tracked |
| Mover loses `sales.export` | New token/API does not re-grant Sales privilege |
| Leaver yet RT still accepted by AS | Lifecycle integration test FAIL |
| SCIM disables User yet refresh still works | Gap detected, remediated |
| App session survives RT revocation | Do not report fully logged out |
| DPoP proof signed with wrong key | Sender-bound request rejected |
| DPoP proof replayed | Rejected per anti-replay rules |
| mTLS certificate binding mismatch | Rejected |
| Browser XSS steals token | Threat model must include mitigations |
| Token logged in error report | Security test FAIL, incident |
| Token in `localStorage` read by injected script | Design must recognize and minimize exposure |
| Refresh encounters HTTP 429 | Backoff/`Retry-After`, no storm |
| Client refreshes on API 403 due to missing role | Do not retry infinitely |
| Device lost | Revoke device-bound grant/session per capability |
| Consent withdrawn | Grant cannot continue issuing withdrawn scopes |
| User changes email | Token binding still relies on stable ID |
| User has multiple valid contracts | Do not wrongly revoke unrelated valid privileges |
| Service Client Credentials requests RT by default | Do not assume issuer provides refresh tokens |
| Stale grant event arrives after Leaver | Do not re-issue privileges |
| Refresh token family store race | Atomic consume-and-replace |
| Raw token/secret in audit | Treated as security defect |
| Token endpoint unavailable | Bounded retry, safe reauth/fallback |
| DPoP key lost on device reset | Re-auth or key recovery per issuer |
| BFF cookie HttpOnly yet lacks CSRF protection | Security review FAIL |
| Revoke endpoint returns 200 yet API still accepts old token | Do not conclude effective revocation |
| Target does not allow session verification | Mark UNVERIFIED with owner |
| Scope P1 ends while P2 stays active | Revoke exact P1, retain valid P2 privileges |

## 40. Common Mistakes and Implementation Checklist

| Mistake | Consequence | Fix |
|---|---|---|
| Treating refresh tokens as access tokens | Long-lived credential exposed to APIs | Send RTs only to the token endpoint |
| Treating ID tokens as access tokens | Wrong audience/authorization | Use tokens for their intended purpose |
| Not protecting RTs in SPAs | XSS steals credentials | BFF or appropriate browser security controls |
| Hardcoding client secrets in mobile/SPA | Secret can be extracted | Public client + PKCE, suitable binding mechanisms |
| Failing to persist new token after rotation | Client reuses old token | Atomic persistent replacement |
| Two tabs refreshing same R0 | False reuse and logouts | Single-flight/coordination |
| Infinite R0 retries after timeout | Reuse detection/family revoke | Idempotent recovery or re-auth |
| Accepting R0 forever to avoid races | Replay protection defeated | Controlled grace if issuer supports it |
| Refresh tokens without absolute/idle limits | Grants can survive indefinitely | Lifetime policies |
| Revoking RT and assuming all APIs blocked | Old JWTs/sessions still work | Access-token/target follow-up |
| Retaining stale role claims after Mover | Privilege creep | Current entitlement evaluation |
| Not revoking refresh tokens after Leaver | Continued minting of access tokens | Lifecycle-driven revocation |
| Putting RTs in logs/URLs | Credential exposure | Redaction and proper transport |
| Refreshing continuously on `403` | Extra load, never solves missing role | Distinguish authn vs. authz errors |
| Using RTs for daemon client credentials | Unnecessary secret | Workload re-auth/token issuance |
| Using DPoP while skipping XSS defense | Attacker invokes key in origin | Defense in depth |
| Not verifying client/grant/tenant | Token used by wrong actor | Proper binding |
| Failing to verify logout scope | False offboarding reports | Reconciliation and exceptions |

Pre-production checklist:

- **Flow:** Are you using Authorization Code + PKCE for user-facing apps where appropriate?
- **Client type:** Are confidential, public browser, native, and workload clients separated?
- **Issuance:** Are policies defined for consent, scope, client, tenant, and risk?
- **Binding:** Are tokens bound to the right client/grant/device/issuer, not just email?
- **Storage:** Are RTs kept out of browser logs, URLs, analytics, and source code?
- **Expiry:** Are absolute lifetimes, idle timeouts, and reauthentication rules configured?
- **Rotation:** Do AS/clients handle one-time replacement, token families, and reuse detection?
- **Concurrency:** Do you prevent two tabs/replicas from refreshing the same old token?
- **Network failures:** Is there handling for lost responses and `invalid_grant`?
- **Sender-constraining:** If DPoP/mTLS is used, are key binding, replay, and lifecycle verified?
- **Authorization:** Do access tokens stay within scopes and APIs enforce current RBAC/ABAC/PBAC?
- **JML:** Do Mover/Leaver transitions update grants/tokens promptly?
- **Revocation:** Are RT, access token, IdP/app session, and entitlements distinguished?
- **Audit:** Are event IDs, grant families, reasons, and timestamps logged without raw credentials?
- **Reconciliation:** Can you verify tokens/grants no longer issue and actual API access is blocked?
- **Testing:** Are negative tests, concurrency/race tests, stale events, and incident drills covered?
- **Privacy:** Are user/device/session identifiers protected with proper retention?
- **Operations:** Are SLAs, monitoring, rate limits, HA, and recovery clearly defined?

**Conclusion:** Effective refresh token lifecycle management ensures that **the right client and grant can request new access tokens**, old tokens cannot be replayed indefinitely, and identity/privilege changes are reflected in both issuance and actual authorization. Combining **OAuth 2.0/OIDC, IdP/SSO, IAM/IGA, SCIM, RBAC/ABAC/PBAC, credential protection, auditing, and Joiner–Mover–Leaver** sustains continuous login experiences without trading them for **lingering refresh tokens and residual access**.

# Resource Owner Password Credentials as legacy pattern

## Learning objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, we study the trust model and secure token lifecycle in OAuth 2.0/OIDC: JWT and opaque tokens, access tokens and refresh tokens, issuance, `iss`/`aud`/`scope` validation, storage, revocation, and preventing token theft or replay. To apply those controls properly, we must understand **how clients obtain tokens** and why certain *grant types* once permitted in OAuth 2.0 are no longer security-appropriate.

This lesson focuses on **Resource Owner Password Credentials (ROPC)**, also called the **password grant**, as a **legacy pattern to recognize and eliminate**, **not as an implementation guide for new systems**.

After this lesson, you will be able to:

- Explain how ROPC was defined in **RFC 6749 `4.3** and how it differs from Authorization Code.
- State the current recommendation: **RFC 9700 (OAuth 2.0 Security Best Current Practice) requires not using ROPC**.
- Analyze why ROPC exposes the **Resource Owner's password** to the client, breaks trust boundaries, and clashes with MFA, passkeys, SSO, and federation.
- Distinguish **user password authentication**, **OAuth client authentication**, **authorization to issue access tokens**, and **token verification at the Resource Server**.
- Select appropriate replacements: **Authorization Code + PKCE**, BFF/confidential backend, OAuth Device Authorization, or Client Credentials for genuinely userless workloads.
- Plan **decommissioning the password grant** and handling legacy tokens/grants during migration without unsafe fallbacks.
- Build a test matrix verifying new clients never collect passwords and the AS rejects `grant_type=password`.

> **Key takeaway upfront:** ROPC is a historical artifact of OAuth 2.0, **not a security-equivalent alternative** to modern flows. When designing or upgrading systems, never pick ROPC merely because it looks easy to call with a single HTTP POST.

## 1. Context: ROPC is a legacy grant type

In OAuth 2.0, a **grant** is the basis on which an Authorization Server (AS) issues an access token to a client under policy. The main roles:

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource Owner** | Principal authorized to grant access to resources. | A user who owns or is authorized to read orders. |
| **Client** | Application wanting to call APIs and requesting an access token from the AS. | `sales-portal`, mobile app, `report-worker`. |
| **Authorization Server** | Validates the grant, authenticates per flow, decides scope/audience, and issues tokens. | `https://identity.example.com`. |
| **Resource Server** | API verifying the access token and data permissions. | Orders API with audience `api://orders`. |

**ROPC** allowed the client to directly collect the **Resource Owner's username/password** and send that credential pair to the AS **token endpoint** in exchange for tokens. It was included in RFC 6749 with the expectation of tightly restricted use where trust between the Resource Owner and client was exceptionally high.

Standard name: **Resource Owner Password Credentials Grant**; parameter `grant_type=password`.

Across IAM products and SDKs, the same concept may appear under names such as **password grant**, **direct access grant**, **direct password login**, **direct grant**, or similar direct-login features. Vendor branding does not determine whether a feature is ROPC: look at whether **the client application collects and forwards the user's password to the AS instead of sending the user to the AS's login interface**.

### Distinguishing specification versions

| Document | Relevance to ROPC |
| --- | --- |
| **RFC 6749 `4.3 (2012)** | Described the password grant as a historical OAuth 2.0 option under strict usage conditions. |
| **RFC 9700 — Best Current Practice for OAuth 2.0 Security** | Explicitly states **ROPC MUST NOT be used**. This is the authoritative current security guidance for system design. |
| **OAuth 2.1** | OAuth 2.1 drafts/designs remove the password grant; never assume a draft is a finalized RFC without checking document status. |

**Never cite "RFC 6749 defined it" to argue ROPC should still be deployed.** Older specifications describe mechanisms for historical compatibility while newer security guidance requires retiring them.

## 2. How did ROPC work? Strictly for understanding legacy systems

In ROPC, the client **renders or manages its own login form** and receives the user's username/password. It then calls the token endpoint directly:

```mermaid
sequenceDiagram
    autonumber
    participant U as Resource Owner
    participant C as OAuth Client (legacy)
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Enter username + password into client
    Note over C: Client can see the user's password
    C->>AS: POST /token with grant_type=password<br/>+ username/password
    AS->>AS: Validate password and apply policy
    alt Credentials accepted in legacy system
        AS-->>C: Access token; refresh token if issued
        C->>RS: Authorization: Bearer AT
        RS->>RS: Verify token and permissions
    else Credentials / grant rejected
        AS-->>C: OAuth error
    end
```

**Historical** request pattern for spotting legacy usage in logs/source code (placeholders only, **never use to implement**):

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <encoded-confidential-client-credentials-if-applicable>

grant_type=password&username=demo-user&password=%3Credacted%3E&scope=orders%3Aread
```

Field meanings:

- `grant_type=password`: requests ROPC; **not** an Authorization Code login parameter.
- `username` and `password`: the **end-user's credentials**, received and forwarded by the client.
- `scope`: permissions requested by the client, **not proof the AS will grant** them.
- `Authorization: Basic ...`: if the client is a **confidential client** and the AS requires client authentication, these are the **application's** credentials—**distinct** from the Resource Owner's username/password.

This request has no authorization redirect, no authorization code, and no `code_verifier`/PKCE. The user's password passes through the client runtime before reaching the AS. **HTTPS is still necessary, but it does not undo the fact that the client saw the password.**

Example response that might exist in a legacy deployment:

```json
{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "<refresh-token-if-policy-allows>",
  "scope": "orders:read"
}
```

Not every AS issues a refresh token, and not every access token is a JWT. The token response is not proof of permission to read all orders: **the RS still validates issuer, audience, token type, expiration, scope, and owner/tenant policy**.

**Example warning:** The HTTP snippet is solely to help maintainers spot legacy traces. **Never send this request with real credentials, never add ROPC to new products, and never store passwords in logs or test fixtures.**

## 3. Root problem: the client learns the Resource Owner's password

In a modern Authorization Code flow, the user is sent to an **authentication UI controlled by the AS/Identity Provider**. The OAuth client receives an **authorization code** and exchanges it for tokens; it never needs to know the password. ROPC inverts that boundary: the client application **receives and transports the user's login credentials**.

| Aspect | **ROPC/password grant (legacy)** | **Authorization Code + PKCE** |
| --- | --- | --- |
| Where the user enters their password | UI/runtime controlled by the client. | Authentication UI of the AS/OP or delegated identity login component. |
| Does the client see the user's password? | **Yes, by nature of the flow.** | **Neither necessary nor allowed.** |
| Authorization redirect | No code-flow redirect step. | Front-channel authorization request/response. |
| PKCE | Not a mechanism of ROPC. | Binds the authorization code to `code_verifier`. |
| Login methods | Constrained to the client collecting a password pair. | AS can freely apply password, MFA, passkeys, federation, or other policies. |
| OAuth consent | No standard authorization-redirect consent step. | AS can present consent/enforce contextual policy. |
| Client type | Confidential client auth **does not stop** the client from seeing the user's password. | Public clients use PKCE; confidential clients also authenticate when appropriate. |
| Verification at the RS | Still must verify access token. | Still must verify access token. |

**Even a "first-party" client should not hold user passwords.** A first-party app can suffer XSS, compromised CI/CD, leaked logs, supply-chain attacks, or broad operator access. Once passwords pass through the client, the attack surface extends beyond the Identity Provider.

### Why is a password more dangerous than a bearer access token?

If an access token is stolen, scope, audience, and lifetime limit the fallout to some extent (though still dangerous). A user's password can:

- Be used to **log in again**, mint new tokens while passwords remain accepted, or access other services sharing the same credential.
- Outlive access tokens by far and lack natural binding to a single audience/scope.
- Be **reused** by the user on external services outside the AS's control.
- Become a target for phishing, credential stuffing, keyloggers, and log scraping.

**A short access token TTL does not render a leaked password harmless.** Nor can refresh token rotation fix a password collected and routed through the client.

## 4. Why does the OAuth Security BCP prohibit ROPC?

ROPC fails architecturally on multiple fronts:

### 4.1. Expanding the trusted computing base

The AS is no longer the sole place trusted to handle passwords: **every client implementing ROPC** becomes a point that can receive, read, log, or leak passwords. With 20 client apps, compromising just one exposes user accounts.

Using a `client_secret` on a confidential backend **does not solve** users sending passwords to that backend. **Client authentication** proves the client's identity to the AS; it does not replace isolating passwords from clients.

### 4.2. Training users to hand passwords to third-party apps

ROPC conditions users to enter Identity Provider credentials into interfaces **that are not the Identity Provider's interface**. Users struggle to distinguish legitimate apps from fake apps/pages harvesting passwords.

Authorization Code redirects to the official AS/IdP domain **keep authentication responsibility inside the identity provider**. Redirects still need phishing defenses, state/PKCE, URI validation, and browser security, but the password boundary is fundamentally cleaner than ROPC.

### 4.3. Incompatible with MFA and modern authentication

ROPC assumes sending a username/password pair suffices to complete authentication at the token endpoint. This **does not work well** with:

- Multi-factor authentication (MFA) involving extra confirmation steps or risk-based step-up challenges.
- Passkeys/WebAuthn and **phishing-resistant** methods, which require a browser session and authenticator interaction.
- Federation/SSO, where the AS redirects to an external IdP whose password the client never knows.
- Conditional Access, CAPTCHAs, managed-device checks, location policies, and dynamic multi-step flows.
- Passwordless sign-in, social login, or accounts without passwords.

Vendors may bolt on **custom extensions** to pass OTPs or extra fields, but that never makes ROPC a recommended choice. It couples clients deeper into authentication mechanics and widens credential exposure.

### 4.4. Weak separation between authentication, consent, and authorization

ROPC turns **knowing a password** into the central condition for getting tokens, whereas OAuth separates:

1. **Authentication:** who is the user, and were they verified strongly enough?
2. **Authorization:** which client may request which scopes/resources based on grants and policy?
3. **Token issuance:** which access token did the AS issue, with what `aud`/`scope`/TTL?
4. **API authorization:** how does the RS verify the token and enforce permissions on specific data?

Having the AS check scopes in ROPC **does not remove** the need for consent or policy, yet the flow lacks the standard interactive authorization redirect to present consent, step-up challenges, and modern IdP handoffs.

### 4.5. Increased risk of password spraying and operational mistakes

An endpoint accepting `grant_type=password` can be abused as a high-throughput oracle for testing username/password pairs. Brute-force protections are required regardless of whether an AS supports password login, but ROPC exposes an extra API surface for submitting user credentials and often pairs with hard-to-govern **automation/clients**.

If an application logs token endpoint request bodies, **passwords land in telemetry**. If a frontend collects passwords in script, **XSS or third-party libraries** can intercept them before transmission. `Cache-Control: no-store`, client-side password hashing, or turning off console logs cannot fully eliminate these risks.

## 5. ROPC does not make every issued token "special"

A common confusion: **ROPC's flaw is the flow that collects and sends the user's password**, not that resulting access tokens necessarily have a distinct format.

A legacy AS might issue:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "api://orders",
  "client_id": "legacy-portal",
  "scope": "orders:read",
  "iat": 1800000000,
  "exp": 1800000900
}
```

This is an **illustrative JWT payload**, not a complete signed token. It can look identical on the surface to a token issued by the Authorization Code flow. Therefore:

- **Never infer the grant type merely from seeing `sub`, `client_id`, or `scope`.** If policy requires distinguishing tokens by grant/assurance, the AS must include explicit claims or metadata trusted under contract.
- The Resource Server must still verify signature and trusted issuer, API audience, access token type, expiration, scope, and order/tenant permissions.
- An opaque token must be verified via a trusted source/introspection; never attempt to decode opaque tokens or treat `active=true` as blanket permission across all APIs.
- **OIDC ID Tokens** belong to the client, not as bearer access tokens at Resource Servers. ROPC **does not inherently provide a standard OIDC identity flow**, even if a product adds proprietary extensions.
- **Refresh tokens** are used at the AS; issuing refresh tokens under ROPC prolongs blast radius if the password or client is compromised. The AS must enforce rotation, binding, and revocation where issued.

**Do not try to "fix" the password grant at the RS simply by requiring a different scope** while leaving clients collecting passwords. The RS cannot see the password-capture surface at the client. ROPC must be eliminated at the **client and AS**, alongside validation at the RS.

## 6. Common misconceptions when reasoning about ROPC

| Misconception | Reality to understand |
| --- | --- |
| "The app is first-party, so ROPC is still a fine default." | First-party does not stop the app from seeing passwords; RFC 9700 states ROPC MUST NOT be used. |
| "A confidential backend has a secret, so handling user passwords is safe." | The secret authenticates the **client**, without reducing the core risk of collecting user passwords. |
| "HTTPS prevents passwords from leaking." | HTTPS protects transit, not XSS, logs, malware, or backend compromise. |
| "Without a refresh token, ROPC has no risk." | The password still passes through the client and can be stored, reused, or replayed. |
| "ROPC can replace OIDC login and MFA." | It lacks standard browser interaction for modern authentication methods. |
| "Just switch `grant_type=password` to `client_credentials`." | Client Credentials represents the **application**, not user rights; switching blindly creates confused deputies. |
| "ROPC has no redirect, so it is safer than Authorization Code." | Avoiding redirects doesn't compensate for handing passwords to clients and losing PKCE/browser login security. |
| "Switching from JWT to opaque fixes ROPC." | Token format does not change where the user's password is collected. |
| "PKCE can be added to ROPC to make it safe." | PKCE protects **authorization code exchanges**, not ROPC password submissions. |
| "Disabling ROPC automatically invalidates all old access tokens." | Issued tokens may still be accepted by RSes until `exp` or explicit policy revocation. |

## 7. Choosing replacements by application type

No single flow fits every situation. Base your choice on **whose authority is needed** and **whether the client can hold its own credentials**.

| Context | Suitable replacement | Rationale |
| --- | --- | --- |
| **Browser SPA**, user logs in and calls APIs. | Authorization Code **+ PKCE** with public client; consider BFF. | User authenticates at AS/OP; client never sees passwords. |
| **Backend web application** or **BFF** with trusted server. | Authorization Code + PKCE, client authentication when AS requires. | Tokens/secrets stay server-side; browser uses a session. |
| **Mobile/native/desktop** with a user. | Authorization Code + PKCE using external user-agent and proper redirect mechanism (RFC 8252). | Avoids embedding shared secrets; uses AS login. |
| **TV/CLI/input-constrained device** with a user. | OAuth 2.0 **Device Authorization Grant** (RFC 8628), if supported by AS and product fits. | User completes login on a browser-capable device. |
| **Userless service-to-service worker**. | **Client Credentials** on a confidential client, minimal scope/audience. | Service principal rights; no user password needed. |
| **API A calls API B on behalf of a user**. | Token Exchange (RFC 8693) or AS-supported on-behalf-of/delegation per policy. | Avoids borrowing user passwords for new tokens; preserves delegation context. |
| **App needing OIDC login/SSO/MFA**. | OIDC Authorization Code flow with ID Token verification and session policy. | Lets the AS/OP control authentication and federated login. |

Each option requires **AS support, accurate client grant/scope registration, and RS audience validation**. Never assume an AS supports Device Flow, Token Exchange, or BFF out of the box without verifying configuration.

### 7.1. Authorization Code + PKCE: the preferred flow for users

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Browser
    participant C as OAuth Client
    participant AS as Authorization Server / OIDC OP
    participant RS as Orders API
    C->>C: Generate state + code_verifier + S256 code_challenge
    C-->>U: Redirect to AS authorization endpoint
    U->>AS: Sign in via AS-supported method
    AS->>AS: MFA/passkey/federation/consent per policy
    AS-->>U: Redirect back to client with code + state
    U->>C: Callback code + state
    C->>C: Verify state and request binding
    C->>AS: Token request: code + code_verifier<br/>+ client authentication if confidential
    AS->>AS: Validate code, PKCE, redirect URI, client
    AS-->>C: Access token; ID Token/refresh if grant permits
    C->>RS: Access token with exact audience over HTTPS
    RS->>RS: Verify token + scope + object policy
```

In the new flow, **passwords (if used by the AS) are handled solely within the identity provider's authentication UI**. The client handles authorization codes, `state`/PKCE, ID Tokens, and access tokens, but **never collects the user's username/password to forward to the token endpoint**.

#### Distinguishing traits in HTTP

**Authorization Code + PKCE** sends the user via the authorization endpoint:

```http
GET /authorize?response_type=code&client_id=sales-portal&redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback&scope=openid%20orders%3Aread&state=<state>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

After the callback, the client exchanges the code:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<short-lived-code>&redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback&code_verifier=<verifier>
```

**No `username`/`password` fields are sent by the OAuth client to the token endpoint** during code exchange. Confidential backends add registered **client authentication**. Enforce state/CSRF protection, exact redirect URI matching, PKCE, and anti-issuer-mix-up in multi-AS systems per relevant profiles. **Never put access tokens into query strings** merely because the initial callback carried an authorization code.

### 7.2. BFF: minimizing token exposure in JavaScript

A **Backend for Frontend** is especially helpful when an SPA currently collects passwords for ROPC and stores access/refresh tokens in `localStorage`. In the new design:

1. The browser redirects through the AS for login; the BFF handles the authorization callback and token exchange.
2. The BFF stores **access tokens, refresh tokens, and client credentials server-side** in a protected store.
3. The browser holds only an appropriate **`Secure`, `HttpOnly`, `SameSite` session cookie** to call the BFF.
4. The BFF refreshes tokens as needed and sends access tokens **server-to-server** to APIs with exact audience and scope.
5. The BFF/RS verifies session, CSRF, user authorization, and owner/tenant policies; **never returning raw AT/RT to JavaScript**.

```text
Before (legacy):
User password -> SPA/backend -> AS password grant -> AT/RT in app

After (BFF):
Browser -> AS login -> authorization code -> BFF -> AT/RT server-side
Browser <-> BFF via session cookie; BFF -> RS with access token
```

An `HttpOnly` cookie stops JavaScript from reading the cookie directly, **not active XSS from making requests inside the session**. A BFF still needs XSS/CSRF defenses and session management rather than assuming "moving to backend solves everything."

### 7.3. Device Authorization: no device password submission

For TVs/CLIs/input-constrained devices, Device Authorization (RFC 8628) uses a **`device_code`** and **`user_code`**: the user opens a verification URI on a login-capable browser/device to enter the code and complete consent, while the constrained client polls status per AS rules.

It is **not** a way to have clients transmit usernames/passwords. Protect `user_code`/`device_code`, enforce lifetimes, defend against phishing/remote code injection, and respect polling intervals. **Never mistake `device_code` or `user_code` for a bearer access token** usable at an API.

### 7.4. Client Credentials is not a substitute for user login

`grant_type=client_credentials` lets a confidential service request an access token representing **application permissions**. If a user is operating a portal, never silently switch all requests to a high-privilege service token and skip user-level authorization.

```text
Wrong:
ROPC disabled -> backend uses a service admin token for all users

Right:
User logs in via Authorization Code/OIDC
-> AS issues token per grant/user/client
-> RS verifies audience/scope and tenant/owner policy
```

For genuinely userless service workflows, Client Credentials is the right choice **if the AS grants appropriate service permissions**. Avoid creating a "robot-user" account with username/password just to keep running ROPC for scheduled jobs.

## 8. Migration plan off ROPC in live systems

Retiring the password grant involves **two independent changes:** **applications stop collecting passwords** and **the AS stops issuing tokens for `grant_type=password`**. Deleting a UI form while leaving the old endpoint open allows SDKs/scripts or attackers to keep hitting it.

### 8.1. Inventory phase: know exactly who still uses it

Gather **safe metadata** without capturing real passwords:

| Information needed | Purpose | Safety boundary |
| --- | --- | --- |
| List of `client_id`s configured for `password` grant. | Identify apps/integrations needing migration. | Distinguish self-declared client IDs from authenticated clients in logs. |
| Frequency of `grant_type=password` by client, environment, and time. | Measure remaining dependencies. | **Never log request bodies** because they contain passwords. |
| Client type: SPA, mobile, desktop, backend, worker. | Choose Authorization Code / Device Flow / Client Credentials. | Never infer client type solely from its name or repo path. |
| Scopes and audiences each client actually needs. | Preserve functionality while minimizing privilege. | Distinguish `requested_scopes` from `granted_scopes`. |
| Dependencies on MFA/SSO/IdP/federation. | Design transition UX. | Never copy passwords/OTPs from old apps into new ones. |
| Existing refresh tokens/grants and revocation policy. | Plan logout, cutover, and legacy token cleanup. | Audit via safe references; never export raw tokens. |

All client activity metrics must come from **verified sources**, never attributing traffic to a client solely from an unauthenticated caller's self-declared `client_id`.

### 8.2. Design phase: match replacement flows to clients

1. Register appropriate clients/grants/redirect URIs at the AS, separating public and confidential clients.
2. Enable Authorization Code + PKCE for user-facing apps; use external browsers for native clients where appropriate.
3. For SPAs with backends and sensitive tokens, evaluate a BFF/session cookie + server token vault.
4. For CLIs/TVs, evaluate Device Authorization; for pure M2M backends, use Client Credentials with exact resources/scopes.
5. Where OIDC applies, verify `state`/`nonce`, issuer, and ID Token audience/signature/expiry per profile.
6. Update Resource Servers to verify `iss`, `aud`, token type, `scope`, and object-level authorization rather than trusting "token came from password grant."

Never **keep the client password form and simply rename the endpoint**. Proper migration moves **user credential collection back to the AS/IdP** instead of having clients capture and relay passwords through a different API.

### 8.3. Controlled rollout phase

```mermaid
flowchart TD
    A["Inventory clients using ROPC<br/>without logging passwords"] --> B["Choose new flow<br/>by client type"]
    B --> C["Register grants/redirects/PKCE<br/>and configure policies"]
    C --> D["Migrate client:<br/>stop collecting user passwords"]
    D --> E["Test MFA/SSO/login,<br/>scopes, audience, refresh"]
    E --> F["Track adoption<br/>via safe telemetry"]
    F --> G["Block password grant<br/>for migrated clients"]
    G --> H["Retire ROPC globally<br/>and handle legacy grants/tokens"]
    H --> I["Test fallback blocking<br/>and post-cutover audit"]
```

A practical roadmap may include:

- Coordinate with client/integration owners, providing SDKs or migration guides.
- Roll out the new flow to pilot groups, measuring login success, MFA/SSO behavior, token renewal, and redirect errors.
- Set an organizational **password-grant sunset date**, addressing straggling integrations rather than creating "permanent exceptions."
- Remove `password` from each client's allowed grants, then disable support globally on the AS as soon as feasible.
- **Never enable a fallback** like "if Authorization Code fails, try password grant"—that preserves every vulnerability.
- Evaluate legacy grants/refresh tokens: the AS may need to revoke legacy sessions/refresh families, enforce re-authentication, or run a policy-compliant safe session migration.
- Monitor rejection logs post-cutover to spot misconfigured clients and credential-probing activity without logging passwords.

### 8.4. Disabling the old endpoint does not automatically revoke issued access tokens

A JWT access token issued before disabling ROPC may stay valid until `exp` if the RS only checks signatures and expiry. Old refresh tokens can also keep minting new tokens if the AS still honors those legacy refresh grants.

Separate decisions are therefore needed:

- **Should refresh tokens/families from legacy ROPC grants be revoked?** If so, update AS grant/consent/session state cleanly.
- **Should users be forced to re-login via the new flow?** Often yes, bringing users under current MFA/SSO policies.
- **Must unexpired access tokens be invalidated early?** Consider denylists/introspection/session-aware checks, or accept short TTLs within risk tolerance.
- **Are clients using API A tokens against API B?** Keep enforcing audience validation to block token substitution during migration.

**Never rely solely on rotating a client secret** to "revoke" all circulating JWT access tokens.

## 9. What if a legacy system cannot be removed immediately?

**RFC 9700 requires not using ROPC**; complete removal remains the target. In an existing system, being unable to migrate immediately is a **temporary managed risk**, not justification to enable ROPC for new integrations.

**Transitional mitigations** (which do not make ROPC secure):

1. **Never register new clients** for the password grant; strictly bound existing legacy clients and never grant `admin`/broad resources just to avoid errors.
2. **Enforce TLS** and hardened endpoint config; keep passwords out of queries, URLs, arbitrary `Authorization` headers, logs, traces, or exceptions.
3. **Minimize privileges/token lifetimes:** AS issues minimal audiences/scopes; RS strictly verifies tokens and object-level authorization.
4. **Rate limiting, risk monitoring, account protection** against password spraying/credential stuffing; never trust client-supplied user/IP claims as sole evidence.
5. **Restrict access to code and systems** handling passwords, verify log/redaction hygiene at token endpoints and frontends, and monitor anomalies.
6. **Refresh token controls:** rotation/reuse detection or sender-constraining per client type, client/grant binding, expiry, and revocation where issued.
7. **Clear sunset deadline and accountable owner;** track telemetry to retire remaining dependencies.
8. **Never build extra workarounds collecting secondary OTPs/passwords** inside the client to prolong the legacy flow.

**Mitigations do not remove the fundamental hazard:** the client still sees user passwords. While temporarily supporting legacy constraints, document the risk, enforce the retirement schedule, and prioritize removal.

## 10. Public clients, confidential clients, and "whose password is it?"

A critical confusion arises when placing three credentials side by side:

| Credential | Who owns it? | Where should it be presented? | Must not be confused with |
| --- | --- | --- | --- |
| **Resource Owner password** | User/identity account. | At the AS/IdP login UI—never collected by an OAuth client for ROPC. | Client secret or API access token. |
| **Client secret/private key** | OAuth confidential client. | To the AS during client authentication per profile; kept server-side. | User password or proof of consent. |
| **Access token** | Credential issued by AS for client to call resources per grant. | To the **Resource Server matching audience** over an appropriate channel. | Password, refresh token, or ID Token. |
| **Refresh token** | Credential bound to client/grant for renewal. | At the AS token endpoint with required bindings. | Access token for calling Resource Servers. |
| **OIDC ID Token** | Authentication assertion addressed to the OIDC client. | Verified by the client per OIDC profile. | Access token used directly against APIs. |
| **Authorization code** | Intermediate credential for one authorization transaction. | Exchanged by the client at the AS token endpoint with PKCE/client auth as required. | Bearer access token usable at an RS. |

ROPC blurs the first two boundaries: the client has to **collect user credentials** to get tokens, even though OAuth explicitly separates client identity from principal identity. A backend holding a valid client secret is still **prohibited** from using ROPC in new designs.

### Illustrative Java code for "blocking the grant" at the token endpoint

This is **pseudocode for an ROPC-rejection policy**, not how to implement a password grant:

```java
TokenResponse handleTokenRequest(TokenRequest request) {
    // Reject password grant immediately. Never invoke user password verification code.
    if ("password".equals(request.grantType())) {
        audit.recordDeniedGrantType(
            safeCorrelationId(request),
            "PASSWORD_GRANT_DISABLED"
        ); // Never log username/password/body/secret.
        throw new OAuthError("unsupported_grant_type");
    }

    // Remaining grants go through the AS's modern pipeline.
    AuthenticatedClient client = authenticateClientIfRequired(request);
    return supportedGrantHandler.issue(client, request);
}
```

This models an AS **that does not support the password grant**. The error code may be `unsupported_grant_type` when the AS disables the grant altogether, or `unauthorized_client` when the grant exists but **that specific client is disallowed**. At an OAuth 2.0 token endpoint, client authentication failure is separate (`invalid_client`), whereas legacy ROPC credential/grant errors historically used `invalid_grant`.

**Log protection:** even if the handler rejects the grant immediately, an upstream gateway may still log raw request bodies containing `password`. Redact at the **very first ingress point**, not only via one safe audit log in the handler.

## 11. Securing tokens after replacing ROPC

Switching from ROPC to Authorization Code is a **vital architectural step**, yet does not finish token security. Required layers remain:

| Stage | Required control | Mistakes not to overlook |
| --- | --- | --- |
| **Authorization code issuance** | Exact redirect URI, `state`, PKCE, anti-AS-mix-up when multi-AS. | Code interception, open redirects, login CSRF. |
| **Token exchange** | AS checks code, client auth if confidential, verifier, grant, and policy. | Treating self-declared client ID as a secret or reusing codes. |
| **Access token issuance** | `iss`, `aud`, `scope`, expiry, token type, and granted rights. | Broad-audience tokens or unauthorized admin scopes. |
| **Token storage** | Server-side BFF vault or platform-safe storage; avoid raw AT/RT in `localStorage` where better options exist. | XSS, logs containing refresh tokens or client secrets. |
| **Transport** | HTTPS, `Authorization: Bearer` at RS, never put tokens in query strings. | URL/history/analytics/logs leaking credentials. |
| **Resource Server validation** | Verify JWT or introspect opaque token, issuer, audience, scope, token type, and data permissions. | Token substitution, ID Token confusion, BOLA/IDOR. |
| **Refresh** | Client/grant binding, rotation or sender-constraining as needed, TTL/reuse detection. | Stolen tokens refreshing indefinitely. |
| **Logout/revocation** | Revoke refresh families/sessions; manage unexpired JWTs at RS when needed. | Believing clearing `localStorage` invalidates all copies. |

A client using Authorization Code correctly can still suffer **wrong audiences, insecure refresh token storage, or missing object-level authorization**. Security does not end with choosing the right grant type.

### Passwordless and multi-factor authentication

Replacing ROPC lets the AS/IdP choose user authentication methods (password, passkey, MFA, federation) independently of the client. Still, **Authorization Code by itself does not enforce MFA**, and an **OIDC ID Token does not automatically guarantee a particular authentication strength**; configure AS policies and evaluate `acr`/`amr` or assurance mechanisms when required and supported by the profile.

**Never conclude:** "we migrated to PKCE so every user uses MFA." PKCE protects the **authorization code**, not proof of MFA.

## 12. Testing migration and ROPC blocking

Example setup:

```text
Issuer:    https://identity.example.com
Orders API audience: api://orders
Client sales-spa: public, Authorization Code + PKCE
Client portal-bff: confidential, Authorization Code + PKCE
Client report-worker: confidential, Client Credentials
Password grant: DISABLED
```

Use **synthetic test credentials and authorized test environments only**; never put real passwords into fixtures, screenshots, proxy captures, or logs.

| Scenario | Expected result |
| --- | --- |
| `sales-spa` sends `grant_type=password`. | AS rejects; does not verify password, issues no AT/RT, logs no raw body. |
| `portal-bff` sends `grant_type=password` even with valid client secret. | AS still rejects; confidential clients get no ROPC exception. |
| Client lacks permission for an enabled grant type. | `unauthorized_client` per contract; distinct from `unsupported_grant_type` when AS disables the grant globally. |
| User uses SPA Authorization Code + PKCE and logs in at IdP. | Client receives no password; `state`/PKCE and redirect verified; AS issues tokens per policy. |
| Authorization code submitted a second time. | Token endpoint rejects; code must be single-use. |
| Code exchanged with wrong `code_verifier`. | Token endpoint rejects per PKCE; no token issued. |
| Confidential backend presents wrong secret during code exchange. | Client authentication fails; no token issued. |
| Mobile app embeds shared client secret in bundle. | Security review/test flags architectural flaw; switch to public client and matching flow. |
| User logs in with MFA/passkey/federated IdP. | AS handles per policy; OAuth client never collects password/OTP. |
| SPA granted `orders:read` attempts Orders `PATCH`. | API rejects due to missing scope/operation permission. |
| Access token `aud=api://orders` calls Billing API. | Billing rejects token due to wrong audience. |
| OIDC ID Token presented to Orders API. | RS rejects due to wrong token type/purpose. |
| M2M worker uses Client Credentials with dedicated scope. | Permitted when AS policy allows; never impersonates users. |
| Legacy ROPC disabled while legacy grant refresh tokens remain active. | Verify revocation/re-authentication policy; never assume automatic invalidation. |
| Network error during code exchange. | Client retries per rules, never falling back to ROPC. |
| AS/RS writes access logs or request payloads in error reporting. | Must not record passwords, codes, raw AT/RT, client secrets, or sensitive JWT claims. |

### Self-check questions

1. Which document originally defined ROPC? Why does being defined there not justify using it today?
2. At the core of ROPC's danger, **which credential** does the client receive?
3. Why should a confidential backend with a valid `client_secret` still not collect user passwords to request tokens?
4. Can ROPC handle MFA, passkeys, SSO, and federation under modern standard flows as well as Authorization Code?
5. Which step does PKCE protect? Can PKCE cure ROPC's fundamental flaw?
6. If a scheduled job uses a "robot-user" account + ROPC to call APIs, which grant should be evaluated and with what limits?
7. When migrating from ROPC to a BFF, what should the browser hold and where should tokens live?
8. Does disabling the password grant at the AS immediately make all existing JWT access tokens rejected by RSes?
9. An OAuth client uses the code flow properly yet sends the ID Token to the Orders API. What is wrong?
10. A public SPA might still send `grant_type=password` from an old SDK after a UI migration. Where must tests check to catch it?

**Answer hints:**

1. RFC 6749 `4.3 described it historically, while RFC 9700 Security BCP now states **ROPC MUST NOT be used**.
2. The **Resource Owner's username/password**, which an OAuth client must not collect in place of the AS/IdP.
3. Client authentication and user authentication are separate; a backend secret does not stop the client from seeing the password.
4. No; password-only token requests are incompatible with modern interactive/IdP authentication, even with vendor extensions.
5. PKCE binds an authorization code to a verifier; ROPC has no code exchange to protect.
6. Client Credentials for a true confidential service with app-only authority, narrow scope/audience, and no user impersonation.
7. Browser holds an appropriate `Secure`/`HttpOnly` session cookie; AT/RT and client credentials remain server-side; still defend against CSRF/XSS.
8. No; unexpired JWTs and legacy refresh families/grants require separate policy handling.
9. The ID Token targets the OIDC client; APIs require an access token with the right audience and profile.
10. Test both **client code/SDKs** and the **AS token endpoint**, confirming `grant_type=password` is rejected and logs capture no passwords.

## 13. Implementation and legacy removal checklist

- [ ] Document **ROPC as legacy**, never selecting it for new apps; comply with RFC 9700: do not use the password grant.
- [ ] Inventory clients still using `grant_type=password` via safe metadata, **never logging usernames/passwords or raw token request bodies**.
- [ ] Migrate user-facing apps to Authorization Code + PKCE so users authenticate at the AS/IdP.
- [ ] Use a BFF/confidential backend when keeping tokens server-side; browser holds only a protected session.
- [ ] For native/mobile, use public-client Authorization Code + PKCE and compliant redirects; never embed shared client secrets.
- [ ] For input-constrained devices, evaluate Device Authorization if supported by the AS.
- [ ] For userless M2M workloads, use Client Credentials if permitted by the AS; never swap service authority for user authority.
- [ ] Clearly separate client authentication, user authentication, consent/authorization, token issuance, and RS authorization.
- [ ] Never treat client IDs, confidential client secrets, or JWT signatures as automatic grants of admin scope.
- [ ] Verify `state`, PKCE, and redirect URIs; for OIDC, verify ID Tokens and `nonce` when required by profile.
- [ ] Resource Servers verify issuer, audience, expiry, token type, scope, and owner/tenant/object permissions.
- [ ] Protect access/refresh tokens in storage and transit; avoid query strings, credential logging, and confusing ID/refresh tokens with access tokens.
- [ ] Where refresh tokens are issued, enforce binding, TTL, rotation/sender-constraining per client/risk policy, and revocation.
- [ ] Block the password grant at the AS even when the client secret is valid; **never fall back to ROPC** when the new flow errors.
- [ ] Handle legacy tokens/grants before and after cutover; never assume disabling a grant revokes unexpired JWTs.
- [ ] Test `unsupported_grant_type`/`unauthorized_client`, code reuse, wrong verifier, MFA/SSO, callback errors, scope/audience, and log redaction.
- [ ] Monitor adoption, legacy grant attempts, support feedback, and plan complete removal of password-collection code paths.

## Foundational references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** `4.3` historical Resource Owner Password Credentials definition; `4.1` Authorization Code; `4.4` Client Credentials; token request and OAuth error handling.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** states **ROPC MUST NOT be used**, anti-replay controls, PKCE, and refresh token protection.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** `code_verifier`, `code_challenge`, protecting code exchange.
- **RFC 8252 — OAuth 2.0 for Native Apps:** native public clients, external user-agents, and redirect mechanisms.
- **RFC 8628 — OAuth 2.0 Device Authorization Grant:** input-constrained devices, user codes, and device flow.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated/on-behalf-of tokens per AS policy when supported.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** anti-AS-mix-up measures in authorization responses.
- **RFC 7519 / RFC 9068:** JWT claims and the JWT profile for OAuth access tokens.
- **RFC 7662 / RFC 7009:** Token Introspection and Token Revocation.
- **OpenID Connect Core 1.0:** user authentication, ID Tokens, `nonce`, and OIDC client validation requirements.
- **OWASP OAuth 2.0 Cheat Sheet:** guidance on hardening OAuth/OIDC and avoiding deprecated flows.

**Key takeaway:** **ROPC = OAuth client collects user passwords and exchanges them directly for tokens at the AS.** It is a legacy pattern described in RFC 6749 that **RFC 9700 requires not using**. Replace it with **Authorization Code + PKCE** for user-facing apps, a **BFF** to keep tokens out of JavaScript when appropriate, **Device Authorization** for constrained devices, or **Client Credentials** for services acting strictly under their own privileges. After migration, you must still protect **access/refresh tokens, audience, scope, lifetime, revocation, and per-resource permissions**; retiring the password grant is just one essential part of a sound trust model.

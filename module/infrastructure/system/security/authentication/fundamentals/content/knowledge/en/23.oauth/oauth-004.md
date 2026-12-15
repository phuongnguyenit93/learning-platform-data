# Authorization Server

## 1. What Is an Authorization Server?

The **authorization server (AS)** is the component in OAuth 2.0 responsible for granting authorization grants and issuing tokens to clients according to configured policies. The AS verifies the client, determines the access request, applies authentication/consent rules when needed, and issues access tokens or related credentials for the client to access resource servers.

In user-interactive flows, the AS often coordinates with a login system to verify the user, handle MFA, and obtain consent. However, two concepts must be distinguished: **OAuth 2.0 is an authorization framework**, whereas **OpenID Connect (OIDC) adds an identity authentication layer** on top of OAuth 2.0. An authorization server may participate in login, but an OAuth access token is not by default proof of login for the client.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, the authorization server connects credentials, passwords/passkeys, MFA, tokens, sessions, identity federation, and trust boundaries. Learners must understand who the AS accepts requests from, which conditions it checks, which audience it issues tokens for, and how resource servers validate granted permissions.

After this lesson, learners can:

- Distinguish the authorization server, resource server, client, resource owner, and OpenID Provider.
- Describe the responsibilities and primary endpoints of an authorization server.
- Explain Authorization Code + PKCE, client credentials, and device authorization.
- Distinguish access tokens, ID tokens, refresh tokens, and authorization codes.
- Design client authentication, consent, scope, audience, and token lifetimes.
- Understand discovery, JWKS, introspection, revocation, PAR, and sender-constrained tokens.
- Identify authorization server flaws that can lead to token theft, code injection, mix-up, or privilege escalation.

## 2. Roles in OAuth 2.0

OAuth 2.0 defines coordinating roles so clients can receive permissions to access resources:

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource Owner** | Entity capable of granting resource access; usually a user | User owning profile data |
| **Client** | Application requesting permissions and using access tokens to call APIs | Web app, mobile app, or backend |
| **Authorization Server (AS)** | Validates authorization requests, enforces policy, and issues tokens | OAuth server/IAM platform |
| **Resource Server (RS)** | Hosts or provides protected resources; validates access tokens | Profile API, payment API |

~~~mermaid
flowchart LR
    U[Resource Owner] -->|Allows or denies| AS[Authorization Server]
    C[Client] -->|Authorization request| AS
    AS -->|Authorization code / token| C
    C -->|Access token| RS[Resource Server]
    RS -->|Protected resource| C
~~~

The AS and RS may reside in the same product or be operated by two independent systems. Even within the same organization, they maintain separate trust boundaries and responsibilities: the AS issues tokens per policy; the RS decides whether a token is valid for its API and whether the principal is authorized to perform a specific action.

### 2.1. Authorization Server Is Not Synonymous with Resource Server

The AS does not necessarily store business data. It typically manages clients, authorization grants, consent, authentication sessions, signing keys, and token lifecycles. The RS receives tokens and protects APIs or resources.

An API must not trust a token simply because the client claims the AS issued it. The RS must validate tokens itself or invoke a trusted introspection mechanism, checking issuer, audience, expiry, scope, and resource policy.

### 2.2. Authorization Server and OpenID Provider

An **OpenID Provider (OP)** is an authorization server that supports OIDC. OIDC adds ID tokens and identity authentication rules, such as issuer, subject, audience, nonce, authentication time, and claims.

- OAuth access tokens are used to access resource servers.
- OIDC ID tokens are sent to the client to confirm the authentication result per OIDC.
- Do not use an ID token in place of an access token when calling APIs.
- Do not interpret every OAuth access token as proof that a user has signed in.

A system may support OAuth without supporting OIDC. When user login and structured identity information are needed, the client should use OIDC or an appropriate authentication protocol.

## 3. Core Responsibilities of the Authorization Server

The AS must execute a controlled sequence of decisions:

1. Receive authorization requests or token requests via appropriate endpoints.
2. Identify the client and check whether the client is permitted to use the requested flow, redirect URI, scope, and resource.
3. For user flows, verify the user via credentials and current policy; may require MFA or step-up.
4. Determine whether the resource owner has authority to issue the grant.
5. Display and process consent when policy requires it.
6. Issue authorization codes or tokens with appropriate scope, audience, and lifetime.
7. Manage refresh, revocation, introspection, and grant status according to capabilities.
8. Protect signing keys, client credentials, sessions, and consent data.
9. Record audits, detect abuse, and provide operational/recovery mechanisms.
10. Publish metadata and public keys for client/resource server configuration and verification.

Not every flow has a consent screen. Internal clients or admin-preapproved permissions may use a different consent policy; however, skipping consent must be a deliberate governance decision, not defaulting to granting all scopes.

## 4. Common Endpoints

An authorization server may expose the following endpoints. Actual paths are defined by the issuer and should be retrieved from trusted metadata.

| Endpoint | Purpose | Typical Caller |
| --- | --- | --- |
| **Authorization endpoint** | Starts interactive flows; handles login, consent, and returns authorization response | Browser/client via user-agent |
| **Token endpoint** | Exchanges authorization code or other grants for tokens; refreshes tokens | Client |
| **JWKS URI** | Publishes public keys used to verify JWTs/assertions | Client, RS, or verification library |
| **Introspection endpoint** | Checks token status, typically returning active, scope, subject, audience, and metadata | Authorized resource server or gateway |
| **Revocation endpoint** | Requests revocation of a token or grant per policy | Client |
| **Pushed Authorization Request (PAR) endpoint** | Accepts authorization parameters over back-channel and returns a request URI | Client |
| **Device authorization endpoint** | Initiates device authorization flow for input-constrained devices | Device client |
| **Metadata/discovery endpoint** | Publishes issuer, endpoints, grants, response types, keys, and capabilities | Client/RS/admin tooling |

Not every AS supports every endpoint or extension. Clients should not construct endpoint URLs by guessing from a domain; use metadata/discovery or approved configuration, then verify the issuer.

### 4.1. Discovery and Metadata

OAuth Authorization Server Metadata is described in RFC 8414; OIDC Discovery provides metadata for OpenID Providers. Metadata may publish:

- Issuer.
- Authorization endpoint and token endpoint.
- JWKS URI.
- Introspection/revocation endpoints if present.
- Supported grant types and response types.
- Token endpoint authentication methods.
- PKCE methods or related capabilities when published.
- Signing algorithms and policy details.

Clients must verify that the issuer in metadata matches the configured/trusted issuer. Never fetch metadata from a URL provided by an untrusted request and automatically send authorization codes or client secrets to the received endpoints.

## 5. Authorization Code Flow and PKCE

**Authorization Code** is the standard flow for user sign-in and delegated authorization. The client redirects the browser to the AS; after the user authenticates and grants permissions per policy, the AS returns an authorization code via the redirect URI. The client exchanges the code at the token endpoint to obtain tokens.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant B as Browser
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Start login / access feature
    C->>C: Generate state, PKCE verifier and challenge
    C->>B: Redirect to authorization endpoint
    B->>AS: Authorization request
    AS->>U: Authenticate and consent if needed
    U->>AS: Complete policy
    AS-->>B: Redirect URI + authorization code + state
    B->>C: Callback
    C->>C: Verify state
    C->>AS: Code + redirect_uri + code_verifier
    AS->>AS: Validate code, client, redirect, and PKCE
    AS-->>C: Access token (+ ID token if OIDC)
    C->>RS: API request + access token
    RS->>RS: Validate token and authorization
    RS-->>C: Protected resource
~~~

### 5.1. PKCE

PKCE (Proof Key for Code Exchange) binds an authorization code to a client-initiated transaction:

1. The client generates a random and sufficiently strong `code_verifier`.
2. The client computes `code_challenge`, typically using the `S256` method.
3. The authorization request carries `code_challenge` and `code_challenge_method`.
4. When exchanging the code, the client sends `code_verifier`.
5. The AS recomputes the challenge and accepts only if it matches the challenge bound to the code.

PKCE reduces the risk of an attacker intercepting an authorization code and exchanging it. Do not use `plain` if `S256` is supported. PKCE does not replace redirect URI validation, state, issuer validation, or OIDC nonce.

### 5.2. State and Nonce

- **State** is generated by the client to bind the callback to the authorization transaction, helping prevent CSRF/login CSRF.
- **Nonce** in OIDC binds the ID token to the authentication request.
- **PKCE** binds the authorization code to the client transaction.

These three mechanisms serve different purposes. Do not omit state just because PKCE is used if the implementation and threat model require state; nor omit nonce in OIDC flows when the profile requires it.

### 5.3. Authorization Codes Must Be Single-Use

An authorization code is a short-lived credential, not an access token. The AS must:

- Bind the code to the client, redirect URI, and PKCE challenge.
- Set a short lifetime.
- Consume the code atomically so it cannot be exchanged twice.
- Reject codes that are already used, expired, for the wrong client, or for the wrong redirect URI.
- Avoid writing codes to logs or analytics.
- Prevent code leakage via referrer, browser history, or unnecessary URL logging.

Clients also must protect callbacks and avoid forwarding codes to third-party URLs.

## 6. Other Grants and Scope of Use

An AS may support multiple grants. Each grant represents a way a client proves eligibility to exchange for tokens.

| Grant | Used For | What Needs Control |
| --- | --- | --- |
| **authorization_code** | Interactive users, delegated access | Redirect URI, state, PKCE, one-time code |
| **client_credentials** | Service-to-service, not representing a resource owner | Client authentication, minimal scope/audience, secret/key lifecycle |
| **device_code** | Input-constrained devices such as TVs/CLIs | User code, device code, polling interval, expiry, and phishing-resistant UX |
| **refresh_token** | Exchange refresh token for a new access token | Rotation/reuse detection or sender constraint, expiry, revocation |
| **token exchange** | Exchange token across trust domains or audiences when AS supports it | Subject/actor token, audience, delegation policy, and scope |
| **implicit** | Legacy flow returning tokens via browser front-channel | Not recommended for new applications |
| **resource owner password credentials** | Client directly receives user's password | Should not be used for new flows; clients should not collect user passwords |

### 6.1. Client Credentials Is Not User Login

The client credentials grant issues a token to the client/service itself. The token represents a workload or client identity, not an end user. Never place a client-supplied user ID into a token and treat it as an authenticated user.

If a service needs to perform actions on behalf of a user, use an appropriate delegated flow or token exchange per policy; never simulate a user with client credentials.

### 6.2. Device Authorization Flow

The device flow is intended for devices with limited input capabilities. The device receives a `device_code` and `user_code`, displaying the URL and code to the user. The user uses another device to sign in at the AS and confirm the request. The device polls the token endpoint at the specified interval.

The AS must limit lifetime, polling rate, and attempt counts; the user code must be sufficiently unpredictable within its lifetime. The confirmation page must show client information and requested permissions so users avoid entering codes on spoofed pages. Do not let devices poll excessively or exchange device codes repeatedly outside policy.

## 7. Authentication, Consent, and Policy at the Authorization Server

In user flows, the AS typically combines authentication services with authorization policy:

- **Authentication:** verifies the user via password, passkey, MFA, certificate, or federated IdP.
- **Session:** maintains login state at the AS; this session is separate from the client's session.
- **Consent:** records user/admin agreement to grant permissions if policy requires it.
- **Authorization policy:** decides which scopes/resources the client may request and whether the user has authority to grant them.
- **Step-up:** requires stronger or more recent authentication before granting sensitive permissions.

The AS may require reauthentication if the user signed in a long time ago, when accessing sensitive data, or when policy requires a specific assurance level. In OIDC, parameters such as `max_age`, `acr_values`, and `claims` may participate in requesting authentication context; the OP must handle them per its published capabilities and profile.

Do not confuse "user is signed in at the IdP" with "user has approved every scope." An SSO session may skip re-entering credentials, but authorization and consent must still be applied for the specific client/resource.

## 8. Scope, Audience, and Granted Permissions

**Scope** describes the group of permissions or information the client requests. **Audience** specifies the resource server or recipient the token is directed to. Together, these two factors bound tokens.

Example authorization request:

~~~http
GET /authorize?
  response_type=code&
  client_id=portal-web&
  redirect_uri=https%3A%2F%2Fportal.example.test%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=random-state&
  code_challenge=challenge-value&
  code_challenge_method=S256
~~~

This is a simplified example; real requests require proper URL encoding, nonce when OIDC requires it, and profile-specific parameters.

The AS must not grant every scope simply because the client asked for it. It must verify:

- Is the client registered and permitted to request that scope?
- Does the user or admin have authority to grant the scope?
- Is consent present and still valid?
- Does the scope match the resource/audience?
- Is step-up/MFA required for sensitive permissions?
- Does the actually granted scope need to be narrowed relative to the request?

The RS must verify the token's audience matches the API it serves. A token intended for API A must not be accepted at API B merely because the same issuer signed the token.

## 9. Access Token, Refresh Token, and ID Token

| Type | Purpose | Who Uses/Verifies |
| --- | --- | --- |
| **Authorization code** | Short-lived credential exchanged for tokens | Client sends to token endpoint; AS consumes once |
| **Access token** | Allows client to call resource server within granted scope | Client sends; RS verifies or introspects |
| **Refresh token** | Exchanged for a new access token without re-running the full authorization flow | Client sends to AS; AS verifies and manages lifecycle |
| **ID token** | Asserts authentication event and claims about subject for the OIDC client | OIDC client verifies |

An access token can be an opaque token or a JWT. For opaque tokens, the RS typically uses introspection or state lookup via a trusted system. For JWTs, the RS verifies signature, issuer, audience, expiry, token type, and required claims.

Do not put excessive personal data into tokens. Tokens often travel through multiple components and can appear in memory, logs, or telemetry if poorly implemented. Use minimal claims and appropriate lifetimes.

### 9.1. Token Lifetime

Access tokens should have lifetimes commensurate with risk and revocation capability. Long-lived tokens reduce refresh frequency but widen the window if stolen. Overly short tokens increase refresh load and dependency on the AS.

Refresh tokens typically have longer lifecycles than access tokens and require strict protection. For public clients, refresh token rotation or sender-constrained refresh tokens should be applied per policy; reuse detection can trigger revoking the token family or related session.

## 10. Refresh Tokens and Grant Revocation

When a client uses a refresh token, the AS must verify the token belongs to the client, is still valid, has not been revoked, and remains permitted for use. The AS can apply:

- Rotation: each refresh issues a new refresh token and invalidates the old one.
- Reuse detection: detects reuse of an old token after rotation.
- Sender constraint: binds the token to a key/client when supported by the profile.
- Absolute lifetime and inactivity timeout.
- Revocation by client, user, session, grant, or security event.
- Requiring reauthentication/MFA when risk or policy changes.

If a refresh token is stolen, an attacker can maintain access after the short-lived access token expires. Therefore, refresh tokens should not be stored where public JavaScript can easily read them if a BFF/session cookie architecture is more suitable. Mobile apps must use secure storage per platform capabilities.

## 11. Token Format and Token Signing

The AS can issue opaque access tokens or JWTs. For JWTs, the AS signs tokens with a private key; the RS verifies them with the corresponding public key from JWKS or trust configuration.

A JWT access token might contain conceptual claims:

~~~json
{
  "iss": "https://issuer.example.test",
  "sub": "service-or-user-subject",
  "aud": "orders-api",
  "exp": 1795323900,
  "iat": 1795323000,
  "scope": "orders.read",
  "client_id": "portal-web"
}
~~~

This is an illustrative example, not a mandatory schema. Claim structure depends on the token profile, AS, and RS.

### 11.1. JWKS and Key Rotation

JWKS publishes public keys for recipients to verify JWT signatures. The AS must protect private signing keys, manage key IDs, algorithms, and rotation.

- Private keys are accessible only to authorized signing components.
- Public JWKS is distributed over HTTPS via the configured issuer.
- Key IDs must uniquely identify keys within the key set.
- The RS must accept only algorithms on an allowlist; never trust arbitrary algorithms in the token header.
- When rotating, publish the new key before using it, maintain an overlap suited to token lifetime/caches, then retire the old key.
- When a key is compromised, perform emergency rotation and evaluate tokens issued during the exposure window.

The RS must never fetch JWKS from a URL self-declared in the token header and trust the fetched key. The JWKS URI must be bound to a trusted issuer and verified metadata.

### 11.2. Opaque Tokens and Introspection

Opaque tokens do not carry directly readable claims at the RS. The RS sends the token to the authorization server's protected introspection endpoint to ask whether the token is active and which subject/client/scope/audience it belongs to.

Introspection enables near-real-time status checks and supports revocation, but creates an availability/latency dependency on the AS. The RS should protect the endpoint, cache within bounded limits, and avoid logging raw tokens. Caching too long can allow revoked tokens to continue being accepted.

## 12. Introspection and Revocation

These two mechanisms serve different roles:

- **Introspection:** the RS asks the AS about token status at the time of inspection. The AS may return `active` and token metadata per policy.
- **Revocation:** an authorized client or system asks the AS to invalidate a token/grant.

Having a revocation endpoint does not mean every RS immediately knows a token has been revoked. With self-verifying JWTs, an RS may continue accepting a token until expiration unless a denylist, introspection, or status update mechanism exists. The design must balance revocation latency against availability when the AS is unavailable.

The AS should support revocation workflows for events such as user logout, password reset, user disablement, refresh token reuse, client compromise, or admin consent revocation. The RS needs policies for expired tokens, invalid tokens, wrong issuer/audience, and unavailable introspection.

## 13. Pushed Authorization Requests (PAR)

PAR allows the client to send authorization parameters to the AS over the back-channel beforehand. The AS returns a short-lived request URI; the client then redirects the browser to the authorization endpoint with that request URI.

Benefits:

- Reduces putting sensitive authorization parameters in front-channel URLs.
- The AS can authenticate the client and validate the request before the browser is redirected.
- Limits certain types of request tampering and supports stricter control policies.
- Can be combined with signed request objects per supported profile.

PAR does not replace PKCE, redirect URI validation, state, or token validation. The request URI must be short-lived, bound to the client, and used only per policy; the AS must reject expired URIs or those used by the wrong client.

## 14. Client Authentication at the Token Endpoint

Confidential clients must authenticate when calling the token endpoint using their registered method. Common options:

| Method | Characteristics | Risks/Controls |
| --- | --- | --- |
| **client_secret_basic** | Client sends secret via HTTP Basic over TLS | Secret needs protection, rotation, and log redaction |
| **client_secret_post** | Client sends secret in body | Avoid logging request body; use only per policy |
| **private_key_jwt** | Client signs JWT assertion with private key | Manage JWKS, assertion lifetime, audience, and replay |
| **mTLS** | Client authenticates via certificate in TLS | PKI, certificate mapping, renewal/revocation |
| **none** | Public client uses no secret at token endpoint | PKCE and redirect binding are especially critical |

The AS must bind the client to its registered method, verify the exact credential, and prevent clients from downgrading to a weaker method. Never accept client secrets in URLs.

Public clients cannot protect static secrets embedded in browsers/mobile apps. Use Authorization Code + PKCE and environment-appropriate token protection mechanisms.

## 15. Sender-Constrained Tokens: mTLS and DPoP

A bearer access token can be used by any party holding the token. If the token is exposed, an attacker can replay it to the RS within the token's lifetime and permission scope.

**Sender-constrained tokens** bind a token to proof of control over a key or client identity:

- **mTLS-bound access token:** token bound to a client certificate/key; the RS verifies the client certificate matches the token.
- **DPoP:** the client creates a proof JWT signed with a private key, bound to the HTTP method, URI, and token per profile; the RS verifies the proof and prevents replay per required mechanism.

These mechanisms reduce the risk of a stolen token being used from another client, but do not protect if the attacker controls both the client and private key or can proxy through a legitimate device. TLS, key protection, nonce/replay controls, and authorization are still required.

## 16. Threat Model for Authorization Server

| Threat | How It Occurs | Key Control |
| --- | --- | --- |
| **Authorization code interception** | Code exposed in browser, redirect, or logs | PKCE, TLS, exact redirect URI match, one-time code |
| **Open redirect** | Redirect URI or callback forwards response to attacker domain | Exact allowlist, no broad wildcards |
| **Login CSRF** | Attacker attaches their session/authorization response to victim's browser | State, browser transaction binding, PKCE |
| **Authorization server mix-up** | Client confuses issuer/AS in multi-IdP environment | Issuer validation, issuer identification, and fixed endpoint configuration |
| **Token substitution** | Token with wrong audience/purpose accepted | Validate iss, aud, exp, type, scope, and token profile |
| **Refresh token theft** | Long-lived token stolen from storage/logs | Rotation, sender constraint, secure storage, revocation/reuse detection |
| **Client secret compromise** | Secret leaked in app, CI, logs, or repository | Public/confidential classification, secret manager, rotation |
| **Signing key compromise** | Attacker signs forged tokens | HSM/KMS, access control, emergency rotation, audit |
| **Consent phishing** | User tricked into granting broad scopes to fake app | Clear client/owner/scope display, admin policy, and revocation |
| **Scope escalation** | AS issues unpermitted scopes or RS misinterprets | Scope allowlist, audience binding, least privilege |
| **Device flow phishing** | Attacker tricks user into entering code on fake page | Display client and permissions, code entropy, expiry, and rate limit |
| **PAR/request URI replay** | Request URI leaked or used by wrong client | TTL, client binding, one-time/defined-use policy |
| **Introspection abuse** | Attacker uses endpoint to probe tokens | Client auth, rate limit, minimal response |
| **JWKS confusion** | RS trusts keys from untrusted URL or weak alg | Issuer-bound metadata, allowlist, and key rotation |
| **Tenant confusion** | Token or consent used for wrong tenant | Issuer/tenant/audience binding and authorization |

## 17. Designing and Operating a Secure Authorization Server

Principles to maintain:

1. Prefer Authorization Code + PKCE for interactive sign-ins.
2. Do not use implicit grant or Resource Owner Password Credentials for new applications.
3. Authenticate clients at the token endpoint according to client type and registered method.
4. Exact-match redirect URIs; verify issuer, state, nonce, and PKCE per flow.
5. Issue tokens with minimal scope, audience, and lifetime.
6. Protect refresh tokens and signing keys; maintain rotation, revocation, and incident procedures.
7. Apply MFA/step-up based on risk, while keeping authentication policy distinct from authorization policy.
8. Isolate tenants and environments; never arbitrarily share client secrets/signing keys.
9. Protect the admin console, registration API, consent management, and metadata.
10. Monitor anomalies: code failures, refresh reuse, token issuance spikes, consent changes, key rotation, and client abuse.
11. Keep system clocks synchronized to handle expiry, nonce, and assertions.
12. Test both happy paths and negative paths before enabling production.

The AS is critical security infrastructure. AS administrative privileges, signing keys, and the registration store typically have broad blast radius; enforce least privilege, tamper-evident audits, and recovery procedures when the system or signing keys face incidents.

## 18. Authorization Server Review Checklist

| Question | Sign of Good Design |
| --- | --- |
| Are AS and RS roles clearly separated? | Clear token contract and trust boundaries |
| Is the issuer fixed and trusted? | Discovery/JWKS bound to configured issuer |
| Are clients properly classified? | Public clients use PKCE, confidential clients authenticate at token endpoint |
| Are redirect URIs exact matched? | No wildcards/open redirects |
| Are authorization codes one-time with short TTL? | Client/redirect/PKCE binding enforced |
| Are state, nonce, and issuer verified? | Each mechanism used for its intended purpose |
| Are grant types minimized? | No unnecessary legacy flows enabled |
| Are scopes/audiences restricted? | Least privilege, RS-specific audience |
| Are token types distinguished? | ID tokens not used in place of access tokens |
| Are refresh tokens protected? | Rotation/reuse detection, expiry, and revocation |
| Do JWKS/signing keys have a lifecycle? | Protected private keys, public key rotation, and emergency plan |
| Are introspection/revocation protected? | Client auth, rate limit, clear cache policy |
| Is consent transparent? | Client and scope clearly displayed, revocable |
| Are device/PAR flows abuse-resistant? | Binding, TTL, polling/rate limit |
| Are sender constraints needed? | DPoP/mTLS evaluated per threat model |
| Is logging safe? | No codes, secrets, raw tokens, or private keys logged |
| Are there negative tests? | Wrong issuer/audience, replay, expired, redirect mismatch, key revocation |

### Self-Check Scenarios

**Scenario 1:** A client receives an access token from the AS. Can that token be used to prove to the client that the user has logged in?

**Answer:** Not by default. An access token is intended for the resource server. If a user authentication result in OIDC is needed, the client validates the ID token per OIDC.

**Scenario 2:** An SPA is issued a client secret and uses it to call the token endpoint. Can the SPA be treated as a confidential client?

**Answer:** No. A secret in the browser can be extracted. An SPA is a public client and should use Authorization Code + PKCE.

**Scenario 3:** The RS verifies the JWT signature but ignores the audience. What is the risk?

**Answer:** Tokens issued for another API/client can be misused here. The RS must verify audience and token purpose.

**Scenario 4:** The AS uses refresh token rotation. An old, already-replaced refresh token appears again. What should be done?

**Answer:** This may indicate token theft/replay. The AS should apply reuse detection and revoke the token family/session per policy and log an audit event.

**Scenario 5:** A client credentials token contains a `sub` representing a service account. Can it be treated as a logged-in user?

**Answer:** No. The token represents a client/workload. If user delegation is needed, use a flow or token exchange with appropriate subject/actor binding.

## 19. Key Takeaway

**The authorization server is where policies are enforced and tokens are issued in OAuth 2.0.** It identifies clients, validates flows/redirects, authenticates users or clients as appropriate, handles consent and scope, and issues tokens for the appropriate resource servers. OIDC adds ID tokens and identity authentication rules; an OAuth access token does not automatically serve as login proof for the client.

A secure AS requires Authorization Code + PKCE, exact redirect URIs, state/nonce/issuer validation, proper client authentication, minimal token scope/audience/lifetime, refresh rotation, key management, introspection/revocation, and auditing. Resource servers must still independently validate tokens and authorization. Protect the entire lifecycle from client registration, authorization requests, and token issuance through refresh, revocation, and incident response.

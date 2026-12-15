# Registered Client

## Learning Objectives

The **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module examines trust models and secure token lifecycles: distinguishing **JWTs**, **opaque tokens**, **access tokens**, and **refresh tokens**, using OAuth 2.0/OpenID Connect (OIDC), issuing and validating claims, scopes, and audiences, storage, revocation, and preventing token theft or replay. Within the **Authorization server** chapter, the **"Registered client"** lesson focuses on the core configuration object of the Authorization Server (AS): **who a registered OAuth/OIDC client is, which grants it may use, under what conditions it may receive tokens, and how it must authenticate with the AS?**

After this lesson, learners will be able to:

- Explain **registered client**, `client_id`, registration metadata, **client authentication**, and how they differ from user authentication/authorization grants.
- Distinguish **public clients** (SPA, native) and **confidential clients** (server-side/BFF, machine-to-machine), understanding why `client_id` is not a secret and public clients cannot hide a shared client secret.
- Read and design registration fields: `redirect_uris`, `grant_types`, `response_types`, `token_endpoint_auth_method`, `scope`, `jwks_uri`, `client_name`, `post_logout_redirect_uris`, and AS-defined settings.
- Enforce **Authorization Code + PKCE `S256`**, client/redirect binding, issuer, and resource/audience restrictions.
- Choose client authentication methods: `client_secret_basic`, `client_secret_post` (discouraged/restricted), `private_key_jwt`, mTLS, and `none` for public clients; distinguish client assertions from access tokens.
- Understand **static registration**, **Dynamic Client Registration (RFC 7591)**, and **registration management (RFC 7592)**, how to restrict who may register/modify clients, and how to protect registration credentials.
- Design the lifecycle of **client secrets/keys/certificates**, redirect URIs, consent, refresh-token families, grant restrictions, disabling/decommissioning, and security audits.
- Practice configuring **Spring Authorization Server `RegisteredClient`**, Java/Spring Security Resource Servers, security scenarios, a test matrix, and a deployment checklist.

> **Core rule:** **`client_id` identifies a client within an Authorization Server's scope; it does not prove that the calling party is actually that client.** The AS trusts a confidential client only after **valid client authentication**; for public clients, the AS must rely on registration policies, PKCE, redirect URIs, refresh-token replay controls, and other constraints. **A registered client does not automatically gain access to user data**: effective permissions still depend on the authorization grant, user/consent, resource/audience, scope, and Resource Server checks.

## 1. What Is a Registered Client?

In OAuth 2.0, a **client** is an application requesting access to protected resources on behalf of a Resource Owner or under the application's own authority, depending on the grant. A **registered client** is the **client record managed by the AS**, containing identification details, permitted endpoints/mechanisms, and policies for evaluating authorization/token requests.

Example system:

```text
Issuer / Authorization Server: https://identity.example.com
Resource Server:               https://api.example.com
Client A:                      orders-web-bff (confidential)
Client B:                      orders-spa (public)
Client C:                      billing-worker (confidential)

Registered clients at AS:
  orders-web-bff -> authorization_code, refresh_token, PKCE, redirect URI
  orders-spa     -> authorization_code, PKCE, no shared client secret
  billing-worker -> client_credentials, client auth via private_key_jwt/mTLS
```

The AS **does not** treat these three clients as identical merely because they all call Orders API. Each client has its own registration/policy; an AT intended for `api://orders` does not become a credential to impersonate another OAuth client at the AS.

### 1.1. Involved Roles

| Component | Primary Responsibility |
| --- | --- |
| **Resource Owner / End User** | Authenticates and decides whether to authorize the client per authorization flow and AS policy. |
| **OAuth Client** | Initiates authorization, receives codes/tokens, stores credentials appropriately for its architecture, and uses ATs at the RS. |
| **Authorization Server (AS)** | Stores/validates registered clients, authenticates clients when required, evaluates grants, and issues/revokes tokens. |
| **OpenID Provider (OP)** | An AS supporting OIDC, issuing ID Tokens and providing authentication information to Relying Parties. |
| **Resource Server (RS)** | Verifies ATs for valid issuer, audience, token type, lifetime, scopes/revocation, and object-level authorization. |

**A registered client is a trust configuration at the AS, not a user table.** One client can serve thousands of users; one user can use multiple clients. Do not create a separate client registration per browser tab or per access token.

### 1.2. Position in the OAuth Authorization Code Flow

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as OAuth Client
    participant B as Browser
    participant AS as Authorization Server
    participant DB as Registered Client Store
    participant RS as Resource Server
    C->>B: Redirect to /authorize + client_id
    B->>AS: Authorization request (client_id, redirect_uri, scope, PKCE)
    AS->>DB: Lookup registered client by issuer + client_id
    DB-->>AS: Allowed redirect URI, grants, scopes, PKCE policy
    AS->>AS: Validate registration, user login & consent
    AS-->>B: Authorization code K + state
    B->>C: Callback with K/state
    C->>AS: POST /token with K, verifier, client auth if required
    AS->>DB: Verify client registration and auth method
    AS->>AS: Verify one-time code, client/redirect, PKCE, grant policy
    AS-->>C: AT (+ ID Token/RT per policy)
    C->>RS: Authorization: Bearer AT
    RS->>RS: Verify AT + business/object authorization
    RS-->>C: Resource or error
```

`client_id` appearing in a front-channel authorization request **is normal and not confidential**. What matters is that **the AS must never treat the presence of `client_id` as authenticating a confidential client**, and must validate all relevant parameters against the registration.

### 1.3. How Does a Registered Client Differ From an Authorization Grant?

| Registered Client | Authorization Grant / Consent |
| --- | --- |
| Identifies and configures an **application** known to the AS. | Represents a decision/delegation for **one client**, subject/resource/scope under a flow. |
| Can persist for years across many user sessions. | Has an issuance/revocation/expiration lifecycle scoped by user/client/resource/policy. |
| Contains `client_id`, redirect URIs, auth method, allowed grants, allowed scopes. | Contains subject/client binding, approved scopes/resources, grant status/version, and consent where applicable. |
| Can be disabled, have keys rotated, or be decommissioned. | Consent/grant/refresh family can be revoked without deleting the client registration. |
| Does not itself grant permission to read any resource. | Still must be evaluated by the AS and enforced via object-level authorization at the RS. |

**Example:** User A revokes `orders:write` from `orders-web-bff`. That does not force the AS to delete the `orders-web-bff` client registration; the AS must invalidate/adjust User A's grant and handle AT/RTs per policy. Conversely, disabling the **client registration** affects all grants/sessions belonging to that client—a far broader impact.

## 2. `client_id`, Internal ID, and Client Identity

The AS typically needs two identifiers:

- **`client_id`**: string issued by the AS and used by the client in the OAuth protocol; exposed to browsers/public clients and may appear in authorization URLs.
- **Internal record ID**: internal database/framework key used for versioning, indexing, and auditing; not necessarily equal to `client_id`.

Example schema:

```json
{
  "internal_id": "8c9a6b1d-8a54-470e-9e30-8f4d9ba77567",
  "issuer": "https://identity.example.com",
  "client_id": "orders-web-bff",
  "display_name": "Orders Portal",
  "client_type": "confidential",
  "enabled": true
}
```

**This is an illustrative system schema**, not a mandatory RFC response. **`client_id` only has meaning within its AS/issuer context**, so an RS or another AS must never assume two identical client ID strings represent the same identity.

### 2.1. `client_id` Is Not a Password

An SPA contains:

```javascript
const CLIENT_ID = "orders-spa"; // Public identifier, not a secret.
```

Anyone inspecting source/devtools can read this ID; **that itself is not a vulnerability**. The danger arises if the AS allows:

```text
POST /token
client_id=orders-spa
grant_type=authorization_code
code=K

-> Issues token without checking code/PKCE/redirect/client binding.
```

**Client ID is a lookup key, not proof of possession.** Confidential clients need an appropriate credential/private key/certificate; public clients need the constraints enforceable in a public architecture.

### 2.2. Should an SPA and BFF Share One `client_id`?

Generally, **registrations should be separated** when security profiles differ:

```text
orders-spa:
  public, PKCE, token endpoint auth method none, browser CORS policy.

orders-web-bff:
  confidential, PKCE, private_key_jwt or client_secret_basic,
  tokens server-side, BFF HTTPS callback.
```

Merging both applications under one `client_id` risks **downgrading client authentication**, mixing redirect URIs, grants/scopes, and audit events. Any combined approach must be explicitly supported by the AS profile and strictly evaluated—never treat an SPA as confidential merely because it shares an ID with a BFF.

### 2.3. Client Owner, Contacts, and Environments

Records should carry operational metadata:

- Responsible owner/team and contact channel in case secrets leak or a redirect URI faces takeover.
- Separate `dev`/`staging`/`prod` environments.
- Verified domain/app owner and actively maintained callback list.
- Security classification, rotation policy, and review/decommission schedule.
- Trusted legal/privacy links when the AS renders consent branding.

These fields may **fall outside the core protocol**, yet are vital for governance. **Never treat `client_name`/`logo_uri` as proof of domain ownership or client authentication**; they may merely be registrant-supplied display strings.

## 3. Registration Metadata: Which Fields Govern Behavior?

A registration can be described using standard OAuth/OIDC attributes plus AS-specific policy extensions.

### 3.1. Key Fields Table

| Field | Meaning | Security Checks |
| --- | --- | --- |
| **`client_id`** | Client identifier at the AS. | Not secret; clear issuer/tenant namespacing. |
| **`client_secret`** | Shared credential if issued by AS for a confidential client. | Hash/secret vault, rotate, do not return arbitrarily; never use for public SPA/mobile. |
| **`redirect_uris`** | List of URIs receiving authorization responses. | HTTPS for browser web, exact match, no wildcards/open redirects, prevent domain takeover. |
| **`grant_types`** | Permitted authorization grants, e.g., `authorization_code`, `refresh_token`, `client_credentials`. | Token endpoint rejects grants outside registration/policy. |
| **`response_types`** | Authorization response types, usually `code`. | Do not enable implicit `token` needlessly; consistent with grants/profile. |
| **`token_endpoint_auth_method`** | Client authentication method at the token endpoint. | `none` only for public; confidential methods must be fully verified. |
| **`scope` / allowed scopes** | Set of scopes the client may request. | Never treat registered scopes as user/AS-approved scopes. |
| **`jwks_uri` or `jwks`** | Public keys for client JWT authentication/encryption/signatures when supported. | Trusted HTTPS URI, key ownership, `kid`/`alg` constraints, and rotation. |
| **`client_name`, `logo_uri`, `client_uri`** | Consent branding/UX. | Domain verification and anti-phishing/SSRF/remote resource abuse protection when fetching URLs. |
| **`contacts`** | Operational/security owners. | Never turn contact info into an auth factor. |
| **`post_logout_redirect_uris`** | Destinations for OIDC RP-Initiated Logout when supported by OP. | Registered separately; not automatically equal to OAuth login `redirect_uris`. |
| **`require_pkce`/`require_proof_key`** | AS policy requiring PKCE (often implementation-specific field). | Enforce `S256`; no downgrade or skipping verifier. |
| **Token lifetimes/refresh policy** | `access_token_ttl`, `refresh_token_ttl`, rotation/sender constraint (AS-dependent). | Risk-based; never grant long lifetimes merely because a client is registered. |
| **Allowed resources/audiences** | APIs for which the client may request ATs when AS supports resource indicators. | Never issue ATs for arbitrary `aud`/`resource` values from requests. |

**Distinction:** field names such as `redirect_uris`, `grant_types`, `response_types`, and `token_endpoint_auth_method` are standard in **RFC 7591 dynamic registration metadata**; Spring Authorization Server has its own **API/field model names** (e.g., `redirectUri(...)`, `authorizationGrantType(...)`, `clientAuthenticationMethod(...)`). Do not try feeding the JSON examples directly as Spring config files without a mapping layer.

### 3.2. Sample Registration JSON — Confidential Web Client

```json
{
  "client_name": "Orders Portal BFF",
  "redirect_uris": [
    "https://portal.example.com/login/oauth2/code/identity"
  ],
  "grant_types": ["authorization_code", "refresh_token"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "private_key_jwt",
  "scope": "openid profile orders:read orders:write",
  "jwks_uri": "https://portal.example.com/.well-known/jwks.json",
  "client_uri": "https://portal.example.com",
  "contacts": ["security-team@example.com"]
}
```

**This is an illustrative RFC 7591-style metadata request** and does not assert that every AS supports dynamic registration or accepts these exact scopes/fields. Having `refresh_token` in `grant_types` **only permits considering the refresh grant**, not guaranteeing the AS issues an RT on every login. Never assume the user consented to `orders:write` simply because it appears in client metadata.

### 3.3. Sample Registration JSON — Browser SPA

```json
{
  "client_name": "Orders SPA",
  "redirect_uris": [
    "https://app.example.com/auth/callback"
  ],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "none",
  "scope": "openid profile orders:read",
  "client_uri": "https://app.example.com"
}
```

An SPA has no `client_secret`. At runtime, **authorization requests must still use PKCE `S256`**, and callbacks must be bound by `state`, issuer, and transaction/redirect URI. If the AS supports RTs for SPAs, configure replay protection (rotation or sender-constraining) and token storage/expiry policies; never add `refresh_token` to metadata merely to "keep an RT forever."

### 3.4. Sample Registration JSON — Machine-to-Machine

```json
{
  "client_name": "Billing Worker",
  "grant_types": ["client_credentials"],
  "response_types": [],
  "token_endpoint_auth_method": "private_key_jwt",
  "scope": "billing:submit",
  "jwks_uri": "https://billing.example.com/oauth-client-jwks"
}
```

Client Credentials uses **application privileges**, not an end-user login. Do not require a browser redirect URI for a workload using only the `client_credentials` token endpoint, and never insert `sub=user-42` into an AT merely because a service calls an API on someone's behalf without an explicit delegation grant.

## 4. Public and Confidential Clients: Trust Model

**Confidential clients** are capable of keeping credentials secret from the Resource Owner/user-agent given their deployment and environment. **Public clients** cannot keep credentials secret in that manner (browser SPAs, widely distributed native/mobile binaries).

| Characteristic | Public Browser SPA | Public Native/Mobile | Confidential Web BFF/Server | Confidential Backend Workload |
| --- | --- | --- | --- | --- |
| Where does it run? | JavaScript in browser. | User's device. | Organization-controlled backend. | Controlled backend/workload. |
| Can it keep a shared secret? | **No**. | **Not** reliably in widely distributed binaries. | Yes, with secret manager/IAM. | Yes, with workload identity/secret manager. |
| Token endpoint auth | Usually `none`; PKCE/code binding still mandatory. | Usually `none` + PKCE; OS app links/loopback callbacks per RFC 8252. | `client_secret_basic`, `private_key_jwt`, mTLS per registration. | `private_key_jwt`/mTLS/secret per policy. |
| Authorization Code redirect | HTTPS SPA path. | App link/custom scheme/loopback per native profile. | HTTPS BFF server endpoint. | Not needed if `client_credentials` only. |
| RT replay protection | Rotation or sender-constraining per OAuth Security BCP when RT issued. | Same as public client. | RTs still protected, rotated/bound per risk policy. | Typically no RT issued in `client_credentials` grant. |
| Primary risks | XSS, token storage, browser policy, callbacks. | App impersonation, deep-link interception, lost device. | Secret/key compromise, session cookies, CSRF, BFF vault. | Compromised workload identity/keys, excessive scope. |

### 4.1. Putting `client_secret` in JavaScript Does Not Make an SPA Confidential

```javascript
// ANTI-PATTERN: client_secret is inside the bundle and anyone can read it.
const clientId = "orders-spa";
const clientSecret = "hard-coded-shared-secret"; // INSECURE.
```

Minification, removing source maps, or obfuscation **cannot prevent extracting secrets** from the browser. The AS should register this client as public with `token_endpoint_auth_method=none`, PKCE `S256`, exact redirect URI, and a browser token-protection threat model. If confidential authentication is required, move token exchange/secrets to a **BFF**.

### 4.2. Confidential Means Credentials Are Actually Protected by the Environment

A BFF configured with `client_secret_basic` that logs secrets, bakes them into a public Docker image, or exposes them to browsers via `/config` **no longer satisfies confidential client assumptions**. A client authentication method is only meaningful when keys/secrets are truly guarded and rotation/invalidation works.

### 4.3. Sender Constraints Do Not Turn a Public Client Into Confidential

DPoP (RFC 9449) or mTLS-bound tokens (RFC 8705) restrict replay using copied tokens. However, a DPoP private key inside a browser can be used by **same-origin scripts** to sign proofs while XSS is running; it does not turn browser JavaScript into a confidential server. **Never use sender constraints as an excuse to drop PKCE, scope restrictions, or revocation.**

## 5. Client Authentication: How Does the AS Verify Who Calls `/token`?

**Client identification** means seeing a request declare `client_id=orders-web-bff`. **Client authentication** means the AS verifies the caller possesses the **credential/key/certificate** bound to the client registration. These are distinct:

```text
Client identification:
  client_id=orders-web-bff
  -> AS knows which registration to look up.

Client authentication:
  Client proves possession of registered secret/key/certificate.
  -> AS has proof the caller is authenticated per auth method.
```

Public clients can be **identified** by `client_id` yet cannot authenticate reliably using a shared secret embedded in distributed apps. The AS must never treat a public `client_id` as proof of identity at the token endpoint.

### 5.1. Choosing a Method Based on Credential Protection Capability

| Method | How It Works | Suitability / Warnings |
| --- | --- | --- |
| **`client_secret_basic`** | Client sends ID/secret in HTTP Basic at token endpoint over TLS. | Confidential servers; secret in vault, redaction, expiry/rotation. |
| **`client_secret_post`** | Client sends ID/secret in form POST body. | Only when permitted by AS/profile; body capture/logging can leak credentials. Usually prefer Basic or stronger methods when available. |
| **`private_key_jwt`** | Client signs JWT client assertion with private key; AS verifies registered public key. | Confidential backends; supports key rotation/JWKS; check `iss`/`sub`/`aud`/`exp`/`jti` replay. |
| **`tls_client_auth` / `self_signed_tls_client_auth`** | Client authenticates via mTLS and corresponding certificate profile. | TLS/client cert infrastructure with sound trust model; requires cert lifecycle/rotation/revocation. |
| **`none`** | No confidential client authentication; public client presents `client_id` when required by profile. | Browser SPA/native public; requires PKCE, redirect/client/code binding, RT replay protection. |

**Important distinction:** a request carrying `Authorization: Bearer <access_token>` is **presenting an AT to a Resource Server**, not a default OAuth client authentication method at the AS token endpoint. A `private_key_jwt` **client assertion** is likewise not a JWT access token; its `aud` targets the AS token endpoint per profile.

### 5.2. HTTP Example of `client_secret_basic`

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <base64-encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_K&redirect_uri=https%3A%2F%2Fportal.example.com%2Flogin%2Foauth2%2Fcode%2Fidentity&code_verifier=VERIFIER_V
```

**`Basic` does not encrypt the secret against header observers**; Base64 is merely encoding. HTTPS, proxy redaction, and secret storage are mandatory. Constructing the Basic value per RFC requires proper encoding/escaping rather than naive raw string concatenation in all cases.

### 5.3. HTTP Example of `private_key_jwt`

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=billing%3Asubmit&client_id=billing-worker&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<signed-client-authentication-jwt>
```

Illustrative JWT assertion payload:

```json
{
  "iss": "billing-worker",
  "sub": "billing-worker",
  "aud": "https://identity.example.com/oauth2/token",
  "iat": 1800000000,
  "exp": 1800000060,
  "jti": "assertion-4f18e63a"
}
```

With `private_key_jwt`, the AS must:

1. Look up the registration by client identity per profile.
2. Trust **only the exact public keys/JWKS bound to the client**, never fetching arbitrary `jku`/`x5u` URLs from the JWT header.
3. Verify signature/allowed `alg`, key type, `kid`, and anti-algorithm-confusion policies.
4. Check `iss`/`sub` match the client ID, `aud` matches the profile-defined AS endpoint identifier, `exp`/`iat` are sufficiently short, and `jti` is unused when replay protection requires it.
5. Never accept a JWT assertion signed by an **AS signing key** as client authentication merely because the signature is "valid": these belong to separate trust namespaces.
6. Return an appropriate authentication error if the assertion is expired/replayed/misbound; never log raw JWT assertions.

**Warning:** `client_assertion` used for authentication and `grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer` (JWT bearer grant) are two different mechanisms. Do not confuse client authentication assertions with credentials for impersonating end users.

### 5.4. mTLS: Client Authentication vs. Sender-Constrained Tokens

mTLS serves **two potentially related yet non-identical purposes**:

- **mTLS client authentication:** AS verifies the client certificate against registration/trust chain (`RFC 8705`).
- **Certificate-bound access token:** AT contains an appropriate binding, and the RS verifies the API caller's certificate matches the token binding.

A client authenticating at `/token` via mTLS **does not automatically ensure** the resulting AT is certificate-bound unless AS/client/RS enable and enforce that profile. Conversely, a sender-constrained AT does not replace checks for `aud`, scope, expiry, revocation, or object policy.

### 5.5. Never Let Requests Choose a Weaker Auth Method

A confidential client registered with `private_key_jwt` must not fall back to:

```text
if client_assertion_missing:
    accept client_id only    // WRONG
```

That turns a confidential client into a public client whenever an attacker chooses. The AS must **enforce the registered method** or an explicitly governed migration policy, never silently downgrading when a secret expires or key rotation breaks.

## 6. Redirect URIs and Callback Binding in Registration

When authorization responses traverse the browser, `redirect_uri` is **the boundary where the AS is permitted to return codes**. It must be registered by the client and verified by the AS before issuing an authorization code.

### 6.1. Exact Matching and HTTPS

Suppose a registration contains:

```text
https://portal.example.com/login/oauth2/code/identity
```

The following URIs **are not the registered URI**:

```text
https://portal.example.com/login/oauth2/code/identity/
https://portal.example.com/login/oauth2/code/identity?next=...
https://evil.example.net/login/oauth2/code/identity
http://portal.example.com/login/oauth2/code/identity
```

Per **RFC 9700**, the AS requires exact redirect URI matching against client registration, with a specific exception for **native loopback redirect ports** per RFC 8252. **Browser web/SPAs** must never abuse native loopback exceptions to allow arbitrary hosts/paths/ports.

### 6.2. Do Not Register Wildcards or Open Redirectors

Anti-patterns:

```text
https://*.example.com/*
https://portal.example.com/redirect?next=*
https://portal.example.com/?return=https://attacker.example/
```

A subdomain takeover or open redirect can send codes to an unintended destination. **Never register a redirect URI pointing to an open redirect endpoint as a "relay station"** for authorization responses.

Register **specific URIs**; post-login return paths should be stored beforehand in a trusted transaction/state mapping, then redirected only to a validated **internal relative path** after the code/ID Token is verified.

### 6.3. Redirect URIs Must Not Contain Fragments

```text
https://app.example.com/#/auth/callback
```

OAuth redirect endpoint URIs must not contain fragments. Using a browser hash router is not a reason to register callbacks with `#...`. Use a hosted path like `https://app.example.com/auth/callback`, then navigate the client router after processing the authorization response.

### 6.4. Code + PKCE and `state`

```mermaid
flowchart TD
    A["AS receives /authorize with client_id"] --> B["Lookup Registered Client"]
    B --> C{"grant/response_type<br/>permitted?"}
    C -- No --> X["Reject"]
    C -- Yes --> D{"Exact registered<br/>redirect_uri?"}
    D -- No --> Y["Safe error at AS<br/>DO NOT redirect to invalid URI"]
    D -- Yes --> E{"Valid PKCE S256<br/>and consent/user policy?"}
    E -- No --> Z["Deny or prompt interaction"]
    E -- Yes --> F["Issue short-lived authorization code<br/>bound to client + redirect + PKCE"]
    F --> G["Callback code + state"]
    G --> H["Client verifies state/issuer,<br/>exchanges code at trusted token endpoint"]
```

AS and client must coordinate:

- AS enforces `client_id`, registered redirect URI, allowed `response_type=code`, and PKCE challenge.
- Client generates random `state`, binds it to the browser transaction and expected issuer, and verifies it prior to token exchange.
- Code must be short-lived, **one-time**, bound to `client_id`, redirect URI (per grant), and PKCE challenge.
- Token endpoint verifies verifier/client authentication/binding; never exchange a code if the client ID is wrong or URI was altered.
- OIDC RP checks ID Token issuer, audience, nonce where applicable, and signature/time; **an authorization code itself is not login success**.

### 6.5. A `redirect_uri_mismatch` Error Is Not a CORS Error

**`redirect_uri`** is the full URI validated by the AS for the authorization response. **CORS origin** comprises only scheme/host/port and governs whether browser scripts can read cross-origin token endpoint responses. An SPA can redirect validly yet fail CORS during token exchange; never "fix" that by enabling wildcard redirects.

**`post_logout_redirect_uri`** in OIDC RP-Initiated Logout is also a separate registry, not interchangeable with the OAuth authorization callback by default.

## 7. Allowed Grant Types, Response Types, and Token Lifecycle

A registered client is **permitted to use only** the grants/response types defined for it by the AS. Each grant has a distinct trust model:

| Grant / Response | Actor Using It | Security Policy |
| --- | --- | --- |
| **`authorization_code` / `response_type=code`** | Browser user authorization via redirects, SPA/BFF/native. | Exact redirect URI, PKCE `S256`, state/issuer binding, one-time code, client auth if confidential. |
| **`refresh_token` grant** | Client holding valid RT from a prior authorization grant. | RT/client/grant binding, expiry, rotation/replay detection or sender constraint for public clients; revocation. |
| **`client_credentials`** | Confidential machine client acting under application privileges. | Client authentication, scope/resource restrictions, never fake a user subject. |
| **`urn:ietf:params:oauth:grant-type:device_code`** | TV/CLI/input-constrained device when AS supports RFC 8628. | Client/user code binding, polling interval/expiry, anti-device-phishing, public client policy. |
| **Token Exchange (`RFC 8693`)** | Authorized service exchanging tokens for controlled delegation/impersonation. | Subject/actor/delegation policy, requested audience/resources, token provenance, and issuance restrictions. |
| **Implicit `response_type=token`** | Legacy front-channel AT. | **Do not enable for new designs** when Code+PKCE applies; front-channel/fragment AT exposure risks. |
| **Resource Owner Password Credentials** | Legacy password grant. | Do not implement for new clients; RFC 9700 advises against using this grant due to user password exposure risks. |

**Being allowed `authorization_code` does not automatically mean `refresh_token` is allowed.** The AS must evaluate each request; e.g., a BFF only receives an RT if policy/scope/consent/resource requests it and the AS permits it. In OAuth/OIDC, `offline_access` has profile-defined semantics, not "if this scope appears, the AS is forced to issue an RT regardless of policy."

### 7.1. Grant Policy at the Token Endpoint

Decision pseudocode:

```text
client = findByIssuerAndClientId(request.client_id)
require(client.enabled)
require(request.grant_type in client.allowed_grants)

if client.confidential:
    requireAuthenticateByRegisteredMethod(request, client)
else:
    requirePublicClientProfileAndBindings(request, client)

if grant_type == authorization_code:
    requireValidOneTimeCodeBoundTo(client, redirect_uri, PKCE)
if grant_type == refresh_token:
    requireActiveRefreshFamilyAndGrantBoundTo(client)
if grant_type == client_credentials:
    requireConfidentialClientWithApprovedResourceAndScopes

authorizeScopesResourcesAudienceUnderPolicy()
issueLeastPrivilegeTokenWithBoundedLifetime()
```

**Exact ordering depends on the framework**, yet **never issue tokens merely because `grant_type` and `client_id` appear in registration**. Specific grant artifacts, authorization state, and token bindings must all be verified.

### 7.2. AS Must Not Issue RT on `client_credentials` Merely Because Client Has `refresh_token` Grant

Per the OAuth 2.0 model, in the Client Credentials flow a client can request another AT using client authentication directly; **refresh tokens should generally not be issued** for this grant. Never do this automatically:

```text
if "refresh_token" in client.allowed_grants:
    issue_refresh_token_for_every_grant()  // WRONG
```

Issuance policy must depend on the **actual grant**, client type, risk, and standards/profiles.

### 7.3. Access Token Type/Format Must Not Be Dictated Arbitrarily by Client Input

The AS may configure JWT ATs or opaque ATs per resource/policy. Client registration does not allow clients to arbitrarily specify:

```text
requested_alg=none
token_audience=api://admin
expires_in=315360000
```

and have the AS accept them. Token type, signing/encryption, `iss`, `aud`, `exp`, scopes, and sender constraints must originate from **trusted AS policy**, potentially constrained by client/resource registration.

## 8. Scope, Resource/Audience, and Consent: Registration Is Not Access Permission

Suppose a client registers allowed scopes:

```text
orders:read orders:write profile openid
```

This only states that the client **may request** those scopes. To grant effective permissions, the AS must still evaluate:

1. Whether the **Resource Owner/user** is authenticated and what permissions they hold (if a user flow).
2. Whether **consent** was already granted or needs prompting, for specific scopes/resources.
3. Whether **business/admin policy** restricts the client/tenant/subject.
4. Whether **requested resources/audiences** belong to APIs the client is permitted to access.
5. Whether the **grant and refresh family** are currently ACTIVE, not revoked or violating policy.
6. Whether **token lifetime/sender constraints** fit the risk level.

### 8.1. Example Scope-Narrowing Flow

```text
Registered client:
  allowed = orders:read orders:write

Authorization request:
  requested = orders:read orders:write

User consent + AS policy:
  granted = orders:read

Access token:
  scope = "orders:read"
  aud = "api://orders"
```

The client **must not assume** it received `orders:write` simply because that scope is in registration. The RS must also verify user/tenant/owner of the object before reading/writing.

### 8.2. Audience / Resource Indicators

When the AS supports **RFC 8707 Resource Indicators**, the client can request a resource:

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web-bff&redirect_uri=https%3A%2F%2Fportal.example.com%2Flogin%2Foauth2%2Fcode%2Fidentity&resource=https%3A%2F%2Fapi.example.com%2Forders&scope=orders%3Aread&state=S&code_challenge=C&code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

The AS must validate that the resource URI complies with policy, rather than minting tokens for arbitrary APIs typed into `resource` by the client. RFC 8707's `resource` **does not mean the JSON `aud` claim must be copied verbatim** if the AS profile defines a different mapping; the goal is **scoping the token to a specific RS**.

### 8.3. Cross-API Token Substitution

If a client receives an AT with `aud=api://orders` and sends it to Billing API, Billing must reject it even if the JWT signature is valid. **A client trusted by the AS does not mean every RS trusts every AT issued to that client.** Each RS checks issuer, audience, type, expiry/revocation, scope, and its own object policies.

### 8.4. Consent UI Must Not Blindly Trust Self-Declared Client Metadata

`client_name`, `logo_uri`, `client_uri`, or privacy URLs may be displayed to users. If an AS allows self-service registration without verifying domain/branding, an attacker can register a client imitating a reputable app's name/logo to deceive users.

Mitigations:

- Client owner/domain verification and review for sensitive scopes.
- Clearly display **verified application identity and actual requested permissions**, not just name/logo.
- Never fetch `logo_uri` or `jwks_uri` targeting internal IPs/localhost via an SSRF-unsafe HTTP client.
- Prevent branding from mimicking AS security indicators.
- Bind consent approval to **verified `client_id` + issuer**, not merely display name.

### 8.5. Client Credentials Does Not Go Through User Consent

`billing-worker` using Client Credentials may receive an AT per **service policy** without browser/user consent. Therefore, **never attach the token to a fake user ID** or explain a machine-to-machine AT as "the user consented." Separate client/service principals from user subjects in claims and audits.

## 9. Registered Client Lifecycle: From Onboarding to Decommissioning

A registration is an **entity with a lifecycle**. Exact state models depend on the AS, but both configuration and credentials require governance:

```mermaid
flowchart TD
    A["Application owner requests onboarding"] --> B["Identity/domain/security review"]
    B --> C{"Eligible?"}
    C -- No --> X["Reject / request revisions"]
    C -- Yes --> D["REGISTERED / ACTIVE"]
    D --> E["Versioned metadata changes<br/>redirect/scope/auth method"]
    E --> D
    D --> F["SUSPENDED / DISABLED<br/>on compromise/policy"]
    F --> G{"Resolved and approved?"}
    G -- Yes --> D
    G -- No --> H["DECOMMISSIONED<br/>revoke grants/tokens per policy"]
    D --> H
```

This is an **illustrative system state machine**, not mandatory statuses from RFC 6749/7591. In production, changes must support versioning, audits, approvals, and rollbacks per policy.

### 9.1. Secure Onboarding Workflow

1. **Identify owner and workload**: organization, team, responsible contact, environment, domain/URI owner.
2. **Classify client**: public SPA/native vs. confidential BFF/service.
3. **Select flow**: Code+PKCE for browser/user; Client Credentials for services; device grant only when genuinely needed.
4. **Register callbacks**: HTTPS, specific paths, exact matching, no wildcards/open redirects.
5. **Select client authentication**: `none` for public; secret/private key/mTLS for confidential.
6. **Limit scopes/resources**: least privilege, audience restriction, and consent/admin policy.
7. **Configure token settings**: AT TTL, RT issuance/rotation/revocation, sender constraints, key policy.
8. **Security review/threat model**: XSS, CSRF, secret leakage, domain takeover, consent phishing.
9. **Approval and audit**: record requestor, approver, timestamps, version; notify owner.
10. **End-to-end testing**: authorization/code/PKCE/token validation/refresh/revoke/logout in the proper environment.

**The AS should not allow "register a new client knowing only `client_name`" for all scopes**, especially admin/financial APIs. Automated registration (Dynamic Client Registration) must restrict caller privileges and allowed metadata.

### 9.2. Changing Redirect URIs

When a BFF migrates from:

```text
https://portal-old.example.com/login/oauth2/code/identity
```

to:

```text
https://portal.example.com/login/oauth2/code/identity
```

ensure that:

- The owner proves control over the new domain.
- The AS registers the new URI with approval, versioning, and a bounded migration window.
- The client deploys config matching the new URI, and the token endpoint uses the exact URI from the authorization transaction.
- Remove the old URI after migration; never leave old domains registered if takeover risk exists.
- Test all URI changes against redirect mismatch, open redirect, and cookie/callback bugs.

**Never open wildcards** merely to avoid updating a registration.

### 9.3. Changing Scopes and Grants

Adding `orders:admin` or `client_credentials` requires a privilege-escalation security review. **Do not automatically apply new scopes to existing grants/consents** merely because registration now allows them; the AS must still check the corresponding approval/authorization. When **narrowing** allowed scopes, decide whether existing unexpired ATs and RTs may still claim old scopes; updating registration does not rewrite already-issued JWTs.

### 9.4. Disabling a Client Registration

**Disabling a registered client** should typically block **new authorization requests, token requests/refreshes, or `client_credentials` issuance** per policy. However:

- Already-issued ATs may continue working at RS instances if they are offline-verified JWTs.
- Existing RTs/grants may remain in storage and must be explicitly revoked/invalidated.
- Users may still have RP/OP sessions; disabling a client does not automatically erase their sessions/data.
- RS instances need revocation checks/denylists/introspection or a TTL strategy to block ATs early.

During severe compromises, **broader incident response** is needed beyond setting `enabled=false`. Security outcomes must be verified at both the **AS and RS instances**, not just the admin portal UI.

### 9.5. Decommissioning and Retention

When retiring a client:

1. Disable authorization/token usage and close token issuance paths.
2. Revoke grants/RT families and handle unexpired ATs per SLO.
3. Rotate/revoke secrets, private keys/certs per policy; confirm no backend workloads still depend on them.
4. Remove unsafe redirect URIs/JWKS metadata.
5. Retain security event audits per compliance; do not purge forensic evidence prematurely.
6. Notify owners/users per policy and verify the client disappears from issuance metrics.

**Immediately hard-deleting the registration row from the database** can destroy traceability for old tokens/grants. Separate **logical disabled/decommissioned** states from physical purges under a clear lifecycle.

## 10. Client Secrets, Private Keys, JWKS, and Rotation

A confidential registered client must manage credentials across their lifecycle: **issuance, storage, usage, rotation, revocation, auditing**.

### 10.1. Managing `client_secret`

**Wrong:** hardcoding secrets in repos, browser bundles, public Docker images, unprotected Helm values, URLs/queries, or logs.

**Right:**

- High-entropy random secrets, issued only to confidential clients that need them.
- Stored in a secret manager/vault; apps retrieve them via workload identity/least-privilege IAM.
- AS stores secrets using an appropriate hash when only comparison is needed (e.g., an appropriate password encoder) or framework-supported mechanism; never log raw values.
- Support scheduled/incident rotation with **managed** versioning/expiration/overlap when zero downtime is needed.
- Emit alerts on spikes in failed client authentication or credentials used outside expected workloads.
- **Never reuse the same secret** across multiple clients/environments/tenants.

### 10.2. Secret Rotation: Controlled Overlap Window

```text
T0: client credential version v1 ACTIVE
T1: AS issues v2; v1 remains accepted during short grace window
T2: BFF rolls out v2 across all nodes
T3: Verify v2 succeeds; v1 receives zero traffic
T4: Disable v1 -> all requests using v1 must fail
```

Overlap reduces downtime while temporarily increasing the number of valid credentials; bound it by SLO and audit it. **If a secret is compromised, do not prolong overlap for rollout convenience**; security response may require revoking v1 immediately and absorbing availability impact.

### 10.3. `private_key_jwt` and JWKS Registration

The client holds the **private key** in KMS/HSM or appropriate secure storage. The AS knows the **public key** via `jwks`/`jwks_uri` bound to the registration:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "billing-worker-key-2027-01",
      "alg": "RS256",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
```

This is an **illustrative JWKS**; never include `d`/RSA private components or symmetric shared secrets in a public JWKS. Key material must belong to the verified client; `jwks_uri` fetched by the AS must follow **SSRF-safe** policy (HTTPS, hostname/IP allowlist, redirect rules, cache/timeout, egress policy).

**Never let a JWT header `jku` point to an arbitrary key URL** that the AS automatically fetches and trusts to accept a signature. `kid` is solely a hint to select a key **within the already-trusted set**, not proof the signer is authorized for the client.

### 10.4. Key Rotation

```text
JWKS before:
  kid=old-key

During rollout:
  kid=old-key, kid=new-key

After client switches to signing with new-key and overlap ends:
  remove old-key per policy
```

Verify AS JWKS cache/rotation timings, short client assertion lifetimes, `jti` replay store, clock skew allowance, and key-compromise policies. On key compromise, revoke keys/disable the client or execute emergency controls rather than waiting out planned overlap.

### 10.5. Signatures and Algorithm Restrictions

The AS must:

- Accept only JWS algorithms for client auth allowed by registration/profile, preventing `alg=none` or algorithm confusion.
- Never confuse **AS signing keys** (signing AT/ID Tokens) with **client authentication public keys** (verifying `private_key_jwt`).
- Verify `iss`, `sub`, `aud`, `exp`, `jti` on client assertions per security profile; never accept arbitrary audiences.
- Prevent replay of client assertions by tracking `jti` when required or using an equivalent anti-replay mechanism.
- Configure key rollover/cert pinning/trust appropriately for mTLS if used.

### 10.6. Compromised Credentials: Rotating Secrets Alone Is Not Enough

If an attacker obtains a confidential client's secret:

- They can impersonate that client at allowed endpoints unless additional controls block them.
- For `client_credentials`, they can obtain ATs up to allowed scopes/resources.
- For `authorization_code`, code/redirect/PKCE bindings still apply, yet attackers can chain other vulnerabilities.
- Rotate/revoke the secret, investigate anomalous issuance and resulting AT/RTs.
- For `client_credentials`, assess unexpired ATs at RSs; offline JWTs may not be blocked immediately.
- Hunt for leaked secrets across code repos, CI logs, APM, container images, support tickets, and backups.

**Never say "the new secret is saved so all old access tokens are invalidated."** Token revocation and client credential rotation have separate semantics.

## 11. Dynamic Client Registration and Management APIs

Not every AS relies on manual admin-portal registration. **RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol** defines how clients register metadata via an endpoint; **RFC 7592** defines registration management to read/update/delete registrations per profile.

### 11.1. Static Registration

Admins/DevOps create client records via console/configuration/database migrations at the AS:

```text
Owner request
  -> security review
  -> registered client in AS
  -> client_id (+ confidential credential if needed)
  -> owner deploys configuration
```

Pros: easier control/approval. Cons: manual onboarding, harder to scale across many clients/tenants; requires drift review processes.

### 11.2. Dynamic Registration (RFC 7591)

An HTTP example **only when the AS supports the endpoint and the caller is authorized**:

```http
POST /connect/register HTTP/1.1
Host: identity.example.com
Authorization: Bearer <initial-access-token-if-required>
Content-Type: application/json

{
  "client_name": "Orders Partner App",
  "redirect_uris": ["https://partner.example.com/oauth/callback"],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "private_key_jwt",
  "jwks_uri": "https://partner.example.com/.well-known/jwks.json",
  "scope": "orders:read"
}
```

**`/connect/register` is an example endpoint**, not an RFC-mandated path. The AS may require an **initial access token** (IAT) or another policy; never leave **open anonymous registration** enabled by default in production.

Illustrative response:

```json
{
  "client_id": "partner-orders-318",
  "client_id_issued_at": 1800000000,
  "redirect_uris": ["https://partner.example.com/oauth/callback"],
  "grant_types": ["authorization_code"],
  "token_endpoint_auth_method": "private_key_jwt",
  "client_name": "Orders Partner App",
  "registration_client_uri": "https://identity.example.com/connect/register/partner-orders-318",
  "registration_access_token": "<sensitive-management-token>"
}
```

**Not every AS returns `registration_client_uri`/`registration_access_token`** — they depend on RFC 7592 registration management support. If present, `registration_access_token` is a **registration management credential**, not an OAuth access token to call Orders API, and must never be logged or shared.

### 11.3. Who Is Permitted to Register Clients?

Unrestricted Dynamic Registration can be abused by attackers to:

- Create massive numbers of clients causing exhaustion/DoS.
- Register phishing clients mimicking genuine app names/logos.
- Claim broad scopes/grants or bypass review for sensitive resources.
- Point `jwks_uri`/`logo_uri` to internal URLs causing SSRF.
- Use redirect URIs on someone else's domain without ownership verification.

**Protections:**

- Allow registration only under trusted onboarding policies, initial access tokens/verified organizations, or admin approval.
- Validate redirect domain ownership, allowlisted schemes, auth methods, grants, and resource scopes.
- Quotas/rate limits, owner attribution, audits, expiry/onboarding reviews.
- Issue `client_secret` only for genuine confidential clients over a protected channel.
- Never let a caller declare "trusted admin app" and automatically receive `orders:admin`.
- Restrict fetching metadata URLs against SSRF, DNS rebinding, and unsafe redirects.

### 11.4. Registration Management (RFC 7592)

A client/owner may need to update callbacks when a domain changes. When RFC 7592 is supported:

```text
Client / authorized manager
  -> registration_client_uri
  -> valid registration_access_token
  -> GET/PUT/DELETE per API profile

AS:
  verify management token + owner/scopes/organization policy
  validate proposed redirect URIs/grants/keys
  audit changed fields and version
```

**Never let an Orders API access token modify client registrations** merely because it contains `client_id`. Registration management credentials have a distinct trust boundary/purpose; privilege-raising changes (adding redirect URIs, changing jwks, enabling `client_credentials`/admin scopes) may require separate approval/re-authentication.

### 11.5. DCR and OIDC Registration

OIDC Dynamic Client Registration extends metadata (e.g., `post_logout_redirect_uris`, `id_token_signed_response_alg`, `application_type`) per OP profile. The AS/OP must validate **consistency** between OIDC settings and OAuth grants/response types. Never accept a client profile claiming `application_type=native` while allowing mismatched redirect URIs or bypassing TLS policy.

## 12. Registered Client State, Persistence, and Concurrency

Registered clients change less often than tokens, yet may be read on **every authorization/token request**. Multi-node AS clusters must keep configuration versions consistent and handle sensitive changes carefully.

### 12.1. Illustrative Metadata Persistence

```text
registered_clients
  internal_id (PK)
  issuer_id
  client_id (unique per issuer)
  client_type
  status ACTIVE/DISABLED/DECOMMISSIONED
  authentication_method
  credential_versions / trusted_jwks_ref
  allowed_grants
  allowed_response_types
  allowed_scopes/resources
  redirect_uris
  token_policy_ref
  owner_ref
  version
  created_at / updated_at
```

This **is not a mandatory SQL schema**. In practice, normalize multi-value sets and protect secrets separately from broad-read metadata. `client_id` uniqueness should be scoped by issuer/tenant namespace per AS design.

### 12.2. Registered Client Caching and Stale Config

```text
AS Node A: client=orders-web-bff, enabled=false, version=8
AS Node B: client=orders-web-bff, enabled=true, version=7 (stale cache)

Node B receives refresh token request.
If relying solely on stale config, Node B may still issue an AT.
```

Required policies:

- Cache TTL/invalidation aligned with the **client disable/revoke SLO**.
- Version/notification/reconciliation mechanisms across AS nodes.
- Token endpoint still checks RT/grant state, not just `client.enabled`.
- For security-critical disables, consider synchronous/strong consistency during token issuance.
- Never serve `ACTIVE` from stale cache in strict mode when storage is unreachable if policy demands immediate disabling.

### 12.3. Atomic Updates and Optimistic Locking

Admin A adds a redirect URI while Admin B disables the client. With a **non-versioned read-modify-write** update, the last write can accidentally **restore `enabled=true`** or overwrite the removed URI.

```text
UPDATE registered_client
SET fields=..., version=version+1
WHERE internal_id=? AND version=7

Affected rows = 0 -> conflict; re-read latest version and review.
```

**Never allow an "auto-un-disable" side effect** from branding or redirect URI edits. Separate permissions for **enable/disable** from routine metadata updates, and require review/step-up for sensitive changes.

### 12.4. Audit Changes

```json
{
  "event_type": "REGISTERED_CLIENT_UPDATED",
  "event_id": "evt-91c8",
  "issuer": "https://identity.example.com",
  "client_ref": "orders-web-bff",
  "actor_ref": "admin-safe-ref",
  "change_type": "REDIRECT_URI_REMOVED",
  "version_before": 7,
  "version_after": 8,
  "approved_by": "security-review-safe-ref",
  "occurred_at": "2027-03-10T10:00:00Z"
}
```

Audits must **never** include raw client secrets, private keys, authentication JWT assertions, AT/RTs, or registration management tokens. Metadata such as redirect URIs and owner identities can also be sensitive depending on the organization, requiring retention and access controls.

## 13. Spring Authorization Server: `RegisteredClient` in Java

**Spring Authorization Server** provides `org.springframework.security.oauth2.server.authorization.client.RegisteredClient` to represent client registrations. It differs from the **consumer-side** Spring Security OAuth2 Client object (`ClientRegistration`). Similar names, different roles:

| Spring Model | Runs At | Purpose |
| --- | --- | --- |
| **`RegisteredClient`** | **Authorization Server** | AS stores and enforces policies on clients calling `/authorize`/`/token`. |
| **`RegisteredClientRepository`** | **Authorization Server** | Looks up/persists registrations by internal ID or client ID. |
| **`ClientRegistration`** | **OAuth2 Client/BFF/RP** | Tells the BFF `client_id`, issuer endpoints, redirect URI, and credentials to call the AS. |
| **`OAuth2AuthorizedClient`** | **OAuth2 Client/BFF** | Stores user/client authorizations/tokens, not AS registered client records. |
| **`JwtDecoder` / opaque introspector** | **Resource Server** | Validates access tokens; never used as a client registration repository. |

### 13.1. Configuring a Confidential BFF

Example for **Spring Authorization Server API reference**; verify against your deployed dependency version and environment. Never place real secrets in source code.

```java
import java.time.Duration;
import java.util.UUID;

import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.core.oidc.OidcScopes;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClient;
import org.springframework.security.oauth2.server.authorization.settings.ClientSettings;
import org.springframework.security.oauth2.server.authorization.settings.TokenSettings;

// Build RegisteredClient as part of AS onboarding/provisioning.
// secretManager is a system-defined abstraction, not a built-in Spring API.
RegisteredClient ordersBff(
        PasswordEncoder passwordEncoder,
        SecretManager secretManager) {

    String rawSecret = secretManager.read("oauth/orders-web-bff");
    String encodedSecret = passwordEncoder.encode(rawSecret);

    return RegisteredClient.withId(UUID.randomUUID().toString())
        .clientId("orders-web-bff")
        .clientSecret(encodedSecret)
        .clientAuthenticationMethod(
            ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
        .authorizationGrantType(
            AuthorizationGrantType.AUTHORIZATION_CODE)
        .authorizationGrantType(
            AuthorizationGrantType.REFRESH_TOKEN)
        .redirectUri(
            "https://portal.example.com/login/oauth2/code/identity")
        .postLogoutRedirectUri(
            "https://portal.example.com/signed-out")
        .scope(OidcScopes.OPENID)
        .scope(OidcScopes.PROFILE)
        .scope("orders:read")
        .clientSettings(ClientSettings.builder()
            .requireProofKey(true)
            .requireAuthorizationConsent(true)
            .build())
        .tokenSettings(TokenSettings.builder()
            .accessTokenTimeToLive(Duration.ofMinutes(5))
            .refreshTokenTimeToLive(Duration.ofDays(7))
            .reuseRefreshTokens(false)
            .build())
        .build();
}
```

**Constraints to understand:**

- `clientSecret` stores an **encoded value** compatible with the AS credential validator, never a hardcoded raw secret; encoder choice and runtime environment must align.
- `requireProofKey(true)` requires PKCE, yet **does not automatically solve client-side state/issuer/redirect governance**.
- `requireAuthorizationConsent(true)` enables consent prompts per client config; **does not automatically grant all scopes** or replace governance policies.
- `reuseRefreshTokens(false)` enables refresh token rotation per framework capability, yet still requires replay/family handling, concurrency safety, and RS revocation semantics matching the threat model.
- Lifetimes of **5 minutes / 7 days are examples**, not mandatory OAuth rules.
- `postLogoutRedirectUri` is used if the app participates in an OIDC logout profile; optional for OAuth-only clients.
- If provisioning runs multiple times, **do not generate a fresh UUID and insert duplicate records on every startup**; maintain stable internal IDs and update idempotently in storage.
- `SecretManager` is an **application-defined mock interface**, not a built-in Spring class.

### 13.2. Configuring a Public SPA With PKCE

```java
RegisteredClient ordersSpa() {
    return RegisteredClient.withId(UUID.randomUUID().toString())
        .clientId("orders-spa")
        .clientAuthenticationMethod(ClientAuthenticationMethod.NONE)
        .authorizationGrantType(
            AuthorizationGrantType.AUTHORIZATION_CODE)
        .redirectUri("https://app.example.com/auth/callback")
        .scope("orders:read")
        .clientSettings(ClientSettings.builder()
            .requireProofKey(true)
            .requireAuthorizationConsent(true)
            .build())
        .tokenSettings(TokenSettings.builder()
            .accessTokenTimeToLive(Duration.ofMinutes(5))
            .build())
        .build();
}
```

This is a **public client**:

- **No `clientSecret(...)`**, even though developers can see `client_id` in JavaScript.
- Only `authorization_code` enabled; **`refresh_token` grant is not permitted** in this example. If issuing RTs to an SPA is needed, the AS requires rotation/sender-constraining policies plus storage/XSS risk management.
- **`redirectUri(...)` is an exact full URI**, not a CORS origin; token endpoint CORS must be configured separately if browsers call the AS directly.
- PKCE challenges must use `S256` per security profile; reject clients requesting `code_challenge_method=plain` when disallowed by policy.

### 13.3. Configuring a Machine-to-Machine Client

```java
RegisteredClient billingWorker() {
    return RegisteredClient.withId(UUID.randomUUID().toString())
        .clientId("billing-worker")
        .clientAuthenticationMethod(
            ClientAuthenticationMethod.PRIVATE_KEY_JWT)
        .authorizationGrantType(
            AuthorizationGrantType.CLIENT_CREDENTIALS)
        .scope("billing:submit")
        .clientSettings(ClientSettings.builder()
            .jwkSetUrl("https://billing.example.com/oauth-client-jwks")
            .build())
        .tokenSettings(TokenSettings.builder()
            .accessTokenTimeToLive(Duration.ofMinutes(5))
            .build())
        .build();
}
```

This client **has no redirect URI** because `client_credentials` never uses browser authorization redirects. In production, the AS must verify JWKS URL ownership, prevent SSRF, pin allowed algorithms/claim validation, and manage key rotation. `ClientAuthenticationMethod.PRIVATE_KEY_JWT` and `jwkSetUrl` are valid only in the **corresponding Spring Authorization Server version**; verify at compile/runtime and test rather than copying blindly.

### 13.4. `RegisteredClientRepository`

```java
// Demo for test/sandbox environments; do not use in-memory
// as default durable persistence for a multi-node production AS.
@Bean
RegisteredClientRepository registeredClientRepository(
        PasswordEncoder passwordEncoder,
        SecretManager secretManager) {
    return new InMemoryRegisteredClientRepository(
        ordersBff(passwordEncoder, secretManager),
        ordersSpa(),
        billingWorker()
    );
}
```

In production, use **`JdbcRegisteredClientRepository`** or a custom database implementation supporting consistency and governance. Spring's JDBC schema, JSON serialization, and resource/converter setups must match your running version.

**Do not deploy `new InMemoryRegisteredClientRepository(...)` generating fresh IDs on every startup** and treat it as cluster persistence. Rotation, disabling, secret updates, and owner audits require a **durable source of truth**.

### 13.5. How the AS Looks Up Registrations

Logical pseudocode:

```java
// Not a complete Spring Authorization Server filter implementation.
RegisteredClient client =
    registeredClientRepository.findByClientId(requestedClientId);

if (client == null || clientIsDisabledByPolicy(client)) {
    throw new OAuthClientValidationException();
}

enforceRegisteredAuthenticationMethod(client, request);
enforceAllowedGrantAndScopes(client, request);
// For authorization_code also check state/issuer on client;
// AS checks registered redirect URI, PKCE, one-time code, and bindings.
```

**Frameworks run request validators/filters in a specific pipeline**; do not replace standard hooks with this pseudocode. The AS must authenticate clients properly, block invalid grants, and enforce resources/policies at both authorization and token issuance.

### 13.6. Spring `ClientRegistration` Differs From `RegisteredClient`

On the **BFF OAuth2 Client** side, Spring Security can use:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          identity:
            provider: identity
            client-id: orders-web-bff
            client-secret: "${CLIENT_SECRET_FROM_SECURE_ENV}"
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
              - orders:read
        provider:
          identity:
            issuer-uri: https://identity.example.com
```

**This is OAuth2 Client/BFF-side configuration**; it does not create a registered client on the AS. The BFF's URI **must match** the registration stored by the AS. In production, load secrets via a vault/integration and verify `{baseUrl}` behind reverse proxies against Host header injection. The YAML env placeholder is illustrative only; never commit real secrets.

## 14. HTTP Walkthrough: AS Evaluating a Registered Client

### 14.1. Valid Authorization Request

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web-bff&redirect_uri=https%3A%2F%2Fportal.example.com%2Flogin%2Foauth2%2Fcode%2Fidentity&scope=openid%20orders%3Aread&state=STATE_S&code_challenge=CHALLENGE_C&code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

The AS looks up `orders-web-bff` and verifies:

1. Registration is ACTIVE, issuer/client match.
2. `authorization_code` and `response_type=code` are permitted.
3. `redirect_uri` exact-matches a registered URI.
4. `orders:read`/`openid` do not exceed allowed scopes and resource/user policy.
5. PKCE `S256` challenge is valid as required.
6. User is authenticated and consent/grant is approved when needed.

The AS can then return the code via callback:

```http
HTTP/1.1 302 Found
Location: https://portal.example.com/login/oauth2/code/identity?code=CODE_K&state=STATE_S
Cache-Control: no-store
```

**The response carries only code/state**, never Bearer AT/RT in the URL. Codes must be short-lived, single-use, and bound to the transaction.

### 14.2. Token Endpoint With a Confidential Client

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_K&redirect_uri=https%3A%2F%2Fportal.example.com%2Flogin%2Foauth2%2Fcode%2Fidentity&code_verifier=VERIFIER_V
```

The AS checks credentials against registration, one-time code, client/redirect binding, PKCE verifier, and grant status; if PASS, it may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque-or-JWT-access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders:read"
}
```

This is an illustrative response; with OIDC `openid` succeeding per profile, the token response also includes **`id_token`**, and per RT policy may include **`refresh_token`**. **Do not assume** every AS returns opaque/JWT or refresh tokens identically to this example.

### 14.3. Client Credentials

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=billing%3Asubmit&client_id=billing-worker&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<signed-assertion>
```

The AS authenticates `billing-worker` via `private_key_jwt` and allows `client_credentials`; checks `billing:submit` against allowed scopes/resource policy. **No browser user login/consent is required**, and no OIDC ID Token is returned for a `client_credentials`-only service.

### 14.4. Client Authentication Error

If a confidential client sends a wrong secret/assertion/mTLS identity, the AS must reject (typically OAuth `invalid_client` per RFC 6749), never falling back to accepting `client_id` alone.

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_client"}
```

Exact HTTP status and `WWW-Authenticate` depend on authentication method/standards handling. **Never return public responses stating "`client_id` exists but secret is wrong"** when that creates an unnecessary enumeration oracle. Never echo credentials in responses/logs.

### 14.5. Disallowed Grant

`orders-spa` is permitted only `authorization_code`, yet the client sends:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=orders-spa
```

The AS must reject because **the grant is not registered and the client is not confidentially authenticated**. The appropriate OAuth error may be `unauthorized_client` or `invalid_client` depending on check ordering/profile; never issue tokens merely because the caller knows the client ID.

### 14.6. Disallowed Scope

If `orders-web-bff` is only allowed `orders:read` yet requests `orders:admin`:

```text
Requested:  orders:admin
Registered: orders:read
Result:     reject (invalid_scope) or policy narrowing per standard/profile
```

**Never automatically grant `orders:admin` because the logged-in user is an admin**, unless AS policy/registration explicitly allows that scope under the right grant. Allowed client scopes act as a **ceiling on what can be requested**, while user permissions are a separate condition.

## 15. Threat Model: What Can Misconfigured Registered Clients Cause?

### 15.1. Client Impersonation via `client_id`

An attacker reads `orders-web-bff` from an authorization URL and calls:

```text
POST /token
  client_id=orders-web-bff
  grant_type=client_credentials
```

**Correct system:** `client_credentials` is outside the client's grants or lacks confidential authentication and is rejected. **Broken system:** treats `client_id` like a secret and issues an AT, causing client impersonation.

### 15.2. Stolen Client Secret

An attacker extracts a secret from CI logs/container images:

- Can authenticate as that client at permitted endpoints if extra controls are missing.
- With `client_credentials`, can obtain ATs up to allowed scopes/resources.
- With Authorization Code, still faces code/redirect/PKCE constraints; a secret alone does not automatically impersonate users.
- Must rotate/revoke the secret, audit issuance, and handle resulting AT/RTs per compromise severity.

**Never announce "all tokens are invalidated" if offline RS JWT validators still accept unexpired tokens.**

### 15.3. Redirect URI Takeover

Client registration still holds `https://old-portal.example.com/callback`, whose domain/subdomain was taken over by a third party. The AS keeps redirecting codes to that host.

**Defenses:** inventory, domain ownership checks, exact URI matching, removing old callbacks, and PKCE. **PKCE only prevents exchanging a code when the attacker lacks the verifier**; it does not legitimize an unowned callback.

### 15.4. Open Redirects and Wildcards

An attacker exploits registered URI `https://portal.example.com/redirect?next=...` or wildcard paths to bounce the browser to an attacker domain. Never allow the AS to send codes to unregistered URIs; **client callbacks must not act as open redirects** after receiving codes.

### 15.5. Auth Method Downgrade

When a `private_key_jwt` client's key expires, the AS "temporarily lets it" send `client_id` without an assertion. Attackers only need the ID to impersonate the workload.

**Defenses:** enforce registered method, manage key rotation before expiry, never silently fall back to unauthenticated mode. Credential errors must fail closed, paired with approved emergency rotation/disable procedures.

### 15.6. Malicious `jwks_uri`/`logo_uri` in DCR

An attacker registers:

```json
{
  "jwks_uri": "http://127.0.0.1:8080/admin/secrets",
  "logo_uri": "http://169.254.169.254/latest/meta-data/"
}
```

If the AS fetches arbitrarily, **SSRF** against internal services/metadata occurs. **Block improper URLs** using HTTPS/domain ownership allowlists, IP/port validation, DNS rebinding protection, redirect restrictions, egress policies, and never fetch unapproved metadata. Example URLs are **anti-examples**, never valid endpoints to probe in production.

### 15.7. Overbroad Grants/Scopes

Registering `grant_types=[authorization_code, client_credentials, refresh_token]` and `scope="*"` for every client speeds integration yet lets services mint overly privileged tokens and retain long-lived refresh access. **Separate clients by workload**, apply least privilege, owner/consent approvals, resource indicators, audiences, and bounded token lifetimes.

### 15.8. Multi-Issuer / `client_id` Collisions

Two AS instances may issue the same `client_id=orders-web-bff`. If policies/logs key only on client ID, events from AS A can affect AS B's client. Use **issuer/tenant namespacing** and trust metadata/keys only from trusted issuers. An AT from issuer A is not automatically valid at an RS configured solely for issuer B.

### 15.9. Leaked Registration Management Token

An RFC 7592 `registration_access_token` can allow modifying client metadata (e.g., redirect URIs/JWKS), depending on permissions/profile. **Never confuse it with an Orders API AT and never store it in logs/telemetry**. If leaked, revoke/rotate the credential, review registration change history, and inspect token/code issuances resulting from any changes.

### 15.10. Disabled Client Yet AS Node Uses Stale Cache

AS Node A sees registration DISABLED version 8; Node B still holds ACTIVE version 7 and keeps issuing tokens. Enforce **invalidation/version consistency and security-critical disable SLOs**; when immediate disabling is required, token issuance must check authoritative fresh state rather than long cache TTLs.

### 15.11. User/Client Confusion at the Resource Server

An API treats the token's `client_id` claim as a user ID, or accepts a Billing AT at Orders. **Registered clients do not replace user/tenant authorization.** RS instances must verify issuer, audience, token purpose, expiry, scopes/revocation, and object-level permissions; for `client_credentials`, never fabricate non-existent users.

### 15.12. Credential Transport Leakage

Client sends secret in query string:

```text
https://identity.example.com/oauth2/token?client_id=orders-bff&client_secret=<SECRET>
```

Secrets can surface in browser history, proxies, logs, traces, and shared links. **The token endpoint uses HTTPS POST; client authentication follows the registered method.** Suppress logging of `Authorization` headers and form bodies containing `client_assertion`/`client_secret`.

## 16. Test Matrix for Registered Clients on the AS

### 16.1. Test Fixtures

```text
Issuer: https://identity.example.com
RS Orders: api://orders
RS Billing: api://billing

Client A / orders-web-bff:
  confidential, client_secret_basic, Code+PKCE, refresh_token
  redirect: https://portal.example.com/login/oauth2/code/identity
  scopes: openid profile orders:read

Client B / orders-spa:
  public, auth_method none, Code+PKCE S256
  redirect: https://app.example.com/auth/callback
  scopes: orders:read

Client C / billing-worker:
  confidential, private_key_jwt, client_credentials
  scopes: billing:submit
  public key: trusted billing-worker JWKS
```

**Use only dummy clients/secrets/codes/tokens in tests.** Isolate production issuers, keys, and confidential client credentials.

### 16.2. Registration and Authentication

| Test | Expected Outcome |
| --- | --- |
| Lookup `client_id=orders-web-bff` under valid issuer. | Returns ACTIVE registration with exact auth method/grants/URI. |
| Non-existent Client ID. | Authorization/token endpoints reject safely; never auto-create client. |
| `client_id` exists but client DISABLED. | Issues no new authorization code/token; verify cache/SLO. |
| Same `client_id` string under another issuer. | Namespaces remain isolated; secrets/keys never mixed. |
| Confidential client sends valid Basic secret. | AS authenticates per registration before evaluating grant. |
| Confidential client sends wrong Basic secret. | AS returns authentication error; issues no token. |
| Confidential client omits secret and sends client ID only. | Does not fall back to public. |
| Client uses `client_secret_post` while registered as `client_secret_basic`. | AS accepts only the method permitted by registration/profile. |
| Public SPA sends `client_id` without secret. | Identified as `none`, still required to PASS PKCE/redirect/grant. |
| Public SPA sends fake secret to get `client_credentials`. | Does not become confidential and cannot use unregistered grants. |
| `private_key_jwt` assertion valid signature, registered key, valid claims. | AS authenticates per profile, then evaluates grant/scope. |
| Assertion `iss` or `sub` differs from client ID. | Rejects client authentication. |
| Assertion `aud` mismatches AS endpoint identifier. | Rejects client authentication. |
| Assertion `exp` expired. | Rejects. |
| Assertion `jti` already used (replay). | Rejects per profile replay detection; mints no new AT. |
| JWT assertion header `alg=none` or disallowed algorithm. | Rejects without downgrade. |
| JWT header `jku` points to attacker host/internal IP. | Never fetches arbitrary keys; uses only trusted registered keys/JWKS. |
| JWKS rotation has old/new keys during valid overlap. | Accepts approved keys within policy window; rejects old after cutoff. |
| mTLS client sends certificate mismatching registration. | Rejects client auth even with matching `client_id`. |
| Client key/secret disabled while token endpoint caches stale data. | Consistency/revocation check meets security SLO; stops issuing out-of-policy tokens. |

### 16.3. Authorization Code, Redirect, and PKCE

| Test | Expected Outcome |
| --- | --- |
| Client A uses registered URI, Code+S256. | AS accepts URI when other checks pass. |
| URI differs by trailing slash from registration. | AS rejects mismatch. |
| URI swaps host to `evil.example`. | AS does not redirect authorization response to foreign host. |
| URI uses `http` instead of `https` in production. | AS rejects per registration/HTTPS policy. |
| URI contains `#fragment`. | Registration/authorization request rejected per redirect endpoint rules. |
| URI uses wildcard `*.example.com`. | Security configuration FAIL; require exact URIs. |
| Callback URI points to open redirect `?next=...`. | Security review FAIL; do not issue code to unprotected redirector. |
| Authorization request `response_type=token` for code-only client. | Rejects unregistered response type. |
| Client requests Code Flow without PKCE when policy requires it. | AS rejects; issues no code/token. |
| `code_challenge_method=plain` under `S256`-only policy. | AS rejects downgrade. |
| Code K intercepted by attacker without verifier. | Token endpoint rejects code redemption. |
| Client exchanges K with wrong verifier. | `invalid_grant`/appropriate error; mints no AT/RT. |
| Client exchanges code with `redirect_uri` differing from authorization request. | Token endpoint rejects binding mismatch. |
| Client B tries redeeming code issued for client A. | AS rejects cross-client code substitution. |
| Already-used Code K resubmitted. | Rejects one-time code reuse; issues no extra tokens. |
| User picks OP B while client hits OP A token endpoint. | Client/AS mix-up defenses detect; never send code to wrong issuer. |
| Callback `state` does not belong to browser transaction. | Client neither exchanges code nor creates session (client-side test). |
| OIDC ID Token `aud` or `nonce` invalid. | RP rejects identity assertion; login fails. |

### 16.4. Grants, Scope, Audience, and Tokens

| Test | Expected Outcome |
| --- | --- |
| Client C requests authorization code despite lacking redirect URI. | AS rejects unregistered grant/response type. |
| Client C authenticated and requests `billing:submit`. | AS enforces service policy/resource binding and issues AT if permitted. |
| Client C requests `orders:admin`. | AS rejects `invalid_scope`/policy without exceeding allowed scopes. |
| Client A allowed `orders:read`, user consent denies it. | AS does not grant scope when policy requires consent. |
| Client A allowed `orders:read` yet requests `orders:write`. | Never grants unregistered scope, regardless of user role alone. |
| Client A requests `resource` outside allowlist API. | AS rejects/limits per resource indicator policy. |
| AT with `aud=api://orders` sent to Billing API. | Billing RS rejects wrong audience despite valid issuer/signature. |
| Service AT from Client C treated by RS as user subject. | Security test FAIL; must separate service principals from users. |
| Client A has `refresh_token` grant yet request violates issuance policy. | Not forced to issue RT. |
| Client B lacks RT grant yet requests refresh. | AS rejects if unpermitted. |
| Revoked RT with valid client auth. | `invalid_grant`; mints no new AT. |
| Public client RT replayed after rotation. | AS applies family reuse policy or appropriate sender constraint; rejects old RT as ACTIVE. |
| Client disabled after JWT AT was issued. | Test RS revocation SLO separately; never assume AT invalidates automatically. |
| Unexpired JWT AT after grant revoked. | Revocation-aware RS validator rejects; offline JWT-only RS maintains clear policy/window. |

### 16.5. Dynamic Registration, Governance, and Concurrency

| Test | Expected Outcome |
| --- | --- |
| Unauthorized caller calls DCR endpoint. | Creates no registration, leaks no credentials. |
| DCR initial access token expired/insufficient scope. | Rejects onboarding. |
| DCR requests `scope=admin:*` while policy allows `orders:read`. | Registration rejected/narrowed; high-privilege scopes require review. |
| DCR `jwks_uri`/`logo_uri` targets localhost/metadata IP. | Blocks SSRF and never fetches unsafe URLs. |
| DCR `redirect_uri` not on owner's verified domain. | Rejects/routes to review; never auto-approves. |
| DCR creates client imitating reputable app name/logo. | Branding/consent policy checks; never relies solely on display name. |
| Client A registration management token edits Client B. | Rejects cross-client/tenant access (IDOR/BOLA). |
| Client A edits registration to enable `client_credentials`. | Requires authority/approval; never self-escalates. |
| Client A changes `jwks_uri` to attacker domain. | Blocks or triggers owner/key binding review; audited. |
| Admins concurrently edit scopes and disable client. | Optimistic versioning prevents disabled → ACTIVE unintended flip. |
| Node A disabled client, Node B caches ACTIVE. | Cache invalidation/state check meets disable SLO. |
| Client revoked/disabled then AS suffers storage outage. | Fails closed per policy; never issues tokens from stale defaults. |
| Client secret v1 revoked post-rotation while workload still sends v1. | Client auth rejects v1 and audits; v2 works where deployed. |
| Decommission client with active RTs/grants. | AS revokes/handles grants/RTs, RS handles unexpired ATs; never just delete metadata row. |
| Registration audit logs raw client secret/JWT assertion. | Security test FAIL; enforce redaction/retention. |

### 16.6. Race and Consistency Testing

```text
Setup:
  Registered client C: ACTIVE, version=7.
  RT Family F: ACTIVE; user authorization grant G: ACTIVE.

Thread A (refresh):
  AS node 1 reads C ACTIVE version 7, F ACTIVE.
  Block before committing AT.

Thread B (security admin):
  AS node 2 disables C, commits version 8.
  Revokes F/G per incident policy.

Release Thread A:
  Attempts to issue AT based on stale C v7 / F ACTIVE.

Expected when policy requires disable effective from commit:
  - Do not commit new issuance after disable/revoke decision point.
  - Never bypass using stale client cache.
  - Previously issued ATs handled per AT revocation SLO.
```

Do not test only `synchronized` inside one JVM: test across multiple AS nodes, shared stores, transaction/version barriers, cache invalidation, and network partitions. An eventually consistent system must **explicitly define its staleness window**; if the UI promises immediate disabling, the mechanism must meet that bar.

### 16.7. Java Test Pseudocode

```java
// Illustrative test-double pseudocode, not standalone compilable.
@Test
void publicClientCannotAuthenticateUsingFakeSecret() {
    var result = tokenEndpoint.clientCredentials(
        "orders-spa", "fake-secret", "orders:read");
    assertOAuthError("unauthorized_client", result);
}

@Test
void confidentialClientRejectsMethodDowngrade() {
    var result = tokenEndpoint.clientCredentialsWithoutAssertion(
        "billing-worker");
    assertAuthenticationRejected(result);
}

@Test
void redirectUriMustMatchRegisteredValue() {
    var request = authorizationRequest("orders-web-bff")
        .redirectUri("https://attacker.example/callback");
    assertNoRedirectToUntrustedUrl(
        authorizationServer.authorize(request));
}

@Test
void scopeIsBoundedByClientRegistration() {
    var result = tokenEndpoint.requestScope(
        "billing-worker", "orders:admin");
    assertScopeRejectedOrNarrowedUnderPolicy(result);
}

@Test
void disabledClientCannotRefreshToken() {
    clientAdministration.disable("orders-web-bff");
    var result = tokenEndpoint.refresh(refreshTokenFromBff);
    assertNoNewAccessTokenIssued(result);
}

@Test
void staleVersionUpdateCannotReenableClient() {
    clientAdministration.disableWithVersion("orders-web-bff", 7);
    assertVersionConflict(() -> clientAdministration
        .updateBrandingWithVersion("orders-web-bff", 7));
}
```

These test methods belong to a **mocked test harness**, not default Spring Authorization Server public APIs. An AS may return `invalid_client` rather than `unauthorized_client` when authentication is evaluated before grants; integration tests must reflect the **HTTP semantics of your actual profile and configuration**, rather than flagging an out-of-order error code as a vulnerability.

## 17. Real-World Deployment Scenarios

### 17.1. An SPA Has a Client Secret in Its Bundle

**Scenario:** a frontend team registers `orders-spa` as a confidential client and places the secret in `.env` built into JavaScript to "protect the token endpoint."

**Issue:** the secret can be extracted from the browser bundle/devtools, allowing attackers to impersonate the client in any flow trusting that secret.

**Solution:** change the registration to a **public client** (`auth_method=none`), Code+PKCE `S256`, exact HTTPS redirect, and RT replay controls if RTs are issued; or move token exchange to a **confidential BFF**. **Hiding secrets from devtools is insufficient.**

### 17.2. BFF Secret Rotation Breaks Login

**Scenario:** the AS switches to secret v2 while half of the BFF nodes still use v1. The token endpoint starts returning `invalid_client` even though users already authenticated at the OP.

**Analysis:** this is a **client authentication** error, not a user password or redirect mismatch issue.

**Solution:** perform approved short-overlap rotation when no compromise occurred, monitor rollout/telemetry per version, then revoke v1; never enable fallback to `none`. If v1 was stolen, incident policy may require immediate invalidation of v1 and handling resulting AT/RTs.

### 17.3. API Issues Token for Wrong Audience

**Scenario:** client `orders-web-bff` is allowed `orders:read` yet sends `resource=https://billing.example.com`; the AS mints a JWT with `aud=api://billing` because it trusted the request.

**Issue:** cross-resource privilege expansion; allowed scopes alone are insufficient to restrict targets.

**Solution:** the AS constrains resource indicators/audiences by registered client + user/admin policy and proper scope mapping; the Billing RS must still validate `aud`/scope/object policy. Never let clients specify arbitrary `aud` values.

### 17.4. Retired Subdomain Remains in Redirect URIs

**Scenario:** `https://retired.example.com/callback` remains registered post-migration; the subdomain is vulnerable to takeover.

**Risk:** the AS redirects authorization codes to a host no longer controlled by the owner; PKCE may block exchanging a lone code, yet the registration remains unsafe.

**Solution:** domain inventory, ownership checks, exact matching, prune legacy URIs, audit callback traffic, and review code/token redemptions on incidents.

### 17.5. Partner DCR Uses Arbitrary `jwks_uri`

**Scenario:** an integration partner receives a DCR initial access token and registers `jwks_uri` pointing to an internal metadata IP.

**Issue:** the AS or consent UI fetches the URL causing SSRF, client ownership is unverified, and privileges may escalate.

**Solution:** restrict DCR policy, allow only verified HTTPS hosts, enforce egress controls, prevent DNS rebinding, and review keys/algs/grants and quotas. DCR permission **must never** imply permission to claim unlimited admin scopes.

### 17.6. Client Disabled Yet JWT ATs Keep Working

**Scenario:** an admin sees `enabled=false` at the AS, while Orders RS validates old ATs solely by JWT signature/`exp`.

**Reality:** the AS blocked new issuance, yet existing ATs remain usable until `exp` unless the RS checks client/grant revocation.

**Solution:** define client-disable SLOs, RS denylists/client-version/grant checks, or opaque introspection based on risk; manage refresh families and token propagation. **Never equate disabling a registration with instant AT revocation.**

### 17.7. Two Clients in the Same Tenant With Different Privilege Levels

```text
Client A: orders-spa          -> orders:read, public
Client B: orders-admin-bff    -> orders:admin, confidential, step-up
```

Never merge into one client solely because they share an owner/team. Separate client registrations, auth methods, scopes/resources, and token issuance policies to limit blast radius if the browser SPA suffers XSS. Even when the admin BFF is authenticated, AS and RS still enforce user admin policy/step-up and object-level authorization.

### 17.8. Token Exchange Across Multiple Services

Service A holds an AT for API A, needs to call API B, and uses Token Exchange (RFC 8693) if supported by the AS. **Service A's client registration** must authorize the operation and target resource policy. Never take `client_id` while ignoring subject/actor/provenance; the new AT needs minimal `aud`/scopes and RS B must validate independently.

### 17.9. OIDC Login Succeeds Yet API Returns 403

The RP validates a valid ID Token: the user is authenticated. However, the AT carries only `orders:read` while the endpoint demands `orders:write` → RS returns `403 insufficient_scope`. **Never "fix" this by adding the scope to client registration and assuming old consents/ATs automatically gain it.** Request fresh authorization when permitted by policy, issue an AT with the proper scopes, and enforce user/tenant permissions at the API.

### 17.10. Global Logout for One Registered Client

A user wants to disconnect all devices of `orders-web-bff`. The registered client remains ACTIVE for other users; the AS must revoke **that user's grants/RT families** for the client, handle unexpired ATs, and clear RP/OP sessions per policy. **Never delete the entire client registration** just to log out one user.

## 18. Self-Check Questions

1. What is a **registered client** and how does it differ from an authorization grant?
2. Why is `client_id` **not a secret** and insufficient to authenticate a confidential client?
3. Can an AS use the same `client_id` string for two issuers? How should policies/caches be namespaced?
4. Distinguish a **public browser SPA** from a **confidential BFF** regarding client secret protection.
5. Why must a `client_secret` never be embedded in a JavaScript bundle or mobile binary and treated as secret?
6. Does `token_endpoint_auth_method=none` mean the AS skips PKCE, redirect URI, and client/grant binding checks?
7. When registering `redirect_uris`, why is exact matching safer than wildcards?
8. Is `post_logout_redirect_uri` an OAuth authorization `redirect_uri`?
9. Why does a client registered for `authorization_code` and `response_type=code` still require `state` and PKCE `S256`?
10. How does a `private_key_jwt` client assertion differ from a JWT access token?
11. Which claims and key constraints must an AS verify when receiving a `private_key_jwt` assertion?
12. If a confidential client registered `private_key_jwt` and its key expires, may the AS fall back to `client_id`?
13. Does mTLS client authentication automatically make every issued AT a certificate-bound AT?
14. Does `scope` in a client registration mean the user has approved those scopes?
15. A user holds `orders:admin`, yet the client registration allows only `orders:read`; may the AS grant the admin scope to the client?
16. Does the Client Credentials flow require browser login or an OIDC ID Token for a user?
17. Why does the Client Credentials flow generally not need a refresh token?
18. Does RFC 8707 `resource` in a request empower a client to pick any arbitrary `aud`?
19. Why can Billing API not trust an Orders AT merely because both tokens were issued by the same AS?
20. Does registering a client with `grant_types` containing `refresh_token` force the AS to issue an RT on every Code Flow?
21. How should RFC 7591 Dynamic Client Registration constrain caller permissions and metadata?
22. Is RFC 7592's `registration_access_token` an access token for calling Orders API?
23. Why cannot `jwks_uri` and `logo_uri` be fetched arbitrarily?
24. When a secret leaks, does rotating the secret immediately cause RSs to reject unexpired JWT ATs?
25. Does disabling a client registration automatically delete grants, user sessions, and consents?
26. Why does an AS cluster need invalidation/version checks for registration changes?
27. In Spring Authorization Server, how does `RegisteredClient` differ from `ClientRegistration` on the BFF?
28. Why should you avoid generating a `RegisteredClient` with a fresh UUID on every app restart and persisting it to a production store?
29. If a public SPA hits a CORS error calling the token endpoint, should you change `redirect_uri` to a wildcard or disable PKCE?
30. An application completes OIDC login successfully yet the API returns `403 insufficient_scope`; does adding the scope to registration resolve it immediately?
31. Why is owner verification important when DCR permits setting `client_name` and `logo_uri`?
32. One user wants to revoke consent from client A: do you need to decommission client A for all users?

**Suggested answers:**

1. A registered client is the application's identity/policy record at the AS; a grant is the authorization record for the client in a specific context and can be revoked independently.
2. `client_id` appears in browser authorization URLs; confidential clients must also prove possession of a secret/key/certificate.
3. They can overlap across issuers; AS/RS/logging policies must namespace by issuer/tenant.
4. Public JS SPAs cannot guard shared secrets; backend BFFs can protect credentials in vaults/IAM.
5. Users/attackers can extract credentials from bundles; obfuscation does not make a client confidential.
6. No. Public clients still require Code+PKCE, exact redirect URIs, state/issuer/client bindings, and grant policies.
7. Wildcards can route codes to compromised subdomains/routes or open redirects; exact matching constrains targets.
8. No. It belongs to a separate OIDC logout profile/registration.
9. `state` binds authorization responses to browser transactions; PKCE binds code redemption to the verifier, mitigating code interception.
10. Client assertions authenticate the client to the AS; ATs authorize access to an RS for specific audiences/scopes. Never interchange their purposes.
11. The AS verifies signature against trusted client keys, allowed `alg`, `iss`/`sub`, `aud`, lifetime, and `jti` anti-replay per profile.
12. No. Fail closed, rotate keys/disable client, or handle per policy—never downgrade the auth method.
13. No. Certificate-bound tokens require both AS and RS to support and enforce that profile.
14. No. Allowed scopes define what may be requested; granted scopes depend on user/consent/AS policy.
15. No. Both client permission and user/policy approval are required; never exceed registered scopes.
16. No. It is a service grant and does not represent an end-user subject.
17. Services can re-authenticate as the client to request a new AT; RTs are typically omitted for `client_credentials`.
18. No. The AS must restrict resources/audiences per registration and policy.
19. Billing RS checks that the AT has `aud=api://billing` and API permissions; a valid signature alone is insufficient.
20. No. RT issuance depends on AS policy, flow, consent, and risk profile.
21. Caller authN/authZ, quotas, domain/redirect ownership, allowed grants/scopes/auth methods, SSRF-safe metadata fetches.
22. No. It protects the registration management API, serving a different purpose/privilege set than OAuth API ATs.
23. It risks SSRF/internal network access, key substitution, or phishing branding.
24. No. Offline JWT RS validators may keep accepting ATs until `exp` without revocation state checks.
25. Not automatically. The AS must handle grants/RTs/ATs/sessions per lifecycle contract.
26. To prevent issuing tokens from stale ACTIVE state or overwriting DISABLED state with outdated updates.
27. `RegisteredClient` is managed by the AS; `ClientRegistration` configures the BFF/RP consuming AS services.
28. It causes duplicates/unstable identity and breaks grants/secrets/rotation; use idempotent provisioning and durable persistence.
29. No. CORS origins and redirect URIs are separate configs; fix token endpoint CORS properly or use a BFF.
30. Not immediately. A new authorization/grant/consent/AT matching policy is required, and the RS continues enforcing object authorization.
31. Prevents phishing clients mimicking reputable names/logos, redirect takeovers, and consent confusion.
32. No. Revoke that user's grant/consent rather than deleting the shared registration for all users.

## 19. Checklist for Deploying Registered Clients on an Authorization Server

### 19.1. Identity, Ownership, and Registration

- [ ] Every client has an **issuer namespace**, stable `client_id`, internal ID, and owner/team/security contact.
- [ ] Clients are classified **public/confidential** based on actual runtime capability to guard credentials, not wishful thinking or the presence of a secret in a bundle.
- [ ] Separate SPA/BFF/workload registrations whenever trust/authentication/grant profiles differ.
- [ ] Dev/staging/prod environments are separated without uncontrolled reuse of secrets/IDs.
- [ ] Production registrations require approval, domain ownership verification, security review, and auditing/versioning.
- [ ] DCR, if enabled, enforces onboarding authorization, quotas/rate limits, and metadata validation—never open registration for high privileges.
- [ ] `client_name`/`logo_uri`/`client_uri` serve UX only, never proof of identity; branding is verified against phishing.

### 19.2. Client Authentication and Secret/Key Lifecycle

- [ ] Public clients use `none` and never hardcode static client secrets in SPAs/mobile binaries.
- [ ] Confidential clients enforce their exact registered auth method and never auto-fallback to `none` when credentials fail.
- [ ] `client_secret_basic`/secret methods use HTTPS, vault/hashed storage per framework, log redaction, and rotation.
- [ ] `private_key_jwt` verifies trusted registered keys, allowed `alg`, `iss`, `sub`, `aud`, `exp`, and `jti`/replay.
- [ ] `jwks_uri`/`jwks` are bound to verified client owners; never trust arbitrary JWT header key URLs, and protect fetches against SSRF.
- [ ] mTLS client authentication and certificate-bound access tokens are configured and verified **independently** per profile.
- [ ] Rotation procedures exist: bounded overlap, old-credential revocation, emergency key-compromise response, and per-version observability.
- [ ] Registration management tokens (if any) are isolated and never accepted as API access tokens.

### 19.3. Redirect URIs and OAuth/OIDC Code Flow

- [ ] Allow only **exact** registered redirect URIs, HTTPS in production web, with no wildcards, open redirects, or fragments.
- [ ] AS never redirects users to an **invalid** redirect URI to report errors.
- [ ] Native loopback port exceptions apply strictly to RFC 8252 native clients, never opening wildcard ports for SPAs/web.
- [ ] Code Flow uses PKCE `S256`, short-lived one-time codes, and client/redirect binding at the token endpoint.
- [ ] Clients verify `state`, browser transaction, and expected issuer/mix-up defenses prior to token exchange.
- [ ] OIDC RPs verify ID Token `iss`/`aud`/nonce/timestamps/signature per profile and never use ID Tokens as API ATs.
- [ ] Browser token-endpoint CORS origins are configured separately, never conflated with full `redirect_uri` values.
- [ ] Never place AT/RTs in callback queries, fragments, logs, or post-logout redirects.
- [ ] Prune old domain/subdomain callback registrations once migrations finish.

### 19.4. Grants, Scope, Resource, and Token Issuance

- [ ] Clients use only registered grants/response types permitted by AS/security policy.
- [ ] Do not enable implicit or password grants for new apps when Code+PKCE or other modern grants fit.
- [ ] Having `refresh_token` grant does not guarantee issuing RTs unconditionally; issuance depends on flow, risk, and consent.
- [ ] Public-client RTs enforce replay protection via rotation or sender-constraining per RFC 9700.
- [ ] `client_credentials` requires confidential client authentication, service scopes/resources, and never fakes end-user identities.
- [ ] Token scopes **never exceed** allowed client scopes, authorization grant, and resource owner/admin policy.
- [ ] Audiences/resources are constrained by the AS, never copied blindly from client `resource`/`aud` inputs.
- [ ] JWT/opaque ATs carry proper issuer, audience, type, expiry/scope, and sender bindings; RSs validate independently.
- [ ] Grant/consent revocation, RT family state, AT revocation SLO, and client disabling are managed as distinct lifecycles with clear contracts.
- [ ] Resource Servers enforce object-level authorization (tenant/owner/ACL), never trusting client registration alone.

### 19.5. Persistence, Audit, and Multi-Node Consistency

- [ ] Registered client repository is durable, versioned, and never creates duplicates on AS restart.
- [ ] Cache invalidation/version checks guarantee tokens are never minted from stale registrations past the disable/revoke SLO.
- [ ] Admin updates use optimistic locking/transactions and never accidentally re-enable DISABLED clients.
- [ ] Adding sensitive scopes/grants/auth methods/redirect URIs requires approval and auditing.
- [ ] Audit events include issuer/client ref, verified actor, changed fields, version, timestamp, and reason; **never raw secrets/JWT/AT/RTs**.
- [ ] Gateways, AS, APM/tracing, error logs, admin UI, and support tooling all enforce redaction.
- [ ] SLAs/SLOs exist for registration disable/decommission and credential/token revocation across AS/RS.
- [ ] Decommissioning handles sessions, grants, RTs, ATs, and credential lifecycles—not merely deleting a database row.

### 19.6. Testing and Operations

- [ ] Test public-client secret spoofing and confidential auth method downgrades.
- [ ] Test disallowed grants, scope/resource escalation, cross-client code redemption, and exact redirect matching.
- [ ] Test Code+PKCE replay, client/redirect binding, state/issuer mix-up, and OIDC nonce validation.
- [ ] Test `private_key_jwt` assertion audience/subject/expiry/replay, JWKS rotation, and mTLS certificate mismatches.
- [ ] Test DCR SSRF, unauthorized management tokens, forged branding, and unowned redirects.
- [ ] Test client disable/secret rotation concurrently with token issuance/refresh across multiple AS nodes.
- [ ] Test unexpired already-issued JWT ATs after client disable against both offline RS and revocation-aware RS.
- [ ] Test BFF/SPA CORS-vs-redirect errors, public vs. confidential token storage, and XSS/CSRF boundaries.
- [ ] Maintain incident runbooks for leaked client secrets/keys, redirect URI takeovers, malicious DCR, and mass client disables.

## 20. Foundational Standards and References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** `2` Client Registration, `2.3` Client Authentication, `3.1.2` Redirection Endpoint, `4` Grants, `5` Token Response.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** Authorization Code + PKCE, client authentication/trust boundaries, exact redirect URI matching, refresh-token replay protection, and avoiding legacy insecure flows.
- **RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol:** client metadata (`redirect_uris`, `grant_types`, `response_types`, `token_endpoint_auth_method`, `jwks_uri`), registration requests/responses, and endpoint protection.
- **RFC 7592 — OAuth 2.0 Dynamic Client Registration Management Protocol:** registration management credentials, updates/deletions, and management scopes.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** discovering trusted AS endpoints/capabilities such as authorization, token, JWKS, and revocation when published.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** `code_verifier`, `code_challenge`, `S256`, and authorization code binding.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** issuer in authorization responses to mitigate AS mix-up when supported.
- **RFC 8252 — OAuth 2.0 for Native Apps:** redirect methods/loopback exceptions, distinguishing native apps from browser SPAs.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** client JWT assertion `iss`/`sub`/`aud`/`exp` and grant semantics.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS auth methods and certificate-bound ATs.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained token/refresh protection and limits when the client runtime is compromised.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** controlled resource/audience requests and preventing cross-RS token misuse.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegation, subject/actor provenance, and target-resource restrictions per AS policy.
- **RFC 8628 — OAuth 2.0 Device Authorization Grant:** public/device clients, user/device codes, and polling policies.
- **RFC 7009 — OAuth 2.0 Token Revocation:** client-authenticated token revocation endpoint, token/grant relationships, and 200 for unknown tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, RS policies, and revocation effect for opaque/access tokens.
- **RFC 9068 / RFC 7519 — JWT Profile for OAuth 2.0 Access Tokens / JSON Web Token:** `iss`/`aud`/`exp`/`jti` and token purpose; never confuse ATs with client assertions/ID Tokens.
- **OpenID Connect Core 1.0 / Discovery 1.0 / Dynamic Client Registration 1.0:** RP/OP, ID Tokens, client metadata, nonces, issuers, and OIDC client registration.
- **Spring Authorization Server Reference — Core Model/`RegisteredClient`, `ClientSettings`, `TokenSettings`, `RegisteredClientRepository`:** Java APIs and persistence; verify against the running version.
- **Spring Security OAuth2 Client / Resource Server Reference:** BFF-side `ClientRegistration`, token validators/RS trust, and callback configuration.
- **OWASP OAuth 2.0 Cheat Sheet, API Security Top 10, Secrets Management Cheat Sheet:** least privilege, client secret governance, callback protections, BOLA/IDOR, and log redaction.

**Remember:** **A registered client is an application's identity and policy record at the Authorization Server**, not a token, user session, or authorization grant. **`client_id` serves only for identification**, while confidential clients must prove identity via their exact **registered authentication method**; public clients require **Code+PKCE, exact redirect URIs, state/issuer bindings**, and appropriate replay controls. Registration bounds **grants, scopes, resources/audiences, and token policies**, yet does not grant access in place of user/consent decisions or API object-level authorization. A secure lifecycle requires **owner verification, secret/JWKS rotation, dynamic registration hardening, durable versioned persistence, auditing/redaction, consistent revocation/disabling, and testing** from client through AS and RS. When a client is compromised or disabled, **already-issued tokens and grants/RT families follow their own lifecycles**; cutting off access requires explicit policies and enforcement across all participating components.

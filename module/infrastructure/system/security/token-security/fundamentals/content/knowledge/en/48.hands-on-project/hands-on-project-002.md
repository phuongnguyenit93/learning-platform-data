# Register Confidential and Public Clients

## 1. Project Objectives

In OAuth 2.0/OIDC, a client is an application that requests tokens from an Authorization Server (AS) to access resources. A web application running on a backend can keep secret credentials on the server; an SPA running in a browser or a native app installed on a user's device cannot reliably keep long-term secrets. Therefore, the AS distinguishes two client categories:

- **Confidential client:** capable of protecting client credentials, typically because credentials reside only on a server or within a controlled workload environment.
- **Public client:** cannot reliably keep client secrets, such as an SPA running in a browser or a mobile/desktop application distributed to users.

This hands-on project registers two OIDC clients in a test realm:

1. `orders-web-confidential`: a backend-backed web application using the Authorization Code Flow and authenticating the client at the token endpoint.
2. `orders-spa-public`: an SPA application using the Authorization Code Flow with PKCE and no client secret.

Both clients request permission to read orders from a resource server `orders-api`. We will configure redirect URIs, grants/flows, client authentication, PKCE, scopes, and audience; then issue tokens, verify tokens at the API, and run negative tests.

The goal is to be able to explain why the two applications require different registration types, create the clients in a test IdP, prove tokens are issued for the right resource and scope, and confirm that invalid configurations are rejected.

## 2. Architecture and Components

```mermaid
flowchart TD
    U[End user] --> W[Confidential web app]
    U --> P[Public SPA]
    W -->|Authorization Code + client authentication + PKCE| AS[OIDC Provider / Authorization Server]
    P -->|Authorization Code + PKCE; no client secret| AS
    AS -->|Access token for orders-api| W
    AS -->|Access token for orders-api| P
    W -->|Bearer access token| API[Orders API]
    P -->|Bearer access token| API
    API -->|Verify issuer, audience, expiry, scope| API
```

Components:

| Component | Role in Lab |
| --- | --- |
| **OIDC Provider / AS** | Registers clients, authenticates users/clients, issues authorization codes and tokens |
| **Realm `token-lab`** | Dedicated configuration namespace for the hands-on lab |
| **Confidential client** | Represents a backend web app capable of holding server-side credentials |
| **Public client** | Represents an SPA; has no client secret |
| **Test user** | Logs in and grants permissions during the Authorization Code Flow |
| **Resource server `orders-api`** | API that receives access tokens, validates audience/scope, and protects endpoints |
| **Browser** | Redirects the user to the authorization endpoint and receives callbacks |
| **PKCE** | Binds the authorization code to the client instance that generated the code verifier |

A Client ID is the public identifier of an application, not a password. A client secret or private key is the credential used to authenticate a confidential client. Knowing the `client_id` does not allow an attacker to automatically obtain tokens; the AS also checks redirect URIs, user authentication, grants, scopes, and other security conditions.

## 3. How Confidential Clients and Public Clients Differ

| Attribute | Confidential Client | Public Client |
| --- | --- | --- |
| Can keep long-term secrets? | Yes, if the secret stays strictly in a controlled environment | No; users can extract it from the browser/app package |
| Client authentication at token endpoint | Yes, e.g. `client_secret_basic`, `private_key_jwt`, or mTLS | Typically `none`; no client secret sent |
| Examples | Server-side web app, backend service | SPA, mobile app, desktop app |
| Authorization Code Flow | Yes | Yes |
| PKCE | Recommended, especially to protect authorization codes | Mandatory per best practices for public clients |
| Where credentials are kept | Server-side secret manager/KMS/HSM | No shared client secret; holds temporary code verifier and tokens by design |
| Primary risks | Secret/key exposure, overly broad redirect configuration | XSS, code interception, token theft, app instance spoofing |
| How credentials are revoked | Rotate/revoke secret, key, or certificate | No shared secret to rotate; revoke grants/tokens and update app/client policy |

A client does not become confidential merely because its source code is minified, obfuscated, or because a secret is embedded in an encrypted config file. If every user can download the application and extract the credential, that credential is no longer secret.

A public client still has a `client_id` and can have redirect URIs, scopes, grant types, and policies registered with the AS. A public client simply does not prove identity using a shared secret embedded in the application. PKCE proves that the party exchanging the authorization code is the one that created the `code_verifier`; PKCE does not turn a public client into a confidential client.

## 4. Prepare the Lab Environment

We use Keycloak as an example OIDC IdP because it supports realms, clients, client scopes, service accounts, and token endpoints. The concepts apply to other OAuth/OIDC IdPs, though menu names and configuration steps may vary by product and version.

Preparation:

- A dedicated Keycloak instance for the lab, running locally or in an isolated test environment.
- Administrative permissions on the test realm.
- A browser to log in and complete consent/login.
- A confidential web app and a public SPA for testing. You can use sample apps, Postman, or a test harness capable of running Authorization Code + PKCE.
- A test resource server/API capable of validating access tokens.
- Do not use production users, client secrets, signing keys, or tenants.

Create the realm:

```text
Realm: token-lab
Issuer: https://idp.example.test/realms/token-lab
Test user: alice
Resource audience: api://orders
Scope: orders.read
```

`example.test` URLs are documentation placeholders. When running for real, replace them with the hostname/port of your IdP and configured callbacks. The issuer must match `iss` in the token and the resource server configuration exactly. If services run inside a Docker network while the browser/test runner runs on the host, design hostnames so they resolve consistently from every component.

Create a test user with a dedicated password, enable active status, and grant minimal permissions. Do not use an admin user to test calling business APIs.

## 5. Define Requirements Before Client Registration

Before opening the Admin Console, prepare a specification sheet for each application:

| Attribute | `orders-web-confidential` | `orders-spa-public` |
| --- | --- | --- |
| Application type | Server-side web app | Single-page application |
| Client type | Confidential | Public |
| Client ID | `orders-web-confidential` | `orders-spa-public` |
| Grant/flow | Authorization Code | Authorization Code |
| Client authentication | Enabled | Disabled |
| PKCE | S256 | S256 required |
| Redirect URI | `https://web.example.test/login/oauth2/code/oidc` | `https://spa.example.test/callback` |
| Scope | `openid profile orders.read` | `openid profile orders.read` |
| Resource/audience | `api://orders` | `api://orders` |
| Implicit flow | Disabled | Disabled |
| Password grant / Direct Access Grants | Disabled | Disabled |
| Client secret | Yes, server-held only | None |

Callback URLs must be real URLs of the application/harness. Do not register broad wildcards like `https://*.example.test/*` unless explicitly required. Redirect URIs must match exactly per AS rules; do not use patterns that easily allow an attacker to redirect authorization codes to an uncontrolled domain.

For native apps, redirect URIs may use claimed HTTPS app links or loopback redirects per OAuth guidance for native apps. Do not reuse an SPA callback as a mobile app callback when platform mechanisms differ.

## 6. Register the Confidential Client in Keycloak

### 6.1. Create the Client

In the Admin Console of the `token-lab` realm:

1. Open **Clients** and choose to create a new client.
2. Select protocol/type **OpenID Connect**.
3. Set Client ID to `orders-web-confidential`.
4. Save the client and open the capability/configuration section.
5. Enable **Client authentication** so the client is confidential.
6. Enable **Standard Flow** (Authorization Code).
7. Disable **Implicit Flow**.
8. Disable **Direct Access Grants** unless the application has a specific requirement.
9. Do not enable **Service accounts roles** for this web login client if Client Credentials is not used.
10. Save the configuration.

Field names may vary across Keycloak versions. What must be verified is that the client is marked confidential, uses the Authorization Code Flow, and does not accidentally enable unnecessary grants.

### 6.2. Configure Client Authentication

On the credentials tab, select the appropriate method:

- **Client secret:** simple approach for the lab. The AS issues a secret; the backend sends the secret when exchanging the authorization code.
- **`private_key_jwt`:** the backend signs a client assertion with a private key, and the AS verifies it using the registered public key. Suitable when the system has KMS/HSM or strong key management.
- **mTLS:** the client authenticates with a certificate per AS and TLS infrastructure configuration.

In a basic lab, `client_secret_basic` can be used. The secret must only be stored in a secret manager or backend environment variable, never committed to Git and never sent to the browser.

Do not prefer `client_secret_post` if a safer client authentication method is available: secrets in the request body can easily appear in logs or application diagnostics if logging is misconfigured.

### 6.3. Configure Redirect URIs and Web Origins

Set:

```text
Valid Redirect URI:
https://web.example.test/login/oauth2/code/oidc

Valid Post Logout Redirect URI:
https://web.example.test/logout/callback

Web Origins:
Only the exact origin of the web app if the browser needs CORS.
```

The redirect URI is where the AS sends the authorization response. Web origins control CORS for certain browser requests; they do not replace redirect URI validation. Add only necessary origins and avoid wildcards.

For a confidential web app, the callback usually resides on the backend/BFF. The backend receives the code, verifies `state`, exchanges the code at the token endpoint using client authentication and the PKCE verifier (if used), and then creates an application session for the browser.

### 6.4. Store and Verify the Secret

After saving, retrieve the secret from the client's credentials page. Put the secret into a secret manager or secure runtime environment. Example variable names:

```text
OIDC_CLIENT_ID=orders-web-confidential
OIDC_CLIENT_SECRET=<inject-from-secret-manager>
OIDC_ISSUER_URI=https://idp.example.test/realms/token-lab
OIDC_REDIRECT_URI=https://web.example.test/login/oauth2/code/oidc
```

Do not place secrets in JavaScript bundles, HTML, mobile apps, query strings, browser storage, or configuration files packaged into client-side artifacts.

If a secret is leaked, rotate/revoke the credential and inspect already-issued access tokens. Changing the secret does not automatically invalidate existing access tokens.

## 7. Register the Public Client for the SPA

### 7.1. Create the Client

Create the second OIDC client:

1. Client ID: `orders-spa-public`.
2. Disable **Client authentication** so the client is public.
3. Enable **Standard Flow**.
4. Disable **Implicit Flow**.
5. Disable **Direct Access Grants**.
6. Do not enable service accounts.
7. Configure the SPA's callback redirect URI.
8. Declare only the required web origin.
9. Save the configuration.

A public client still has a Client ID, but has no secret used to authenticate the client at the token endpoint. If the Admin Console still displays a secret value due to how the product manages metadata, do not embed or rely on that secret for the public app.

### 7.2. Enforce PKCE S256

Configure PKCE so the AS requires `code_challenge_method=S256`. If the product has Client Policy/Advanced settings for Proof Key for Code Exchange, choose S256 and disallow `plain` where possible.

The client generates a random `code_verifier` with sufficient entropy, retains it temporarily in the context of that login attempt, and computes:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
```

When exchanging the code, the client sends `code_verifier`. The AS recomputes the challenge and compares it with the challenge in the authorization request. If an attacker only intercepts the authorization code without the verifier, the code cannot be exchanged for a token.

PKCE does not replace `state`, redirect URI validation, or XSS protection. With OIDC, the client also uses `nonce` to bind the ID token to the authentication request.

### 7.3. Configure Redirect URI and Browser Origin

Example:

```text
Valid Redirect URI:
https://spa.example.test/callback

Web Origins:
https://spa.example.test
```

The SPA needs an actual callback route that handles the authorization response and validates `state`, `nonce`, and the PKCE verifier. Do not register all origins using `*` in production. If the application runs across multiple environments, create separate clients/configs for dev, staging, and production, or explicitly restrict each URI/origin.

### 7.4. Why Is There No Client Secret?

All code and configuration sent to a browser can be inspected by the user. Mobile/desktop packages can also be unpacked and analyzed. Obfuscation only makes code harder to read; it does not create a secret boundary.

Do not invent a fake secret for a public client just to make registration forms look like a confidential client. Doing so creates a false sense of security and may lead teams to send public credentials to the token endpoint.

## 8. Configure Scopes and Audience for the Orders API

Registering a client successfully does not mean tokens automatically have permission to access the API. The AS must know which resource is requested and which scopes are granted.

### 8.1. Scopes

In the test realm, create or configure scopes:

```text
openid
profile
orders.read
```

- `openid` activates OIDC and allows issuing ID tokens.
- `profile` requests profile claims according to scope/claim mapping.
- `orders.read` is the custom API scope of the Orders API.

Assign `orders.read` only to authorized clients/users. Do not use `admin`, `orders.write`, or broad scopes just to make testing simpler.

### 8.2. Audience

The resource server needs an access token whose audience is intended for it, such as `api://orders`. Depending on the IdP, you may need to:

- Create a resource/client representing the API.
- Create an audience mapper/client scope.
- Attach the mapper to the client scope or client.
- Require a resource indicator per RFC 8707 if the AS supports it and the system uses that mechanism.

Do not assume the audience automatically equals the application's Client ID. `orders-web-confidential` and `orders-spa-public` are clients; `api://orders` is the resource audience. These are two distinct roles.

### 8.3. Distinguish ID Tokens and Access Tokens

| Token | Intended Recipient | Purpose |
| --- | --- | --- |
| **ID token** | OIDC client, typically `aud` is the client ID | Confirms login details and subject for the client |
| **Access token** | Resource server/API, `aud` must contain allowed resource | Calls APIs under granted scopes/permissions |
| **Refresh token** | AS token endpoint | Requests new access tokens per grant |

Do not send an ID token to the Orders API merely because the token is a JWT signed by the same issuer. The resource server must check token profile/type, issuer, audience, lifetime, and scopes.

## 9. Execute Authorization Code Flow for the Confidential Client

Overall flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Web backend
    participant AS as Authorization Server
    participant API as Orders API

    B->>W: Open page requiring login
    W-->>B: Redirect authorization request
    B->>AS: code + state + nonce + PKCE challenge
    AS->>B: Login / consent
    AS-->>B: Redirect callback with code + state
    B->>W: Send callback
    W->>W: Validate state
    W->>AS: Exchange code + client authentication + verifier
    AS-->>W: ID token + access token
    W->>W: Validate ID token, create app session
    W->>API: Call API with access token
    API-->>W: Result per scope/policy
```

The authorization request contains the main parameters:

```http
GET /authorize?
  response_type=code&
  client_id=orders-web-confidential&
  redirect_uri=https%3A%2F%2Fweb.example.test%2Flogin%2Foauth2%2Fcode%2Foidc&
  scope=openid%20profile%20orders.read&
  state=<random-state>&
  nonce=<random-nonce>&
  code_challenge=<base64url-sha256>&
  code_challenge_method=S256
```

After the user logs in, the backend receives the code at the callback. The backend verifies `state`, then exchanges the code at the token endpoint. Conceptual token endpoint request:

```http
POST /token HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64(client_id:client_secret)>

grant_type=authorization_code&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Fweb.example.test%2Flogin%2Foauth2%2Fcode%2Foidc&
code_verifier=<original-verifier>
```

This is a protocol illustration. The client must properly URL-encode form values and construct HTTP Basic credentials according to standard rules. An authorization code is single-use, short-lived, and must be bound to the client/redirect URI/PKCE per AS policy.

The backend verifies the ID token per OIDC, creates a secure session cookie for the browser (appropriate `HttpOnly`, `Secure`, `SameSite`), and holds access/refresh tokens server-side if needed. Do not return the client secret or refresh token to the browser.

## 10. Execute Authorization Code Flow for the Public SPA

The SPA also uses the Authorization Code Flow, but sends no client secret:

```mermaid
sequenceDiagram
    participant U as Browser / SPA
    participant AS as Authorization Server
    participant API as Orders API

    U->>U: Generate state, nonce, code_verifier
    U->>AS: Authorization request + PKCE S256 challenge
    AS->>U: Login / consent
    AS-->>U: Redirect callback with code + state
    U->>U: Validate state
    U->>AS: Exchange code + client_id + code_verifier
    AS->>AS: Validate PKCE, redirect URI, and client policy
    AS-->>U: Access token (+ ID token / refresh token if policy allows)
    U->>API: Bearer access token
    API-->>U: Result per audience/scope
```

The code exchange request contains:

```http
POST /token HTTP/1.1
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=orders-spa-public&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Fspa.example.test%2Fcallback&
code_verifier=<original-verifier>
```

There is no HTTP Basic client secret. The AS verifies the public client by `client_id`, authorization code, redirect URI, PKCE verifier, and other policies.

The SPA must protect tokens from XSS and avoid storing long-lived tokens where any script can read them if a safer option exists. For browser apps with a backend, the **Backend for Frontend (BFF)** pattern typically keeps tokens server-side while the browser holds only a secure session cookie. If deploying a pure SPA, thoroughly evaluate XSS/CSP/dependency supply chain, token lifetimes, refresh token rotation, and revocation capabilities.

## 11. Application Configuration and Credential Storage

### 11.1. Confidential Web App

Conceptual configuration example for the backend:

```yaml
security:
  oauth2:
    client:
      registration:
        orders-web:
          client-id: orders-web-confidential
          client-secret: OIDC_CLIENT_SECRET_FROM_SECRET_STORE
          authorization-grant-type: authorization_code
          client-authentication-method: client_secret_basic
          redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
          scope:
            - openid
            - profile
            - orders.read
      provider:
        token-lab:
          issuer-uri: OIDC_ISSUER_URI_FROM_ENVIRONMENT
```

This is a conceptual configuration example; property names and how registrations/providers link depend on the framework/version. Values suffixed with `FROM_SECRET_STORE`/`FROM_ENVIRONMENT` are placeholders that must be injected at runtime. Secrets must not be written directly into configuration files or committed to repositories. Add PKCE for the confidential client per framework/AS support to protect the authorization code.

### 11.2. Public SPA

SPA configuration without a secret:

```javascript
const oidcConfig = {
  authority: "https://idp.example.test/realms/token-lab",
  client_id: "orders-spa-public",
  redirect_uri: "https://spa.example.test/callback",
  response_type: "code",
  scope: "openid profile orders.read"
};

// OIDC library generates state, nonce, and PKCE verifier/challenge.
```

Do not add `client_secret` to this object. Use a vetted OIDC library; do not write custom PKCE or token validation logic unnecessarily.

### 11.3. Token Storage

| Location | Confidential Backend | Public SPA |
| --- | --- | --- |
| Client secret/private key | Secret manager/KMS/HSM or runtime secret store | No shared client secret |
| Access token | Server-side token store/cache with restricted read permissions | Prefer in-memory or BFF architecture; assess XSS |
| Refresh token | Encrypted, server-side, with rotation and concurrency control | Use only if AS/client policy permits; understand rotation/reuse and browser risks |
| Session | Appropriate `HttpOnly`, `Secure`, `SameSite` cookie | Can use session cookie via BFF |
| Logs/traces | Never log tokens/secrets | Never log tokens/secrets |

Do not use `localStorage` to store client secrets; public clients must not have secrets. For access/refresh tokens in the browser, `localStorage` makes tokens easy to read if XSS occurs. Storage choices must be based on the specific threat model and architecture.

## 12. Validate Tokens and Call the Orders API

After issuing a token, verify that the access token was actually issued for the Orders API. If the token is a JWT, decode it only to inspect claims; signature and claim verification must be performed by a trusted verifier library.

Claims commonly checked per profile/contract:

| Claim/Attribute | Check |
| --- | --- |
| `iss` | Matches the realm's trusted issuer |
| `aud` | Contains `api://orders` or the configured resource server audience |
| `exp` | Token has not expired |
| `nbf` | Token is already valid |
| `iat` | Issued-at time is reasonable under clock policy |
| `sub` | Subject matches the expected user/service |
| `scope` or permission claim | Contains `orders.read` when calling the read endpoint |
| Token type/profile | Is an access token per API contract, not an ID token |
| Signature/algorithm | Key belongs to the trusted issuer's JWKS and algorithm is in the allow-list |

For opaque tokens, the API uses introspection or an AS-provided mechanism to check `active`, audience, scope, and related info. Do not attempt to decode an opaque string as a JWT.

Example request:

```http
GET /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

Expected results:

- Valid token, right audience, and `orders.read`: API allows if business policy is also satisfied.
- Expired token, wrong issuer, or wrong audience: authentication rejected, typically `401`.
- Valid token missing `orders.read`: authorization rejected, typically `403`.
- Token meant for another client without the Orders API audience: rejected.
- ID token sent to the API: rejected per token profile/policy.

Scopes are API-level permissions; they do not prove the user can read every order. The API must still check tenant, resource ownership, and business authorization.

## 13. Static Client Registration and Dynamic Client Registration

There are two ways to manage registration:

| Approach | Description | When to Use |
| --- | --- | --- |
| **Static/admin registration** | Admins or internal automation create clients via console/admin API | Enterprise systems with owners, approvals, and inventory |
| **Dynamic Client Registration (DCR)** | Client sends metadata to a registration endpoint per RFC 7591 | Ecosystems requiring self-service client registration under AS policy |

DCR does not mean the registration endpoint should be publicly open to anyone. The AS needs policies on who can register, what client metadata is allowed, redirect URI validation, rate limits, approvals, client ownership, and the ability to disable clients. RFC 7592 defines managing registration access tokens for certain client metadata management operations.

Metadata may include:

- `client_name`
- `redirect_uris`
- `grant_types`
- `response_types`
- `token_endpoint_auth_method`
- `scope`
- `application_type`
- `contacts`

Abbreviated metadata example for a public client:

```json
{
  "client_name": "Orders SPA",
  "application_type": "web",
  "token_endpoint_auth_method": "none",
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "redirect_uris": ["https://spa.example.test/callback"],
  "scope": "openid profile orders.read"
}
```

Metadata example for a confidential client:

```json
{
  "client_name": "Orders Web Backend",
  "application_type": "web",
  "token_endpoint_auth_method": "client_secret_basic",
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "redirect_uris": [
    "https://web.example.test/login/oauth2/code/oidc"
  ],
  "scope": "openid profile orders.read"
}
```

The metadata above is illustrative and does not require every AS to support this exact configuration. For confidential clients, the AS may issue a separate credential after registration or use `private_key_jwt`/mTLS. Never put client secrets in public metadata or repositories.

## 14. Post-Registration Client Lifecycle Management

Client registration is the first step; clients need an owner and a change process:

1. **Create:** create client ID, client type, redirect URI, grants, and scopes.
2. **Review:** verify owner, purpose, environment, resources, authentication method, and risk.
3. **Issue credential:** deliver secret/certificate/key for confidential clients via a secure channel.
4. **Deploy:** inject credentials into the right workload, verify version and secret access permissions.
5. **Monitor:** track token issuance, authentication failures, redirect mismatches, scopes, and audience.
6. **Rotate:** create new credential, deploy under overlap policy, verify new credential works, then revoke old credential.
7. **Change:** re-review when adding redirect URIs, scopes, grants, audiences, or changing owners.
8. **Disable/delete:** disable the client when no longer in use; revoke related grants/tokens per policy and keep an audit trail.

Do not reuse the same client ID/secret across dev, staging, and production. Do not share one confidential client across multiple applications with different owners without clear justification. The client inventory should record owner, environment, client type, redirect URI, authentication method, credential version, grants, scopes, audience, and last review date.

## 15. Project Test Suite

### 15.1. Registration and Configuration Tests

| Test | Action | Expected Result |
| --- | --- | --- |
| T1 | Register confidential client | Client authentication enabled |
| T2 | Register public client | Client authentication disabled; no secret relied upon |
| T3 | Check grants | Only Authorization Code Flow enabled for both clients |
| T4 | Check implicit/password grant | Not enabled unless explicitly approved |
| T5 | Check redirect URI | Only exact callbacks accepted |
| T6 | Check web origin | Only required origins allowed |
| T7 | Check public PKCE | S256 required |
| T8 | Check scope/audience | Both clients only request approved Orders permissions |

### 15.2. Token Flow Tests

| Test | Action | Expected Result |
| --- | --- | --- |
| T9 | Confidential client exchanges code with valid secret | Token endpoint issues token |
| T10 | Confidential client uses wrong secret | AS rejects client authentication |
| T11 | Public client exchanges code with valid verifier | AS issues token without secret |
| T12 | Public client omits verifier | AS rejects |
| T13 | Public client sends wrong verifier | AS rejects |
| T14 | Reuse authorization code | AS rejects already-used code |
| T15 | Change redirect URI when exchanging code | AS rejects mismatch |
| T16 | Missing or wrong state | Client rejects callback |
| T17 | Wrong nonce in ID token | OIDC client rejects authentication response |
| T18 | Request ungranted scope | AS withholds scope or rejects per policy |

### 15.3. Resource Server and Operations Tests

| Test | Action | Expected Result |
| --- | --- | --- |
| T19 | Call API with access token having right audience/scope | Allowed if business policy passes |
| T20 | Call API with ID token | Rejected |
| T21 | Use token with wrong audience | Rejected |
| T22 | Use expired token | Rejected |
| T23 | Use token missing `orders.read` | `403` or authorization error per contract |
| T24 | Call API with token from untrusted issuer | Rejected |
| T25 | Rotate confidential secret | New secret works, old secret rejected after cutover |
| T26 | Disable client | New token requests rejected per policy |
| T27 | Add redirect URI outside owner review | Change rejected or alerted |
| T28 | Check logs | No client secret, access token, or refresh token |

Negative tests are more important than simply proving login succeeds. A secure configuration must prove the AS rejects unknown redirect URIs, public clients cannot use fake secrets, missing/wrong PKCE is blocked, wrong-audience tokens do not pass the API, and missing scopes are not granted access.

## 16. Common Errors and Remedies

| Error | Consequence | Fix |
| --- | --- | --- |
| Embedding client secret in SPA/mobile app | Secret can be extracted and used to impersonate client | Register public client, drop secret, use Authorization Code + PKCE |
| Calling a public client confidential because it is obfuscated | No real boundary protecting the secret | Classify based on ability to hold credentials at runtime |
| Using Implicit Flow for SPA | Tokens travel via front-channel and increase exposure risk | Use Authorization Code + PKCE |
| Omitting PKCE on public client | Authorization code interception is easier to exploit | Enforce S256 |
| Using wildcard redirect URIs | Codes can be sent to attacker-controlled endpoints | Exact redirect URIs and review every change |
| Treating Web Origin as a replacement for Redirect URI | Misses callback control | Configure and validate both properties separately |
| Not checking audience | Tokens intended for another API may be accepted | API checks `aud` for its own resource |
| Using ID token to call API | Confuses user authentication token with resource access credential | Accept only access tokens with the right profile/audience |
| Granting overly broad scopes | Client has excessive permissions | Least privilege and scope review |
| Sending secret in query string | Secret easily leaks into access logs/referrers | Use proper client authentication method over TLS |
| Sharing clients across environments | Hard to isolate credentials and redirect URIs | Separate clients per environment |
| Not rotating secrets | Compromised secret can be used long-term | Credential lifecycle and rotation |
| Testing login only without testing API | Tokens may have wrong audience/scope undetected | End-to-end resource server testing |
| Leaving Dynamic Registration uncontrolled | Attackers create arbitrary clients/redirect URIs | Authenticated/approved DCR, rate limits, and metadata policies |

## 17. Project Acceptance Criteria

- [ ] Realm `token-lab` created in the test IdP.
- [ ] `orders-web-confidential` registered with client authentication enabled.
- [ ] Confidential client secret resides only in backend/secret manager.
- [ ] `orders-spa-public` registered with client authentication disabled and no secret used.
- [ ] Both clients enable only Authorization Code Flow as required.
- [ ] Public client requires PKCE S256; confidential client also uses PKCE if supported.
- [ ] Redirect URIs and web origins are restricted to exact applications.
- [ ] Scope `orders.read` and audience `api://orders` are clearly configured.
- [ ] Both clients obtain access tokens via their respective flows.
- [ ] Orders API validates signature/issuer/audience/expiry/scope or corresponding introspection.
- [ ] ID tokens, wrong-audience tokens, and missing-scope tokens are all rejected.
- [ ] Secrets, tokens, and Authorization headers do not appear in logs or repositories.
- [ ] Owner and client rotation/disable procedures exist.
- [ ] Negative test suite has been executed with recorded evidence.

Lab deliverables include secret-stripped realm/client configurations, flow diagrams, client inventory table, positive/negative test results, and credential operations notes.

## 18. Extending the Project

After completing the two interactive clients, you can extend:

- **Service-to-service:** create a separate confidential client for `inventory-worker`, enable Client Credentials and service account, grant separate audience/scopes. Do not reuse web login clients for workloads.
- **Private key JWT:** replace secret with a key pair managed in KMS/HSM; check assertion expiry and replay.
- **mTLS:** register certificate-bound clients/tokens if infrastructure supports it.
- **Dynamic Client Registration:** build a client registration flow with approval, ownership, and metadata restrictions.
- **Refresh token rotation:** enable policy for suitable clients, test reuse detection and race handling.
- **Tenant isolation:** separate clients/redirect URIs/consent per tenant if the product serves multiple organizations.
- **BFF:** move tokens out of the browser to the backend and use secure session cookies.
- **Credential rotation exercise:** simulate a leaked secret, deploy a new secret, and verify the old credential is rejected.

Each extension should have its own client registration and tests. Do not enable extra grants or scopes on existing clients just for convenience in a new lab.

## 19. Key Takeaways and References

Confidential and public clients differ in their ability to keep credentials secret. Confidential clients authenticate at the token endpoint using a secret, private key, or mTLS; public clients have no shared secret and use Authorization Code + PKCE to protect code exchange. Both still require exact redirect URIs, proper state/nonce handling, minimal scopes/audiences, and resource server validation.

Registering a client does not by itself grant access to data. The AS must issue tokens according to authorized grants/scopes/resources, and the API must verify that tokens are intended for it. Client secrets must not be placed in SPAs/mobile apps, and ID tokens must not be used in place of access tokens.

Standard references:

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client types, authorization code, and client authentication.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE and code verifier/challenge.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): public native apps and external user-agents.
- [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591): dynamic client registration.
- [RFC 7592 — OAuth 2.0 Dynamic Client Registration Management Protocol](https://www.rfc-editor.org/rfc/rfc7592): managing metadata/registration access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security best practices.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS and token binding.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, authentication requests, and nonce.
- [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/): realms, clients, client authentication, and client scopes.

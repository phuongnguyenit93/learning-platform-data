# Client Authentication vs. User Authentication

In a token security model, a single request may involve **two distinct principals**: the **application sending the request** and the **person using the application**. *Client authentication* answers "which application/service is communicating with the token-issuing system?". *User authentication* answers "which user just proved their identity?". Both can appear within the same OAuth 2.0/OpenID Connect (OIDC) flow, yet **neither proves the other**.

For example: an ordering application has a backend `orders-web`. When a customer logs in, the identity system authenticates the **customer** via password and MFA. When the backend exchanges an authorization code for tokens, the authorization server may authenticate the **application `orders-web`** using a secret or private key. Next, the API validates the **access token** to decide which orders the request may read. These are three decisions at distinct trust boundaries.

## 1. Distinguishing Identity, Authenticated Party, and Goal

### 1.1. Client Authentication: Authenticating the Application Calling the Authorization Server

In OAuth 2.0, a **client** is an application requesting access to resources. A client can be a web backend, background service, mobile app, or browser-based app. **Client authentication** is the process by which the authorization server verifies whether the client actually controls its registered credentials when the flow requires client authentication.

Examples:

- Backend `billing-service` sends `client_id` and proves possession of `client_secret` over an HTTPS connection to the token endpoint.
- Backend `orders-web` signs a JWT client assertion using its registered private key; the authorization server verifies the signature and claims.
- A server-side service authenticates using mutual TLS (mTLS) with a certificate bound to the client.

**Key takeaway:** proving "this is client X" **does not** prove "user A is logged in." A client can operate completely without a user, such as a scheduled report-aggregation job.

### 1.2. User Authentication: Authenticating the End User

**User authentication** is the process of confirming that an end user really is who they claim to be. Systems may use passwords, passkeys/WebAuthn, multi-factor authentication (MFA), federated login, or other appropriate methods. In OIDC, the **OpenID Provider (OP)** authenticates the user and issues an **ID token** so the client application (*Relying Party/OIDC client*) receives details about the authentication event.

User authentication may occur **before** or **outside** the OAuth 2.0 access token issuance step. In an OIDC login flow, the authorization server/OpenID Provider often maintains its own login session to avoid prompting the user for credentials on every authorization request.

**Key takeaway:** a successful user login **does not** turn a browser-based app into a confidential client, nor does it prove that the app can safeguard a `client_secret`.

### 1.3. Authorization: Deciding What May Be Done After Authentication

Authentication answers **"who/which entity?"**; authorization answers **"what actions, on which resources, in which context?"**. OAuth 2.0 is an **access delegation** framework; OIDC adds a **user identity authentication** layer on top of OAuth 2.0.

An authenticated client may still **lack permission** to obtain a certain token type. An authenticated user may also **lack permission** to view someone else's invoice. The API must validate the token and enforce actual authorization rules; a valid identity alone is not enough to grant access.

| Question | Client Authentication | User Authentication | Authorization at the API |
| --- | --- | --- | --- |
| **Who is verified?** | Registered application/client | End user | Principal and permissions in request context |
| **Typical verifier** | OAuth authorization server/token endpoint | Identity Provider/OP or login system | Resource server/API |
| **Common evidence** | Client secret, JWT client assertion, mTLS certificate | Passkey, password + MFA, login session at IdP | Valid access token and authorization policies |
| **Outcome** | Client is identified/authenticated per policy | User is authenticated, potentially with a login session/ID token | Allow or deny operation on resource |
| **Is a user required?** | Not necessarily | Yes | Depends on flow; token may represent a user or an application |
| **Value insufficient on its own** | Public `client_id` | Username/email | Holding a token without matching audience/scope/permissions |

## 2. Placing Principals in the Right Trust Model

Relevant roles:

- **End user:** person interacting and proving identity; in many authorization flows, also the resource owner.
- **OAuth client:** application requesting tokens, with a `client_id` and registration profile at the authorization server.
- **Authorization Server (AS)/OpenID Provider (OP):** issues tokens; may authenticate clients and users, and manage grants, consent, and policies.
- **Resource Server (RS):** API receiving access tokens and enforcing permission policies on resources.
- **Browser or native app:** runtime environment for client-side code; has different trust limits than a backend.

~~~mermaid
flowchart LR
    U["User"] -->|"Login / MFA"| AS["Authorization Server / OP"]
    B["Browser or mobile app"] -->|"Authorization request, client_id + PKCE"| AS
    C["Backend client (if any)"] -->|"Client authentication at token endpoint"| AS
    AS -->|"ID token for OIDC client"| C
    AS -->|"Access token for API"| C
    C -->|"Bearer access token"| API["Resource Server / API"]
    API -->|"Verifies audience, scope, and permissions"| API
~~~

The diagram depicts a configuration with a backend; with a **public client**, the browser/mobile app itself can run Authorization Code + PKCE without using a client secret. With a backend-for-frontend (BFF) architecture, the browser may hold only a session cookie while the backend manages tokens.

Three **trust boundaries** must be checked separately:

1. **User → OP:** is the login method trustworthy enough and does it satisfy MFA/re-authentication requirements?
2. **Client → AS:** what type of client is it, and does it need/possess the ability to authenticate using secret credentials?
3. **Client → API:** was the token issued by a trusted AS, intended for the right API, unexpired, and granted the right permissions?

An API must not treat receiving a `client_id` in a request as proof that the application was authenticated. Similarly, a client must not treat an API returning data from an access token as sufficient proof of user identity without performing proper OIDC validation.

## 3. Confidential Clients vs. Public Clients

OAuth classifies clients by their ability to keep credentials confidential; **not simply by whether the client is web or mobile**.

| Property | Confidential Client | Public Client |
| --- | --- | --- |
| Typical environment | Backend running on a server with protected secret/key storage | JavaScript SPA, or native/mobile/desktop app distributed to users |
| Can keep `client_secret` safe? | Yes, if configured and operated properly | Untrusted: source code and secrets can be extracted |
| Client authentication at token endpoint | Typically present, per registration method | Typically no secret-based client authentication; sends `client_id` for identification |
| Mitigating authorization code theft | Use PKCE (recommended even for authenticated clients) | **Mandatory/best practice to use Authorization Code + PKCE** |
| Where tokens/secrets typically live | Secrets/keys and tokens on backend with strict access control | Tokens in platform-appropriate storage; avoid exposure, limit lifetime |

**`client_id` is not a password.** It routinely appears in authorization request URLs and must not be treated as secret. The `client_id` + `redirect_uri` pair helps the AS identify the app registration, yet is **not sufficient** to prove the caller controls a confidential client.

Putting a `client_secret` inside JavaScript code, mobile bundles, desktop apps, or downloadable configs **does not make the app a confidential client**. Any secret embedded in an app distributed to users must be assumed to be compromised.

**PKCE is not client authentication.** PKCE binds the authorization code exchange to the request initiator via `code_verifier` and `code_challenge`, defending against authorization code interception/theft. It does not prove application identity using a secret reserved by the AS for a single client. Public clients need PKCE and remain public clients.

## 4. Common Client Authentication Methods

| Method at Token Endpoint | What Does the Client Prove? | Security Notes |
| --- | --- | --- |
| **`client_secret_basic`** | Knowledge of registered secret via HTTP Basic Authentication | Use only over TLS; keep secret on backend; avoid logging headers |
| **`client_secret_post`** | Sends client secret in token request body | Supported by some ASes, but generally disfavored over Basic because it leaks easily into logs/body tracing |
| **`private_key_jwt`** | Possession of private key via signed JWT assertion | Verify signature, `iss`, `sub`, `aud`, `exp`, `jti`/replay protection per policy |
| **mTLS client authentication** | Possession of private key matching a registered client certificate | Manage PKI, certificate validity/revocation, and proper TLS configuration |
| **`none` (no client authentication)** | Declares client identity in request only; no proof of secret possession | Typically used for public clients; combine PKCE, redirect URI registration, and other controls |

Example of a confidential client requesting a token via the **Client Credentials grant** (assuming the authorization server permits it and the client is registered):

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64(client_id:client_secret)>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports%3Aread
~~~

The `Authorization: Basic` header must be constructed from registered client credentials and sent over **HTTPS**. Examples use placeholders; never place real secrets in source code, URLs, or logs.

Abbreviated example using **`private_key_jwt`**:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=reports-service&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<signed-client-JWT>
~~~

The JWT assertion is signed with the **client's private key**, not an access token or ID token. Typical claims include:

~~~json
{
  "iss": "reports-service",
  "sub": "reports-service",
  "aud": "https://auth.example.com/oauth2/token",
  "exp": 1795390000,
  "iat": 1795389940,
  "jti": "unique-one-time-id"
}
~~~

In this client assertion method, `iss` and `sub` are normally the **client ID**, while `aud` points to the authorization server/token endpoint per provider requirements. Timestamps and `jti` here are illustrative; in practice, use current timestamps, a very short lifetime, and a unique anti-replay ID. The AS must validate signature, algorithm, registered key, and claims.

**mTLS and DPoP are not synonymous:** mTLS can be used **to authenticate an OAuth client** at the AS as well as to bind an access token to a certificate. DPoP uses proof of key possession to **bind a token to the request sender**, without automatically authenticating OAuth client identity in every configuration. They are distinct mechanisms and verification steps.

## 5. When Both Client and User Are Authenticated: Authorization Code + OIDC

Consider a website with backend `orders-web`; a user wants to log in and view orders through an API.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant C as Backend client
    participant AS as Authorization Server / OP
    participant API as Orders API
    U->>B: Clicks Login
    B->>C: GET /login
    C-->>B: Redirects to /authorize + client_id, state, PKCE
    B->>AS: Authorization request
    AS->>U: Prompts login, possibly MFA/consent
    U-->>AS: Completes user authentication
    AS-->>B: Redirects code + state to redirect_uri
    B->>C: Forwards authorization code
    C->>C: Verifies state, retrieves matching code_verifier
    C->>AS: POST /token + code, PKCE + client authentication
    AS->>AS: Validates code, verifier, and client
    AS-->>C: Access token + ID token (OIDC) and possibly refresh token
    C->>C: Validates ID token, creates app login session
    C->>API: GET /orders, Bearer access token
    API->>API: Validates access token, audience, scope, ownership
    API-->>C: Authorized data or error
~~~

In this flow there are **two authentications of different entities**:

1. **User authentication** happens when the OP verifies the user during login/MFA; the result relates to user `sub`, timestamp, and authentication method.
2. **Client authentication** happens when the backend exchanges the code at the token endpoint; the AS confirms `orders-web` is indeed the registered client via secret/key or corresponding method.

Additionally, there is **validation/authorization** by the API on the access token. The API checks whether the token was issued by a trusted AS, targets the right audience, and grants the right scopes/permissions. This is neither a repeat user login nor direct client authentication between the API and OAuth client.

Conceptual authorization request example:

~~~text
GET https://auth.example.com/authorize
  ?response_type=code
  &client_id=orders-web
  &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
  &scope=openid%20profile%20orders.read
  &state=<random-state>
  &code_challenge=<S256-code-challenge>
  &code_challenge_method=S256
~~~

`state` helps the client correlate the response with the initiated request and mitigate certain CSRF/mix-up attacks depending on implementation; `code_challenge` is derived from `code_verifier` for PKCE. In OIDC apps, `nonce` is also used per flow/security requirements to bind the ID token to the authentication session; it must be validated when sent. `redirect_uri` must match both registration and the initial request.

Abbreviated token request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-of-orders-web>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<one-time-code>&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&code_verifier=<original-verifier>
~~~

In this request, `code_verifier` **protects the authorization code**, while HTTP Basic **authenticates the confidential client**. The user was already authenticated at the OP; the client does not use the user's password to prove application identity.

### 5.1. What If the Client Is an SPA or Mobile App?

Public clients also use **Authorization Code + PKCE** for user login at the OP. They normally send `client_id` **without sending a client secret** at the token endpoint. Lacking secret-based client authentication is a valid design property of public clients, not a bypass of all checks. The AS must still validate the authorization code, `redirect_uri`, PKCE, code expiration/single-use, and token issuance policies.

If an app wants to keep tokens out of browser JavaScript, it can use a **BFF**: the backend performs token exchange and stores access/refresh tokens, while the browser carries only a protected session cookie. The cookie proves the app login session via server-side session lookup—**it is not itself proof of backend client authentication to the AS**.

## 6. When Only Client Authentication Occurs: Client Credentials Grant

A scheduled metrics collection service may need to call an API **with no user present**. It uses the OAuth 2.0 Client Credentials grant if supported by the authorization server:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as reports-service
    participant AS as Authorization Server
    participant API as Metrics API
    C->>AS: POST /token: client_credentials + client authentication
    AS->>AS: Validates client and grant/scope permissions
    AS-->>C: Access token intended for Metrics API
    C->>API: GET /metrics + Bearer access token
    API->>API: Verifies token, aud, scope, and service policy
    API-->>C: Data or 401/403
~~~

Here:

- The client is authenticated (e.g., via mTLS or `private_key_jwt`).
- **There is no user authentication step** and normally **no OIDC ID token**.
- The access token represents **application/service permissions** within the grant's scope, not an arbitrary user's action.
- Some JWT access token formats set `sub` to the client ID in a client credentials grant; other systems represent the principal differently. **Never infer a user exists just because the token has a `sub` claim.**

If an API requires permission to act on a user's resources, **never take a `client_credentials` token and pass a self-supplied `userId` to act "on behalf of" the user**. You need a proper authorization mechanism such as a user-delegated access token or token exchange/on-behalf-of per system policy.

Conversely, a user logging into a web app **does not allow** the backend to arbitrarily use application-level privileges to bypass user-level authorization. The API must determine whether a request runs in an **app-only** or **delegated user** context and enforce the corresponding policy.

## 7. Which Identities Do Tokens and Claims Reflect?

You cannot conclude identity merely from the fact that a token is a JWT. **JWT vs. opaque** describes token format; **access token, refresh token, and ID token** describe role; **client authentication and user authentication** describe who was authenticated.

| Credential / Artifact | Associated User / App | Rightful Consumer | Key Caution |
| --- | --- | --- | --- |
| **Client secret / client assertion** | OAuth client identity | Authorization server | Never use to call resource APIs like an access token |
| **Authorization code** | Initiated client/user authorization request | Token endpoint | Short-lived, single-use, bound to redirect URI/PKCE and client |
| **Access token** | Permissions granted to client; app-only or delegated user | Resource server/API | Validate issuer, audience, lifetime, scopes, and policies |
| **ID token (OIDC)** | **User** authentication event and user identity presented to OIDC client | OIDC client/Relying Party | `aud` is the client; never use as a bearer access token for APIs |
| **Refresh token** | Grant permitted to keep issuing tokens to the client | Authorization server/token endpoint | Protect, restrict, rotate/revoke per policy |
| **Session cookie** | Active session maintained by the app or OP | Session-owning server | Not equivalent to client credentials; protect against XSS/CSRF/session hijacking |

### 7.1. ID Token Authenticates the User to the Client

Illustrative example of a JWT ID token issued by an OP:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "orders-web",
  "iat": 1795380000,
  "exp": 1795380600,
  "auth_time": 1795379980,
  "amr": ["pwd", "otp"]
}
~~~

`sub` is a stable identifier within the issuer's scope for the **end user**; `aud` specifies the OIDC client receiving the ID token. Claims like `auth_time` (authentication time) and `amr` (authentication methods references) may appear depending on the request/OP. The `acr` claim may indicate an authentication context class/assurance level; **never self-interpret** `acr`/`amr` as "sufficient MFA" without an explicit policy and semantic agreement with the OP.

The OIDC client must validate the ID token per the flow's rules: issuer, audience, signature/algorithm when required, expiration, `nonce` when applicable, and other constraints. Seeing an email or `sub` in a JWT payload **is not enough to authenticate a user** until the token's validity is verified.

### 7.2. Access Token Authorizes API Access, Not Implicitly a Login Session

Illustrative example of a JWT access token intended for the Orders API:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-web",
  "scope": "orders.read",
  "iat": 1795380000,
  "exp": 1795380900
}
~~~

This is only **one way to define claims**; not every token contains `client_id` or the same structure. Depending on the token profile/format, you may see `azp`, `client_id`, `appid`, or another claim identifying the client that received the token. **The API must rely on the issuer's profile and documentation**, rather than assuming every `sub` is a user or `azp` always carries the same meaning.

For JWT access tokens, the API must verify signature with trusted keys/algorithms, `iss`, `aud`, `exp`, `nbf` if present, token purpose, scopes, and permissions on the requested object. For **opaque tokens**, the API must look up/introspect via a secure channel or AS solution to obtain equivalent status and metadata. Regardless of token type, **prior user authentication does not eliminate current authorization checks**.

Example: `scope: orders.read` grants access to the order-reading capability, yet **does not mean `user-42` can read every order**. The API must still check whether the requested order falls within that user's, tenant's, or service principal's permissions.

### 7.3. One Valid Token Does Not Replace the Remaining Verification Steps

- **Valid ID token:** informs the OIDC client about user authentication; does not replace client authentication at the token endpoint.
- **Valid client assertion:** proves the client possesses a key; does not prove a user logged in.
- **Valid access token:** proves the request carries an issued credential to access the API per policy, but does not let the API skip audience/scope/permission checks or reuse that token to log the user into another app.
- **Valid refresh token:** allows requesting new tokens when policy allows; not a credential sent directly to resource APIs.

## 8. Common Design Mistakes and Fixes

### 8.1. Embedding a Client Secret in an SPA and Calling It "Authenticated Client"

**Wrong:** a secret in a JavaScript bundle can be downloaded and inspected by any user. Once exposed, an attacker can impersonate the client in eligible flows.

**Right:** register the SPA as a **public client**, use Authorization Code + PKCE, redirect URI validation, and required bindings; or move secret-bearing logic to a controlled backend/BFF.

### 8.2. Believing Successful User Login Means the Client Is Authenticated

**Wrong:** a user logging into the OP does not prove an app is authorized to use a registered client identity. A spoofed page can trick users into logging in or hijack codes if redirect/PKCE controls are missing.

**Right:** the AS independently validates client registration, redirect URI, PKCE, grant, and client authentication where applicable; the application properly validates the ID token to verify the user.

### 8.3. Using Client Credentials to Exercise User Permissions

**Wrong:** an app-only token carries no delegation from a specific user. Using it to bypass permission checks on invoices, personal data, or tenants can create privilege escalation vulnerabilities.

**Right:** separate service-only endpoints/permissions from endpoints requiring a delegated user. Check principal type, scope/role, tenant, and per-resource permissions; use delegation/on-behalf-of flows when acting on behalf of a user is needed.

### 8.4. Using an ID Token to Call an API Because "It Has a Signature and `sub`"

**Wrong:** an ID token's `aud` is normally the OIDC client; an API requires an access token targeting **the API's own audience**. Accepting the wrong token leads to **token substitution / confused deputy**.

**Right:** APIs reject ID tokens and access tokens for other resources, even with valid signatures. OIDC clients validate ID tokens; resource servers validate access tokens per the agreed standard/profile.

### 8.5. Trusting `client_id` or `user_id` Sent in the Request Body

~~~http
POST /orders/123/refund HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{"userId": "admin", "client_id": "trusted-app"}
~~~

**Wrong:** self-asserted values in the body/header/query do not prove identity or permissions. **Right:** principal and permissions must be derived from **verified** credentials and checked against the resource and policy; ignore or strictly validate spoofable parameters.

### 8.6. Ignoring Credential Lifecycle and Revocation

Exposing a **client secret/private key** can let an attacker impersonate the application to request new tokens under granted flows. Exposing a **user session/access token** can lead to user impersonation or replay of an unexpired token. Exposing a **refresh token** can extend access duration if detection/revocation mechanisms are absent.

Mitigations must match what was exposed:

| Incident | Relevant Response |
| --- | --- |
| Client secret/private key leaked | Revoke/rotate client credential, audit related tokens/grants, review client permissions |
| User/session hijacked | Revoke session/refresh tokens per policy, require re-authentication, investigate anomalous logins |
| Bearer access token leaked | Revoke if possible; shorten lifetime, scope, and audience; consider sender-constrained tokens |
| Client assertion replayed | Restrict `exp`, verify `aud`, enforce single-use `jti` and trusted keys |
| Token leaked in logs | Eliminate credential logging, secure stored log data, rotate credentials/tokens as needed |

**User logout does not automatically rotate a client secret**; **rotating a client secret does not automatically log out every user**; **revoking a refresh token does not necessarily invalidate already-issued access tokens immediately**. Each credential's lifecycle must be designed explicitly.

## 9. Choosing a Model by Scenario

| Context | User Authentication? | Client Authentication? | Typical Pattern |
| --- | --- | --- | --- |
| Backend website with user login | Yes, at OP/IdP | Yes, if backend is a confidential client | OIDC Authorization Code + PKCE; client auth at token endpoint; BFF/session cookie if appropriate |
| Pure frontend SPA login | Yes | No secret-based client authentication | OIDC Authorization Code + PKCE, public client, safe token and redirect URI handling |
| Mobile app login | Yes | Usually not client-secret based | OIDC Authorization Code + PKCE via system browser, platform-secure token storage |
| Scheduled job/service calling internal API | No user needed | Yes | OAuth Client Credentials, service scopes/audience |
| API receiving access tokens from many clients | Does not directly authenticate user on every request | Does not necessarily re-authenticate client directly on every request | Validate AS-issued token, distinguish app-only/delegated user, and enforce policy |
| User accessing app via session cookie | Occurred when session was created | Does not imply OAuth client authentication | Web server looks up session and checks permissions; protect cookies/CSRF |

The outcomes in this table are **common patterns**, not absolute laws: identity providers, security requirements, and deployment topologies may vary. What matters is explicitly stating who authenticates whom, using what evidence, and with what permissions.

## 10. Self-Check Scenarios

**Scenario A.** A mobile app hardcodes `client_id=shop-mobile` and `client_secret=top-secret`. The developer claims only users of the genuine app can call the token endpoint because of the client secret.

**Analysis:** False. Secrets distributed with an application can be extracted. Register it as a public client, use Authorization Code + PKCE, and apply appropriate safeguards; attestation techniques, if used, provide only supplementary signals per design.

**Scenario B.** `inventory-service` uses `private_key_jwt` to obtain an access token via client credentials. The API sees `sub=inventory-service` and returns `user-42`'s order details without checking application permissions.

**Analysis:** This is client authentication/app-only authorization, with no user authentication for `user-42`. The API must validate scopes, audience, and service permissions on the resource; never assume an application may act on behalf of a user.

**Scenario C.** An OIDC client receives an ID token with `sub=user-42`, `aud=orders-web`. Another API, `payments-api`, accepts that ID token because the signature is valid and the user has not expired.

**Analysis:** Wrong audience and wrong token type for an API target. `payments-api` must require an access token intended for itself and verify permissions, rather than using an OIDC client's ID token for API authorization.

**Scenario D.** A backend authenticates as a client via mTLS when exchanging an authorization code, yet an attacker hijacked the user's login session at the OP.

**Analysis:** mTLS proves the client holds a key/certificate; it **does not guarantee the prior user authentication was not hijacked**. Protect user sessions, evaluate login assurance/MFA, enforce `nonce`/`state`/PKCE per flow, and monitor anomalous events.

**Scenario E.** An SPA uses PKCE and assumes it can skip ID token validation because "the AS already checked `code_verifier`."

**Analysis:** PKCE protects the code exchange; it does not replace ID token validation or checking issuer, audience, expiration, and `nonce` when applicable. Each step addresses different threats.

## 11. OAuth 2.0/OIDC Design Checklist

1. **Name the exact principal:** does this request represent a user, an app/service, or both at different stages?
2. **Register the right client type:** confidential or public; are secrets/keys genuinely protected on a backend?
3. **Choose the right flow:** OIDC Authorization Code + PKCE for user login; app-only jobs may use Client Credentials per policy.
4. **Choose client authentication method:** secret, `private_key_jwt`, mTLS, or none for public clients; check token endpoint configuration.
5. **Protect user authentication:** select MFA/passkeys where appropriate, manage sessions, and evaluate `auth_time` and `acr`/`amr` when policy requires.
6. **Keep credentials distinct:** ID tokens for OIDC clients, access tokens for APIs, refresh tokens for the AS; never reuse across purposes.
7. **Validate access tokens at the API:** trusted issuer, signature/introspection, audience, lifetime, scopes, principal type, tenant, and resource permissions.
8. **Prevent leakage and replay:** HTTPS, no secrets embedded in public clients, no token logging, short lifetimes, rotation/revocation, and sender constraints when needed.
9. **Test negative cases:** fake client with real `client_id`; invalid PKCE; unauthenticated user; app-only token impersonating user; ID token sent to API; wrong `aud`/`scope`; replayed assertion.

**Conclusion:** **Client authentication** authenticates an application to the authorization server; **user authentication** authenticates a human to the identity system; **authorization** governs permissions on resources. OAuth 2.0/OIDC may combine all three, yet each step requires its own evidence and verification rules. Accurately identifying the **principal, verifier, token type, and trust boundary** prevents confusing application privileges, user login sessions, and API access permissions.

# Trust Boundaries Between Browsers, Applications, and Services

A system using JSON Web Tokens (JWT) typically involves multiple components: the user's browser, a frontend application, an application server, an identity provider, an API gateway, and backend services. These components do not share the same level of trust and should not share the same security assumptions. A **trust boundary** is where data, identity, permissions, or commands cross from one control domain into another; at that boundary, the system must re-verify necessary conditions before trusting and using the data.

This lesson belongs to the **Trust Fundamentals** chapter of the **Security – JSON Web Token (JWT)** module. The content applies to web applications, mobile applications, APIs, and distributed systems in general, independent of programming language or framework.

## 1. What Is a Trust Boundary?

A trust boundary appears whenever a component receives input from another component that it does not directly control. Inputs can include:

- Declared identities, credentials, or tokens.
- User data, URL parameters, HTTP headers, and request bodies.
- Permissions, roles, tenants, session states, or decisions from another system.
- Inter-service messages, webhooks, queue events, or results from external providers.

**Trust is not synonymous with an encrypted connection or residing inside an internal network.** HTTPS/TLS protects data in transit and authenticates endpoints according to certificate configuration; it does not by itself prove that a user is allowed to view an invoice, that one service is permitted to call another service, or that input data is valid from a business perspective.

### 1.1. Three Questions to Ask at Every Boundary

| Question | Example When Receiving a JWT |
| --- | --- |
| **Who sent or issued it?** | Did the token come from a trusted issuer, and does the verification key genuinely belong to that issuer? |
| **Is the data valid in this context?** | Which API is the token for, what token type is it, is it unexpired, and do the claims satisfy the contract? |
| **What is the sender allowed to do?** | Does the principal have the appropriate scope and permission to access the specific resource? |

These three questions must be resolved separately. A valid JWT signature provides cryptographic evidence only within the scope of the signed data and trusted key; it does not automatically grant access across all components.

## 2. Viewing the System by Trust Domains

A typical web architecture can be simplified as follows:

~~~mermaid
flowchart LR
    U["User and device"] --> B["Browser / frontend"]
    B <-->|"Login, redirect"| I["Identity Provider"]
    B -->|"HTTPS, session or access token"| A["Application / BFF"]
    A -->|"Token for API"| G["API Gateway"]
    G --> S1["Invoice service"]
    G --> S2["Payment service"]
    S1 <-->|"Service identity / separate token"| S2
~~~

The domains in the diagram serve different purposes and carry different risks:

| Component | Role | Trust Assumptions to Avoid |
| --- | --- | --- |
| Device and browser | Render UI, accept interactions, hold partial session state | Cannot assume the device is clean, JavaScript is untampered, or client-side data is accurate |
| Frontend running in browser | Send requests to application/API | Frontend code, configuration variables, and any secrets embedded in the bundle can be viewed by the user |
| Identity Provider (IdP) / Authorization Server | Authenticate users, issue tokens per protocol and policy | Trust only configured issuers, endpoints, keys, and issuance flows |
| Backend / Backend-for-Frontend (BFF) | Manage sessions, process business logic, call downstream APIs | Must validate inputs from the browser and use credentials/tokens only for their intended purpose |
| API Gateway | Common entry point, routing, rate limiting, and optional token inspection | A request passing through the gateway does not mean every downstream service may trust payloads or skip permission checks |
| Resource Server / service | Serve resources or execute actions | Must verify tokens and permissions specific to its own resources/actions |
| Third-party services | Provide APIs, webhooks, or integrations | Do not share internal tokens or trust data merely because connecting to a partner succeeded |

A small system might combine multiple roles into a single process. Even when physically co-located, security roles must still be distinguished: the browser is a client, the backend may be a confidential client, and the API is a resource server. A single component can assume multiple roles, yet must know which token is used for which role.

## 3. The Browser Is a Domain That Cannot Keep Long-Term Secrets

Browsers run on devices controlled by users. Users can inspect JavaScript code, modify requests, alter submitted data, install extensions, use developer tools, or run malware on the device. HTTPS protects the connection, yet does not turn the browser into an unconditionally trusted execution environment.

### 3.1. The Frontend Is Not a Place for Client Secrets

A Single Page Application (SPA) downloading JavaScript and running directly in the browser is a **public client** in the OAuth model: it cannot keep a shared secret the way a server can. Any value embedded into the bundle, including environment variables substituted at build time, can be read by the user.

Do not place the following data in frontend code expecting it to remain secret:

- OAuth `client_secret` or JWT signing keys.
- HMAC keys shared with the backend.
- Credentials for accessing databases, internal services, or cloud resources.
- Long-lived refresh tokens or broad-privilege credentials if the architecture can avoid delivering them to the browser.

A public client can still have a `client_id`; this value identifies the application, not a password. For OAuth/OIDC login flows in public clients, use **Authorization Code Flow with PKCE**. PKCE binds the authorization code exchange to a client-generated verifier; it does not turn the browser into a confidential client and does not protect tokens from all forms of XSS.

### 3.2. Login Flow of a Browser Application

Overview of the flow:

1. The frontend constructs a login request and redirects the user to a trusted authorization server.
2. The request carries `state` to bind the response to the login-initiation session; if using OpenID Connect, `nonce` helps bind the ID token to the authentication request.
3. The public client generates a PKCE `code_verifier` and sends the `code_challenge` in the authorization request.
4. After the user authenticates and grants consent, the authorization server returns an authorization code to the registered redirect URI.
5. The client sends the code along with `code_verifier` to exchange for tokens; the authorization server validates PKCE.
6. The application uses the access token with the proper audience to call the resource server. The ID token, if present, serves the client to confirm the authentication event per OpenID Connect.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / public client
    participant I as Authorization Server
    participant R as Resource Server
    U->>B: Initiate login
    B->>B: Generate state, PKCE verifier and challenge
    B->>I: Authorization request + challenge
    I->>U: Authenticate and request consent
    U->>I: Complete authentication / consent
    I->>B: Redirect to URI with authorization code + state
    B->>B: Verify state
    B->>I: Exchange code + PKCE verifier
    I->>B: Access token (and ID token if OIDC)
    B->>R: Request with access token
    R->>R: Verify token and permissions
    R->>B: API response
~~~

`state`, PKCE, and `nonce` serve distinct purposes:

| Value | Purpose |
| --- | --- |
| `state` | Binds the callback to the initial login request, helping prevent request forgery and session mix-ups |
| PKCE `code_verifier` / `code_challenge` | Prevents an interceptor of the authorization code from exchanging it without the verifier |
| OIDC `nonce` | Binds the ID token to the authentication request and helps detect replayed tokens in that context |

Redirect URIs must be registered and strictly matched. Do not forward authorization codes or tokens to arbitrary URLs taken from user-controlled parameters.

### 3.3. Tokens in the Browser: Storage Locations and Risks

A bearer access token is a credential: whoever possesses a valid token can use it within its granted permissions, unless additional sender-constraining mechanisms are present. Consequently, where tokens are stored directly affects the impact of XSS, malware, and device compromise.

| Storage Method | Advantages | Risks / Limitations |
| --- | --- | --- |
| In-memory application variable | Does not persist across page reloads or tab closures like persistent storage | Running JavaScript, including XSS payloads, can still read or use the token |
| `localStorage` | Easy to use and persists across page reloads | Same-origin JavaScript can read it; tokens can persist long-term and be exfiltrated if XSS occurs |
| `sessionStorage` | Generally scoped to the tab and tab session | Same-origin JavaScript can still read it; does not prevent XSS |
| `HttpOnly` cookie | JavaScript cannot directly read the cookie value | Browser sends cookies automatically per cookie rules; requires CSRF defenses, domain/path scoping, and expiration design |
| BFF holding tokens server-side | Browser does not need to hold OAuth access/refresh tokens | BFF becomes a sensitive component; session, cookie, CSRF, and backend must be protected |

No storage mechanism turns the browser into a trusted environment. If using tokens in the browser, reduce permissions and lifetimes, avoid persistent storage when unnecessary, never write tokens into URLs/logs, and mitigate XSS via output encoding, safe DOM handling, appropriate Content Security Policy, and dependency management.

### 3.4. BFF: Keeping Tokens on the Server Side

With the **Backend-for-Frontend (BFF)** pattern, the browser interacts with the backend via a session cookie; the BFF holds access tokens and refresh tokens server-side and calls APIs on behalf of the browser.

~~~mermaid
flowchart LR
    B["Browser"] -->|"Session cookie"| F["BFF"]
    F -->|"Access token"| R["Resource Server"]
    R --> F
    F -->|"Processed data"| B
    I["Authorization Server"] <-->|"Code / token"| F
~~~

Session cookies should be properly configured, typically including:

- `Secure`: transmitted only over secure connections.
- `HttpOnly`: JavaScript cannot read the cookie directly.
- `SameSite`: restricts sending cookies in certain cross-site contexts; choose `Lax`, `Strict`, or `None` based on business flows.
- `Path`, `Domain`, lifetime, and cookie name scoped strictly to what is needed; avoid unnecessarily broad sharing scopes.

Cookies are attached automatically by browsers according to cookie-sending rules, so the BFF must address **CSRF** for state-changing operations: anti-CSRF tokens or equivalent mechanisms, checking `Origin`/`Referer` where appropriate, and SameSite configuration. `HttpOnly` reduces the ability to steal cookies via JavaScript, yet **does not prevent XSS from executing actions on behalf of the user** while a page is compromised.

After login or privilege changes, manage the session lifecycle securely, rotate session identifiers appropriately, and expire/revoke sessions upon logout or incident. The BFF must also enforce server-side authorization; never treat the browser's ability to call a BFF endpoint as proof that the user is allowed to operate on any data.

### 3.5. Mobile Applications Are Also Typically Public Clients

Applications installed on phones may be distributed through app stores, yet users still control the device and can analyze installation packages. Therefore, do not embed `client_secret` or token-issuing keys in mobile apps expecting them to stay secret. For OAuth, native apps typically use Authorization Code Flow with PKCE via the **system browser or an external user-agent**, rather than building an embedded login view to collect passwords.

After authentication, the redirect back to the app must be bound to the registered app, for instance via claimed HTTPS links or strictly configured custom URI schemes. Local tokens and keys should use OS-provided protected storage where appropriate; do not write refresh tokens into configuration files or plaintext storage. Rooted/jailbroken devices or malware can still undermine these protections, requiring scoped permissions, limited token lifetimes, and revocation mechanisms.

## 4. Application Servers Form a Separate Trust Domain

Applications running on a backend can protect secret credentials better than browsers, but only when credentials are properly managed. A server may act as:

- **Confidential OAuth client:** holds credentials and exchanges authorization codes or requests tokens via permitted flows.
- **BFF:** maintains browser sessions and calls APIs on behalf of users.
- **Resource server:** receives access tokens, verifies them, and protects resources.
- **Workload/service client:** calls other services using its own workload identity or delegated permissions.

A single process may hold multiple roles, yet should not reuse one broad-privilege credential or token across all roles.

### 4.1. Distinguishing User Identity and Application Identity

When a backend calls a payment service, the target service needs to know whom the request represents:

- **Application calling as itself:** the backend uses its own workload/client identity. OAuth Client Credentials is an example authorization flow for an application, with no end user as the direct principal.
- **Application calling on behalf of a user:** the backend uses a system-supported delegation mechanism to propagate user permissions within an appropriate scope. The token may contain the user subject alongside client/actor information depending on the token profile.

Do not infer user identity from a header like `X-User-Id` sent by the browser. If a gateway or proxy is permitted to set identity headers, clear network boundaries and authentication must exist: strip client-supplied headers, accept only values generated by the trusted component, and protect transit between components.

### 4.2. Who Is the Access Token Intended For?

An access token must be issued for the intended resource server. The `aud` claim identifies the audience, while `iss` identifies the issuer. Each API must verify that the token is intended for itself according to the configured contract and policy.

Example:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://billing-api.example.org",
  "scope": "invoice:read",
  "exp": 2000000000
}
~~~

This sample token only illustrates claims, not a real signed token. If the billing API receives a token whose audience is the payment API, it must reject it even if the signature is valid. If a token carries multiple audiences per contract, each resource server must verify that it itself is in the permitted audience set and that the token was genuinely issued for the corresponding purpose.

**Do not use an ID token instead of an access token.** An OpenID Connect ID token is issued to the client to provide information about the authentication event; its audience is typically the client. Access tokens are for resource servers to access APIs. Seeing `sub` or a valid signature does not make the two token types equivalent.

### 4.3. Token Verification at Every Service

A resource server should verify at a minimum the following items according to the token profile it accepts:

1. Signature/MAC verified using a key belonging to a configured trusted issuer and an allowlisted algorithm.
2. `iss` matches an accepted issuer.
3. `aud` includes the current resource server and matches the intended purpose.
4. `exp`, `nbf`, and other time limits checked per policy.
5. Token type and claims structure match the contract; do not accept an ID token as an access token.
6. Scope/permission satisfies the requested action.
7. Object-level permissions, tenant, state, and context checked at the execution point.

A validly signed JWT does not necessarily reflect current permissions: a role may have been revoked, an account locked, or a tenant changed. For sensitive decisions, look up current state/policy or use appropriate TTLs and revocation mechanisms.

## 5. Boundary Between API Gateway and Downstream Services

An API gateway often handles routing, initial authentication, rate limiting, observability, and shared policies. It reduces direct exposure of services, yet must not become an excuse for downstream services to blindly trust internal requests.

### 5.1. Why Should Verification Not Happen Only at the Gateway?

- A service may be reachable via another internal path, background job, message consumer, or administrative endpoint.
- Network misconfigurations can unexpectedly expose a service externally.
- A token may be sent to the wrong audience or contain scopes inappropriate for the target service.
- A gateway might forward client-spoofed headers if it fails to strip and regenerate trusted headers.
- Permissions on a specific resource can often be accurately decided only by the service that owns the data.

Therefore, the gateway can perform early verification to block invalid requests, while the resource server must still verify identity/tokens and enforce policies under its own responsibility. Workload authentication between services, mTLS, network policies, and tokens with dedicated audience/scope can be used to limit lateral movement if one service is compromised.

### 5.2. Do Not Use One Broad-Privilege Token for Every Service

Suppose a backend holds an access token with `aud=all-internal-services` granting permissions to read invoices, edit customer records, and create payments. If the token leaks at one service, the impact can spread to every API that accepts it.

A safer design is to:

- Issue tokens with an audience dedicated to the service being called.
- Grant only the minimal scope/permission required for the task.
- Limit token lifetimes and workload privileges.
- Separate credentials across environments and across workloads.
- Avoid writing tokens to logs, traces, URLs, or unnecessary messages.

### 5.3. Token Forwarding and Delegation Across Multiple Services

An API that receives a user's access token and forwards the exact same token to multiple downstream services may inadvertently expand the token's usage scope. Downstream services might not be the intended audience, or might exercise broader privileges than the current task warrants.

When service A needs to call service B:

1. Determine whether the request is A's own action or a delegated action on behalf of the user.
2. Use A's credentials when the workload calls as itself.
3. For delegation, use a mechanism supported by the authorization server, such as OAuth Token Exchange when the system implements an appropriate profile, to obtain a token intended for B and scoped to the task.
4. B verifies issuer, audience, expiration, token type, client/actor, and required permissions.

Do not turn self-asserted headers or claims from an upstream service into independent proof. If service A is allowed to assert that the user is Alice, service B must know why A is authorized to make that assertion and how the channel between the two services is protected.

## 6. Protocols and Mechanisms Supporting Trust Boundaries

| Mechanism | Boundary Supported | Role and Limitations |
| --- | --- | --- |
| TLS | Browser–server, server–server | Protects the transport channel and authenticates endpoints via certificates; does not replace user authentication or authorization |
| OAuth 2.0 Authorization Code + PKCE | Public client–authorization server | Protects authorization code exchange; does not enable a public client to hold a client secret |
| OpenID Connect | Client–identity provider | Standardizes user authentication information; ID token is for the client, not an API access token |
| JWT/JWS | Issuer–resource server | Carries claims and provides key-based integrity/origin checks; does not conceal payload |
| JWE | Issuer–authorized decrypting recipient | Protects content confidentiality; requires separate origin verification when issuer identification is required |
| OAuth Client Credentials | Workload/client–authorization server | Authorizes an application calling an API as itself; does not represent an end user |
| mTLS | Workload–workload or client–server | Mutual certificate authentication and channel protection; certificate lifecycle management remains mandatory |
| DPoP / sender-constrained tokens | Client–resource server | Reduces usability of stolen tokens elsewhere; does not protect against malware able to use keys on the client itself |
| OAuth Token Exchange | Service–authorization server–target service | Supports exchanging/delegating tokens for a new audience and scope per policy; does not automatically make all delegation safe |

These mechanisms can be combined. For example, services use mTLS for workload authentication at the transport layer and JWT access tokens to describe permissions at the application layer. These two layers answer different questions.

## 7. Browser Concepts Commonly Confused With API Security

### 7.1. CORS Is Neither Authentication Nor Authorization

**Cross-Origin Resource Sharing (CORS)** is a browser mechanism deciding whether JavaScript from one origin is allowed to read a cross-origin response, based on server response headers and browser rules.

CORS does not prove who the caller is, does not verify JWTs, and does not replace permission checks at the API. Non-browser clients such as scripts, mobile apps, or CLI tools are not bound by the browser's CORS policy.

When using cross-origin credentials/cookies, origin and credential configurations must be strict; do not arbitrarily reflect any sent origin. Overly permissive CORS can leak responses to unwanted websites, yet properly configured CORS still does not replace authentication and authorization.

### 7.2. CSRF and XSS Are Two Different Risks

| Risk | Attack Vector | Core Mitigations |
| --- | --- | --- |
| **CSRF** | Another website causes the browser to automatically send requests carrying session cookies to the application | Appropriate SameSite, anti-CSRF tokens, Origin/Referer validation, sensitive-action confirmation |
| **XSS** | Malicious script runs within a legitimate origin and interacts with the user's page/session | Output encoding, safe DOM/APIs, CSP, dependency control, minimizing JavaScript privileges |

`HttpOnly` prevents JavaScript from reading cookies directly, yet does not stop XSS code from sending requests from the compromised page. Conversely, access tokens explicitly attached to headers by JavaScript are generally less susceptible to automatic-cookie-based CSRF, yet if the token can be read by XSS, an attacker can steal and use it.

## 8. Broken Trust Boundary Scenarios

### Scenario A — Trusting Authorization Data From the Frontend

The frontend sends `{ "userId": "alice", "role": "admin" }` with a profile update request. If the backend trusts these fields directly, a user can modify the request to claim an admin role. The backend must derive identity from the verified authentication context and obtain permissions from trusted sources/policies; client-submitted data is request data, not proof of privilege.

### Scenario B — Putting a Client Secret in JavaScript

An SPA sends `client_secret` when exchanging an authorization code assuming the source code was minified. Users can download the bundle and read the secret. This is placing a secret across the server–browser boundary. Use a public client with PKCE or move credential storage and code exchange to a BFF/confidential client.

### Scenario C — API Trusts a Token Simply Because the Gateway Verified It

The gateway verifies the signature, yet forwards a token whose audience is for another API to the invoice service. The invoice service skips checking `aud` and processes the request. This is a token substitution / confused deputy bug. Each resource server must verify audience and permissions under its own policy.

### Scenario D — Using an ID Token to Call an API

The frontend receives a validly signed ID token from the IdP and sends it to the payment API. The payment API accepts it upon seeing `sub`. However, the ID token was issued to the client, not necessarily intended for the payment API. The API must require an access token with the proper audience and supported token profile.

### Scenario E — Service Trusts an Identity Header From an Internal Request

A service receives `X-User-Id: admin` and assumes it was added by the gateway. If the gateway does not strip client-supplied headers, an attacker can choose their own identity. A clear boundary must be established: the gateway strips untrusted headers, regenerates values from the verified identity, protects the channel to the backend, and restricts the backend to accept requests only from permitted gateways/workloads.

### Scenario F — Forwarding a User Token to Every Service

A backend receives an access token intended for API A, then forwards the exact token to services B and C. Those services all accept a broad audience and large scope. If one service is compromised, the token can be used in many places. Use dedicated token audiences, minimal scopes, and delegation/token exchange when representing the user to downstream services.

### Scenario G — Trusting the Internal Network

Service B skips authentication because it only receives requests from an internal subnet. A compromised workload or network misconfiguration allows direct calls to B. Network boundaries are a useful control layer, yet do not replace workload identity, token verification, and authorization.

### Scenario H — Token Retains a Valid Signature After User Lockout

A user's account is locked, yet an already-issued JWT has not expired. The signature remains valid because the token content has not changed. The resource server needs policies covering TTL, account status, revocation, introspection, or denylists for rapid invalidation needs.

## 9. Process for Designing and Reviewing Trust Boundaries

For each data flow, identify the sender, recipient, data in transit, asserted identity, and final action. Then answer these questions:

1. **Origin:** which issuer or workload is permitted to send? Which key, certificate, or credential proves that identity?
2. **Recipient:** does the token have the correct `aud` and token type for the processing component?
3. **Integrity:** does the signature/MAC or message protection mechanism cover the data that needs to be trusted?
4. **Confidentiality:** what data is allowed to appear in browsers, logs, URLs, traces, and message queues? Is JWE or storage encryption needed?
5. **Permissions:** do scope, tenant, ownership, and current state permit this action?
6. **Delegation:** does the request represent an application or a user? Is authority being forwarded beyond its original purpose?
7. **Abuse resistance:** can the token be stolen, replayed, or used at another service? How are TTL, sender constraints, and revocation designed?
8. **Client protection:** does the browser hold unnecessary secrets? Do cookies have CSRF protection? Does the app mitigate XSS and token exposure?
9. **Internal controls:** do services verify independently? Does the gateway strip spoofed headers? Are network policies and workload identities appropriate?
10. **Observability:** do logs record rejection reasons without logging tokens, secrets, or sensitive data?

### Per-Boundary Checklist

| Flow | Evidence to Verify | Decision to Enforce |
| --- | --- | --- |
| Browser → BFF | Valid session cookie, CSRF/origin per policy, input data | Is the user permitted to perform the action via the BFF? |
| Browser → API | Access token with right issuer, audience, expiration, token type, and permissions | Does this API accept the token and allow the action? |
| BFF → API | BFF identity, access token intended for the API, delegation if acting for a user | Is the BFF permitted to call this API with these privileges? |
| Gateway → Service | Gateway/workload identity, right-audience token, sanitized headers | Does the service accept the request and authorize access to the resource? |
| Service A → Service B | A's identity, token/delegation intended for B, minimal scope | Should B execute the exact task A is permitted to request? |
| Service → partner | Integration credentials/keys, audience, and webhook/API contract | Does the partner have the right identity and receive only permitted data? |

## 10. Self-Check

| Question | Answer |
| --- | --- |
| Can an OAuth client secret be kept safe in frontend JavaScript by minifying it? | **No.** Code and config sent to the browser can be inspected; the frontend is a public client. |
| Does PKCE replace access token verification at the API? | **No.** PKCE protects authorization code exchange; the API must still verify the access token. |
| Does CORS prevent a non-browser script or user from sending requests directly to an API? | **No.** CORS is a browser mechanism controlling cross-origin response reading. |
| Is a JWT with an audience for service A implicitly valid at service B? | **No.** B must verify its own audience and token profile. |
| If an API gateway already verified a token, can downstream services skip all checks? | **No.** Services must protect their resources and enforce permissions within their scope. |
| Does an HttpOnly cookie prevent CSRF? | **No.** HttpOnly prevents JavaScript from reading the cookie; CSRF requires separate mitigations. |
| Does mTLS by itself decide which invoices a user can read? | **No.** mTLS authenticates workloads/endpoints; resource permissions still must be evaluated. |
| Can a stolen but unexpired access token be reused? | **Yes**, if it is a bearer token without appropriate binding/revocation mechanisms. |
| Should service A forward a user's raw token to every service? | **Not by default.** Audience and permissions must be checked, using delegation/token exchange when appropriate. |

## 11. Principles to Remember

- The browser is a user-controlled domain; do not embed secrets and do not trust self-asserted authorization data from the frontend.
- Use Authorization Code Flow with PKCE for public clients; use a BFF when keeping access/refresh tokens server-side and managing sessions via secure cookies.
- ID tokens serve clients to confirm login; access tokens are for resource servers. Always validate issuer, audience, expiration, token type, and permissions.
- Every API/service must enforce policies at its own resource boundary. Gateways and internal networks are supplementary control layers.
- Distinguish user identity from workload identity; distinguish an application calling as itself from an application calling on behalf of a user.
- Use narrow audiences and scopes, short-lived tokens, per-workload credentials/keys, and explicit delegation mechanisms.
- CORS, TLS, JWT signatures, mTLS, CSRF protection, and authorization solve different problems; no single mechanism replaces all the others.

### Standards and References

- [RFC 6749 – The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 – Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8252 – OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8705 – OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8693 – OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 9068 – JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 – OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)

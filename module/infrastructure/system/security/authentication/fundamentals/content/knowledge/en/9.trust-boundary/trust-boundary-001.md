# Users and Clients in a Trust Boundary

> **Chapter:** Trust boundary  
> **Scope:** The **SECURITY_AUTHENTICATION_FUNDAMENTALS** module explores identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson clarifies the difference between a **user** and a **client**, thereby determining who is making the request, who is sending the request, who is being authenticated, and which component must enforce authorization.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between a user, client application, user agent, device, service account, and principal in a request.
2. Explain why a client ID or client authentication does not prove who the end user is.
3. Model the trust boundary between browser/mobile app, backend, API gateway, identity provider, and resource server.
4. Identify client-controlled data, including URLs, bodies, headers, cookies, local storage, and user identifier values.
5. Choose appropriate identity and token propagation approaches for public clients, confidential clients, BFFs, and service-to-service communication.
6. Design authentication, authorization, CSRF, CORS, session, and token checks aligned with each component's responsibilities.
7. Test scenarios involving spoofing of user ID, client ID, tenant, role, headers, and direct API access.

## 2. User and Client Answer Two Different Questions

A **user** is a human or subject using the system. A user can own an account, log in with a password/passkey/MFA, be assigned a principal, and be authorized based on roles, relationships, tenant, or policies.

A **client** is software that sends requests to a service on behalf of a user or another system. A client can be a web application running in a browser, a mobile app, a desktop app, a backend server, an integration script, or an automated service.

In a single request, two questions must be kept separate:

- **User:** Who is the person or subject on whose behalf the operation is being performed?
- **Client:** Which software component is sending the request, and via what mechanism?

For example, An uses a browser to open a banking application. The browser is the user agent/client at the UI layer; the banking app has its own backend; the payment API receives requests from the backend. User An, the web application, the backend, and the payment service are distinct entities and may each have their own identity and permissions.

| Component | Example | Security Meaning |
|---|---|---|
| **User** | An, account A-104 | Business subject that must be authenticated and authorized |
| **User account** | Record A-104 | Account profile and state managed by the system |
| **Client application** | Mobile app com.example.bank | Software sending requests; may have its own client ID |
| **User agent** | Chrome, Safari, embedded WebView app | Execution environment that sends the user's requests |
| **Device** | An's phone | Device with its own state, keys, certificates, and trust level |
| **Backend service** | bank-web-backend | Server component that can authenticate clients/services and act on behalf of users |
| **Resource server** | Account/payment API | Validates tokens and enforces permissions on the resources it manages |
| **Principal** | Principal representing An or a service | Identity used by the security framework within the request context |

**One person can use multiple clients; one client can serve multiple people; one request can traverse multiple services.** Therefore, a single value such as `clientId`, `userId`, or an IP address should not be used to represent all of these entities.

## 3. Trust Boundary Map

A trust boundary appears where data or authority crosses from one domain of control to another. For a typical web application:

~~~mermaid
flowchart LR
    U["User"] -->|"Interacts"| B["Browser / Mobile<br/>Not fully trusted client"]
    B -->|"HTTPS: request, cookie, token"| E["Ingress / API Gateway<br/>Network perimeter"]
    E -->|"Forward request + normalized context"| S["Backend / BFF<br/>Server domain"]
    S -->|"Token or service identity"| R["Resource API"]
    S <-->|"OIDC / OAuth"| I["Identity Provider"]
    R --> D[("Database / Resource")]
    S --> P["Authorization Policy"]
    P --> R
~~~

This conceptual diagram highlights several boundaries to watch carefully:

1. **User → client:** Users enter data, select a tenant, click buttons, and may act unintentionally. The client can be modified or compromised.
2. **Client → ingress:** Requests arrive from an untrusted network; ingress must handle TLS, size limits, rate limiting, and normalization of proxy headers.
3. **Ingress → backend:** The backend only trusts metadata set by ingress according to an authenticated configuration; it must not trust same-named headers sent directly by the client.
4. **Backend → IdP:** Identity federation flows must use the correct issuer, redirect URI, state, nonce, PKCE, and client authentication when required.
5. **Backend → resource API:** Service identity, user identity, and delegated permissions must be distinguished.
6. **Backend/API → database:** Queries must enforce tenant, ownership, and data policies; do not assume the client has already filtered properly.

This does not mean every browser or mobile app must be treated as malicious. What “not fully trusted” means is that the server **cannot rely on the client to self-assert critical security properties**. The client supports user experience, while security decisions must be enforced by a component with proper control and authoritative data sources.

## 4. Client ID Is Not User ID

In OAuth 2.0/OIDC, an application is typically registered with a **client identifier (`client_id`)**. This value helps the authorization server identify the application participating in the protocol. It is usually not a secret.

A user may log in to `web-portal`, `ios-app`, or `partner-console`. Many users share the same client ID. A client ID therefore cannot answer “which person is using the application?”.

Conversely, `sub` or a user ID can identify a subject within a specific identity domain, but if a client self-submits a user ID value, the server has no proof that the request actually belongs to that person.

| Value | What does it identify? | Does it authenticate the user on its own? |
|---|---|---|
| `client_id` | Registered client application | **No** |
| `client_secret` | Confidential client secret, if used properly | **No**; proves the client holds the secret, not the user |
| `sub` in a verified token | Subject according to the issuer and token context | May identify a user or another subject per profile; requires understanding the issuer and token type |
| `userId` in URL/body | Value the client asks the server to process | **No**; must be checked against the principal and policy |
| Session cookie | Reference/bearer proof binding a request to a session | Only when the server verifies the session and state; if stolen, it can be abused |
| Access token | Token granting access to a resource server in context | Does not implicitly mean “user is logged in”; must check token type, audience, subject/client, and permissions |

### Client Authentication Differs from User Authentication

**Client authentication** proves that a client application is authorized to participate in a flow or call an endpoint as configured. **User authentication** proves that a user subject has satisfied an authentication method. Both may happen in the same flow, but they do not substitute for one another.

For example, a backend server has a valid `client_id` and `client_secret` to exchange an authorization code at the token endpoint. This authenticates the backend as a configured confidential client; it does not mean everyone calling the backend is an administrator. The backend must still authenticate the user and restrict the user's permissions.

## 5. Public Clients and Confidential Clients

OAuth 2.0 distinguishes clients based on their ability to keep client credentials confidential:

| Client Type | Examples | Can it keep a client secret safe long-term? | Implementation Guidance |
|---|---|---|---|
| **Public client** | SPA running in a browser, mobile/desktop app distributed to user devices | Typically **no**; secrets can be extracted from the code or device | Authorization Code Flow + PKCE; do not embed shared secrets in the application |
| **Confidential client** | Backend server, application running on managed infrastructure | Can keep secrets in a controlled server environment | Appropriate client authentication, protect secrets/keys, limit privileges, and rotate |

A mobile app can use private keys in secure hardware or attestation mechanisms for certain purposes, but that does not turn any secret string embedded in a binary into a safe shared client secret. Design must consider extraction risk, cloning, device control, and protocol profiles.

**Do not place client secrets in frontend JavaScript, source maps, downloaded configuration files, APK/IPA binaries, or environment variables bundled into the client.** Users can inspect client contents or extract values. If an SPA needs to call an API, use an appropriate public client model and tokens with limited scope/audience.

## 6. OAuth/OIDC: How Does a Client Represent a User?

In the Authorization Code Flow, a client can initiate a transaction for a user to log in at an IdP. After the user authenticates and grants consent according to the flow, the client receives an authorization code and exchanges it for tokens. Common protections include:

- **Authorization Code Flow:** uses a code instead of passing tokens directly through browser URLs.
- **PKCE:** generates a code verifier/challenge to bind code exchange to the client that initiated the flow.
- **state:** binds the callback to the client-created transaction, helping prevent CSRF/login response injection per profile.
- **nonce:** in OIDC, binds the ID token to the corresponding authentication request.
- **Exact Redirect URI:** returns results only to registered addresses, preventing external parameters from arbitrarily choosing the callback destination.
- **Client authentication:** applies to confidential clients at the corresponding endpoint; public clients do not rely on embedded secrets to prove identity.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Client as Browser / App Client
    participant IdP as Authorization Server / IdP
    participant API as Resource API

    User->>Client: Select login
    Client->>Client: Generate state, nonce, PKCE verifier
    Client-->>User: Redirect to IdP with challenge
    User->>IdP: Authenticate user via passkey/MFA/credential
    IdP-->>Client: Callback with authorization code + state
    Client->>Client: Match state and transaction
    Client->>IdP: Exchange code + PKCE verifier
    IdP-->>Client: Protocol tokens
    Client->>Client: Verify ID token if OIDC client
    Client->>API: Send access token to API
    API->>API: Verify token, audience, expiry, and policy
    API-->>Client: Return only authorized data
~~~

In a backend model, some steps occur between the server and the IdP instead of directly in the browser. This reduces exposure of tokens in JavaScript, but it does not eliminate the requirement to validate the user, client, token, and permissions.

### Do Not Confuse ID Tokens and Access Tokens

- **ID token** is an OIDC statement about the authentication event and subject intended for the client/RP.
- **Access token** is intended for the resource server/API; the API must verify the correct issuer, audience, expiration, permissions, and token type.
- **Refresh token** can issue new tokens according to policy, so it must be strictly protected and stored only where appropriate for the client type.

An API should not accept an ID token as an access token simply because both may be JWTs. Nor should an API trust `sub` or `role` inside a token before verifying its signature and required claims.

## 7. Browsers and Mobile Apps Are Constrained Client Environments

### 7.1. Browser

Browsers execute JavaScript and render the UI. Users can open Developer Tools, alter requests, modify local state, call APIs directly, or use external scripts. XSS can execute code within the application's origin and steal any data readable by JavaScript.

Therefore:

- Do not treat hidden inputs, React state, local storage, URL parameters, or disabled buttons as access controls.
- Do not place client secrets or long-lived authentication material in the bundle.
- Protect session cookies with `Secure`, `HttpOnly`, appropriate `SameSite`, and lifecycle management.
- Prevent XSS via context-aware output encoding, sanitization, CSP, and avoiding dangerous APIs; `HttpOnly` cookies reduce JavaScript cookie reading but do not stop XSS from making requests on the user's behalf.
- If cookies are automatically sent with requests, assess CSRF and apply appropriate CSRF tokens/defenses.
- Enforce authorization in the backend for every endpoint, object, and tenant.

### 7.2. Mobile / Desktop

Mobile/desktop apps are installed on devices controlled by users. Binaries can be analyzed, instrumented, modified, or run on emulators. Secure storage, OS keystores, hardware-backed keys, app attestation, and device posture can increase assurance, but:

- Do not embed a shared client secret across all installations.
- Do not treat `User-Agent` or an app-sent device ID as an authenticated identity.
- Protect refresh tokens with appropriate storage mechanisms; avoid writing tokens to logs, clipboards, crash reports, or insecure backups.
- Use the system browser for OAuth/OIDC flows when recommended by the profile, rather than building an in-app IdP password entry form.
- Have a strategy for revoking sessions/devices and handling lost or rooted/jailbroken phones.

## 8. BFF: Keeping Tokens Out of Frontend JavaScript

**Backend for Frontend (BFF)** is a backend dedicated to the web UI. The browser holds a BFF session cookie; the BFF performs the OIDC flow and stores tokens server-side, then calls APIs on behalf of the browser.

~~~mermaid
flowchart LR
    U["User"] --> B["Browser<br/>Does not hold long-lived access tokens"]
    B -->|"Session cookie"| F["BFF<br/>Server-side session + token store"]
    F <-->|"OIDC"| I["Identity Provider"]
    F -->|"Audience-scoped access token"| A["Resource API"]
    A --> D[("Resource data")]
~~~

Benefits:

- Access/refresh tokens do not need to reside in the JavaScript runtime or local storage.
- The BFF can enforce session policies, rotate tokens, and control requests to APIs.
- The backend can attach trusted user context derived from an authenticated session.

Remaining risks:

- A session cookie is a bearer credential; if stolen, an attacker can use the session.
- Cookies sent automatically with requests create CSRF risk; the BFF needs CSRF protections and appropriate `Origin`/`Referer` checks.
- XSS can still make the browser send requests to the BFF under the user's session, even though it cannot read `HttpOnly` cookies.
- The BFF must enforce authorization per action, not merely validate the cookie.
- If the BFF holds broad service privileges, confused deputy risks must be prevented: do not let the client arbitrarily request actions that the BFF executes using its broad privileges.

BFF is an architectural choice, not a silver bullet that automatically solves every browser risk.

## 9. Headers, IPs, and Client-Sent Data: What Is Trusted?

A client can send:

~~~http
GET /api/accounts/A-104?tenant=T1 HTTP/1.1
Host: api.example.test
X-User-Id: admin
X-Role: ADMIN
X-Tenant-Id: T1
X-Forwarded-For: 10.0.0.5
Authorization: Bearer <access-token>
~~~

In this example, `X-User-Id`, `X-Role`, `X-Tenant-Id`, and `X-Forwarded-For` can be forged by the client. They do not become truth just because their names sound internal. The API must:

1. Validate the access token/session according to trusted configuration.
2. Construct the principal from verified evidence, not from `X-User-Id`.
3. Look up tenant membership/roles from a trusted data source or from validly issued, non-expired, purpose-bound claims.
4. Check whether the user has permission on account `A-104` in tenant `T1`.
5. Only use forwarding headers when requests arrive from a trusted proxy that strips client-supplied headers and sets canonical values.

### Proxies and API Gateways

A gateway may validate tokens in front of the backend and forward normalized metadata. For the backend to trust this metadata, clear constraints are required:

- The backend accepts traffic only from the gateway over controlled networks/channels or service-to-service authentication.
- The gateway strips client-supplied identity headers and generates fresh headers after verification.
- There is no direct path to the backend bypassing the gateway, or the backend still verifies evidence itself.
- Conventions for issuer, subject, tenant, audience, and expiration are aligned.
- Services log both the original actor and intermediate service for traceability.

If the backend can also receive requests from the Internet or from an untrusted service, it must not assume headers typically set by the gateway are valid.

## 10. Authentication and Authorization in the Right Place

**Authentication** establishes a principal from verified credentials/sessions/tokens. **Authorization** decides whether that principal is allowed to perform an action on a resource in the current context.

Example:

- The browser sends `userId=A-104` to view an invoice. The server ignores the self-asserted identity and derives the principal from the session/token.
- The server maps the principal to account `A-104`.
- The API loads invoice `INV-42` and checks owner, tenant, `invoice:read` permission, and business state.
- If the user is validly logged in but the invoice belongs to another account, the API denies access.

| Layer | Responsibility | Should Not Rely On |
|---|---|---|
| Client/UI | Display, input collection, navigation | Hidden buttons, roles in state, user-chosen IDs |
| Authentication middleware | Verify session/token/certificate and establish principal | Arbitrary headers, `userId` in body |
| Authorization/service | Verify action, object, tenant, and policy | Client-filtered data or “being logged in is enough” |
| Data access | Query within authorized scope | Querying by ID without ownership/tenant constraints |
| Audit | Record actor, client/service, resource, action, and outcome | Email/display name as the sole identifier |

**Deny by default** and **least privilege** must be enforced on the server. If a user has read permission but not edit permission, a `PATCH` API call must still be rejected even if the UI hides the edit button.

## 11. CSRF, CORS, and XSS: Three Non-Interchangeable Concepts

These concepts are frequently confused when designing browser trust boundaries:

| Mechanism | Problem Solved | Does Not Solve |
|---|---|---|
| **CSRF protection** | Prevents other pages/sites from abusing the browser to send requests with automatically attached credentials (typically cookies) | Does not prevent same-origin XSS; does not replace authorization |
| **CORS** | Controls which browser JavaScript origins are allowed by policy to read cross-origin responses | Not user authentication; not a firewall/API authorization; requests may still reach the server in some cases |
| **XSS protection** | Prevents untrusted code from executing within the application's origin | Does not replace server-side permission checks; `HttpOnly` does not stop scripts from using the browser to send requests |

**CSRF:** If sessions are carried via cookies, browsers may automatically attach cookies to matching requests. CSRF tokens or equivalent defenses, `SameSite` configuration, `Origin`/`Referer` checks where appropriate, and protection of state-changing endpoints are required.

**CORS:** Only allow necessary origins, and never reflect arbitrary `Origin` headers with credentials. CORS does not stop an attacker from calling endpoints from their own server, `curl`, or another client; it is primarily a browser policy governing whether scripts can read responses.

**XSS:** Context-aware output encoding, sanitization, CSP, and avoiding DOM injection. If malicious script runs in the same origin, it can call APIs under the user's identity even if it cannot read `HttpOnly` cookies.

## 12. Service-to-Service and “On Behalf Of”

A backend can call another service in two distinct ways:

1. **Service identity:** The service calls using its own machine identity, such as `report-service`. Permissions reflect the service's role.
2. **Delegated user context:** The service calls on behalf of An, with delegated scope and restrictions based on An. The receiving API must distinguish which service is executing and which user is the represented subject.

Example:

~~~text
Actor / caller: report-service
Subject / user context: account A-104
Audience: document-api
Action: document:read
Resource: DOC-12
Delegation: report-service is permitted to read DOC-12 on behalf of A-104
~~~

If `report-service` has permission to read all documents, yet only needs to process An's documents, the API must bind delegated authority or use scoped tokens/delegation. Do not accept `X-User-Id: A-104` from the frontend and let the service use its broad privileges without verifying delegation.

### Confused Deputy

A **confused deputy** occurs when a high-privilege component is tricked into using its privileges for an unauthorized caller's request. For example, a BFF holds a service token with full report-export privileges; the browser submits a `reportId` from another tenant and the BFF exports the data simply because the service token is valid.

Mitigations:

- Authenticate user and client/service separately.
- Check user permissions for the resource and action.
- Restrict service tokens by audience, scope, and lifetime.
- Propagate verified delegation if downstream services need to know the original user.
- Log both the acting caller and the represented subject.

## 13. Java/Spring Example: Do Not Derive Principal from Client Input

The example below assumes the API is an OAuth2 Resource Server receiving JWT access tokens, configured with appropriate issuer/audience and validators.

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()))
        .build();
}
~~~

The controller extracts the principal from the verified security context:

~~~java
@RestController
class InvoiceController {
    private final InvoiceService invoices;

    InvoiceController(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @GetMapping("/api/invoices/{invoiceId}")
    InvoiceView read(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable UUID invoiceId,
            @RequestParam(required = false) String tenantId) {

        // Subject comes from the token verified by the resource-server.
        // tenantId from query is only a tenant selection request; membership must be verified.
        return invoices.read(
            jwt.getIssuer().toString(),
            jwt.getSubject(),
            tenantId,
            invoiceId
        );
    }
}
~~~

The service layer maps identity and enforces authorization:

~~~java
InvoiceView read(
        String verifiedIssuer,
        String verifiedSubject,
        String requestedTenant,
        UUID invoiceId) {

    Account account = accounts.findByExternalIdentity(
        verifiedIssuer, verifiedSubject
    ).orElseThrow(AccessDeniedException::new);

    Tenant tenant = tenants.requireMembership(
        account.id(), requestedTenant
    );

    Invoice invoice = invoices.findByIdAndTenant(
        invoiceId, tenant.id()
    ).orElseThrow(ResourceNotFoundException::new);

    if (!policy.canReadInvoice(account, tenant, invoice)) {
        throw new AccessDeniedException("Access denied");
    }
    return InvoiceView.from(invoice);
}
~~~

This is a skeletal example; repositories, policies, and types belong to the application. In practice, you must verify `aud` for the API, account status, tenant membership, object-level permissions, and required claims. Do not rely solely on `sub` if the system supports multiple issuers; use the verified `(issuer, subject)` pair for mapping.

### Browser Cookie Configuration

If the application uses session cookies, consider:

~~~text
Set-Cookie: __Host-session=<opaque-session-id>;
            Path=/; Secure; HttpOnly; SameSite=Lax
~~~

This illustrates cookie attributes, not a complete configuration for every architecture. The `__Host-` prefix imposes specific requirements on `Secure`, `Path`, and `Domain`; `SameSite` must be chosen based on login/redirect flows and application requirements. State-changing endpoints still require CSRF evaluation, and the server must rotate the session after login to prevent session fixation.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `client_id` as user identity | All users of the same app collapse into one principal | Separate client identity from user identity |
| Putting `client_secret` in SPA/mobile | Secret is extracted and used to spoof the client | Use public client + PKCE; keep secrets on the backend |
| Trusting client-sent `X-User-Id`, `X-Role` | User spoofing, privilege escalation | Derive principal from security context after authentication; get roles from trusted sources |
| Only hiding UI buttons to protect functionality | Direct API calls still succeed | Server-side authorization on every endpoint/action |
| Letting BFF use a broad service token without checking user | Confused deputy, cross-tenant access | Enforce user authorization and delegation |
| Using ID tokens to call APIs | Token purpose, audience, and privilege confusion | Use access tokens scoped to the resource API |
| Letting CORS substitute for authorization | API can be called outside browsers or by other clients | Authenticate and authorize at the API |
| Skipping CSRF because CORS is enabled | Auto-sent cookies can still be abused | Design CSRF protection based on credential transport |
| Trusting IP/User-Agent to identify users | Spoofing, NAT, proxies, shared devices | Use IP/UA as secondary signals, never as principal |
| Not rotating session after login | Session fixation | Generate a new session ID upon authentication and privilege changes |
| Authenticating only at the gateway while backend has direct access paths | Gateway bypass and metadata spoofing | Secure service channels and verify context in the backend |

## 15. User/Client Boundary Test Matrix

Suppose user An belongs to tenant `T1`, user Bình belongs to tenant `T2`; the web portal client is public-facing and the BFF backend is a confidential service.

| Test | Expected Result |
|---|---|
| Client sends `X-User-Id: admin` while token/session belongs to An | Principal remains An; no privilege escalation |
| Client changes `tenantId=T1` to `T2` | Server checks membership; An cannot self-switch to `T2` |
| Client replaces `invoiceId` in URL with Bình's invoice | Authorization denies or hides existence per policy |
| Public client sends fake `client_secret` | Secret is not treated as user proof; public client uses PKCE |
| Token has `aud` meant for a different API | Resource API rejects |
| ID token sent to API instead of access token | API rejects wrong token type/audience |
| Client sets `X-Forwarded-For` to an internal IP | Ingress strips/overwrites; backend only accepts metadata from trusted proxy |
| Request has valid cookie but lacks CSRF token on required endpoint | Rejected per CSRF policy |
| CORS allows unknown origin with credentials | Configuration test must fail; never reflect arbitrary origins |
| XSS executes inside application origin | CSP/output encoding prevents it; `HttpOnly` limits cookie reads, yet API still requires authorization |
| BFF receives request to view another tenant's data | BFF verifies user/delegation permissions, does not blindly use service privileges |
| Gateway authenticates, but backend has direct access path | Backend remains protected; headers are not trusted unless caller is verified gateway |
| Successful IdP login, then session reused after logout | Session is revoked/expired per policy; old session ID no longer valid |
| Role in local storage modified to `ADMIN` | Backend does not elevate privileges based on client state |

Beyond HTTP status codes, verify **actual impact**: was the database read or modified, did the response leak cross-tenant data, did tokens leak into logs, and did audit logs record both the true actor and the represented user?

## 16. Design Workflow for Users and Multiple Clients

Before adding a new client or endpoint, determine:

1. **Who is the user/subject?** Human user, service account, device, or background job?
2. **Which client sends the request?** Browser, mobile, backend, or another service? Is it public or confidential?
3. **How does the client prove its identity?** Client ID, secret, certificate, private key, or mTLS? Does the method match its secrecy capability?
4. **How does the user prove their identity?** Session, access token, OIDC login, passkey/MFA, or certificate?
5. **Which boundaries does the request cross?** Do proxy, gateway, BFF, API, and database agree on the authoritative context source?
6. **Who is authorized to do what?** Enforce action, resource, tenant, ownership, and state checks on the server.
7. **Where are credentials/sessions stored and revoked?** Cookies, token stores, device keystores, secret managers; are rotation, timeout, logout, and revocation in place?
8. **Are there bypass paths?** Could direct API calls, spoofed headers, other tenants, background jobs, or broad service tokens circumvent policy?
9. **Does auditing distinguish actor and subject?** Record original user, executing client/service, resource, action, and outcome.

## 17. Key Takeaways

- **User and client are two distinct entities.** The user is the business subject; the client is the software sending requests. One client can serve many users, and one user can use many clients.
- **Client ID/client authentication does not prove user identity.** Public clients cannot safely hold shared secrets; confidential clients must still authenticate users and authorize them separately.
- **The client is an untrusted input boundary requiring verification.** Never trust client-asserted roles, user IDs, tenants, IPs, or UI states.
- **Authentication builds the principal from verified evidence; authorization checks actions and resources.** Both must be enforced server-side.
- **Browser/mobile, BFF, gateway, and backend have different trust levels.** Distinguish user identity, client identity, device identity, and service identity; manage tokens, sessions, CSRF, CORS, and XSS appropriately.
- **When services call on behalf of users, enforce delegation and least privilege.** Avoid confused deputy by checking user permissions and scoping service privileges.

Designing the user/client relationship properly prevents the system from confusing “a valid application is calling” with “an authorized user is acting.” Each boundary requires a clear identity source, a verification mechanism, and a testable authorization decision.

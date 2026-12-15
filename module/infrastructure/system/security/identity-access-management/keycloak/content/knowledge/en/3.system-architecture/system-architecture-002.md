# Admin Console, Account Console, and Protocol Endpoints

In Keycloak architecture, a single hostname can serve very different purposes: administering realms, helping users manage their accounts, and processing application login messages. If a deployment team only sees "the Keycloak page," they can easily expose administrative paths to the Internet by mistake, misconfigure callbacks, or call an HTML page as if it were an API.

This lesson belongs to the **System Architecture** chapter and focuses on the boundaries and relationships among these surfaces. Examples use the `acme` realm, the `learning-web` web application, and the `learning-api` API. The principles apply to applications on any platform or language with suitable OIDC/SAML libraries.

## 1. Learning Outcomes

After this lesson, learners can:

- Choose the right interface for administration, account self-service, or login integration.
- Read a Keycloak URL to identify the realm, functional group, and intended caller.
- Describe the browser and server paths in the Authorization Code Flow.
- Distinguish Keycloak endpoints from application callbacks, business APIs, and local application sessions.
- Design endpoint exposure through a reverse proxy while preserving the realm's issuer identity.
- Isolate incidents by protocol, access permissions, and network path instead of changing configurations at random.

## 2. Three Access Surfaces, Three Types of Work

| Surface | Who uses it? | Typical tasks | Is it a login API for applications? |
|---|---|---|---|
| Admin Console | Authorized administrators | Configuring realms, clients, roles, groups, sessions, and authentication policies | No; this is an administrative UI |
| Admin REST API | Authorized operational tools or management services | Automating permitted administrative operations | No; this is an administrative API |
| Account Console | End users | Managing permitted profile information and sign-in methods | No; this is a self-service UI |
| OIDC/SAML Endpoints | Browsers, applications, and protocol libraries | Logging in, issuing tokens/assertions, and logging out | Yes; this is the protocol integration contract |

One person may use multiple surfaces, but with different permissions. Just because an employee named Lan can log into the learning application does not mean Lan can edit clients. Similarly, Lan accessing her Account Console does not mean Lan can edit roles or view other users' accounts.

Two architectural concepts can be used to read the diagram:

- **Administrative flow:** modifying configuration and identity lifecycle.
- **Authentication flow:** processing sessions and protocol messages that applications rely on.

This is a separation of responsibilities, not a claim that Keycloak runs two separate products or two separate server clusters.

```mermaid
flowchart LR
    A[Administrator] --> G[Admin gateway / VPN]
    G --> AC[Admin Console]
    AC --> AR[Admin REST API]
    T[Authorized automation tool] --> AR
    U[End user] --> APP[Application]
    APP --> P[OIDC or SAML Endpoints]
    U --> ACCOUNT[Account Console]
    ACCOUNT --> P
    AR --> KC[Realms, clients, users, and sessions]
    P --> KC
```

The diagram shows functional relationships. In an actual deployment, login pages and protocol calls also pass through the browser or a server-to-server channel depending on the step.

## 3. Read the URL Structure Before Operating

Assume Keycloak's public base URL is:

```text
https://sso.example.com
```

A common navigation map:

```text
/admin/master/console/                         Admin interface
/admin/realms/acme/...                         Admin REST API for the acme realm
/realms/acme/account/                          Account Console for the acme realm
/realms/acme/.well-known/openid-configuration  OIDC discovery document
/realms/acme/protocol/openid-connect/...        OIDC endpoints
/realms/acme/protocol/saml                      Realm SAML endpoint
/realms/acme/protocol/saml/descriptor           SAML metadata
```

Paths are relative to the configured base URL. If the system exposes Keycloak under a prefix such as `/identity`, that prefix must appear consistently in the actual URLs. Do not add `/auth` just because an older guide uses that path.

Two URL segments look similar but serve different tasks:

```text
/admin/acme/console/    Admin UI in realm context
/admin/realms/acme/     Admin REST API resources
```

The realm name in the path is part of the routing and protocol context. Changing the string `acme` to another realm does not grant new administrative permissions. The server must authenticate and check the caller's permissions on the target resource.

Do not copy an internal console navigation URL verbatim to use as an API. A UI route may be handled by a browser-side router and return HTML, whereas an integrating application needs JSON, XML, or a protocol-compliant redirect response.

## 4. Admin Console: The Identity Control Interface

The Admin Console is where administrators create and adjust configurations that affect subsequent logins. Common task groups include:

- Registering clients, declaring valid callbacks, and configuring client authentication capabilities.
- Managing users, groups, roles, and permission mappings.
- Adjusting authentication flows, MFA requirements, and required actions.
- Configuring external identity providers or federated user sources.
- Observing and terminating sessions according to granted permissions.
- Configuring events for investigation and change tracking.

Specific UI capabilities depend on the version, realm configuration, and administrative permissions. Consult the administration guide for the running Keycloak version. [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

### 4.1. Realm Context and Administrative Permissions

When an administrator views the `acme` realm, client or user changes must be understood within that realm's scope. Before high-impact operations, confirm all of the following simultaneously:

1. Whether the open environment is development, staging, or production.
2. Whether the selected realm matches the intended tenant or identity scope.
3. Whether the target resource is the right client or the right user.
4. Whether permission for the operation has been granted for this task.

For example, the same client name `learning-web` may exist in staging and production. Identical client names do not distinguish environments; the hostname and realm must be made explicit in operational procedures.

Do not grant an account support team system-wide administrative privileges just to perform a small set of tasks. Design permissions by role, review visibility into sensitive data, and record changes that require auditability.

### 4.2. Admin Console and Admin REST API

The console is a UI application; its administrative operations must be permission-checked by the server. When automating, use the **documented Admin REST API** rather than simulating clicks or relying on internal screen details.

Illustrative request to read realm information:

```http
GET /admin/realms/acme HTTP/1.1
Host: admin.example.com
Authorization: Bearer <valid-admin-access-token>
Accept: application/json
```

This API uses `/admin/realms` as its base path. The `{realm}` parameter is the realm name; in many client APIs, `{client-uuid}` is an internal ID, distinct from the `client_id` string that applications use when logging in. Confusing these two identifiers can lead to querying the wrong resource or receiving `404`. [Admin REST API Reference](https://www.keycloak.org/docs-api/latest/rest-api/).

An admin token must have permissions appropriate to the target resource. Do not conclude from "the token is not expired" that every admin API call should succeed. A tool that only inspects client configuration should have the necessary read permissions rather than permissions to modify realms or delete users.

A client used for administrative automation should also be separated from the learning application's client. If the learning application is compromised, its credentials must not become a path to identity administration.

## 5. Account Console: User Account Self-Service

The Account Console is typically accessed at:

```text
https://sso.example.com/realms/acme/account/
```

This is an interface for authenticated users in the realm. Depending on enabled policies and features, users can manage allowed personal information, sign-in methods, sessions, or account links. Do not assume every UI item is always present in every version or every realm. [Keycloak Server Administration and Account Guide](https://www.keycloak.org/docs/latest/server_admin/).

### 5.1. Self-Service Does Not Mean Self-Granting Privileges

Suppose Lan is a learner in `acme`. Lan may be allowed to update editable profile information and configure additional sign-in methods. That does not mean Lan can:

- Assign herself the `course-admin` role.
- Add herself to a privileged operations group.
- Edit clients or register new callbacks.
- Manage another user's sessions.

Business authorization must be enforced on the server side. Hiding a button in the application UI does not replace permission checks when handling requests.

### 5.2. Boundary Between Identity Account and Business Profile

Keycloak can store identity attributes needed for login and claim issuance. The learning application still has its own data such as course progress, submissions, payment history, or learning preferences.

A manageable design explicitly defines the system of record for each data group:

| Data | Where managed in example design | Reason |
|---|---|---|
| Sign-in methods and credentials | Keycloak or an authoritative federated identity source | Tied to authentication |
| Permitted shared profile attributes | Designated identity source | Avoids uncoordinated multi-writer conflicts |
| Learning progress and course resource access | Business system | Tied to business state |
| Account link identifier | Application stores issuer and subject pair | Unambiguously links the identity issuer |

Do not choose email as an immutable key merely because email appears conveniently in the UI. With OIDC, application account linking should consider the `(iss, sub)` pair; display names and emails can change.

### 5.3. Account Console Also Needs a Proper Login Round-Trip

Users may access the Account Console directly or from a "Manage Account" link inside the application. If there is no suitable session, they may be prompted to authenticate. Having an active session in the application does not prove that all Keycloak cookies and sessions are also valid.

When designing return links back to the application, accept only controlled navigation targets. Do not build an arbitrary redirect URL from untrusted parameters.

## 6. OIDC Endpoints: Contract Between Application and Identity Provider

OIDC adds an identity layer on top of OAuth 2.0. An application does not fetch an Admin Console page and parse HTML to log users in. It exchanges protocol messages with realm endpoints.

### 6.1. Discovery Is the Starting Point

For the `acme` realm:

```http
GET /realms/acme/.well-known/openid-configuration HTTP/1.1
Host: sso.example.com
Accept: application/json
```

The abbreviated example below illustrates the structure only, not the full response:

```json
{
  "issuer": "https://sso.example.com/realms/acme",
  "authorization_endpoint": "https://sso.example.com/realms/acme/protocol/openid-connect/auth",
  "token_endpoint": "https://sso.example.com/realms/acme/protocol/openid-connect/token",
  "jwks_uri": "https://sso.example.com/realms/acme/protocol/openid-connect/certs"
}
```

Prefer letting the OIDC library handle discovery from a trusted issuer. Do not accept an arbitrary issuer URL from a user and automatically trust every endpoint it advertises.

### 6.2. Map of Commonly Used Endpoints

The following paths are relative to `/realms/acme/protocol/openid-connect`:

| Path | Role |
|---|---|
| `/auth` | Initiates an authentication request via the browser |
| `/token` | Exchanges an authorization code or refresh token under permitted grants |
| `/certs` | Publishes public keys in JWKS format |
| `/userinfo` | Returns claims for requests carrying an appropriate access token |
| `/logout` | Participates in protocol-based logout flows |
| `/revoke` | Receives token revocation requests according to policy |
| `/token/introspect` | Queries token status with appropriate client authentication |

HTTP methods, parameters, and authentication requirements differ across endpoints; do not assume all of them use `GET`. Discovery and official endpoint specifications are the basis for integration. [Keycloak OpenID Connect Endpoints](https://www.keycloak.org/securing-apps/oidc-layers).

### 6.3. Browser Flow and Server Flow

Consider a web application with a backend holding sessions and using Authorization Code Flow with PKCE:

```mermaid
sequenceDiagram
    participant U as Browser
    participant W as Web application
    participant K as Keycloak
    participant API as Business API
    U->>W: Open resource requiring login
    W-->>U: Redirect to authorization endpoint
    U->>K: Authorization request + PKCE challenge
    K-->>U: Login / MFA if needed
    K-->>U: Redirect to callback with code and state
    U->>W: Call application callback
    W->>W: Validate state and request context
    W->>K: Exchange code at token endpoint + PKCE verifier
    K-->>W: Token response
    W->>W: Verify OIDC response, create application session
    W->>API: Call API with appropriate access token
    API-->>W: Result after token and permission checks
    W-->>U: Application content
```

This is one specific deployment model. Pure browser applications or mobile apps handle callbacks and store tokens in different locations, yet must still follow the rules for their client type and protocol flow.

Three URLs must be distinguished:

```text
https://sso.example.com/.../auth       Keycloak endpoint
https://learn.example.com/oidc/callback Callback owned by the application
https://api.example.com/courses       Business API
```

The application callback is not a Keycloak endpoint. Nor should the business API be replaced by `/userinfo`; identity attributes and course data are two different resource types.

### 6.4. Distinguishing Tokens and Sessions

- **ID token** serves the client processing authentication results; do not treat it as a default access token to call every API.
- **Access token** is sent to an appropriate resource server; the resource server validates its validity and permissions.
- **Refresh token** is used per policy to request new tokens; do not send it to business APIs.
- **SSO session at Keycloak** and **application session** have separate lifecycles and termination mechanisms.

For example, a user terminates their session at Keycloak, yet the application still holds a local session cookie. If the application does not handle logout and session lifecycles properly, the UI may continue showing a logged-in state. Conversely, deleting the application cookie does not guarantee that the SSO session has ended.

When an API verifies a JWT using JWKS, it must also validate constraints such as issuer, expected audience, validity period, and algorithm policy. "Signature verified" is not enough to conclude the token is allowed to call this API.

The fact that an API verifies JWTs locally also means it does not automatically query Keycloak about session status on every request. Do not promise that every issued access token will immediately stop working across all APIs just because the user clicked logout.

## 7. SAML: Same SSO Goal, Different Message Contract

When Keycloak acts as a SAML Identity Provider, the application acts as a Service Provider. Instead of exchanging OIDC tokens over the same endpoint set, the two sides exchange SAML messages according to agreed bindings and configuration.

A common metadata URL:

```text
https://sso.example.com/realms/acme/protocol/saml/descriptor
```

Metadata helps the integrating side obtain identity details and appropriate endpoints. Keycloak publishes this metadata to support SAML configuration. [Keycloak SAML Configuration Documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/saml.adoc).

When checking an integration, verify the following points:

1. **Entity ID:** do the IdP and SP identities match the configuration on both sides?
2. **Binding:** by what configured mechanism are messages transmitted?
3. **Application ACS:** the address owned by the SP to receive SAML responses.
4. **Signatures and certificates:** the receiving side must verify according to trust configuration.
5. **Timestamps and context:** the assertion must match the intended recipient and login request.

Do not use the term "callback" as if an OIDC redirect URI and a SAML ACS share the same message structure. Both can serve as return points to the application, but they are validated under two different protocols.

If Keycloak brokers to an external IdP, Keycloak also acts on the receiving side for messages from that IdP. When reading logs, know whether you are investigating the **application ↔ Keycloak** leg or the **Keycloak ↔ external IdP** leg. The two legs have corresponding clients, metadata, and callbacks; fixing the callback on the wrong leg usually does not resolve the error.

## 8. Exposing Endpoints and Trust Boundaries

### 8.1. Public Does Not Mean Unconditional

External users typically need access to the login page and related protocol endpoints. Certain resources such as discovery or public keys are designed for clients to fetch without a user session. However, exposing a path does not waive requirements for HTTPS, parameter validation, rate control, or event observability.

Conversely, the `/token` endpoint may need to be reachable by mobile or browser applications depending on architecture. Do not apply a blanket rule that "every token request is only allowed from the internal network" without checking actual client types.

Build an access matrix from usage flows:

| Access group | Example paths | Design questions |
|---|---|---|
| End users | Login page, Account Console | Do users outside the corporate network need access? |
| Protocol clients | Discovery, token, JWKS, metadata | Where do clients run and how do they authenticate to endpoints? |
| Administrators | Admin Console | Does access go through VPN, an admin gateway, and MFA? |
| Admin tools | Admin REST API | Which services are allowed to call it, for which realm, and with what permissions? |
| Monitoring systems | Separately configured operational endpoints | Is the monitoring path independent from the login path? |

Do not treat health check or metrics endpoints as part of the OIDC/SAML contract. The location and exposure of operational endpoints must be determined by the specific deployment configuration.

### 8.2. A Separate Admin Hostname Is Not a Firewall

You can expose the admin UI on a dedicated hostname, such as `admin.example.com`. However, configuring `hostname-admin` does not automatically block Admin REST API access through the frontend hostname. To restrict the admin API, you must enforce appropriate rules at the reverse proxy or network layer. [Keycloak Hostname Configuration Guide](https://www.keycloak.org/server/hostname).

This implies a concrete verification step during deployment: test both the public hostname and the admin hostname against protected admin paths. Check `/admin/.../console/` and `/admin/realms/...` separately; blocking the UI does not prove the API is blocked.

Routing rules must be tested after ingress changes. Do not reopen all administrative paths to fix a static asset error without understanding the root cause.

### 8.3. Issuer Is a Logical Identity, Not Just a Network Address

Suppose a token contains:

```json
{
  "iss": "https://sso.example.com/realms/acme",
  "sub": "illustrative-subject"
}
```

An application configured to trust this issuer should not arbitrarily accept a different issuer such as:

```text
http://keycloak-internal:8080/realms/acme
```

Both URLs may point to the same server cluster, but that does not make them the same issuer value in protocol verification. If an internal network path is needed for certain backend calls, hostname, discovery, and token validation must be designed consistently with supported capabilities; do not resolve it by disabling issuer validation.

The reverse proxy must also forward accurate scheme and host information according to trusted configuration. If the server generates login links or callbacks using the wrong scheme/host, users can encounter redirect loops, internal URLs, or invalid callback errors.

### 8.4. Keep Credentials Out of Unnecessary Places

Specific design tasks include:

- Do not place client secrets in code downloaded to the browser.
- Do not pass tokens via arbitrary query strings for navigation convenience.
- Do not write access tokens, refresh tokens, authorization codes, or session cookies into routine analytics logs.
- Use specifically registered callbacks; widen scope only with clear need and review.
- Configure CORS according to real clients; do not use CORS as an API authorization mechanism.
- Protect administrative accounts and administrative automation paths commensurate with their impact.

These points apply across all integration platforms and do not depend on the application's HTTP framework.

## 9. Surface-Based Diagnostic Scenarios

| Symptom | First check | Interpretation to avoid |
|---|---|---|
| Console opens, but calling Admin API returns `403` | Token, actual permissions, and target realm | "Being able to log in means full permissions" |
| Discovery returns URLs with an internal hostname | Hostname, proxy, and base path configuration | "The application can just string-replace every URL" |
| Invalid redirect URI reported after login | Sent callback and allowlist of the right client | "Open a domain-wide wildcard to clear the error" |
| API rejects token | Issuer, audience, token type, expiration, and signature | "Since a decoder tool can read the JWT, it is valid" |
| Account Console lacks expected features | Permissions, policies, and account configuration | "The user must be granted admin rights" |
| User logged out, but app still has a session | Local session and application logout flow | "One logout action always clears all state everywhere" |
| SAML metadata is valid, but SP rejects response | Entity ID, ACS, binding, signature, and timestamps | "Fetching XML means SSO already works" |
| Admin Console is blocked, but Admin REST is reachable | Ingress rules per path and hostname | "A dedicated admin hostname is enough network restriction" |

An HTTP status code is only a signal. For instance, `404` could originate from a wrong path, wrong prefix, or nonexistent resource. Inspect the response from the right layer: reverse proxy, Keycloak, or business application.

When using browser developer tools, classify the request into one of three groups: UI resources, protocol messages, or admin APIs. Only then choose which logs and configurations to inspect. Before sharing screenshots or HAR captures, strip cookies, tokens, and sensitive data.

## 10. Lab Exercise: Mapping a Test Realm

This lab requires only a test environment and appropriate read permissions. Never modify production configuration for demonstration purposes.

### Step 1: Identify Base URL and Issuer

Record from the known deployment configuration:

```text
Base URL: https://sso.example.com
Realm: acme
Expected issuer: https://sso.example.com/realms/acme
```

If there is a base path, include it in all three values accordingly. Determine these values from a trusted source, not from a link supplied by an unknown party.

### Step 2: Read Discovery

Read-only PowerShell example without sending credentials:

```powershell
$issuer = 'https://sso.example.com/realms/acme'
$discovery = Invoke-RestMethod -Uri "$issuer/.well-known/openid-configuration"
$discovery | Select-Object issuer, authorization_endpoint, token_endpoint, jwks_uri
```

Verify:

- Does `issuer` match the exact value the application will trust?
- Do endpoints use HTTPS and the expected hostname?
- Are any internal hostnames, unexpected ports, or missing base paths appearing?

Do not manually patch the discovery response and consider the server configuration fixed.

### Step 3: Build an Access Matrix

For each surface, specify who needs access and over which network path. Example:

```text
External learners → login protocol and Account Console
Administrators over VPN → Admin Console
Internal sync tool → Admin REST API, restricted permissions
Web application → discovery, token, and JWKS per integration design
```

This serves as input to ingress and authorization design, not a one-size-fits-all configuration.

### Step 4: Trace a Login Round-Trip

Use a test client with a properly registered callback. Observe:

1. The initial request to the authorization endpoint.
2. The login page or reuse of an SSO session.
3. The redirect back to the application-owned callback.
4. The application completing the protocol round-trip and creating its session.
5. Requests from the application to the business API.

In a backend code-exchange model, the token endpoint call occurs server-to-server; do not conclude "missing token request" simply because the browser does not display that request.

### Step 5: Explain Logout Boundaries

Separately describe three states: the application session, the SSO session, and tokens that APIs may still accept under policy. Specify which mechanism invalidates each state. If any cannot be determined, it is a design point to clarify before promising logout behavior to users.

## 11. Self-Check Questions

1. Does a user who can open the Account Console have permission to call the API to modify clients? State the layer where permissions must be checked.
2. Why must an OIDC callback belong to the application rather than an Admin Console path?
3. Can JWKS be used to know whether an account just had its session terminated by an administrator?
4. If `hostname-admin` is configured separately, what else must be checked on the public hostname?
5. Why can internal and external issuers not be swapped arbitrarily even though both point to the same Keycloak cluster?
6. A SAML application has downloaded metadata, yet login still fails; which contracts between IdP and SP must be distinguished?

A strong answer clearly states the actor, endpoint, realm, message type, and where permissions are enforced. Simply saying "Keycloak handles login" is not sufficient to design or operate a centralized identity system.

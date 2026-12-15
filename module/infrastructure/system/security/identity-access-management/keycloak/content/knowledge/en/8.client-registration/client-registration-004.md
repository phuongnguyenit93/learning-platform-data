# Registering Web Apps, SPAs, Mobile Apps, and Services

Client registration is the step that turns a system component into a clearly configured participant in Keycloak: which protocol it uses, which flows it runs, where it receives login results, and which permissions it carries. A configuration suited for a web backend should not be copied verbatim to an SPA, mobile app, or background job.

This lesson belongs to the **Client Registration** chapter and guides the selection and verification of configurations for common application architectures. The focus is on OIDC and OAuth 2.0 in Keycloak; the end further distinguishes web applications using SAML. The principles apply across platforms and languages, independent of specific security frameworks.

## 1. Start from Where the Protocol Executes

Before opening the Admin Console, identify which component:

- Initiates the login request.
- Receives the authorization code or assertion.
- Calls the token endpoint.
- Holds the secret or private key, if any.
- Stores tokens and sends tokens to APIs.

One product may require multiple client registrations:

```text
Online learning platform
├── learning-web: session-managing web backend
├── learning-spa: SPA directly executing OIDC
├── learning-mobile: mobile application
├── catalog-sync: background synchronization job
└── course-api: API with dedicated roles and audience per design
```

It is not mandatory to have both a web backend and an SPA in the same product. The diagram illustrates components with distinct boundaries, not a checklist requiring all to be created.

## 2. Configuration Selection Matrix

| Component | Entity Executing OAuth/OIDC | Client Authentication | Reference Primary Flow |
|---|---|---|---|
| Web app with backend holding tokens | Backend | Enabled with appropriate method | Authorization Code, combined with PKCE per design |
| BFF serving frontend | BFF | Enabled if capable of keeping credentials | Authorization Code and PKCE |
| SPA directly performing OIDC | Browser | Disabled for public client | Authorization Code with PKCE S256 |
| Mobile app directly performing OIDC | Native app | Do not rely on embedded shared secret | Authorization Code with PKCE S256 |
| Userless service | Server workload | Enabled | Client credentials if fitting need |
| API only receiving and verifying JWTs | Resource server | Per registration role and architecture | No need to enable interactive login solely to verify tokens |

The name of the UI technology does not solely dictate the client type. A JavaScript page can still use a confidential BFF; an app with a backend can still have an SPA act directly as a public client. Identify who actually calls the token endpoint.

## 3. Preparing a Registration Profile

A minimal profile should contain:

| Information | Example |
|---|---|
| Realm and environment | `learning`, production |
| Client ID | `learning-spa-prod` |
| Owner | Student portal team |
| Application type | SPA directly executing OIDC |
| Application URL | `https://learn.example.com` |
| Login callback | `https://learn.example.com/auth/callback` |
| Post-logout destination | `https://learn.example.com/signed-out` |
| Required Web Origin | `https://learn.example.com` |
| Target API | `course-api` |
| Required roles or scopes | Learning read and action permissions per policy |
| Credential management method | No shared secret in SPA; backend/services have separate mechanisms |
| Test criteria | Login, invalid callback rejection, right permissions, and properly scoped logout |

Separating clients across environments avoids putting localhost or staging callbacks into production registrations. Client ID is a public-safe identifier; secrets or private keys are data that must be protected.

Do not reuse one client for applications with very different owners, flows, or permissions just to reduce the number of entries in the Admin Console.

## 4. General Steps in Keycloak

### Step 1: Select the Right Realm and Protocol

Create the client in the realm chosen according to the identity and tenancy architecture. For OIDC apps, choose the OpenID Connect protocol. If the application is genuinely a SAML Service Provider, configure it per SAML and corresponding metadata.

Do not pick a protocol simply because a login UI looks familiar. The protocol must match the application's capabilities.

### Step 2: Set Client ID and Identification Info

Choose a stable ID following conventions that distinguishes environments. Display name can be human-friendly, but integrating systems must use the exact Client ID.

Keycloak also has an internal client ID. When using the Admin API, distinguish this internal ID from the Client ID; many administrative endpoints require the internal ID.

### Step 3: Enable Only the Right Capabilities

Enable only flows used by the architecture. Do not enable standard flow, implicit flow, direct access grants, and service account simultaneously out of habit.

For the interactive architectures described in this lesson, prefer code flow with PKCE over passing tokens directly via implicit flow or collecting user passwords in the app.

### Step 4: Declare URLs and Authentication Method

Enter callbacks, post-logout redirects, and origins according to each field's exact role. For confidential clients, configure the authentication method and provision credentials via an appropriate operational channel.

### Step 5: Design Scopes, Roles, and Audience

Determine which user/service account roles apply and the scope of roles the client may receive. Check mappers emitting claims for APIs and token audience.

### Step 6: Verify with Real Flows

Log in or obtain tokens using the actual application, then call APIs. Verify both allowed and rejected operations. A successful client-save response does not prove the integration works properly.

## 5. Registering a Web App with Backend

### 5.1. Model

The browser is redirected to Keycloak to authenticate. The authorization code returns to the backend's callback. The backend exchanges the code, keeps tokens, and manages the application session per design.

```text
Browser → Keycloak → backend callback
                           ↓
                     token endpoint
                           ↓
                   application session
```

The backend can be a confidential client if the operating environment can keep secrets or private keys away from end users.

### 5.2. Reference Configuration

| Item | Reference Choice |
|---|---|
| Client authentication | Enabled |
| Standard flow | Enabled |
| PKCE | Use S256 per library and deployment policy |
| Implicit flow | Disabled unless an identified need exists |
| Direct access grants | Disabled for this browser login architecture |
| Service account | Disabled if the client does not perform machine-identity tasks |
| Valid redirect URIs | Specific backend callbacks |
| Valid post logout redirect URIs | Permitted return destinations, if used |
| Web origins | Declare only when cross-origin browser requests are genuinely needed |

Example:

```text
Client ID: learning-web-prod
Callback: https://portal.example.com/oidc/callback
Post-logout: https://portal.example.com/signed-out
```

The URLs above must match the backend library's configuration, including scheme, hostname, port, and path. If the app runs behind a reverse proxy, verify the public URL generated by the backend rather than looking only at internal addresses.

### 5.3. Credentials and Sessions

Secrets or private keys must stay on the backend, never embedded in HTML or configuration endpoints returned to browsers. If using application session cookies, configure cookies and CSRF protection fitting the design.

Code flow with client authentication does not remove the need to verify transaction correlation, tokens, and sessions. Use a suitable OIDC library and retain its built-in checks.

## 6. Registering an SPA Directly Executing OIDC

### 6.1. Model

The SPA running in the browser receives the code and directly exchanges it for tokens. Frontend code cannot keep a shared secret hidden from users.

Therefore, use a public client and Authorization Code with PKCE S256. Environment variables bundled into the frontend package can still be read; do not use them to store a client secret.

### 6.2. Reference Configuration

| Item | Reference Choice |
|---|---|
| Client authentication | Disabled |
| Standard flow | Enabled |
| PKCE | Require or enforce S256 per supported configuration |
| Implicit flow | Disabled for this architecture |
| Direct access grants | Disabled |
| Service account | Disabled |
| Valid redirect URIs | Exact callback routes used by the library |
| Web origins | Specific frontend origins needing to call endpoints from the browser |

Example:

```text
Client ID: learning-spa-prod
Application: https://learn.example.com
Callback: https://learn.example.com/auth/callback
Origin: https://learn.example.com
Post-logout: https://learn.example.com/signed-out
```

If the library uses an additional dedicated callback for session checks or specific flows, register only the needed path after confirming that feature is actually used.

### 6.3. Redirect URI Differs from Origin

These two values serve different roles:

```text
Redirect URI: https://learn.example.com/auth/callback
Origin:       https://learn.example.com
```

The Redirect URI receives navigation results. An origin consists of scheme, host, and port if any, not the callback path. CORS does not replace redirect URI checks and does not authenticate client identity outside the browser.

### 6.4. Tokens Reside Within the Browser Boundary

Token management must be designed alongside XSS prevention and session lifecycle. PKCE binds the code to the original transaction, but it does not protect tokens from malicious code executing within the SPA's own origin.

If architectural requirements demand keeping tokens away from JavaScript, consider a BFF instead of adding a secret to the SPA.

## 7. Registering a Frontend Using a BFF

In the BFF model, the frontend calls a dedicated backend, and that backend is the OAuth/OIDC client. The BFF receives the callback, authenticates with Keycloak, exchanges the code, and can keep tokens completely on the server.

Client configuration is typically similar to a web backend:

```text
Client authentication: enabled
Standard flow: enabled
PKCE: S256 per design
Callback: BFF endpoint
Secret/private key: accessible only to BFF
```

The frontend can use session cookies with the BFF instead of holding access tokens itself. This moves token management responsibility to the backend, while introducing responsibilities for session management, CSRF protection, and restricting which APIs the BFF allows calling.

Do not build an endpoint returning the secret to the frontend so the frontend can exchange codes itself. At that point, credentials have crossed outside the confidential boundary and the BFF pattern no longer achieves its original goal.

## 8. Registering a Mobile App

### 8.1. Choose Public Client for Apps Directly Doing OAuth

Mobile installers are distributed to users, so do not rely on a static embedded client secret. Use code flow with PKCE S256 and the platform-appropriate system browser mechanism.

| Item | Reference Choice |
|---|---|
| Client authentication | Disabled for typical native public clients |
| Standard flow | Enabled |
| PKCE | S256 |
| Direct access grants | Disabled for this architecture |
| Service account | Disabled |
| Redirect URI | Platform-controlled native callback |
| Web origins | Do not copy SPA origins if the app has no corresponding CORS need |

### 8.2. Choosing Native Callbacks

Callbacks can use OS-associated HTTPS app links or URI schemes fitting the platform and authorization server.

Format examples, not a universal configuration across platforms:

```text
HTTPS app link: https://mobile-login.example.com/oauth/callback
Custom scheme: com.example.learning:/oauth2redirect
```

With HTTPS app links, the organization must control the domain and configure app associations per OS requirements. With custom schemes, evaluate the risk that another app could register the same scheme and maintain PKCE protection.

Desktop apps using loopback callbacks are a special case. Handling hosts and ports must match the platform, library, and Keycloak version used; do not solve it with a wildcard permitting callbacks to any address.

### 8.3. Separate Clients When Operational Boundaries Differ

Clients can be separated for iOS, Android, or releases with different callbacks and policies. Base the decision on governance, investigation, and revocation needs, not just matching product names.

Do not log tokens or verifiers into application logs during user support. Protect tokens stored on the device per OS capabilities and have a process for handling lost devices.

## 9. Registering a Background Service or Machine-to-Machine Client

### 9.1. Confirm It Is Truly a Machine Identity

A catalog synchronization worker does not need to impersonate a student or collect an administrator's password. If the task runs under the service's own identity, client credentials can be used.

Example:

```text
Client ID: catalog-sync-prod
Task: update course catalog
Target API: course-api
Required permission: catalog.sync
```

### 9.2. Reference Configuration

| Item | Reference Choice |
|---|---|
| Client authentication | Enabled |
| Service account/client credentials | Enabled |
| Standard flow | Disabled if no users log in via this client |
| Implicit flow | Disabled |
| Direct access grants | Disabled |
| Redirect URI | No interactive callback needed solely for client credentials |
| Service account roles | Only required machine roles |
| Role scope mapping | Limit the set of roles issuable to the client |
| Audience | APIs the service actually calls |

Authentication with secret or signature-based methods must match the client's configuration. Credentials are delivered to the workload via secrets management, not stored in repositories or frontends.

### 9.3. Illustrative Token Request

Example when the client is configured with `client_secret_basic`:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

The library must generate the header according to the selected authentication method. This is an illustrative shape; never substitute real credentials in documentation or support logs.

This token represents the service context, not proof that an end user approved an action. APIs must distinguish subject types per the system's contract.

### 9.4. Check Both Service Account Roles and Client Scope

Two distinct errors can occur:

- The service account has not been assigned the required role.
- The service account has the role, but client scope or mappers do not emit the role into the token.

Enabling a service account does not automatically grant business permissions or realm admin privileges. Grant only permissions sufficient for the service's task.

## 10. Registering an API as a Resource Server

An API may need its own registration to define client roles, audience, or Authorization Services configuration depending on architecture. This role differs from a client initiating login.

Example:

```text
learning-spa-prod → requests login and receives tokens
course-api        → resource receiving tokens
```

A token can be issued to the SPA while having `course-api` as its audience and carrying roles belonging to `course-api`, if scopes and mappers are configured appropriately.

Do not enable code flow or service accounts for an API just to let the API check JWTs. An API can verify tokens using trusted public keys from Keycloak per configuration; there is no need to distribute the SPA's client secret to the API.

If the API uses introspection, Authorization Services, or calls endpoints requiring client authentication, configure the corresponding mechanism. Do not assume every API has identical needs.

## 11. Configuring Roles, Scopes, and Audience After Creating the Client

Creating a client only establishes the protocol skeleton. The permission contract still needs completion:

1. Define roles at the appropriate realm or client level.
2. Assign roles to users, groups, or service accounts per policy.
3. Restrict the scope of roles the client can receive.
4. Attach required default/optional client scopes.
5. Verify mappers emit the right claims or attributes.
6. Ensure audience matches target APIs.
7. Enforce tenant and resource permissions at the API.

A user having a role does not force every client to receive that role. A client being allowed to receive a role also does not automatically grant that role to every user.

If using `Full Scope Allowed`, understand how broadly it expands token scope. When the design requires an explicit allowlist, turn off full scope and configure corresponding role scope mappings. Do not enable all scopes just to stop a test from returning `403`.

## 12. Creating Clients via Admin REST API

Clients can be registered via the Admin Console or automated via the Admin API. Automation helps repeat configurations across environments, but must still confirm the right realm and avoid accidentally overwriting existing clients.

Example creating an SPA public client:

```http
POST /admin/realms/learning/clients HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Content-Type: application/json

{
  "clientId": "learning-spa-prod",
  "name": "Student Portal",
  "protocol": "openid-connect",
  "enabled": true,
  "publicClient": true,
  "standardFlowEnabled": true,
  "implicitFlowEnabled": false,
  "directAccessGrantsEnabled": false,
  "serviceAccountsEnabled": false,
  "fullScopeAllowed": false,
  "redirectUris": [
    "https://learn.example.com/auth/callback"
  ],
  "webOrigins": [
    "https://learn.example.com"
  ],
  "attributes": {
    "pkce.code.challenge.method": "S256"
  }
}
```

This example belongs to the SPA directly performing OIDC model. It does not replace full realm configuration, client scopes, role scope mappings, audience, post-logout redirects, and applied policies. With `fullScopeAllowed` disabled, required role scopes must be added before expecting application roles in tokens.

Upon successful creation, record the client's internal ID from the response or a confirmation query. If the Client ID already exists, tooling must verify ownership and state rather than blindly overwriting the entire configuration.

Do not take the same JSON and merely change the Client ID to create confidential web, mobile, and service clients. Each type requires intentional changes to authentication, flows, callbacks, and permissions.

If the organization uses Dynamic Client Registration, design separate policies for who can register, registration token types, and update capabilities. Do not treat dynamic registration endpoints as uncontrolled public APIs just for fast onboarding.

## 13. Public URLs, Reverse Proxies, and Environments

Applications and Keycloak may run behind load balancers or reverse proxies. Align on:

- Public issuer and hostname trusted by the application.
- Authorization/token endpoint addresses used by the library per configuration.
- Callback URLs generated by the application behind the proxy.
- Context paths if Keycloak or the application has a prefix.
- External HTTPS scheme, port, and path.

Common error example:

```text
Registered callback: https://portal.example.com/oidc/callback
Application sends:   http://internal-web:8080/oidc/callback
```

Adding internal addresses to production to mask a proxy error can make the callback list wider than necessary. Fix URL generation and proxy trust topology first.

Each environment should have separate configurations and credentials. Do not use a production secret for local development, and do not keep test callbacks in production clients without a confirmed need.

## 14. Testing by Application Type

### 14.1. General Checks

- Correct realm, issuer, and Client ID.
- Valid callbacks accepted; unlisted callbacks rejected.
- Tokens have the right audience and permissions for needs.
- Unauthorized users cannot execute protected operations.
- No tokens or sensitive credentials in logs.
- Logout and session state interpreted within their true scope.

### 14.2. Specific Test Matrix

| Application Type | Critical Checks |
|---|---|
| Web backend | Secret/key only on backend; public callback exact; transaction and session correlation right |
| BFF | Tokens not leaked unintentionally to frontend; cookies and CSRF protected; does not arbitrarily proxy all APIs |
| SPA | No secret in bundle; invalid PKCE rejected; origin and callback exact |
| Mobile | Callback goes to right app; per-transaction verifier; login cancellation and lost device handling |
| Service | Wrong credentials rejected; service account has least privilege; rotation works |
| API | Wrong audience/issuer tokens rejected; valid role still cannot cross tenant or resource boundaries |

Logout does not rewrite already issued JWTs. If product criteria require near-real-time revocation, also verify API state or revocation mechanisms rather than merely watching the browser return to the login page.

## 15. Diagnosing Common Errors

| Symptom | Points to Check |
|---|---|
| Redirect rejected | Scheme, host, port, path, URL encoding, reverse proxy configuration |
| Public client asked for secret | Mismatch between client type and library configuration |
| Frontend has secret yet still fails | Architectural boundary error; fix public/confidential before proceeding |
| Code exchange fails | Code, redirect URI, PKCE, timing of use, and client auth method |
| Browser reports CORS | Actual origin and called endpoint; do not replace with global wildcard out of habit |
| Service token lacks roles | Service account roles, role scope mapping, and mappers |
| Token has roles but API rejects | Audience, issuer, token type, role namespace, and resource conditions |
| API still callable with old token after logout | Access token lifetime, revocation, introspection, and caching per design |
| Fails only with multiple instances | Transaction/session state, consistent config, proxies, and secret management across instances |

Errors such as `invalid_grant` or `invalid_client` are starting points for investigation, not sole proof of one fixed cause. Correlate appropriate logs without recording real codes, verifiers, tokens, or secrets.

## 16. Case of Web Applications Using SAML

If the application is a SAML Service Provider, register with SAML details instead of copying OIDC configurations:

- Service Provider Entity ID.
- Assertion Consumer Service and appropriate binding.
- Logout endpoint if used.
- Signing policy, certificates, assertion encryption if applicable.
- `NameID`, attribute mappers, and application requirements.

The Service Provider's ability to keep a private key remains important, but do not mechanically apply OIDC fields like PKCE or client credentials to SAML.

Metadata from parties is an input that must be verified and lifecycle-managed. Do not disable signature or audience checks just to make a test SAML setup work.

## 17. Handing Over an Operable Client Registration

Upon completion, the handover record should capture:

- Which application, environment, and owning team the client belongs to.
- Which flows and authentication methods are enabled.
- Confirmed callbacks, origins, and logout destinations.
- Required roles, client scopes, mappers, and audiences.
- How secrets/keys are provisioned and rotated, if applicable.
- How login, permissions, and sessions are tested.
- Dependencies on proxies, domains, or native callbacks.

A good client registration reflects the real architecture. Web backends hold credentials on the server, SPAs and native public clients use PKCE, services have separate machine identities, and APIs verify tokens and resource permissions. When these boundaries are clear, Keycloak configuration is easy to audit, easy to change, and rarely needs widened permissions just to work around integration errors.
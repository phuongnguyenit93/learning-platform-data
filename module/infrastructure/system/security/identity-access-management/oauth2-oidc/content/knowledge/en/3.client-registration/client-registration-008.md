# Separating Clients Across Environments and Application Types

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, client registration defines the conditions under which an application is permitted to interact with an authorization server or OpenID Provider (OP). Client registration must accurately reflect the deployment environment and application type, because each environment and platform has different trust boundaries, credential storage methods, redirect URIs, and OAuth/OIDC flows.

OAuth 2.0 is an authorization framework; OpenID Connect (OIDC) adds identity authentication. Therefore, client configuration directly affects how an application requests permissions, receives tokens, verifies sign-in results, and protects sessions. This content applies to web applications, SPAs, mobile apps, and server-side services in general, independent of programming language or framework; it does not go into Java- or Spring Security-specific implementation details.

## 1. What Is Client Registration?

**Client registration** is the configuration record of an OAuth client at an authorization server. This record tells the server which application the client is, which flows it is permitted to use, where it may redirect, whether it must authenticate at the token endpoint, and which permission scopes it may request.

Commonly included fields:

| Attribute | Meaning |
|---|---|
| **client_id** | Client identifier issued by the authorization server; typically not a secret |
| **client_secret** or private key | Confidential client authentication credential, if required by the authentication method |
| Redirect URI | Address receiving the response after the user completes an authorization request |
| Grant types | Grant types the client is allowed to use |
| Response types | Response types supported at the authorization endpoint |
| Scope | Permission scopes the client is permitted to request |
| Token endpoint authentication method | How the client authenticates when calling the token endpoint |
| JWKS URI or public key | Public key information used in certain client authentication methods |
| Logout URI | Address allowed to receive logout redirects or messages if supported by the provider |

Depending on the authorization server, admin UIs and field names may vary. Registered attributes are also not necessarily the permissions granted in every transaction. The server must still enforce policies, consent, and conditions of each authorization request.

A client is an application or software component participating in the protocol. A client is not synonymous with a user, user account, device, or target API. One user can sign in to multiple clients; one client can call multiple APIs if granted appropriate permissions. Protected APIs are typically modeled and configured as separate resource servers.

## 2. Why Separate Clients Across Environments?

A system typically has development, integration testing (staging or test), and production environments. These environments differ in data, users, domains, APIs, keys, deployment pipelines, and impact severity if compromised.

If a single client registration is shared across all environments, the record may have to contain redirect URIs for localhost, staging, and production; the same credential might also be used from multiple places. When a less protected environment is compromised, an attacker can abuse shared configuration or credentials to affect production authentication flows. Log investigation and permission revocation also become harder to scope.

Typically, separate client registrations should be created per environment:

| Environment | Illustrative Client ID | Illustrative Redirect URI | Data and permissions |
|---|---|---|---|
| Development | calendar-web-dev | https://dev.example.test/auth/callback | Test accounts and test data |
| Staging | calendar-web-staging | https://staging.example.test/auth/callback | Controlled testing data |
| Production | calendar-web-prod | https://app.example.com/auth/callback | Real accounts and real data |

The names and URIs in the table only illustrate organization. Real systems must use dedicated governed domains, issuers, and identifiers.

Separating clients by environment provides the following benefits:

- **Limiting incident blast radius:** an exposed dev credential should not allow calling the token endpoint as the production client.
- **Reducing redirect confusion:** staging applications do not need to redirect to production domains and vice versa.
- **Separating consent and scopes:** test environments can use mock scopes or APIs without affecting real users.
- **Independent revocation:** a staging client can be disabled without disrupting production sign-in.
- **Easier auditing:** logs and reports can identify the exact client, environment, owner, and intended usage.

Separate Client IDs are one part of separation. To establish real boundaries, also consider separating issuers or tenants, APIs, data, signing keys, secret stores, and administrative permissions. If dev and production share the same authorization server, they must still have separate client IDs, redirect URIs, credentials, and policies; putting a dev suffix in the name should not be treated as sufficient isolation.

The diagram below illustrates the principle of separating registrations and resource targets by environment:

~~~mermaid
flowchart TD
    DEV[Development App] --> CD[Client Registration Dev]
    STG[Staging App] --> CS[Client Registration Staging]
    PROD[Production App] --> CP[Client Registration Production]
    CD --> ASD[Authorization Server Dev]
    CS --> ASS[Authorization Server Staging]
    CP --> ASP[Authorization Server Production]
    ASD --> APID[Dev API and Data]
    ASS --> APIS[Staging API and Data]
    ASP --> APIP[Production API and Data]
~~~

In CI/CD, client configuration must be selected according to the deployment environment. A production build must never accidentally receive dev client IDs, redirect URIs, or endpoints. Production secrets must be granted only to authorized production workloads; staging pipelines should not have permission to read production secrets.

## 3. Classifying Clients by Confidentiality Capability

An important distinction in OAuth 2.0 is between a **confidential client** and a **public client**.

- **Confidential client** has an execution environment in which the application can protect credentials, such as a backend running on servers managed by the organization.
- **Public client** runs in an environment where users or third parties can observe, copy, or control code and data, such as an SPA running in a browser or a mobile app installed on a user's device.

This classification is based on the confidentiality capability of the runtime environment, not on whether the application has a user interface.

Client ID typically appears in authorization requests and is not treated as a secret. Client secrets embedded in JavaScript, mobile installation packages, or code distributed to users can be extracted; therefore, a public client cannot be turned into a confidential client by adding a secret into the application.

| Client type | Ability to keep secret | Typical client authentication | Implementation direction |
|---|---|---|---|
| Web backend | Yes, if secret/key resides only on protected servers | client_secret_basic, private_key_jwt, or mTLS per policy | Authorization Code; may use refresh tokens |
| SPA running in browser | No | none at token endpoint; use PKCE | Authorization Code + PKCE |
| Mobile application | No | none at token endpoint; use PKCE | Authorization Code via system browser |
| Server-side service calling API | Yes, if workload and keys are managed safely | private_key_jwt, mTLS, or dedicated secret per policy | Client Credentials when not acting for a user |

The specific method depends on authorization server capabilities and the assurance level required by the organization. Public clients must still be identified by client ID and subject to registration constraints; lacking a client secret does not mean the server skips redirect URI, PKCE, or scope checks.

## 4. Separating Clients by Application Type

An organization may provide the same functionality across web, browser, mobile, and API-to-API. These applications may share a brand or backend, yet do not share the same security model. Create separate registrations when application types differ in credential storage, redirects, grants, tokens, or administrative permissions.

### Web Application with Backend

A web backend can hold client credentials on the server side. The browser redirects the user to the authorization server, then the backend receives the authorization code and exchanges it for tokens at the token endpoint. Tokens can be held in the backend; the browser typically receives only an application session cookie.

A web registration may permit Authorization Code, specific redirect URIs, and a client authentication method at the token endpoint. If using refresh tokens, the backend must protect tokens in secure storage and apply rotation, revocation, and lifetime policies. Secrets or private keys must never be sent down to the browser.

Example redirect URI:

~~~text
https://app.example.com/oidc/callback
~~~

If the web backend has dev, staging, and production environments, each environment requires its own registration and credentials.

### Single-Page Application (SPA)

An SPA running in the browser is a public client. JavaScript code and client configuration can be downloaded to the user's device; a client secret cannot be kept confidential. SPAs should use Authorization Code + PKCE and a public registration with a token endpoint authentication method appropriate for public clients.

Redirect URIs must be registered accurately. The list of origins allowed via CORS is a separate configuration; CORS does not replace redirect URI validation and does not prove a client is trustworthy. Never place access tokens or refresh tokens in URLs. Consider XSS risks when storing tokens in memory or storage readable by JavaScript.

In a backend-for-frontend (BFF) architecture, the backend acts as the OAuth confidential client and executes the Authorization Code flow server-side; the browser interacts with the BFF via a session cookie. If the SPA only calls the BFF and does not directly participate in the OAuth protocol, the SPA does not need a separate client registration at the authorization server. Do not share the same client ID between a BFF and an SPA directly executing OAuth, as they have different public/confidential characteristics.

### Mobile Application

A mobile application installed on a user's device is a public client. Secrets embedded in the app package can be extracted and cannot be treated as confidential credentials. The app should use the system browser for login, Authorization Code + PKCE, and a redirect URI bound to the app using an appropriate mechanism such as claimed HTTPS links or a private-use URI scheme following platform and authorization server guidance.

Registrations can be separated for iOS and Android when redirect URIs, distribution policies, app identification, or administrative capabilities differ. At minimum, mobile must be separated from web backends and other environments. Tokens should be stored using OS security mechanisms where possible; upon logout or revocation, the app must clear session data and handle tokens per policy.

### Service-to-Service

A workload calling APIs without representing a user typically uses the client_credentials grant. Each workload or workload group with a distinct trust boundary should have its own client registration and credentials. Do not share one secret across multiple services when separating credentials enables more precise revocation and auditing.

Confidential services can authenticate via private_key_jwt or mTLS if supported by the authorization server. The client should only be granted scopes and audiences required for the target APIs. If a service calls APIs on behalf of a user, a purpose-built delegated authorization model is required; client_credentials represents the application's permissions, not an end-user identity.

## 5. Choosing Grant Types, Response Types, and Scopes by Purpose

Client registration must restrict which flows the client is allowed to use. Do not enable all grant types simply to avoid changing configuration later. Each grant opens a different token issuance path and a different attack surface.

| Scenario | Typically appropriate grant | Notes |
|---|---|---|
| User signing into web backend | authorization_code | Confidential client authenticates at token endpoint |
| SPA or mobile user sign-in | authorization_code | Public client must use PKCE |
| Service calling API under workload identity | client_credentials | Does not represent an end user |
| Refreshing access permissions | refresh_token | Enable only when needed with protection, rotation, and revocation policies |

With OIDC, login requests require the openid scope; scopes such as profile and email should only be requested when features need the corresponding claims. API scopes such as calendar.read or invoice.write should reflect least privilege. A registration permitting a scope does not mean every user is granted that scope; the authorization server still applies consent and policy.

Do not use the Resource Owner Password Credentials grant for new applications. Implicit grant is also not suitable for modern apps; Authorization Code + PKCE is the standard path for interactive clients. Legacy grants should exist only when there is an evaluated and controlled compatibility requirement.

Client permissions must be separated from user permissions. A client allowed to request invoice.read still does not mean every user signing in via that client can read every invoice. Resource servers must verify tokens and enforce business authorization on each resource.

## 6. Redirect URIs and Logout Endpoints

Redirect URIs are a critical part of client registration because authorization codes or authentication results are sent back to these addresses. If URIs are overly broad, attackers can exploit open redirects, spoofed callbacks, or other apps to capture responses.

Principles to apply:

- Register specific URIs for each environment and each application type.
- Strictly match redirect URIs against registered values; avoid wildcards and arbitrary prefix matching rules.
- Use only HTTPS for web callbacks in real environments.
- Never take arbitrary redirect URIs from user-controlled parameters and forward them to the authorization server.
- Protect callback endpoints, verify state, and process authorization codes once.
- For mobile, use platform-recommended redirect URI types bound to the app; do not rely on secrets embedded in the app.

In OIDC registration metadata, an RP can declare a post_logout_redirect_uris list; when sending a logout request, the post_logout_redirect_uri parameter must match a registered address. Providers may have additional logout configurations, so check the exact profile and documentation of the system in use. Logging out of an app, logging out of an OP, and cross-app logout are distinct behaviors; redirect configuration is only one part of that process.

## 7. Per-Client Credentials and Keys

Each confidential client needs dedicated credentials. Sharing a single client secret among a web backend, background services, and multiple environments reduces the ability to contain incidents. When one component is compromised, the organization struggles to revoke its credential individually without breaking the remaining components.

Several client authentication options:

- **Client secret:** easy to deploy, though it must be generated with sufficient randomness, stored in a secret manager, read-restricted, and rotated periodically or upon signs of exposure.
- **Private key JWT:** client signs an assertion with a private key; the authorization server verifies with the registered public key. Private keys must be protected and have a rotation plan.
- **Mutual TLS (mTLS):** client proves certificate possession during TLS connections; requires managing issuance, renewal, revocation, and certificate-to-client mapping.
- **None:** used for public clients; no client secret at the token endpoint. Public clients still require PKCE and other flow validations.

Never write secrets, private keys, authorization codes, access tokens, or refresh tokens into logs, source code, public configuration repos, or error tracking systems. Establish procedures for provisioning, rotation, revocation, and investigation upon credential exposure. Dev secrets must never be used in production; production credentials should not reside on personal developer machines.

## 8. Registration Configuration Examples

The examples below illustrate metadata for two clients with different purposes. These are mock configurations to explain fields; actual authorization servers may require different field names or authentication methods.

Web backend confidential client:

~~~json
{
  "client_id": "calendar-web-prod",
  "redirect_uris": [
    "https://app.example.com/oidc/callback"
  ],
  "grant_types": [
    "authorization_code",
    "refresh_token"
  ],
  "response_types": [
    "code"
  ],
  "token_endpoint_auth_method": "private_key_jwt",
  "scope": "openid profile calendar.read"
}
~~~

SPA public client:

~~~json
{
  "client_id": "calendar-spa-prod",
  "redirect_uris": [
    "https://calendar.example.com/auth/callback"
  ],
  "grant_types": [
    "authorization_code"
  ],
  "response_types": [
    "code"
  ],
  "token_endpoint_auth_method": "none",
  "scope": "openid profile calendar.read"
}
~~~

In both cases, the authorization request must use response_type=code; the SPA must send a PKCE challenge and send the verifier when exchanging the code. For the web backend, client authentication with private key JWT works only if the authorization server has registered the public key and supports this method. Do not copy illustrative configurations verbatim into production without verifying provider capabilities and policies.

If the same feature has staging and dev, create corresponding registrations with each environment's client ID, redirect URI, credentials, issuer, and APIs. Do not add production redirect URIs to a dev registration merely for testing convenience.

## 9. Governing the Client Registration Lifecycle

Client registrations need clear ownership and lifecycles. As application counts grow, old registrations can remain even after applications are retired; stale credentials or uncontrolled redirect URIs become attack surfaces.

A governance process should include:

1. **Registration request:** identify owner, purpose, environment, application type, target APIs, data, and sensitivity level.
2. **Client classification:** determine public vs. confidential based on where it runs and ability to hold credentials.
3. **Minimal configuration:** register only necessary redirect URIs, grants, response types, scopes, and authentication method.
4. **Approval:** responsible reviewers inspect permissions, callbacks, credentials, audience, and security requirements.
5. **Credential provisioning:** generate dedicated credentials per client and environment; store in an appropriate secret vault.
6. **Tracking:** record owner, creation date, purpose, last review date, and configuration changes.
7. **Periodic review:** check scopes, redirect URIs, grants, credentials, and ongoing need; remove unneeded configurations.
8. **Decommissioning:** revoke credentials and grants, disable registration, update dependent systems, and retain necessary audit trails.

Dynamic Client Registration can support creating registrations via API, though this endpoint must be protected by registration policy, administrative permissions, and metadata checks. Do not open arbitrary client registration to any party if the system lacks adequate controls.

## 10. Common Configuration Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using the same client ID and secret for dev, staging, and production | An incident in a weak environment can affect production; hard to revoke individually | Separate registrations and credentials by environment |
| Embedding client secret in SPA or mobile | Secret can be extracted and reused | Register public client, use Authorization Code + PKCE |
| Sharing one registration for web backend and SPA | Difficult to apply proper client authentication, redirects, and grants per type | Separate registrations by trust model |
| Allowing overly broad redirect URIs | Authorization responses can be sent to unintended destinations | Exact matching and callback review |
| Enabling all grant types | Expands attack surface and complicates auditing | Enable only grants truly needed |
| Granting overly broad scopes | Tokens can allow access beyond requirements | Least privilege, clear consent, and API permission checks |
| Using one secret for multiple workloads | Cannot revoke one workload without breaking others | Dedicated credentials per client or workload |
| Lacking an owner and review date | Old registrations can be forgotten | Assign owner, review process, and decommissioning |
| Allowing uncontrolled dynamic registration | Strangers can create clients to abuse the system | Protect endpoint and restrict eligible registrants |

## 11. Comprehensive Example: A Calendar Product Across Three Platforms

A calendar product provides a web backend, an SPA, and mobile apps, with both staging and production environments. Instead of using one shared registration, the operations team defines clients per trust boundary:

| Application | Environment | Client type | Primary flow |
|---|---|---|---|
| Web backend | Staging | Confidential | Authorization Code |
| Web backend | Production | Confidential | Authorization Code |
| SPA | Staging | Public | Authorization Code + PKCE |
| SPA | Production | Public | Authorization Code + PKCE |
| Mobile iOS | Production | Public | Authorization Code + PKCE |
| Mobile Android | Production | Public | Authorization Code + PKCE |
| Calendar sync worker | Production | Confidential | Client Credentials |

Each registration has its own client ID, redirect URI matching the app and environment, minimal scopes, and appropriate authentication method. The calendar sync worker has dedicated credentials and can call only necessary APIs. The SPA and mobile apps have no client secret. The web backend keeps credentials on the server. Staging uses test accounts and test data; production uses production issuer, APIs, and real data per deployment policy.

When mobile iOS is suspected of credential exposure or redirect misconfiguration, operations can revoke the iOS registration and handle the incident separately. Doing so does not force revoking the web backend or worker clients. This is the practical benefit of splitting clients by environment and application type.

## 12. Pre-Deployment Checklist for Clients

Before enabling a client registration, verify:

- [ ] Owner, purpose, application type, and environment are identified.
- [ ] Client ID is dedicated and not shared across boundaries requiring isolation.
- [ ] Client is classified as public or confidential based on runtime environment.
- [ ] No secrets are embedded in SPAs or mobile packages.
- [ ] Redirect URIs and logout URIs are registered specifically for the right environment.
- [ ] Only needed grant types and response types are enabled.
- [ ] Public clients use Authorization Code + PKCE; confidential clients authenticate at the token endpoint using the registered method.
- [ ] Scopes and audiences align with APIs, features, and least privilege.
- [ ] Credentials and keys are stored, rotated, and revoked per policy.
- [ ] Audit logs, responsible owner, review schedule, and client retirement procedures are in place.
- [ ] Production configuration does not depend on test environment secrets or endpoints.

## 13. Key Takeaways

- Client registration is the configuration identifying and constraining how an application interacts with an authorization server or OP.
- Separating registrations by environment limits the scope of incidents, redirects, credentials, consent, and permissions.
- Public clients like SPAs and mobile apps cannot hold client secrets; confidential clients are suitable only when the execution environment can protect credentials.
- Web backends, SPAs, mobile apps, and service-to-service workloads have different trust models and grants; configure according to actual application type.
- Client ID is an identifier, not a secret. Secrets and private keys must be managed individually per client.
- Redirect URIs, grant types, response types, scopes, and client authentication methods must be restricted to actual needs.
- Creating a registration is only one piece of security; organizations must still manage lifecycles, API permissions, sessions, tokens, auditing, and revocation.

When designing client registration, begin by answering three questions: where does the application run and who controls that environment; which APIs must it call with what permissions; and if the application's credentials or configuration are exposed, how narrowly must the impact be contained. These answers guide how clients are separated across environments and application types.

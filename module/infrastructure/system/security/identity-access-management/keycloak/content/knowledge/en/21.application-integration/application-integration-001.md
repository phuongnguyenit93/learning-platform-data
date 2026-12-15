# Choosing an OIDC or SAML Library Suitable for the Platform

## Goals and Context

Keycloak provides a centralized identity platform, but applications still need a component to execute the login protocol and manage application-side state. Choosing the right library helps avoid handling callbacks, tokens, XML signatures, or session lifecycles manually in error-prone ways.

A browser-based application, a server-backed website, a bearer-token-only API, and a SAML enterprise portal do not share the same requirements. Therefore, the first question is not "which library is most popular," but "what role does the application play, where does it run, and which protocol does it need?"

After this lesson, learners can:

- Choose between OIDC and SAML based on actual integration requirements.
- Distinguish between login libraries, session middleware, and API token validation libraries.
- Shortlist candidates for platforms outside the Java/Spring ecosystem.
- Evaluate security capabilities, runtime compatibility, operational support, and library lifecycle.
- Build a small proof of concept to verify Keycloak integration before broad rollout.

## 1. Identify the Application Role Before Choosing a Package

Explicitly document the application type and where the protocol is handled:

| Application Type | Where Login Is Handled | Primary Needs |
|---|---|---|
| Browser-based SPA | Browser or accompanying backend, depending on architecture | Redirects, Authorization Code with PKCE, login lifecycle |
| Server-rendered website | Backend | OIDC client or SAML SP, session cookie, and callback protection |
| Backend for Frontend (BFF) | Dedicated backend serving the frontend | Keeping tokens server-side, creating browser sessions, and calling APIs |
| Data-only API | Resource server | Access token validation and resource authorization |
| Native/desktop application | Application coordinating with the system browser | Public client, PKCE, and platform-appropriate redirects |
| Background service | Non-interactive backend | Client authentication and machine-to-machine token acquisition when authorized |

An API that only accepts bearer tokens does not need to open a login screen on every request. Conversely, a library that only verifies JWT signatures does not constitute a complete OIDC client for a website.

Deployment constraints should also be recorded:

```text
Runtime and version in use
Whether a backend exists to protect credentials
Web framework and session storage mechanism
Node count, load balancer, and reverse proxy
Tenant/realm requirements
Login and logout flows to support
```

A client secret is only appropriate for a component capable of safeguarding secrets. Never place secrets in a JavaScript bundle, frontend source code distributed to users, or public configuration files.

## 2. Choose the Protocol Based on the Integration Contract

### 2.1. When OIDC Is Typically a Favorable Starting Point

OIDC fits when an application needs OAuth 2.0-based login and subsequent API calls using access tokens. Modern web, mobile, and backend ecosystems generally provide libraries for Authorization Code, PKCE, discovery, and ID token validation.

In the OIDC model, the logging-in application is the Relying Party or client; Keycloak acts as the OpenID Provider. An API receiving access tokens is a resource server. A single program may fulfill multiple roles, but the library and configuration for each role must still be defined separately.

Do not confuse OAuth 2.0 client credentials with user login. A service obtaining a token using its own credentials does not automatically possess an end-user identity.

### 2.2. When SAML Is the Appropriate Requirement

SAML is typically chosen when an application or partner already has a SAML SSO contract using metadata, an entity ID, an Assertion Consumer Service, and requirements for assertions, signatures, or certificates.

The application usually acts as the Service Provider (SP); Keycloak acts as the Identity Provider (IdP) in that federation link. If Keycloak in turn federates with another IdP, the role on each link must be evaluated separately.

SAML Web Browser SSO provides an authentication result for the application to establish a session. Do not assume you can take a SAML assertion received at the callback and use it as a bearer access token for every REST API. If the application also needs API access, a mechanism for that part must be designed explicitly.

### 2.3. Brief Decision Guide

| Condition | Direction to Consider |
|---|---|
| New application, free to choose protocol, and needs to call APIs | OIDC is the first candidate to evaluate |
| Partner requires SAML metadata and ACS | Choose a suitable SAML SP library |
| Legacy application already has a maintained SAML module | Evaluate the existing module and its ability to connect to Keycloak before replacing it |
| New frontend, but organization has a legacy SAML system | Consider a broker or backend; do not force the SPA to handle XML assertions directly |
| API only needs to validate access tokens | Choose a resource server component; do not select solely by login capability |

The final decision must be based on partner requirements, operational team capability, and verified features, rather than treating one protocol as a universal answer for every system.

## 3. Distinguish Library Layers

A package with "JWT", "OAuth", or "SSO" in its name does not prove it meets all requirements.

| Component Type | Typically Provides | Areas Requiring Further Clarification |
|---|---|---|
| JOSE/JWT library | JWS/JWE/JWK/JWT handling | Does not independently provide full OIDC login, session, or logout flows |
| OAuth/OIDC client | Discovery, authorization requests, flow-based token exchange, related validation | How session, cookies, callbacks, and framework integration work |
| Login middleware | Challenge/callback integration, session, and framework authentication mechanisms | Actual protocol capabilities and security defaults |
| SAML toolkit/SP | Metadata, AuthnRequest, Response/Assertion handling | Signatures, replay cache, session, bindings, and logout requiring configuration |
| Resource server middleware | Validation of access tokens received at the API | Business authorization, tenant, and specific resource checks |
| Framework wrapper | Attaches an underlying library to the framework lifecycle | Lifecycle of both the wrapper and the underlying library |

A solid underlying library paired with an unmaintained wrapper can still be difficult to operate. Conversely, a minimal wrapper that forces disabling validation for compatibility is also unacceptable.

Prefer components with clear boundaries of responsibility. Do not hand-roll a "minimal OIDC client" with a few HTTP calls and token decoding when a suitable library already supports the required protocol checks.

## 4. Selected Candidates by Platform

The table below is a starting point for building an evaluation shortlist, not a guarantee that every version is suitable. Before use, verify releases, security policies, runtimes, and documentation for the exact version branch.

| Platform/Role | Candidate to Evaluate | Points to Verify |
|---|---|---|
| Browser SPA integrating with Keycloak | `keycloak-js` | Public client, PKCE, token lifecycle, and browser cookie restrictions |
| Server-side JavaScript/TypeScript | `openid-client` | Runtime, module system, major version API, and session integration |
| Python web using OIDC | Authlib | Framework integration, callbacks, and server-side session |
| ASP.NET Core web using OIDC | `Microsoft.AspNetCore.Authentication.OpenIdConnect` | Framework version, cookie session, claim mapping, and provider configuration |
| Node.js using SAML SP | `@node-saml/node-saml` | Bindings, validation, request correlation, replay, and multi-node caching |
| Python using SAML | PySAML2 | SP role, XML/crypto dependencies, metadata, and framework integration |
| PHP using SAML SP | SimpleSAMLphp | SP deployment, metadata, session, and application integration API |

Official sources for each group:

- [Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter) describes the browser adapter, Authorization Code, PKCE, and third-party cookie limitations.
- [openid-client](https://github.com/panva/openid-client) provides OAuth/OIDC APIs for supported JavaScript runtimes; verify ESM, Web Crypto, and Fetch requirements for the chosen version.
- [Authlib Web Clients](https://docs.authlib.org/en/stable/oauth2/client/web/index.html) provides integrations such as Flask, Django, and Starlette.
- [Microsoft OIDC Web authentication](https://learn.microsoft.com/en-us/aspnet/core/security/authentication/configure-oidc-web-authentication) describes the OIDC handler alongside cookies for ASP.NET Core web applications.
- [Node-SAML](https://github.com/node-saml/node-saml) describes a framework-agnostic SAML processor and its validation options.
- [PySAML2](https://github.com/IdentityPython/pysaml2) is a SAML 2 implementation for Python; [SimpleSAMLphp SP QuickStart](https://simplesamlphp.org/docs/stable/simplesamlphp-sp.html) describes deploying PHP in the Service Provider role.

A framework may have plugins that wrap these libraries underneath. When evaluating a plugin, trace the actual dependencies and pinned versions; do not only read the plugin's landing page.

Not every application is required to use an adapter named Keycloak. Standard protocol-compliant libraries can integrate with Keycloak, provided they support the right features and are properly configured and thoroughly verified.

## 5. Mandatory Criteria for OIDC Candidates

### 5.1. Login Flow and Callback Validation

For interactive login, a typical selection profile should require:

- Authorization Code and PKCE with the `S256` method.
- A mechanism correlating the callback with the initial request, including state and nonce per the flow/configuration used.
- Validation of issuer, signature, audience, expiration, and ID token conditions per the specification.
- Discovery from a pre-configured trusted issuer.
- JWKS cache and key rotation handling without disabling signature verification.
- Exact registered callback URIs and clear error handling flows.

Current OAuth security best practices prioritize protecting the code flow and avoiding the password grant where the application directly collects user passwords. See [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html).

Do not evaluate a library solely on the "valid password login succeeds" case. You must prove that callbacks with invalid correlation, tokens with a wrong issuer, or invalid codes are rejected.

### 5.2. Application Sessions and Tokens Have Separate Lifecycles

An OIDC library can handle the protocol, but the application still must decide:

- Which cookie represents the local session, with appropriate protective attributes?
- Are tokens kept on the backend or in the browser runtime?
- What component is responsible for refreshing tokens and handling refresh failures?
- How does local logout differ from logout at Keycloak?
- Is RP-Initiated Logout or back-channel logout needed, and does the library support it properly?

Do not persist tokens in durable storage merely for demo convenience without evaluating XSS risks and data lifecycles. With a BFF, keeping tokens on the server shifts the risk profile; cookies and CSRF still require proper design.

A library advertising a silent SSO feature does not guarantee that feature works across all browsers. It must be tested on real browsers under their respective cookie and tracking protection policies.

### 5.3. Distinguish ID Tokens and Access Tokens

The ID token helps the client process the authentication result. The access token serves API access according to the resource server's audience and contract. Choose a library capable of keeping these two roles distinct, rather than just returning a "user" object and ignoring API protection.

Displaying roles in the frontend does not replace permission checks at the API. Successful login also does not automatically grant access across all tenants or data.

## 6. Mandatory Criteria for SAML Candidates

SAML requires more than an XML parser. The selection profile should specify:

| Requirement Group | Questions to Answer |
|---|---|
| IdP trust | Where do metadata and signing keys come from? How are certificates rotated? |
| Signatures | Does the library verify the exact element used as identity data? |
| Recipient scope | Does it validate issuer, audience, and recipient/destination per the profile in use? |
| Timing | Does it enforce validity windows and bounded clock skew? |
| Request correlation | Does SP-initiated login bind the response to the generated AuthnRequest? |
| Replay protection | Are used assertion or request IDs tracked? Is the cache shared across multiple nodes? |
| XML | How do the parser and signature validation defend against related XML vulnerability classes? |
| Session/logout | Does it support the required bindings and SLO type? |

Message, signature, and protocol processing checks are detailed in the [OWASP SAML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html).

Do not extract NameID or Attribute values from arbitrary XML before the library has verified the message per the profile. Finding a valid signature somewhere in the document does not guarantee that the element read by the application is the protected element.

### 6.1. SP-Initiated and IdP-Initiated Are Two Different Requirements

With SP-initiated SSO, the application generates an AuthnRequest and can require the response to answer that exact request. With IdP-initiated SSO, there is no same correlation chain from an SP request; it must be intentionally supported and evaluated with corresponding controls.

Do not disable `InResponseTo` checking just to make an unsolicited response start working. Define the login model, replay protection, and appropriate cache instead. Node-SAML is an example of a library offering options for these decisions; defaults and APIs must be read for the actual version used.

### 6.2. SAML Certificates Differ from HTTPS Certificates

Certificates used to trust SAML signatures and TLS certificates for the website serve different roles. Rotating one type does not automatically update the other.

The candidate library must allow operating key/certificate rotation according to the organization's planned process, including a transition period if needed. Do not hardcode a certificate in source code and treat it as a permanent configuration.

## 7. Evaluating Compatibility and Maintenance Lifecycle

A package that is protocol-compliant may still be unsuitable for the operational environment.

Points to check:

- Minimum runtime version and runtime branches supported by the project.
- ESM/CommonJS for JavaScript, sync/async and framework integrations for Python, or .NET framework version.
- XML/cryptographic dependencies, container images, and OS platforms if choosing a SAML toolkit.
- How session, state, nonce, request ID, and replay cache are stored in a multi-node environment.
- Migration documentation between major versions and how configurations are updated.
- Security policy, advisories, patch release cadence, and ability to upgrade transitive dependencies.
- License and usage terms per organizational requirements.

Do not use repository star counts as a substitute for maintenance health. Nor treat "works with an older Keycloak version" as proof of compatibility with the deployed version.

Protocol certification, where available for the exact product and profile, is useful evidence of interoperability. It does not replace checking application configuration, actual dependencies, or current security advisories.

Two libraries with similar names may belong to two different development forks/branches. Record the exact package name, official repository, major version, and evaluation date to avoid installing the wrong package or following documentation for the wrong version.

## 8. Integration Testing with a Minimal Keycloak Configuration

### 8.1. With OIDC

Start from the realm's trusted issuer. Keycloak publishes discovery at:

```text
https://id.example.test/realms/workforce/.well-known/openid-configuration
```

Discovery provides endpoint information and protocol capabilities; see the [Keycloak OIDC endpoints guide](https://www.keycloak.org/securing-apps/oidc-layers).

Prepare values according to the application contract:

```text
Issuer: https://id.example.test/realms/workforce
Client ID: portal-web or portal-spa depending on architecture
Redirect URI: specific callback URL of the application
Client authentication: based on credential protection capability
Flow: Authorization Code
PKCE: S256
Login scopes: openid and only truly needed scopes
```

Do not accept an arbitrary issuer or discovery URL from a request to dynamically instantiate a client. With multi-tenant/multi-realm setups, maintain an allowlist of permitted issuers and a trusted configuration selection mechanism.

A minimal example with the browser candidate `keycloak-js`:

```javascript
import Keycloak from 'keycloak-js';

const identityClient = new Keycloak({
  url: 'https://id.example.test',
  realm: 'workforce',
  clientId: 'portal-spa'
});

await identityClient.init({
  onLoad: 'login-required',
  pkceMethod: 'S256'
});
```

This snippet only illustrates the shape of browser adapter integration. Public client, redirect URI, and web origins must be configured appropriately in Keycloak; downstream APIs still must validate access tokens and enforce permissions. If choosing a BFF, the OIDC client resides on the backend using the corresponding library.

### 8.2. With SAML

Prepare:

```text
Stable SP entity ID
Application ACS URL
Trusted IdP entity ID and metadata from Keycloak
Bindings used for requests and responses
Signing/encryption requirements per contract
NameID and attribute mapping
Logout endpoint and binding if needed
```

Exchange metadata in a verified manner, verify public URLs behind reverse proxies, and ensure the ACS route is properly handled by the library. Do not write an endpoint that merely BASE64-decodes input and treats discovered attributes as an authenticated user.

## 9. Use a Small PoC to Make an Evidence-Based Decision

The PoC should include both success cases and rejection cases. The table below lists suggested verification criteria; this lesson does not run the libraries against a specific system.

| Scenario | Evidence to Collect |
|---|---|
| Normal login | Identity, issuer, and application session are established correctly |
| Callback with wrong state or request correlation | No login session is created |
| Token/assertion with wrong issuer or audience | Rejected |
| Expired token/assertion | Rejected according to defined clock skew limits |
| Replayed response or code | Anti-replay behavior matches profile and configuration |
| Keycloak key/certificate rotation | Verification can continue according to the transition plan |
| Callback hitting a different node | State is not lost and correlation checks are not bypassed |
| User lacking permissions | Login may succeed, but API still rejects unauthorized operations |
| Logout | Local session and Keycloak session behave as required |
| Browser blocks third-party cookies | Fallback behavior or acceptable limitation is established |
| Keycloak temporarily unavailable | Errors are handled cleanly without failing open |

Beyond technical outcomes, record the amount of custom configuration, glue code, and operational effort required. A library that saves a few lines of callback code but makes certificate rotation or runtime upgrades difficult can incur much higher costs later.

## 10. Documenting the Library Selection Decision

A brief decision record can follow this structure:

```text
Application and runtime:
Role: browser client / server client / resource server / SAML SP
Protocol and flow:
Library, package, major version:
Official documentation referenced:
Mandatory security requirements:
PoC results and remaining limitations:
Management of sessions, secrets, keys, and caches:
Owner responsible for upgrades and advisory tracking:
```

For example, a reasonable conclusion is choosing a framework's OIDC middleware for a server-backed website because it satisfies code flow, PKCE, cookie sessions, and verified callback checks. For a PHP application mandating SAML, an SP toolkit with clear metadata and certificate rotation workflows may be a better fit.

A good choice matches the application's role, properly supports the protocol, and can be operated long-term with verified checks. Keycloak serves as the identity platform; the library helps the application participate in the protocol correctly, while the application remains responsible for session management and protecting data according to actual permissions.
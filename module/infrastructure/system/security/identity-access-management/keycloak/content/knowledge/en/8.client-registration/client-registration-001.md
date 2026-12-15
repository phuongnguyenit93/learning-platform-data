# OIDC Clients and SAML Clients

For an application to use Keycloak as a centralized login provider, that application must be registered as a client in a realm. The client type determines the protocol that the application and Keycloak use to exchange login requests, authentication results, and user information.

Two common options are OpenID Connect, often abbreviated as OIDC, and SAML 2.0. Both can support single sign-on, but they differ in protocol roles, message formats, endpoints, key management, and how the application continues accessing resources after login.

## 1. Lesson Objectives

After this lesson, you will be able to:

- Determine which component an OIDC client or SAML client should represent.
- Explain the relationship between Keycloak and the application in each protocol.
- Distinguish between client ID, redirect URI, SAML Entity ID, and ACS URL.
- Prepare a minimal, controlled registration configuration regarding flows, keys, and transmitted data.
- Choose a protocol based on application capabilities and integration needs.
- Verify critical trust conditions before considering a login successful.

This lesson uses web applications and APIs as examples, independent of language or framework. Item names in the Admin Console may vary between versions; the content focuses on configuration meaning and the results that need to be verified.

## 2. What Does a Client in Keycloak Represent?

A realm can serve multiple applications:

```text
Realm: company
  |
  +-- OIDC Client: employee-portal
  +-- OIDC Client: warehouse-web
  +-- SAML Client: legacy-expense
  +-- Client for permission/API model: orders-api, if needed by the architecture
```

A client is the registration of a component participating in an integration with Keycloak. The registration defines how that component is identified, which protocol is used, which endpoints are trusted, which flows are allowed, and what data can be received.

You should not use a single shared client for all applications just because they are in the same realm. When applications have different callbacks, owners, trust levels, or credential management mechanisms, using separate clients helps reduce the blast radius and clarifies governance.

There is also no mandatory rule that every API verifying a JWT must have a client performing interactive login. In some architectures, a client is created for an API to manage client roles or audiences; the API still acts as a resource server and does not need to open a login page itself. You must distinguish the component's role from the configuration object created in Keycloak.

## 3. Roles of Parties in OIDC and SAML

### With OIDC

Keycloak acts as the OpenID Provider and provides the related authorization server functions. The application wishing to log users in acts as the OIDC client, also known as the Relying Party.

```text
User and browser
  -> OIDC Application / Relying Party
  -> Keycloak / OpenID Provider
```

OIDC builds on OAuth 2.0 to provide an identity layer. OAuth 2.0 focuses on resource access authorization; OIDC adds mechanisms for the client to receive and verify user authentication results.

### With SAML

Keycloak typically acts as the Identity Provider, abbreviated as IdP. The application using SAML login acts as the Service Provider, abbreviated as SP.

```text
User and browser
  -> SAML Application / Service Provider
  -> Keycloak / Identity Provider
```

A SAML client registered in Keycloak represents the SP that Keycloak will trust and send authentication results to.

Keycloak can also federate with an external IdP using identity brokering. That is a configuration on the other side of the integration: configuring an application as a SAML client does not mean you are configuring an external SAML IdP for the realm.

## 4. High-Level Comparison

| Criterion | OIDC Client | SAML Client |
|---|---|---|
| Role of login application | Relying Party / OIDC client | Service Provider |
| Role of Keycloak | OpenID Provider | Identity Provider |
| Primary authentication data | ID token and related protocol information | SAML assertion in the response |
| Common formats | JSON, JWT, and HTTP parameters | XML |
| Illustrative flow | Authorization Code with PKCE depending on application type | SP-initiated SSO via AuthnRequest and SAML Response |
| Application identifier | Client ID | SP Entity ID, often used as the SAML client ID in Keycloak |
| Result receiving endpoint at application | Redirect URI / callback | Assertion Consumer Service URL, abbreviated as ACS |
| Discovery configuration | OIDC discovery document | SAML metadata |
| Key management | OP signing keys, JWKS; client credentials if applicable | IdP/SP certificates and signing keys per configuration |
| API access | Access token per OAuth/OIDC architecture | An SSO assertion is not inherently a typical API access token |
| Token refresh | May have a refresh token if the flow and policy permit | No direct equivalent refresh token mechanism within SAML SSO |
| Logout | OIDC/logout mechanisms supported by Keycloak and the client | SAML Single Logout when both parties support and configure it appropriately |

OIDC is not only for new applications, and SAML is not only for legacy applications. Product protocol capabilities, contractual requirements, and operational readiness are the basis for selection.

## 5. OIDC Clients: Core Configurations

### 5.1. Client ID

The Client ID identifies the application within the realm. For example:

```text
employee-portal
```

The Client ID is typically transmitted in protocol requests, so it is not a secret. Do not assume that knowing the client ID is enough to impersonate a confidential client; client authentication is a separate configuration layer.

If an application has development, testing, and production environments, there should be separate registrations and credentials following the designed environment boundaries. Do not reuse the same secret across all environments just to reduce configuration count.

### 5.2. Redirect URI

The Redirect URI is where Keycloak is allowed to send the browser back after the corresponding protocol step. For example:

```text
https://portal.example.internal/oidc/callback
```

The application sends the redirect URI in the request; Keycloak must validate it against the registered list. Registering overly broad URIs can create opportunities to direct login results to unintended endpoints.

Prefer specific callbacks. If patterns or multiple callbacks are needed, restrict them according to deployment capabilities and verify each case. Do not copy a broad wildcard from development to production.

The Redirect URI, the application's base URL, and the post-logout URL serve different purposes. Entering the home page URL does not guarantee that callbacks or logout are configured properly.

### 5.3. Secret-Keeping Capability and Client Authentication

Applications that can securely hold credentials on a server can use an appropriate client authentication mechanism. An application running entirely in a browser or distributed to user devices should not be considered capable of keeping a shared secret confidential.

| Application Type | Typical Design Direction |
|---|---|
| Web with backend holding credentials | Authorization Code, appropriate client authentication, and PKCE per policy |
| Browser application with no place to hold a secret | Public client, Authorization Code with PKCE, and appropriate browser configuration |
| Native application | Public client, Authorization Code with PKCE, and platform-appropriate callback |
| Background service with no interactive user | Client credentials if appropriate, service account, and separately granted permissions |

A secret embedded in JavaScript, a desktop app, or an installer package does not become secure because it is obfuscated. PKCE helps protect the authorization code exchange in the flow; it does not turn a public client into a secret keeper.

### 5.4. Enable Only Required Capabilities

A web client using Authorization Code does not necessarily need unrelated grants or capabilities. A service account also does not need to be enabled just because an application has a backend.

Client registration should clearly define:

- Whether interactive login is used.
- Whether a service account is used.
- Which additional grants or capabilities are permitted.
- Which PKCE and client authentication mechanisms are required.
- Related limits or client policies.

Do not enable every capability just to avoid making decisions. Every added token issuance path is a path that must be tested and operated.

### 5.5. Web Origins and CORS

For integrations with browser-based requests, configure allowed origins based on actual needs. An origin typically consists of scheme, host, and port, not the callback path.

For example:

```text
Origin:       https://portal.example.internal
Redirect URI: https://portal.example.internal/oidc/callback
```

CORS does not authenticate users and does not replace redirect URI validation. An API must still verify the token and permissions even when the request comes from an allowed origin.

## 6. Illustrative OIDC Flow

With Authorization Code and PKCE:

```text
1. The user opens employee-portal.
2. The application creates request binding data, state, and PKCE.
3. The browser is directed to Keycloak's authorization endpoint.
4. Keycloak authenticates the user according to the realm policy.
5. Keycloak redirects the browser back to the registered callback, along with a code.
6. The client exchanges the code at the token endpoint, with PKCE data and client authentication if applicable.
7. The client verifies the result per protocol and creates the application session state.
8. When calling an API, use an access token appropriate for that API.
```

The application must protect the binding between request and response. `state`, PKCE, and `nonce`, when used, have specific purposes and must be generated, stored, and validated properly according to the flow with the protocol library.

Do not treat the presence of a `code` parameter in the callback as proof that the user is authenticated. The client must still complete the exchange and verify the result.

### Three Token Types Are Not Interchangeable

| Token Type | Primary Purpose in Typical Architecture |
|---|---|
| ID token | Provides the authentication result to the OIDC client per the protocol contract |
| Access token | Grants access to a resource server/API within the granted scope |
| Refresh token | Requests new tokens per session and policy, if issued |

An ID token has an `aud` targeted at the client receiving the authentication result. An access token needs an audience and scope appropriate for the API. Do not use an ID token to call an API just because it is also a signed JWT.

## 7. SAML Clients: Core Configurations

### 7.1. SP Entity ID and Client ID

The SP Entity ID is the identifier of the Service Provider in SAML exchanges. In Keycloak, the client ID of a SAML client typically needs to match the Entity ID used by the SP.

For example:

```text
https://expense.example.internal/saml/metadata
```

An Entity ID may take the form of a URL, but its primary function is an identifier; you should not assume that every Entity ID is an endpoint for receiving logins.

The SP's Entity ID is also distinct from Keycloak's IdP Entity ID. Both sides need to know each other's exact identifier via configuration or metadata.

### 7.2. ACS URL

The ACS is the endpoint the SP uses to receive and process the SAML Response. For example:

```text
https://expense.example.internal/saml/acs
```

The ACS is not an arbitrary home page or login page. If the wrong endpoint is entered, the browser may reach the right domain, yet the application cannot process the authentication result.

The assertion-receiving endpoint must be restricted to match the registered SP. Do not allow a request to send the response to an arbitrary address simply because that request contains a known Entity ID.

### 7.3. Binding

SAML has multiple bindings that define how messages are transported over HTTP. In a browser SSO configuration, you may encounter HTTP-Redirect for requests and HTTP-POST for responses, depending on both parties' capabilities.

The configuration must be agreed upon between the IdP and SP. HTTP-POST does not mean the message is automatically encrypted; transport protection still requires HTTPS, and assertion encryption is a separate configuration.

### 7.4. NameID and Attributes

NameID is the representation of the subject identifier in the assertion according to an agreed format. The SP may require a specific format or use a dedicated attribute as the user linkage key.

You must decide:

- Which identifier is stable within the scope of the integration.
- Whether changing an email or username affects account linkage.
- Whether an SP-specific identifier is needed.
- Which attributes actually need to be transmitted.

Do not use email as an immutable key without analyzing the possibility of address changes or reuse. Also, do not arbitrarily change NameID after the SP has already established data relationships with users.

### 7.5. Signing and Encryption

Both sides need to agree on:

- Whether the SP signs the AuthnRequest and whether the IdP requires that signature.
- Which policy governs signing the response, the assertion, or both.
- Which IdP certificate the SP trusts to verify signatures.
- Whether the assertion is encrypted and whether the SP has the corresponding decryption key.

Signatures help verify origin and integrity within the established trust mechanism. Encryption protects the content for the recipient. The two mechanisms serve different purposes and do not replace checks for audience, destination, time conditions, or request binding.

A public certificate used for verification is not a private key. Do not put IdP or SP private keys into shared documentation, repositories, or support tickets.

## 8. Illustrative SAML Flow

With SP-initiated SSO:

```text
1. The user accesses legacy-expense.
2. The SP creates an AuthnRequest and stores request binding information.
3. The browser forwards the request to Keycloak IdP using the configured binding.
4. Keycloak authenticates the user according to the realm policy.
5. Keycloak creates a SAML Response containing the assertion and protects it per configuration.
6. The browser forwards the response to the SP's ACS.
7. The SP verifies all trust conditions and protocol constraints.
8. The SP creates an application session for the linked user.
```

The SP should not treat an XML document containing a username field as proof of login. It requires a trusted SAML library and complete verification configuration.

Typical checks include:

- The Issuer matches the trusted IdP.
- The signature is valid against the trusted key and agreed signing policy.
- The Audience matches the SP.
- The Destination, Recipient, and receiving endpoint match.
- Time conditions and clock skew are reasonably bounded.
- Request binding, such as `InResponseTo`, in flows requiring binding.
- Replay protection and appropriate subject confirmation handling.

Do not write your own custom XML parser and signature checker just to "read the assertion." Verification must bind the signature to the exact data being consumed, avoiding accepting an XML portion that is not protected as expected.

### IdP-initiated SSO Is a Special Case

Some applications support initiating login from the IdP side without a preceding AuthnRequest. This flow has different conditions and limitations regarding request binding.

Enable it only when the SP and integration policy allow, and test it separately. Do not disable request-binding checks for the SP-initiated flow just to make an IdP-initiated configuration work.

## 9. Discovery and Metadata

Both protocols have configuration publication mechanisms to reduce errors when copying endpoints and keys.

For example, with Keycloak having base URL `https://sso.example.internal` and realm `company`:

```text
OIDC discovery:
https://sso.example.internal/realms/company/.well-known/openid-configuration

SAML IdP metadata:
https://sso.example.internal/realms/company/protocol/saml/descriptor
```

The base URL must reflect the actual hostname and context path of the deployment. If Keycloak sits behind a reverse proxy, a consistent public URL must be configured; do not let applications receive unreachable internal issuers or endpoints.

### With OIDC Discovery

Discovery provides information such as issuer, authorization endpoint, token endpoint, and JWKS URI depending on server capabilities.

Clients should use a trusted configuration source, verify the issuer, and handle key rotation via library-supported mechanisms. Do not load a user-supplied discovery URL and blindly trust every returned issuer.

### With SAML Metadata

Metadata can describe Entity IDs, endpoints, bindings, and certificates. There is IdP metadata for the SP to learn about Keycloak, and SP metadata for the IdP to learn about the application.

Importing metadata is a convenience step, not a guarantee that every setting is appropriate. After importing, you must still verify ACS, Entity ID, signing policy, NameID, logout, and transmitted attributes.

Public metadata can contain certificates and endpoints, but its source must be verified. Tampered metadata can cause an application to trust the wrong key or send messages to the wrong destination.

## 10. Attributes, Roles, and Application Permissions

Both OIDC and SAML clients can receive user data and roles through appropriate mappers.

| Need | OIDC | SAML |
|---|---|---|
| Profile data | Claim in token or corresponding output | Attribute in assertion |
| User identifier | Issuer and subject per configuration | IdP plus NameID or agreed identifier attribute |
| Roles | Role claim via mapper | Role attribute via mapper |
| Permission scope | Client scope, role scope, and related mappers | Corresponding mappers and integration configuration |
| Business enforcement | Verified by API or application | Verified by SP or application |

Do not assume an application understands a role simply because Keycloak issued it. The contract must specify claim or attribute names, single- vs. multi-value format, namespaces, and permission semantics.

For example, `reader` in the orders application does not automatically have the same meaning as `reader` in the finance application. Dumping all roles into a single client-agnostic attribute can cause applications to misinterpret scope.

For multi-tenant systems, an action role still needs to be accompanied by membership and resource tenant checks. Choosing OIDC or SAML does not inherently provide data isolation between tenants.

## 11. Single Sign-On Does Not Mean Identical Application Sessions

Keycloak has its own session, and each application may have its own separate session. When a user already has a valid SSO session at Keycloak, a second application can complete authentication without prompting for credentials again, subject to session policies and conditions.

```text
Keycloak session
  +-- employee-portal session
  +-- legacy-expense session
  +-- token or session of another application
```

Logging out of one application does not necessarily terminate the Keycloak session or every other application. Conversely, terminating the Keycloak session does not guarantee that every application managing its own session has received and properly processed the notification.

### With OIDC

You must check which logout capabilities are used, endpoints, post-logout redirects, and client notification mechanisms if any. Issued access tokens have their own expiration or revocation mechanisms depending on the architecture.

### With SAML

Single Logout requires corresponding support and configuration at both the IdP and SP, including endpoints, bindings, signatures, and related session information. Do not enable an option and assume every SP supports it fully.

Test both the case where a user has multiple applications open simultaneously and the case where an application fails to receive the logout notification.

## 12. Choose OIDC or SAML?

| Situation | Direction to Consider |
|---|---|
| Application supports OIDC well and needs API and OAuth model integration | OIDC is usually the appropriate choice |
| Enterprise product only provides SAML SSO | Use SAML per the SP's contract |
| Native or browser application with supported modern flows | Evaluate OIDC with PKCE and an appropriate client model |
| Partner has a specific metadata set and SAML requirements | Evaluate SAML along with key, NameID, and logout requirements |
| Background service needs to call an API without a user | Evaluate OAuth client credentials and service account; do not treat SAML browser SSO as a direct replacement |
| Both protocols are supported | Compare libraries, verification capabilities, key operations, logout, and data contracts |

Do not choose simply because "JWT is easier to read than XML" or "SAML has certificates so it's more secure." Security depends on the chosen flow, verification conditions, endpoint restrictions, key management, and how the application enforces permissions.

Nor is it necessary to force every application in a realm to use the same protocol. Keycloak can provide a centralized authentication experience while each application uses the protocol suited to it.

## 13. An Auditable Client Registration Process

### Step 1: Gather the Application Contract

Before creating a client, you need to know:

```text
Application name and owner
Deployment environment
Supported protocols
Application role: RP, SP, resource server, or background service
Public URL and result-receiving endpoint
Capability to hold credentials or private keys
User identifier to use
Roles and attributes actually needed
Session and logout requirements
```

Do not take another client configuration and just rename it without checking environment-dependent fields and trust levels.

### Step 2: Choose the Right Protocol and Identifier

For OIDC, agree on the client ID and permitted flows. For SAML, cross-check the client ID against the SP Entity ID and SP metadata.

If changing the protocol of a live integration, treat it as a contract migration plan. Do not view OIDC and SAML as two packaging formats that can be swapped without impacting the application.

### Step 3: Restrict Endpoints

Register callbacks, ACS, logout, and origins for their exact purposes. Separate development endpoints from production according to designed environment boundaries.

HTTPS and public hostnames must be consistent with the application and Keycloak configuration behind any proxy.

### Step 4: Configure Trust and Credentials

For OIDC, configure client authentication if needed, PKCE, and trust in Keycloak's signing keys. For SAML, configure certificates, signing, encryption if used, and trust conditions at the SP.

Plan credential and key rotation before they become unowned operational dependencies.

### Step 5: Limit Data

Select only necessary mappers, scopes, and roles. Do not transmit the entire profile, all groups, or the full permission catalog just because the application can ignore unused parts.

### Step 6: Test Both Success and Failure

Test valid login, unauthorized users, wrong endpoints, wrong-audience tokens/assertions, expiration, and logout. Evidence must confirm that the application properly validated the protocol, not just that the browser redirected successfully.

## 14. Key Management and Configuration Changes

### OIDC

Clients must handle Keycloak's signing keys via JWKS and appropriate library mechanisms. During key rotation, avoid situations where the client only knows a manually copied key and rejects all new tokens.

If a client uses a secret or private key to authenticate, it must have an owner and a corresponding rotation process. Client credentials are different from the keys Keycloak uses to sign ID tokens or access tokens.

### SAML

The SP and IdP must agree on how to update certificates and the transition period when changing keys. An SP that only trusts the old certificate can stop logging users in as soon as the IdP switches to a new signing key.

Do not fix this by disabling signature verification. Update trust sources according to plan and verify metadata, certificates, and live messages.

### Changing Identifiers and Endpoints

Changing the client ID, Entity ID, issuer, callback, or ACS can break linkage and verification. These fields must be managed as integration contracts, with dependency assessments and transition plans.

Changing a user's email or username must also be tested if the application uses either field to match accounts.

## 15. Common Integration Errors

| Symptom | Causes to Check |
|---|---|
| OIDC redirect rejected | Actual URI does not match registration, wrong scheme/host/path, or proxy misconfiguration |
| OIDC code exchange fails | Invalid client ID, client authentication, PKCE, redirect URI, or code |
| API rejects token after OIDC login | Wrongly using ID token, wrong audience, missing role, or token no longer valid |
| SAML reports client/SP not found | Entity ID does not match client ID or request arrived at wrong realm |
| SAML response reaches an unhandled page | ACS or binding does not match SP capabilities |
| SAML reports signature error | Wrong certificate, mismatched signing policy, rotated key, or invalid message |
| SAML reports audience/recipient error | Mismatched Entity ID, ACS, or receiving conditions |
| Login succeeds but creates duplicate accounts | Unstable identifier rules or account linkage |
| One app logs out, another keeps its session | Logout integration and application sessions not fully handled |
| Test environment works, production fails | Public URL, proxy, credentials, metadata, or endpoints not properly separated |

Do not disable time, audience, signature, or request-binding checks just to bypass configuration errors. Identify the mismatched field and fix the contract on both sides.

## 16. Two-Client Comparison Lab

In a test realm, prepare a sample OIDC application and a SAML SP capable of standard verification.

| Step | OIDC | SAML |
|---|---|---|
| 1 | Create client and register specific callback | Create client matching SP Entity ID and ACS |
| 2 | Configure flow, PKCE, and appropriate client authentication | Configure binding and signing policy |
| 3 | Use discovery to determine endpoints and keys | Exchange metadata in the right IdP/SP direction |
| 4 | Agree on minimal subject and claims | Agree on minimal NameID and attributes |
| 5 | Log in and verify ID token per protocol | Log in and verify response/assertion |
| 6 | Call API with appropriate access token if applicable | Create SP session; do not use assertion as an arbitrary API token |
| 7 | Test wrong callback or audience | Test wrong ACS, audience, or time conditions |
| 8 | Test logout and concurrent sessions | Test SLO and concurrent sessions |
| 9 | Practice planned key/credential rotation | Practice planned certificate update |

Use test accounts and test data. Do not send real tokens, assertions containing personal data, or private keys to public analysis tools.

After each step, record evidence on both Keycloak and the application side. A successful authentication event at Keycloak alone is not sufficient proof that the SP/RP verified it properly or applied the right business permissions.

## 17. Self-Assessment Questions

1. In a SAML application integration with Keycloak, which party is the SP and which is the IdP?
2. Is an OIDC Client ID a secret? What different problem do client credentials solve?
3. To what extent do Redirect URI and ACS URL serve similar roles, and why are they not arbitrarily interchangeable?
4. Why should a browser application not hold a shared client secret?
5. How do an access token and an ID token differ in their intended consumers?
6. How does a SAML Entity ID differ from an assertion-receiving endpoint?
7. What errors does metadata help reduce, and why is importing metadata insufficient to complete verification?
8. What conditions should an SP check besides the response containing a username?
9. Why does logging out at Keycloak not automatically prove that all application sessions have ended?
10. When both OIDC and SAML are supported, what operational factors should influence the choice?

Both OIDC clients and SAML clients are trust contracts between applications and Keycloak. Choose the protocol based on integration capabilities, declare exact identifiers and endpoints, limit the issued data, and perform complete verification in the receiving application. Proper client registration is the foundation for reliable single sign-on and ensures downstream authorization layers receive trustworthy inputs.
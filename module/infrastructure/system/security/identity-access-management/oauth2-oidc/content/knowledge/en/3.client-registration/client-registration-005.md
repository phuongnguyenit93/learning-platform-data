# Grant Type, Response Type, and Client Authentication Method

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module distinguishes OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, then dives into authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, revocation, and attack defense. This knowledge applies to web, mobile, and service applications.

This lesson focuses on three common configurations when registering an OAuth client:

- **Grant type**: which mechanism the client is permitted to use to obtain tokens.
- **Response type**: which kind of result the client requests the authorization server to return at the authorization endpoint.
- **Client authentication method**: how the client proves the application's own identity at an endpoint requiring client authentication, typically the token endpoint.

These three concepts are related but not interchangeable. Choosing wrongly or configuring more broadly than needed can increase the attack surface, allow tokens to be issued via unsuitable flows, or prevent the authorization server from properly verifying the client.

After this lesson, learners can:

- Distinguish grant type, response type, and client authentication method.
- Explain commonly used grant types and the limitations of each.
- Read response types in OAuth 2.0 and OIDC, identifying code flow, implicit, and hybrid flows.
- Select an appropriate authentication method for confidential clients and public clients.
- Identify key metadata when registering a client and verify whether the configuration matches the application architecture.

## 2. Three Concepts at Three Different Moments

An authorization code transaction clearly illustrates the difference:

1. At the authorization endpoint, the client sends **response_type=code** to ask the authorization server to return an authorization code via the redirect URI.
2. After receiving the code, the client sends a request to the token endpoint with **grant_type=authorization_code** to exchange the code for tokens.
3. If the client is a confidential client, it must also authenticate at the token endpoint using the registered method, such as **client_secret_basic** or **private_key_jwt**. Public clients lack long-term secrets for client authentication and typically register the **none** method while using PKCE.

| Attribute | Grant type | Response type | Client authentication method |
|---|---|---|---|
| Question | Which mechanism does the client use to obtain tokens? | Which result does the authorization endpoint return via the user agent? | How does the client prove the application's identity? |
| Typical location | Token endpoint, **grant_type** parameter | Authorization endpoint, **response_type** parameter | Endpoint requiring client authentication, usually the token endpoint |
| Examples | **authorization_code**, **client_credentials**, **refresh_token** | **code**, **id_token**, **token**, hybrid combinations | **client_secret_basic**, **private_key_jwt**, **tls_client_auth**, **none** |
| Who decides? | Client registers and authorization server permits | Client requests within the registered response types | Client registers method; authorization server enforces per policy |

Several other parameters are also easily confused:

- **scope** describes the permissions or claim groups the client requests.
- **redirect_uri** specifies where the authorization server is allowed to send the browser back.
- **response_mode** specifies how to return the authorization response, such as query, fragment, or form_post. It is not a response type.
- **client_id** identifies the client; this value itself is not a secret and does not prove the client holds credentials.
- **client_secret** is a type of credential for a confidential client, not a grant type or response type.

## 3. Grant Type: How Does the Client Obtain Tokens?

Grant type is the type of authorization mechanism a client uses at the token endpoint or in an extension protocol. The authorization server must validate the allowed grant types for the client, grant conditions, and associated constraints before issuing tokens.

### 3.1. Authorization Code Grant

This is the standard grant for applications that interact with users. The client redirects the user to the authorization endpoint; after the user authenticates and consents per policy, the client receives an authorization code at the redirect URI and exchanges the code at the token endpoint.

The code exchange request has the general form:

    POST /token
    Content-Type: application/x-www-form-urlencoded

    grant_type=authorization_code
    &code=AUTHORIZATION_CODE
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
    &code_verifier=CODE_VERIFIER

If it is a confidential client, the request also includes client authentication using the registered method. For public clients, PKCE binds the code to the initial transaction. The code must be short-lived, single-use, and bound to the corresponding client and redirect URI.

In new systems, authorization code with PKCE should be used for both public clients and confidential clients. PKCE is especially critical for native applications and SPAs because they cannot protect long-term client secrets.

### 3.2. Client Credentials Grant

This grant is for machine-to-machine communication when the client represents the workload or service application itself, not an interactive user. The client sends its credentials to the token endpoint to receive an access token.

Illustrative request:

    POST /token
    Content-Type: application/x-www-form-urlencoded
    Authorization: Basic <client-credentials>

    grant_type=client_credentials
    &scope=inventory.read

The authorization server authenticates the client, applies authorization policy, and returns an access token if valid. Refresh tokens are typically not issued for the client credentials grant; the workload can obtain a new access token by re-authenticating according to policy.

Only confidential clients capable of protecting credentials are suitable for this grant. Do not embed client secrets into JavaScript code, mobile applications, or binaries distributed to users. If an API request must be authorized on behalf of an end user, a model with user context is required rather than using client credentials to simulate a user identity.

### 3.3. Refresh Token Grant

When an access token expires, the client can send a refresh token to the token endpoint to request a new access token if the authorization server issued a refresh token and the client remains eligible to use it.

    POST /token
    Content-Type: application/x-www-form-urlencoded

    grant_type=refresh_token
    &refresh_token=REFRESH_TOKEN

The client must authenticate according to the policy applying to the client and refresh token. The authorization server may return a new refresh token, rotate the old token, restrict scopes, or reject the request if consent, session, or credentials have been revoked.

Refresh tokens are high value because they typically live longer than access tokens. They must be stored securely, restricted in intended recipients, rotated, and checked for reuse of replaced tokens when supported by the provider. Do not issue refresh tokens merely because the client requests them; issuance depends on client type, grant, risk, and policy.

### 3.4. Device Authorization Grant

The device authorization grant (with grant identifier **urn:ietf:params:oauth:grant-type:device_code**) is designed for devices with limited input or display capabilities, such as TVs or dedicated appliances. The device requests a device code and user code; the user uses another device with a browser to open the verification page, enter the user code, and complete authentication/consent.

The device continues polling the token endpoint according to the returned interval and expiration. The client must handle states such as authorization pending, user denial, expired device code, and polling rate limits. Do not poll aggressively when the authorization server asks to slow down.

The device authorization grant fits devices where opening an interactive browser is inconvenient. It is not a general replacement for the authorization code flow on web or mobile apps capable of opening a browser.

### 3.5. Extension Grants

OAuth can be extended with grants serving cross-system needs. For example, token exchange uses the grant identifier **urn:ietf:params:oauth:grant-type:token-exchange** for one component to exchange one security token for another according to policy; the JWT bearer grant uses **urn:ietf:params:oauth:grant-type:jwt-bearer** to use a JWT assertion as the basis for requesting tokens. These grants require validating issuer, audience, expiration, signature, subject, and permissions according to their respective specifications.

Enable extension grants only when the architecture truly needs them and the authorization server supports the specification properly. Just because a product has a grant name does not mean every client should use it; you must determine who issues the assertion, who verifies it, which audience the new token targets, and how permissions are constrained.

### 3.6. Grants Not Recommended for New Designs

- **Implicit grant** returns access tokens directly via the authorization response over the front channel. This exposes tokens more easily through browsers, history, extensions, and intermediaries; it should not be chosen for new systems.
- **Resource owner password credentials grant** requires the client to collect the user's password and send it to the authorization server. It forces the client to handle user credentials, weakens authentication boundaries, and does not fit modern architectures.

For user-facing applications, choose authorization code with PKCE. For workloads without users, consider client credentials or supported workload identity mechanisms. Legacy systems may still encounter implicit/password grants for compatibility; there should be a plan to phase them out rather than expand their use.

## 4. Response Type: What Result Does the Authorization Endpoint Return?

Response type is a parameter in the request to the authorization endpoint. It tells the authorization server what kind of result the client wants to receive after processing the request. In basic OAuth 2.0, response type **code** requests an authorization code. OIDC defines additional response types containing ID tokens and several hybrid combinations.

### 4.1. Response Type code

With **response_type=code**, the authorization server returns an authorization code via the redirect URI. The client exchanges the code at the token endpoint to receive tokens. This is the recommended choice for new interactive sign-in/authorization flows.

Example of an OIDC request:

    GET /authorize?
      response_type=code
      &client_id=web-client
      &redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Fcallback
      &scope=openid%20profile%20calendar.read
      &state=RANDOM_STATE
      &nonce=RANDOM_NONCE
      &code_challenge=BASE64URL_CHALLENGE
      &code_challenge_method=S256

Here **openid** triggers an OIDC request; **profile** requests the profile claim group; **calendar.read** is a system-defined API scope. State is verified by the client at the callback, nonce is verified in the ID token, and code challenge is used by the authorization server to verify PKCE at the code exchange step.

### 4.2. Response Types Containing Token or ID Token

OIDC Core defines implicit response types such as **id_token**, **id_token token**. They return an ID token, or an ID token along with an access token, directly via the authorization response. These response types transmit tokens over the front channel and increase the exposure surface; do not select them for new designs when code flow with PKCE meets the requirement.

Do not confuse access tokens with ID tokens:

- Access tokens are for resource servers to check API access permissions.
- ID tokens are for OIDC clients to verify authentication results and subject identity.

Having a token in the response does not mean that token is allowed to be used everywhere. The client must still verify the ID token per OIDC; APIs must still verify the access token against audience and API policies.

### 4.3. Hybrid Response Types

OIDC defines hybrid flows with response types combining **code**, **id_token**, and **token**, such as **code id_token**, **code token**, or **code id_token token**. Part of the result is returned via the authorization endpoint, while the authorization code continues to be exchanged at the token endpoint.

Hybrid flow may appear in legacy systems or architectures with special requirements regarding front-channel responses. It increases the number of artifacts and rules to verify, so it is not the default choice. Use it only when there is a clear protocol rationale, full understanding of OIDC validations, and an evaluation of front-channel token exposure risks.

### 4.4. Response Type and Response Mode

Response type specifies the **content** of the authorization response; response mode specifies **how** that response is delivered back to the client. For example:

| Attribute | Example value | Meaning |
|---|---|---|
| response_type | **code** | Authorization response contains a code |
| response_mode | **query** | Response parameters are sent in the query string of the redirect URI |
| response_mode | **form_post** | Response is sent via a form POST to the redirect URI |
| response_mode | **fragment** | Response parameters reside in the URL fragment; commonly tied to legacy front-channel flows |

Do not pick a response mode solely based on UI preference. Use values supported by the issuer and evaluate how browsers, proxies, logs, history, and callback handlers process the data. Regardless of mode, callbacks must verify state and handle codes/tokens as sensitive credentials.

## 5. Client Authentication: How Does the Application Prove Identity?

Client authentication is the authorization server verifying whether the connecting client is indeed the registered application. In the authorization code flow, confidential clients typically authenticate at the token endpoint when exchanging the code. Client authentication establishes the application's identity, distinct from the user signing in at the authorization server.

**Public clients** such as SPAs or native apps cannot keep long-term secrets. Embedding a client secret in JavaScript, mobile apps, or binaries does not turn it into a secret. Public clients typically use the **none** method at the token endpoint and must protect the authorization code with PKCE.

### 5.1. none

The **none** method means the token endpoint does not require the client to prove identity with a shared secret or private key via client authentication mechanisms. It is appropriate for public clients. The authorization server still identifies the client by client_id and enforces other constraints such as redirect URI, grant type, PKCE, and the code issued to the client.

none does not mean skipping all verification or letting any client obtain tokens arbitrarily. PKCE, redirect URI, state, code checks, scopes, and authorization server policies each still play their part.

### 5.2. client_secret_basic

With **client_secret_basic**, the client sends client_id and client_secret in the HTTP Basic Authorization header per OAuth rules. This is a common method for confidential clients when the organization can store, protect, and rotate the secret safely.

The secret needs sufficient entropy, must only be transmitted over TLS, stored in a secret manager or equivalent protected storage, access-restricted for people and processes, excluded from logs, and covered by rotation/revocation processes. Do not share one secret across multiple clients or environments if doing so expands the blast radius when credentials are exposed.

### 5.3. client_secret_post

With **client_secret_post**, the client sends client_id and client_secret in the body of the token endpoint request. This method exists for compatibility, but requires caution because request bodies can be logged or observed by middleware, proxies, and monitoring systems if configured insecurely.

Prefer issuer-supported methods with stronger credential protection. If forced to use client_secret_post, ensure TLS, scrub sensitive data from logs, restrict access rights, and rotate the secret. Never send secrets in URLs or query strings.

### 5.4. client_secret_jwt

With **client_secret_jwt**, the client creates a JWT assertion and signs it with the registered shared secret. The assertion is sent to the token endpoint as proof of client authentication. The authorization server verifies the signature, issuer/subject, audience, expiration, and conditions per specification.

This method still depends on a shared secret; therefore it requires secret protection and rotation similar to client_secret_basic. The JWT assertion requires a short lifetime, exact token endpoint audience, and replay-prevention identifier per implementation rules.

### 5.5. private_key_jwt

With **private_key_jwt**, the client signs a JWT assertion with its own private key. The authorization server uses a registered public key or one published via JWKS for verification. The private key does not need to be shared with the authorization server, reducing risks from shared secrets.

The assertion typically contains claims such as issuer/subject bound to the client, audience set to the token endpoint, short issued-at/expiration times, and a JWT ID to support replay prevention. The authorization server must verify the signature, permitted key, audience, expiration, and that the assertion has not been replayed per policy.

The private key must be kept in a key vault or appropriately protected environment; key rotation procedures, JWKS updates, handling old keys, and incident response for key compromise are required. Never put private keys in source code or repositories.

### 5.6. tls_client_auth and self_signed_tls_client_auth

These two methods use client authentication based on mutual TLS certificates (mutual TLS):

- **tls_client_auth** relies on a client certificate issued and trusted according to the authorization server's PKI configuration.
- **self_signed_tls_client_auth** uses a self-signed certificate whose corresponding public key is registered or trusted via the authorization server's mechanism.

Mutual TLS can authenticate the client at the connection layer and support binding tokens to certificates in suitable architectures. Organizations must manage certificate issuance, storage, renewal, revocation, and configure proxies/load balancers so certificate identity cannot be spoofed when forwarding connections.

### 5.7. Method Comparison Table

| Method | Credential / proof | Typically suited client type | Management points |
|---|---|---|---|
| **none** | No shared secret or private key used for client authentication at token endpoint | Public client | PKCE, redirect URI, code binding, and client policy |
| **client_secret_basic** | Shared secret in Basic Authorization header | Confidential client | Strong secret, TLS, storage, logs, rotation |
| **client_secret_post** | Shared secret in body | Confidential client when compatibility is required | Body logging risk; avoid if a better option exists |
| **client_secret_jwt** | JWT assertion signed with shared secret | Confidential client | Secret, audience, assertion lifetime, replay prevention |
| **private_key_jwt** | JWT assertion signed with private key | Confidential client | Private key protection, JWKS, rotation, audience, and replay prevention |
| **tls_client_auth** | Client certificate trusted by CA | Confidential client/workload | PKI, certificate lifecycle, mutual TLS |
| **self_signed_tls_client_auth** | Self-signed client certificate registered/trusted | Confidential client/workload | Public key registration, rotation, revocation, and private key protection |

There is no single method fitting every system. The choice depends on credential protection capability, key/certificate infrastructure, issuer support, and operational requirements. For new systems, prefer asymmetric mechanisms like private_key_jwt or mutual TLS when suitable infrastructure exists; client_secret_basic can still be a valid option if secrets are managed well.

## 6. Client Authentication Differs from User Authentication and PKCE

Three mechanisms often appear in the same flow yet solve three different questions:

| Mechanism | What is proven | Verifying component |
|---|---|---|
| User authentication | Who the authenticated user is | Authorization server / OpenID Provider |
| Client authentication | Which client the connecting application is | Authorization server, typically at the token endpoint |
| PKCE | Whether the party exchanging the authorization code has the verifier of the initiated transaction | Token endpoint |

For example, a user signing in successfully at the OP does not by itself prove the backend calling the token endpoint is the right client. Likewise, a confidential client authenticating successfully does not mean the user has consented. PKCE also does not replace client authentication; it binds the code to the transaction, even when a public client has no secret.

DPoP and certificate-bound access tokens can bind token usage to the key or certificate of the caller to the resource server. These are sender-constraining mechanisms at the token usage stage; they should not be confused with grant types or treated automatically as client authentication methods at the token endpoint.

## 7. Client Registration and Metadata to Declare

Client registration is the process of creating a client identity and configuring how the authorization server accepts requests from that client. Registration can be performed manually via an administrative interface or automatically via Dynamic Client Registration if supported by the provider. Dynamic registration does not mean anyone is allowed to create clients; the registration endpoint may require an access token, administrative privileges, or an approval workflow.

Important metadata:

| Metadata | Purpose | Configuration principles |
|---|---|---|
| **client_id** | Client identifier | Use the exact ID issued by the authorization server; do not treat as a secret |
| **client_name** | Display name | Use a recognizable name so users understand which application is requesting permissions |
| **redirect_uris** | Allowed callback list | Register each URI explicitly; avoid wildcards and open redirects |
| **grant_types** | Grant types client is allowed to use | Enable only grants actually needed |
| **response_types** | Response types client is allowed to request | For new interactive flows, usually only **code** is needed |
| **token_endpoint_auth_method** | Client authentication method | Choose based on public/confidential client and credential protection capability |
| **scope** or scope policy | Permissions client may request | Restrict permissions; the authorization server must still enforce authorization policies |
| **jwks_uri** or registered keys | Client public keys | Used when authenticating with private_key_jwt or key-based mechanisms |
| **post_logout_redirect_uris** | Callback after OIDC logout if supported | Register accurately and validate redirect permission |
| **client_uri**, **logo_uri**, **policy_uri**, **tos_uri** | Display and policy information | Use trusted, up-to-date URLs under organizational control |

### 7.1. Metadata Example for Web App with Backend

A web app with a backend controlled by the organization can be a confidential client. The illustrative example below uses authorization code, PKCE, and the private_key_jwt method:

    {
      "client_name": "Calendar Web",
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
      "jwks_uri": "https://app.example.com/.well-known/jwks.json"
    }

This metadata is only an example of structure. Field names, supported values, and registration requirements depend on the specification and authorization server. The backend must keep the private key, verify the ID token, store tokens securely, and manage the application session.

### 7.2. Configuration Example for SPA or Native App

SPAs and native apps are public clients. They cannot keep long-term client secrets, so they typically register **token_endpoint_auth_method=none**, use **response_types=code**, **grant_types=authorization_code**, and may be issued refresh tokens if the authorization server supports an appropriate policy.

Every transaction must use PKCE with S256. SPAs must assess XSS and token storage locations; native apps should use the system browser along with a redirect URI bound to the application. If refresh tokens are issued to public clients, rotation or sender-constraining measures are required according to provider capabilities.

### 7.3. Configuration Example for Workload

A workload calling APIs under its own identity typically only needs **grant_types=client_credentials** and an appropriate client authentication method, such as private_key_jwt or mutual TLS. Interactive user response types are not needed. The access token needs the right audience for the resource server and minimal permissions for the workload.

If a client has multiple functions, consider splitting it into separate client registrations to isolate credentials, grants, and blast radius when a credential is exposed.

## 8. Configuration Selection Matrix by Architecture

| Architecture | Common grant type | Response type | Client authentication | Controls to watch |
|---|---|---|---|---|
| Web app with backend | authorization_code; refresh_token if needed | code | private_key_jwt, tls_client_auth, or client_secret_basic | Backend holds credentials/tokens; exact callbacks; PKCE; secure session cookies |
| SPA | authorization_code; refresh_token if issued | code | none | PKCE S256; no client secret; mitigate XSS and tokens in browser |
| Mobile/native | authorization_code; refresh_token if issued | code | none | System browser; PKCE; app-bound redirect URI; secure storage |
| Workload/service | client_credentials | No interactive login response type used | private_key_jwt, mutual TLS, or client_secret_basic per policy | Correct API audience; least privilege; short-lived credentials/rotation |
| UI-constrained device | urn:ietf:params:oauth:grant-type:device_code | Device authorization flow, not using regular callback code response type | Per client type and issuer rules | User code, device code, polling interval, and expiration |

The matrix is a starting point, not an automatic configuration. A system may need multiple client registrations with different permissions and policies. Always verify issuer support, API requirements, and protocol specifications before enabling a grant or authentication method.

## 9. Decision Process When Registering a Client

1. **Determine the represented principal.** Does the client represent an interactive user or the workload itself? If a user, use an interactive authorization flow; if a workload, choose a machine-to-machine mechanism.
2. **Classify the client.** Can the client keep credentials secret outside the user's control? Managed backends can be confidential clients; SPAs and native apps are public clients.
3. **Select grant types.** Use authorization_code for user interaction; client_credentials for workloads; refresh_token only when persistent access is needed with protective policies; device_code for UI-constrained devices.
4. **Select response types.** For new interactive flows, prefer code. Avoid implicit and hybrid unless there is an evaluated special requirement.
5. **Select client authentication method.** Public clients use none combined with PKCE. Confidential clients choose an asymmetric or shared-secret mechanism matching infrastructure and protection capability.
6. **Restrict redirect URIs, scopes, and metadata.** Register exact callbacks, enable only required grants/response types, limit permissions, and publish public keys properly.
7. **Test lifecycle cases.** Verify expired/reused codes, wrong verifier, mismatched state/nonce, wrong token audience, expired secret/key, replayed refresh tokens, and unregistered callbacks.

## 10. Configuration Mistakes and Security Risks

| Mistake | Consequence | Defense |
|---|---|---|
| Enabling unnecessary grant types | Increases paths capable of issuing tokens and complicates access control | Allowlist grant types per each client's needs |
| Using implicit for new apps | Tokens appear on the front channel and are easier to expose | Authorization code with PKCE |
| Using password grant | Client handles user passwords and widens the trust boundary | Switch to authorization code with PKCE |
| Embedding client secret in SPA/mobile | Credentials can be extracted and reused | Register public client with none; use PKCE |
| Overly broad redirect URI | Codes can be sent to unintended endpoints | Exact redirect URI matching; avoid arbitrary wildcards |
| Using client_secret_post without log scrubbing | Secrets can leak into request/body logs | Prefer other methods; filter sensitive data and use TLS |
| Not rotating secrets/keys/certificates | Old credentials remain valid after exposure | Rotation schedule, emergency revocation, credential monitoring |
| Selecting unregistered response type | Authorization server rejects or client mishandles response | Synchronize response_types and actual requests |
| Confusing client authentication with user authentication | Assuming a valid client means the user has logged in/consented | Separately verify client identity, user authentication result, and consent |
| Skipping PKCE because confidential client has secret | Authorization code can still be intercepted and exploited in some scenarios | Use PKCE for authorization code flow regardless of client type |
| Using client_credentials to substitute for a user | Loses user context, risks granting overly broad service permissions | Choose an authorization model with user context |
| Enabling refresh tokens without controls | Long-lived credentials can be abused | Limit issuance, rotation, reuse detection, revocation, and secure storage |

## 11. Checklist for Reviewing a Client Registration

- [ ] Client name and owner are clear; development, staging, and production environments are properly separated.
- [ ] Client is correctly classified as public or confidential.
- [ ] Grant types include only mechanisms truly needed.
- [ ] Response types match the flow; new flows prefer **code**.
- [ ] Client authentication method matches client type and credential storage approach.
- [ ] Redirect URIs are registered accurately; no wildcards or uncontrolled open redirects.
- [ ] Authorization code flow uses PKCE with S256; state and nonce are properly generated, stored, and verified.
- [ ] Scopes and audiences are restricted by function and target API.
- [ ] Secrets, private keys, or certificates have secure storage, an owner, a rotation schedule, and a revocation process.
- [ ] Refresh tokens are issued only when needed and have appropriate rotation/reuse policies.
- [ ] Logs, telemetry, and error reports do not expose codes, tokens, secrets, assertions, or private keys.
- [ ] Rejection cases are tested: disallowed grant/response type, bad client auth, wrong redirect URI, reused code, wrong PKCE, and insufficient token permissions.

## 12. Practice Exercises

1. A calendar application has a backend and needs to read the user's calendar. Identify the client type, grant type, response type, and two client authentication methods to consider. Explain why the backend can protect credentials.
2. An SPA running completely in the browser requests the scopes **openid profile calendar.read**. Write the metadata needed for registration and explain why a client secret must not be embedded.
3. An inventory sync service calls APIs on a schedule without an interactive user. Select the appropriate grant type, audience, and client authentication method; determine how credentials should be rotated.
4. Compare **response_type=code** with **response_type=id_token token**. State where tokens appear and the front-channel risks.
5. A client registered **authorization_code** but sends **grant_type=client_credentials**. Analyze why the authorization server must reject it.
6. A confidential client authenticated with private_key_jwt but sent a code with the wrong code_verifier. Identify which verification step fails and why client authentication does not replace PKCE.
7. An application wants to enable refresh tokens to avoid frequent user re-logins. Propose issuance conditions, storage location, rotation, reuse detection, and revocation behavior.

## 13. Key Terms to Remember

| Term | Brief meaning |
|---|---|
| Grant type | Mechanism a client uses to obtain tokens |
| Response type | Type of result a client requests at the authorization endpoint |
| Client authentication | Verifying application identity at an endpoint requiring client credentials |
| Authorization code | Short-lived code exchanged for tokens |
| PKCE | Mechanism binding an authorization code to the initiated transaction |
| Public client | Client unable to keep long-term secrets |
| Confidential client | Client with a protected environment to hold credentials |
| client_id | Public identifier of the client |
| client_secret | Shared secret of a confidential client |
| private_key_jwt | Client authentication using a JWT assertion signed by a private key |
| Mutual TLS | Two-way authentication using TLS certificates |
| Dynamic Client Registration | Mechanism to register clients via an endpoint per supported specification |
| response_mode | How the authorization response is delivered back to the client |

When reviewing an OAuth/OIDC configuration, examine three parts separately: which **grant types** the client is allowed to use, which **response types** it may request, and which **client authentication method** it must use to prove identity. Then cross-check against the actual architecture, where credentials are held, and where tokens are used. This review approach helps catch mismatched configurations early before putting a client into production.

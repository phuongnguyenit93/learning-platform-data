# Client — Role and Protection of the OAuth Client

In OAuth 2.0, a **client** is an application or software component that requests an authorization server to grant access to resources. A client can act on behalf of a user (for example, a calendar app accessing a personal calendar) or on behalf of its own workload (for example, a sync service calling an internal API). The client is a component in the authorization protocol; it is not synonymous with the user, the resource owner, or the resource server.

An OAuth client has a **client identifier (client_id)** so the authorization server can identify the application configuration. Depending on the client type, it may have to prove its identity at the token endpoint using client authentication. However, **client authentication does not prove a user has signed in** and does not by itself grant data access permissions. User permission granting, grant types, scopes, audiences, consent, and resource server policies must still be handled separately.

This lesson belongs to the **OAuth** chapter in authentication fundamentals, where learners study credentials, tokens, sessions, identity linking, and trust boundaries. The focus here is understanding who the client is in the protocol, classifying public/confidential clients, registering redirect URIs, choosing client authentication methods, and protecting tokens throughout their entire lifecycle.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the roles of client, resource owner, authorization server, and resource server.
2. Distinguish client_id, client secret, client authentication, user authentication, and authorization grant.
3. Classify confidential clients, public clients, browser-based apps, native apps, and machine-to-machine clients.
4. Select a client authentication method suited to the runtime environment's ability to keep secrets.
5. Design client registration, redirect URIs, grant types, response types, scopes, and token endpoint authentication methods.
6. Describe Authorization Code Flow + PKCE and the client's responsibilities at each step.
7. Protect access tokens, refresh tokens, client secrets, and private keys from leakage.
8. Identify flaws such as overly broad redirect URIs, client impersonation, mix-up, secrets embedded in public apps, and token leakage.
9. Write a test suite proving a client only receives tokens matching its registration and granted permissions.

## 2. Roles in OAuth

OAuth 2.0 defines protocol roles; in a real system, a single application may contain multiple components simultaneously, but logical responsibilities must remain distinct.

| Role | Meaning | StudyHub Example |
| --- | --- | --- |
| **Resource owner** | Entity with authority to grant access to protected resources; usually a user | A student allows a calendar app to read their course list. |
| **Client** | Application requesting access to a resource server | StudyHub Calendar app. |
| **Authorization server** | Authenticates the resource owner, collects consent/policy, and issues tokens | Campus Authorization Service. |
| **Resource server** | API holding or serving protected resources, validating access tokens | StudyHub Course API. |

~~~mermaid
flowchart LR
    U["Resource owner"] -->|"Sign in / consent"| AS["Authorization server"]
    C["OAuth client"] -->|"Authorization request"| AS
    AS -->|"Authorization code / tokens"| C
    C -->|"Access token"| RS["Resource server"]
    RS --> DATA[("Protected resource")]
~~~

**The client is not the authorization server.** The client initiates requests, receives authorization codes/tokens, and calls APIs. The authorization server decides whether to issue tokens. The resource server decides whether the token qualifies to access a specific resource.

### 2.1. On Whose Behalf Can a Client Act?

There are two common contexts:

- **Delegated access:** the client requests permissions on behalf of a user. For example, a user grants a document management app permission to read their files. The authorization server must authenticate the user and apply consent/policy.
- **Client/service access:** the client requests a token for its own workload without direct user interaction. For example, a batch service calling a sync API. The client may use the Client Credentials grant if appropriate and permitted.

Do not confuse delegated access with service identity. A token representing a user and a token representing a workload have different subjects, scopes, audiences, audits, and permissions.

## 3. Client Identifier Is Not a Client Secret

When registering a client, the authorization server issues or accepts a **client_id**. This is the identifier used in authorization requests and token requests. It is generally not considered secret; users can see it in the authorize URL or in public applications.

**Client secret** is a credential suitable only for confidential clients able to keep secrets in a controlled server-side environment. If a secret resides in JavaScript, a mobile binary, a desktop package, or a public repository, users/attackers can extract it. A secret embedded in an application distributed to many people is no longer trustworthy proof of client authentication.

| Value | Purpose | Must Be Kept Secret? | Who Can Hold It? |
| --- | --- | --- | --- |
| client_id | Identifies client registration | Usually no | Any client type. |
| client_secret | Authenticates a confidential client per registered method | Yes | Backend/service with secure secret storage. |
| Private key | Signs client assertions or proves key possession | Yes | HSM/KMS or secure key store of a confidential client. |
| Redirect URI | Registered callback target | Not a secret | Client and authorization server; must match policy. |
| Access token | Calls resource server per scope/audience | Yes | Client, stored in memory or an appropriately protected store. |
| Refresh token | Requests new access tokens | Highly sensitive | Only the issued client; stored and rotated per policy. |

**Client ID does not grant permissions.** Knowing `client_id` does not mean an attacker can obtain tokens or access APIs. However, misconfigured clients, loose redirect URIs, or missing PKCE can turn a public identifier into an aid for attacks.

## 4. Client Classification: Public and Confidential

Classification is based on the ability to keep secret credentials in the deployment environment, not on whether the application has a UI.

### 4.1. Confidential Client

A confidential client can keep secret credentials and prove its identity to the authorization server. Examples:

- Backend web application running on organization-controlled servers.
- API gateway or backend service with a secret store/KMS.
- Server-to-server workload with a managed private key or certificate.

Controls typically needed:
- Client authentication at the token endpoint using the registered method.
- Secrets/private keys kept out of source code, images, and logs.
- Least privilege for grants, scopes, and audiences.
- Rotation, expiration, revocation, and auditing for client credentials.
- Separation of credentials by environment and workload.

### 4.2. Public Client

A public client runs in an environment where users or attackers can inspect and extract code/configuration, so it cannot reliably hold a shared client secret. Examples:

- Single-page application (SPA) running in a browser.
- Native mobile application.
- Desktop application distributed to user devices.

Controls typically needed:
- Never embed a client secret as if it were secret.
- Use Authorization Code Flow with PKCE.
- Register exact redirect URIs and properly validate responses.
- Protect refresh tokens via rotation/reuse detection or sender-constraining per current security requirements.
- Use platform secure storage for tokens on mobile/desktop.
- Limit token scopes and lifetimes.

| Characteristic | Confidential Client | Public Client |
| --- | --- | --- |
| Can keep client secret? | Yes, if environment and operations are controlled | Cannot rely on secrets embedded in distributed builds |
| Examples | Server-side web app, backend service | SPA, mobile, desktop app |
| Client authentication | Can use client secret, private_key_jwt, mTLS, or registered method | Typically no client secret; can use PKCE and sender-constraining |
| PKCE | Recommended for authorization code flow | Mandatory in modern designs per best practice |
| Where tokens are kept | Server-side token/session store | Browser/mobile secure storage or BFF |
| Notable risks | Secret/private key exposure, overly broad backend permissions | XSS, compromised device, token theft, redirects, and custom schemes |

**Having a UI does not mean public; lacking a UI does not mean confidential.** An SPA might call a backend BFF; in that model the BFF is the confidential client, while the SPA is a browser client interacting with the BFF. Classify each component that actually talks to the authorization server.

## 5. OAuth Client Registration

Client registration is the process of establishing configuration so the authorization server knows which clients may use the protocol and within what bounds. It can be static registration by an administrator, an organizational onboarding process, or Dynamic Client Registration when supported and tightly controlled by the authorization server.

Client metadata typically includes:

| Metadata | Meaning |
| --- | --- |
| client_id | Client identifier. |
| client_name | Display name for user recognition during consent. |
| redirect_uris | List of permitted callback URIs. |
| grant_types | Grants the client is allowed to use. |
| response_types | Supported authorization response types. |
| token_endpoint_auth_method | Client authentication method at the token endpoint. |
| scope/policy | Permission range the client may request; authorization server still applies grant/consent. |
| application_type | Application type, such as web or native per profile. |
| contacts/owner | Responsible team, operational contact information. |
| software_statement / policy reference | Additional evidence/metadata if required by the onboarding workflow. |

Do not grant all grant types to every client. An SPA does not need the Client Credentials grant just because the server supports it. A service integration does not need user sign-in permissions if it only calls internal APIs.

### 5.1. Environment and Tenant Management

Separate client registrations across development, staging, and production. Production redirect URIs, token audiences, client credentials, and scopes must be managed independently. If a multi-tenant platform shares a client, determine which tenants are allowed, how the tenant is bound in authorization requests and tokens, and who is authorized to change configuration.

Never take `tenant_id`, `client_id`, or `redirect_uri` from client-sent data and trust it directly. The server must look up approved registrations and policies.

## 6. Redirect URI Is a Security Boundary

The authorization server forwards the authorization response to the client's redirect URI. If the URI is overly broad or manipulable, authorization codes or tokens can be sent to an attacker.

Examples of safer configuration:
- Register `https://app.studyhub.example/oauth/callback`.
- Match redirect URIs using exact matching against registered URIs, aside from standard exceptions for native loopback redirects.
- Reject domain wildcards, open redirects, or arbitrary request-specified URIs.
- Do not use redirect endpoints with arbitrary `next`/`return_to` parameters to forward codes to another domain.
- Protect callbacks from logging codes/tokens; use TLS and minimize query data.
- For native apps, use claimed HTTPS links/universal links or loopback redirects per profile; avoid unprotected custom URI schemes where another app might hijack them.

### 6.1. Why Are Wildcards Dangerous?

If the server allows any URI under `*.studyhub.example`, a weak or compromised subdomain can become the destination for authorization responses. If the callback endpoint redirects based on an uncontrolled `return_to`, an attacker can use it as an open redirect.

Redirect URIs must be bound to the client registration. A valid URI for client A must never be treated as valid for client B.

## 7. Client in Authorization Code Flow + PKCE

This is the generally recommended flow for web, mobile, and native apps. The client generates a PKCE verifier/challenge, sends an authorization request to the authorization server, receives a code at the callback, and exchanges the code at the token endpoint.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as OAuth Client
    participant B as Browser
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Generate state, nonce (if OIDC), code_verifier
    C->>C: Compute code_challenge = BASE64URL(SHA256(verifier))
    C->>B: Open authorization request
    B->>AS: client_id, redirect_uri, scope, state, code_challenge
    AS->>U: Authenticate and request consent per policy
    U-->>AS: Complete
    AS-->>B: Redirect callback with authorization code + state
    B-->>C: Client receives callback
    C->>C: Verify state and transaction
    C->>AS: POST token endpoint with code + code_verifier
    AS->>AS: Validate code, client, redirect URI, and PKCE
    AS-->>C: Access token (and refresh token if issued)
    C->>RS: API request with access token
    RS-->>C: Resource response
~~~

### 7.1. Client Responsibilities

1. Generate a random `state` value to bind the callback to the initiated transaction and mitigate CSRF/login CSRF.
2. With OIDC, generate `nonce` and verify the corresponding claim in the ID token.
3. Generate a sufficiently random PKCE `code_verifier`; use `S256` to derive `code_challenge`.
4. Use a registered redirect URI and store it in the pending transaction.
5. Validate `state`, issuer/authorization server, and callback conditions before exchanging the code.
6. Send the code to the exact issuer's token endpoint, along with `code_verifier` and client authentication if confidential.
7. Verify the ID token per OIDC if the client uses OIDC; do not infer identity from the access token alone.
8. Store tokens in an appropriate location, apply proper scope/audience, and avoid logging tokens.

PKCE binds the authorization code to the client holding the verifier. It reduces the risk of codes being intercepted or used by another client, but it does not replace exact redirect URIs, state, issuer validation, client authentication where required, or protecting tokens after issuance.

### 7.2. Clients Must Not Blindly Trust Callbacks

Callbacks arrive via the browser/front channel. The client must match `state` against the created transaction, handle authorization error responses, verify the issuer if supporting multiple authorization servers, and never exchange the code with an arbitrary endpoint indicated by the callback.

Never put client secrets or PKCE verifiers in URLs. Do not store codes in analytics, long-lived browser history, or reverse proxy logs. After completing the callback, navigate to a clean internal URL to reduce trace retention.

## 8. Client Authentication at the Token Endpoint

Client authentication is how a confidential client proves the **application's** identity when calling the token endpoint. It is distinct from user authentication occurring at the authorization endpoint.

Common methods:

| Method | How It Works | Considerations |
| --- | --- | --- |
| client_secret_basic | Sends client ID/secret via HTTP Basic over TLS | Easy to integrate; secret needs protection and rotation. |
| client_secret_post | Sends client ID/secret in form body | Use only when supported/registered; avoid logging bodies and prefer stronger methods per policy. |
| private_key_jwt | Client signs a JWT assertion with its private key; authorization server verifies with registered public key | Avoids sharing symmetric secrets; must protect private key and validate iss, sub, aud, exp, jti, and replay. |
| tls_client_auth / mTLS | Client proves possession of a TLS certificate's private key | Suitable for environments with PKI/certificate management; requires rotation and certificate-client mapping. |
| none | No client authentication at the token endpoint | Typically used for public clients; requires PKCE and appropriate controls. |

Do not enable multiple methods without reason. The client and authorization server must agree on the registered method; the server must not automatically downgrade to a weaker method if client authentication fails.

### 8.1. What Must `private_key_jwt` Bind?

A JWT client assertion typically includes:
- `iss` and `sub` set to the client identifier per profile.
- `aud` pointing to the exact authorization server/token endpoint as required.
- Short `exp`.
- Unique `jti` to mitigate replay.
- Signature using the private key registered for the client.

The authorization server must verify the signature, issuer/subject, audience, timestamps, permitted algorithms, and `jti` replay protection per policy. Never accept an arbitrary public key or JWKS URL from the assertion without a trusted source.

## 9. Client Credentials Grant for Workloads

The Client Credentials grant is used when a client requests a token for itself, typically in service-to-service communication, with no interactive resource owner at token issuance time.

~~~http
POST /oauth/token HTTP/1.1
Host: auth.studyhub.example
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=course.sync
~~~

The authorization server authenticates the client, checks permitted grants and scopes, and issues an access token representing the client/workload. Refresh tokens should not be issued for the Client Credentials grant per standard OAuth design; workloads typically request a new access token via client authentication when needed.

Example:
- `course-sync-worker` calls the course list sync API.
- The token has audience `course-api` and scope `course.sync`.
- The resource server validates the token and only allows the granted sync operation.
- Audits record the workload/client ID, without attributing the request to an absent user.

Never use Client Credentials to impersonate a user or bypass consent. If a workload needs to act on behalf of a user, use an appropriate delegation model rather than treating a service token as a user token.

## 10. Tokens and Sessions on the Client Side

After receiving tokens, the client must protect them according to the application type:

- **Backend web app/BFF:** prefer keeping access/refresh tokens server-side; the browser holds only a protected session cookie.
- **SPA:** consider a BFF to minimize long-lived tokens in JavaScript. If the SPA uses OAuth directly, evaluate XSS, memory/storage, refresh token rotation or sender constraints, and short lifetimes.
- **Mobile/native:** use OS secure storage, avoiding insecure config files/logs/backups; open authorization requests via an external user-agent per best practices.
- **Workload:** use a secret manager, KMS/HSM, workload identity, or client certificates; limit shared credentials.

Clients should not:
- Store access/refresh tokens in URLs.
- Log tokens to console, crash logs, telemetry, or tickets.
- Reuse one token across multiple resource servers with mismatched audiences.
- Retain refresh tokens longer than the grant or without rotation/revocation policies.
- Let tokens alone decide permissions without resource server authorization checks.

## 11. Scope, Audience, and Consent

Clients can request scopes, but the authorization server decides the granted scope based on registration, consent, and policy. The resource server must check the scope/audience appropriate for the API.

Examples:
- `profile.read`: read basic profile.
- `course.read`: read course list.
- `course.sync`: sync data intended for workloads.
- `grades.write`: sensitive permission, may require consent/admin approval and step-up.

Do not request broad scopes like `*` or admin permissions just because the client wants simpler code. The client must ask for only the permissions needed, display clear purposes, and handle partial permission denials.

**Scope does not replace full authorization.** APIs must also check subject, tenant, relationship to the resource, account status, internal roles, and business conditions. A client cannot unilaterally decide a user may edit everything simply because a token was received.

## 12. Multi-Authorization-Server Clients and Issuer Mix-Up

A client may support multiple authorization servers, such as signing in via schools or partners. Without binding the issuer per transaction, the client could send a code to the wrong token endpoint or accept responses from an unexpected server.

Controls:
- Store the selected issuer/authorization server in a server-side transaction.
- Pin authorization endpoint, token endpoint, metadata, and JWKS to approved issuers.
- Verify the issuer in the authorization response when the profile supports it (such as the `iss` parameter per RFC 9207).
- Never use callback data to dynamically select the token endpoint.
- Check ID token `iss` and `aud` in OIDC.
- Separate client registrations and redirect URIs per provider/tenant when necessary.

~~~mermaid
flowchart TD
    A["Client initiates login"] --> B["Select issuer from allowlist"]
    B --> C["Store issuer + state + redirect URI in transaction"]
    C --> D["Redirect to pinned authorization endpoint"]
    D --> E["Callback"]
    E --> F{"Issuer/state match transaction?"}
    F -->|No| G["Reject, do not exchange code"]
    F -->|Yes| H["Exchange code at pinned token endpoint"]
    H --> I["Validate token against issuer/client"]
~~~

Issuer mix-up can lead to codes/tokens being sent to the wrong place or identity confusion. PKCE is an important protection, but it should not be viewed as replacing full issuer binding and response validation in multi-IdP clients.

## 13. Threat Model: Common OAuth Client Flaws

| Threat/Flaw | Cause | Consequence | Control |
| --- | --- | --- | --- |
| **Client secret embedded in SPA/mobile** | Treating a public client as confidential | Attacker extracts secret and spoofs client | Do not embed secrets; use PKCE and public client design. |
| **Wildcard redirect URI** | Allowing overly broad domains/paths | Code/token can be routed to attacker endpoint | Exact matching, allowlist, and no open redirects. |
| **Authorization code interception** | Code exposed via browser/logs/custom scheme | Attacker attempts to exchange code | PKCE S256, safe redirects, short-lived single-use codes. |
| **CSRF/login CSRF** | Not binding callback to request | Victim bound to wrong account/session | state, transaction binding, and appropriate cookie/CSRF controls. |
| **Issuer mix-up** | Multi-IdP client fails to pin issuer | Code/token sent to wrong server | Issuer binding, response issuer validation, and fixed endpoints. |
| **Token leakage** | Logs, URLs, localStorage, crash reports | Attacker uses bearer token | Redaction, secure storage, BFF, TLS, and appropriate lifetimes. |
| **Client impersonation** | Weak, shared, or exposed secret | Attacker impersonates confidential client | private_key_jwt/mTLS when appropriate, rotation, audit, and secret manager. |
| **Over-scoping** | Client asks for overly broad permissions | Large blast radius if token leaks | Least privilege, clear consent, resource/audience restriction. |
| **Refresh token replay** | Long-lived token stolen without rotation/binding | Attacker maintains access | Rotation/reuse detection or sender-constraining per client type. |
| **Public client faking client authentication** | Server trusts client_secret embedded in app | False sense of security, easy impersonation | Proper public client registration, PKCE, and grant controls. |
| **Open redirect after callback** | Arbitrary return_to | Code/token leakage or phishing redirect | Internal destination allowlist, eliminate arbitrary redirects. |
| **Client registration takeover** | Weak onboarding/redirect URI modification flow | Attacker adds endpoint or credential | Owner verification, approval, audit, and metadata governance. |

## 14. Lab Exercise: Registering Two OAuth Clients for StudyHub

**Context:** StudyHub has two applications:
- `studyhub-web`: web backend/BFF handling student sign-in and calling the Course API on behalf of users.
- `course-sync-worker`: scheduled workload syncing the course catalog without an interactive user.

### 14.1. Client Registration Design

Create a table:

| Attribute | studyhub-web | course-sync-worker |
| --- | --- | --- |
| Client type | Confidential (BFF backend) | Confidential workload |
| Grant | Authorization Code + PKCE | Client Credentials |
| Redirect URI | Fixed HTTPS callback | No redirect URI needed |
| Client authentication | private_key_jwt or mTLS/secret per policy | private_key_jwt or mTLS |
| Token audience | Course API | Course API |
| Scope | course.read, profile.read | course.sync |
| Token storage | Server-side token/session store | Secret manager/KMS and runtime memory |
| Owner | Web platform team | Integration platform team |
| Rotation/revocation | Per client credential/token grant lifecycle | Per workload credential lifecycle |

This is a sample configuration; specific methods must match infrastructure, key management capabilities, and authorization server policies.

### 14.2. Acceptance Test Suite

| Case | Expected Result |
| --- | --- |
| Client sends exact registered client_id and redirect URI | Authorization request processed per policy. |
| Client sends redirect URI differing by one character | Rejected unless covered by standard-permitted native exceptions. |
| Public SPA sends client_secret embedded in bundle | Server does not treat that secret as trustworthy confidential client proof. |
| Authorization code exchanged with missing/wrong PKCE verifier | Token endpoint rejects. |
| Callback has wrong state | Client rejects, does not exchange code. |
| Client A uses Client B's authorization code | Rejected due to code/client binding. |
| Client secret expired/revoked | Client authentication fails; no token issued. |
| private_key_jwt has wrong audience or jti replay | Token endpoint rejects. |
| Client Credentials requests scope outside allowlist | Rejected or only permitted scopes granted per policy. |
| Token audience is not Course API | Resource server rejects. |
| Multi-IdP client receives callback issuer mismatching transaction | Rejected and code not sent to another endpoint. |
| Refresh token replayed | Authorization server applies reuse detection/revocation policy. |
| Client logout/revokes grant | Refresh token/grant revoked within defined scope. |
| Client decommissioned | Credentials, grants, and redirect URIs no longer accepted. |
| Client credential appears in logs | Test fails; log pipeline must redact. |

### 14.3. Self-Assessment Questions

1. How does a client differ from a resource owner and a resource server?
2. Why is client_id not a secret?
3. When is a client classified as confidential, and when is it public?
4. Why cannot a client secret be hidden inside an SPA or mobile binary?
5. What type of attack does PKCE protect authorization codes against?
6. Why do redirect URIs require exact matching?
7. How does client authentication differ from user authentication?
8. When is the Client Credentials grant used, and whom does the token represent?
9. How do scope and audience differ?
10. Why do multi-IdP clients need issuer binding?

**Completion criteria:** Learners can accurately diagram the client's role in OAuth, classify applications by secret-keeping capability, design registration/redirect/authentication methods, explain PKCE, and prove through tests that a client cannot obtain tokens outside granted grants, scopes, audiences, and issuers.

## 15. Client Operations and Governance

A client registration is a security asset with a lifecycle. Requirements:
- Assign an accountable owner/team and incident contact.
- Record approved metadata, grants, redirect URIs, scopes, environments, and client authentication methods.
- Track creation date, last used, credential expiration, last rotation, and last review.
- Alert on ownerless clients, stale redirect URIs, broad scopes, or soon-to-expire credentials.
- Have procedures for changing redirect URIs, adding grants, replacing public keys/certificates, and revoking clients.
- Separate developer permissions from production client approval permissions.
- Audit who modifies metadata, issues credentials, and revokes clients.
- Remove/disable registrations when applications retire; do not leave old callbacks trusted.

When rotating client secrets or private keys, a bounded overlap period may be needed for confidential clients; verify all instances have adopted the new credential before revoking the old one. If a credential is compromised, perform an emergency revocation rather than waiting for the overlap to expire.

## 16. Further Reading

- **RFC 6749 — OAuth 2.0 Authorization Framework**: client, resource owner, authorization server, resource server roles, and grants.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security**: PKCE, redirect URIs, public clients, refresh tokens, and flow protection.
- **RFC 7636 — Proof Key for Code Exchange (PKCE)**: code verifier and code challenge.
- **RFC 7591 — OAuth 2.0 Dynamic Client Registration**: dynamic client registration where supported.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens**: client mTLS and certificate-bound tokens.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants**: JWT bearer assertions, including JWT client authentication.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification**: identifying issuer in authorization responses.
- **OWASP OAuth 2.0 Cheat Sheet and ASVS**: translating client configuration into controls and test criteria.

In real deployments, clearly identify where the client runs, who controls the runtime, how well secrets/private keys can be protected, which methods the authorization server supports, and which APIs will receive tokens. **A secure OAuth client must be properly identified, use only registered grants, keep credentials in appropriate environments, and never unilaterally expand permissions issued by the authorization server.**

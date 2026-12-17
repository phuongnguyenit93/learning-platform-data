# What Protocols Solve and What Applications Remain Responsible For

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, this lesson places OAuth 2.0 and OpenID Connect (OIDC) in their proper roles within identity and access management. OAuth 2.0 provides an authorization mechanism so an application is allowed to access resources within granted boundaries. OIDC adds an identity authentication layer built on OAuth 2.0. Both enable systems to coordinate via messages and tokens with shared conventions, yet they do not automatically make an application secure.

The scope here is application and service security in general, applicable to web, mobile, and service-to-service communication. The concepts, flows, and examples are independent of programming language or framework; they do not go into knowledge specific to Java or Spring Security.

## 1. The Problem Before OAuth 2.0 and OIDC

An application often needs to know who a user is and what the user is allowed to do. These two questions are related yet different:

- **Authentication:** verifying who the principal signing in is.
- **Authorization:** deciding which actions a principal or application is permitted to perform on which resources.

Suppose a user wants to let a calendar management application access their personal calendar. If the application asks the user to provide their calendar account password, the application might have to store the password, could access too much data, and would be hard to revoke individually. OAuth 2.0 solves the authorization problem by having the application redirect the user to an authorization server. The user authenticates and grants permissions at the account-managing service; the application receives an access token restricted according to the granted policy.

Another problem arises when multiple applications need to sign in using the same identity provider. OAuth 2.0 alone does not fully define how an application receives and verifies a standardized sign-in assertion. OIDC adds that convention, including ID tokens and information about the authenticated subject.

These protocols help standardize coordination across multiple parties. They do not replace designing business authorization, protecting accounts, managing sessions, or secure operations.

## 2. Participating Parties and Trust Boundaries

An OAuth 2.0 deployment typically has the following roles:

| Component | Responsibility |
|---|---|
| Resource owner | Principal with authority to grant access permissions; typically the user |
| Client | Application requesting access permissions on behalf of the user or the application itself |
| Authorization server | Authenticates the user when needed, collects consent, issues and manages tokens |
| Resource server | API or service protecting resources; verifies access tokens and decides whether to accept requests |

In OIDC, the authorization server plays the role of **OpenID Provider (OP)** when providing identity authentication services. The application using OIDC is called the **Relying Party (RP)**. The resource server can be a separate component or reside within the same system as the API.

The diagram below illustrates a common authorization flow. The browser redirects the user between the client and the authorization server; the access token is sent to the API over a separate channel after the client receives the token.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    U->>C: Request feature access
    C->>U: Redirect to authorization endpoint
    U->>AS: Sign in and review permission request
    AS->>U: Display consent when needed
    U->>AS: Approve
    AS->>C: Redirect with authorization code
    C->>AS: Exchange code and PKCE verifier for tokens
    AS->>C: Access token and possibly ID/refresh token
    C->>API: Send access token over HTTPS
    API->>API: Verify token and check permissions
    API->>C: Return allowed result
~~~

Every boundary is a control point. The client must not blindly trust data just because it comes from the browser. The API must not blindly trust a token string just because the client received it. The authorization server also needs to verify the client, redirect URI, request, and authorization policies.

## 3. What Does OAuth 2.0 Solve?

OAuth 2.0 is an authorization framework. It standardizes how clients request permissions, receive authorization credentials, and use access tokens to call resource servers. Key benefits include:

- **Limited delegation:** the client only receives permissions within the granted scope, instead of needing a password or full account access.
- **Separating credentials from the application:** the user signs in at the authorization server; the client does not need to receive the user's password.
- **Separation of roles:** the authorization server issues tokens, while the resource server is responsible for protecting APIs and resources.
- **Revocable and manageable permissions:** users or administrators can modify consent, revoke refresh tokens, or disable permissions per provider policy.
- **Support for multiple client types:** server-side web apps, browser-executed apps, mobile apps, and backend services can use appropriate grants.

OAuth 2.0 does not by itself define a complete user sign-in protocol. An access token indicates that the client or principal has access permissions under certain conditions; merely receiving an access token does not prove that a user signed in through a specific authentication process. Using plain OAuth as a sign-in protocol and inferring identity from tokens or custom APIs tends to create inconsistent assumptions.

## 4. What Does OIDC Add for Authentication?

OIDC builds on OAuth 2.0 and standardizes how a client requests authentication, receives authentication results, and reads identity information. An OIDC request uses a special scope called **openid**. The authentication result is typically represented by an **ID token**, a structured token with claims following OIDC conventions.

An ID token typically contains claims such as:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-12345",
  "aud": "calendar-client",
  "exp": 1800000000,
  "iat": 1799996400,
  "nonce": "transaction-specific-value"
}
~~~

This is an illustrative payload, not a usable token. Important claims include:

- **iss** identifies the provider that issued the token.
- **sub** is the stable identifier of the subject within that issuer's scope.
- **aud** identifies the client for which the ID token is intended.
- **exp** specifies the time when the token expires.
- **iat** indicates the time when the token was issued.
- **nonce** binds the ID token to the sign-in request initiated by the client, if the client sent a nonce.

The client must verify the signature and claims per OIDC before treating the result as a valid sign-in. When storing account links, the **(iss, sub)** pair should be used as the linked identifier key. Emails can change, be reused, or remain unverified; thus email should not automatically replace a stable subject identifier.

OIDC can provide a UserInfo endpoint for clients to fetch additional claims about the user using an access token. Clients must still understand the source, scope, and trustworthiness of each claim. A claim about a name or email does not automatically prove the user is allowed to operate on the application's business data.

## 5. Authorization Code and PKCE

For web applications, mobile applications, and public clients, the **Authorization Code** flow combined with **PKCE** is a common choice. The client initiates a sign-in or authorization transaction, redirects the user to the authorization server, receives an authorization code via the redirect URI, and exchanges the code for tokens at the token endpoint.

PKCE (Proof Key for Code Exchange) binds the authorization code to the client that initiated the transaction. The client generates a random **code_verifier** for each transaction and sends a derived **code_challenge** value in the authorization request. With the **S256** method, the challenge is computed by SHA-256 hashing the verifier and Base64URL-encoding it. When exchanging the code, the client sends the original verifier. The authorization server accepts it only if the verifier matches the challenge stored alongside the authorization code.

Key steps:

1. The client generates unpredictable random values for **state**, **nonce** (when using OIDC), and **code_verifier**.
2. The client computes **code_challenge** using the S256 method, then redirects the browser to the authorization endpoint with **response_type=code**, **client_id**, **redirect_uri**, **scope**, **state**, **code_challenge**, and required OIDC parameters.
3. The authorization server authenticates the user, applies policies, and requests consent when needed.
4. After approval, the authorization server redirects the browser back to the registered redirect URI, accompanied by the authorization code and state.
5. The client compares the returned state with the state stored for that exact transaction. If they do not match, the client halts processing.
6. The client sends the authorization code, redirect URI, and **code_verifier** to the token endpoint. Confidential clients must also authenticate using their registered method.
7. The authorization server validates the code, client, redirect URI, expiration, usage status, and PKCE; if valid, the server returns tokens.

**state** helps bind the redirect response to the transaction initiated by the client and prevents CSRF in redirect flows. **nonce** binds the ID token to the authentication request, helping detect ID token replay or swapping. PKCE prevents an attacker who steals an authorization code from exchanging it for tokens themselves. These three mechanisms serve different purposes and do not replace one another.

PKCE should use **S256**; the **plain** method should not be used when S256 is available. Authorization codes need short lifetimes, single use, and binding to both client and redirect URI. Redirect URIs must be strictly matched against registered URIs, avoiding wildcards or overly broad matching rules.

## 6. Scopes, Consent, and Boundaries of Granted Permissions

**Scope** describes the group of permissions requested or granted to the client. For instance, a calendar service might define scopes like **calendar.read** and **calendar.write**. Scopes should be named according to functional needs, easy to understand, and granular enough for users or administrators to evaluate.

Three concepts must be distinguished:

- **Requested scope:** permissions the client proposes in the authorization request.
- **Granted scope:** permissions the authorization server actually grants after applying policies and consent.
- **Effective permission:** permissions the resource server allows after checking the token, policies, and business context.

Granted scopes may be fewer than requested scopes. Clients must handle cases where the user denies or grants only partial permissions. Resource servers must check effective permissions on individual resources and actions. For example, a **document.read** scope may allow reading documents in general, yet the API still needs to verify whether the caller is allowed to read a specific document.

Consent is the decision to grant permissions within a specific context. The authorization server may remember consent, re-prompt when scopes expand, or apply organizational policies. The consent screen needs to clearly state which application is requesting which permissions and what those permissions are used for. Consent does not replace API access control, nor does it by itself prove that a request complies with legal or internal organizational policies.

## 7. Distinguishing Access Tokens, ID Tokens, and Refresh Tokens

The three token types have distinct purposes:

| Token | Used for whom and what? | Primary handling |
|---|---|---|
| Access token | Client sends to resource server to access APIs | API verifies token, audience, expiration, and permissions |
| ID token | Client receives authentication result from OpenID Provider | Client verifies token per OIDC rules to establish identity |
| Refresh token | Client sends to authorization server to obtain new access tokens | Protect as long-lived credentials; apply rotation and revocation |

Access tokens can be opaque tokens (without client-readable structure) or JWTs. For opaque tokens, the resource server typically uses introspection or a provider-supported verification mechanism. For JWTs, the resource server must verify signatures and claims according to the token profile agreed upon by the system. Never just decode the payload and trust its contents.

A JWT verification process typically needs to check:

1. Valid signature using trusted keys of the issuer; accept only algorithms in an allowlist.
2. **iss** matches the configured authorization server.
3. **aud** contains the identifier of the resource server expected to receive the token.
4. **exp** is not expired and **nbf** (if present) has reached its valid time; handle clock skew within small bounds.
5. Token type and permission claims match the intended usage.
6. Scope, client, or subject satisfies the API's access policy.

Verification keys are typically published via JWKS. The resource server needs to fetch keys from the configured issuer, handle **kid** safely, cache appropriately, and update keys upon rotation. Do not download keys from arbitrary URLs extracted from a token. Also do not guess algorithms from untrusted headers.

ID tokens are meant for the client to verify the authentication event. Do not send an ID token instead of an access token to an API. Conversely, do not treat an access token as proof of user sign-in at the client. If an API accepts the wrong audience or wrong token type, a token issued for one purpose can be used for another.

Refresh tokens usually have longer lifetimes than access tokens and can mint new tokens. Therefore, refresh tokens must be protected as sensitive credentials. Refresh token rotation should be used: on each exchange, the server issues a new refresh token and invalidates the old one. If an old token is reused, the server can identify signs of theft and revoke the related token family per policy.

## 8. Application Sessions, Sign-Out, and Revocation

The sign-in session at the application and the SSO session at the authorization server are two separate states. When a user signs in via OIDC, the application usually creates its own session after verifying the ID token. That session can be managed via cookies or an equivalent session mechanism. An expired access token does not necessarily end the application session immediately; conversely, signing out of the application does not necessarily sign the user out of all applications sharing the identity provider.

The application needs to define its own session policy, including:

- Absolute lifetime and inactivity timeout.
- When to rotate session identifiers, especially after sign-in or privilege changes.
- How to handle concurrent sign-ins, remembered devices, and account status changes.
- How to handle local sign-out, identity provider sign-out, and cross-application sign-out if supported by the system.
- How to handle sessions when an account is locked, permissions change, or signs of compromise appear.

For web session cookies, **Secure**, **HttpOnly**, and **SameSite** attributes need to be configured appropriately. Applications must still defend state-changing operations against CSRF and mitigate XSS risks because code running in the browser can impact user sessions.

**Revocation** also has multiple layers. The authorization server can revoke refresh tokens or granted authorizations. Already-issued JWT access tokens can continue to be accepted until expiration if the resource server only checks signatures locally and lacks an immediate revocation mechanism. Systems need to choose how to balance short token lifetimes, introspection, denylists, or other state-checking mechanisms depending on security requirements and acceptable latency.

Sign-out does not mean every token across every service has been invalidated. If the business requirement is to block access immediately when an account is locked or an employee leaves the organization, there must be a mechanism to propagate revocation status to resource servers and re-evaluate permissions in appropriate situations.

## 9. What Applications Remain Responsible For

OAuth 2.0 and OIDC provide exchange protocols, tokens, and several transaction protection mechanisms. Applications and deploying organizations remain responsible for the following decisions:

| Protocol supports | Application or organization must still decide and enforce |
|---|---|
| Issuing access tokens by scope | Business permissions on individual objects, records, and actions |
| ID tokens and identity claims | Account linking, internal roles, account status, and identity provisioning/deprovisioning |
| Authorization codes and PKCE | Protecting redirect URIs, state, nonce, browsers, deep links, and transaction data |
| Expiring tokens | Session policies, sign-out, refresh, revocation, and response when tokens are exposed |
| Consent | Permission explanations, organizational policies, and handling user denial |
| Signatures and key metadata | Trusted issuer config, audience, algorithms, JWKS caching, rotation, and verification error monitoring |
| Client-server communication standards | Device security, token storage, secret management, TLS, logging, access control, and operations |

An API must independently check resource permissions. For example, an access token with an invoice-reading scope does not mean the user is allowed to read invoices for every customer. The API needs to determine the principal, tenant, ownership relationships, resource state, and business rules before returning data.

Applications must also manage the identity lifecycle: account creation, account linking, attribute updates, account locking, account recovery, and permission removal. OIDC states which subject an issuer asserts has authenticated; it does not decide on its own how an organization maps that subject to internal profiles or employee roles.

## 10. Applying by Application Type

### Server-Side Web Applications

Server-side web applications can typically keep tokens on the backend. The browser receives an application session cookie; the backend performs code exchange and calls APIs. The backend-for-frontend (BFF) approach helps avoid placing access tokens or refresh tokens in browser-side JavaScript. Cookies must still be protected with appropriate attributes, CSRF controls, and session lifetime management.

### Browser-Only Applications

SPAs are public clients: source code and data sent down to the browser can be observed by users, so a client secret cannot be kept confidential. SPAs should use Authorization Code + PKCE, control redirects and state, and evaluate XSS risks when storing tokens. Storing long-lived tokens in storage accessible to JavaScript increases the consequences when XSS occurs. For applications with sensitive data, BFF may be a better choice.

### Mobile Applications

Mobile applications are also public clients and cannot protect a client secret embedded in an installation package. The system browser should be used for user sign-in, with Authorization Code + PKCE and a redirect URI bound to the application using an appropriate app link or universal link mechanism. Tokens should be stored in OS-provided secure storage whenever possible. Custom embedded WebViews can weaken trust boundaries and the SSO sign-in experience.

### Service-to-Service Communication

When one service calls another without acting on behalf of a user, the **client_credentials** grant is usually suitable. Each workload needs its own identity, minimal permissions, and an audience intended for the target API. Strong client authentication methods such as mTLS or private key JWT can be used if supported by the authorization server.

If a service calls an API on behalf of a user, an appropriate delegated authorization mechanism for the system must be used. One should not turn a service token into unrestricted access or lose the original principal's information. **client_credentials** represents application identity and does not prove an end user has signed in.

## 11. Common Attack Patterns and Defenses

- **Authorization code theft or replay:** use PKCE S256, short-lived single-use codes; bind codes to the client and redirect URI.
- **CSRF or login response swapping:** generate and verify state per transaction; with OIDC, verify nonce in the ID token.
- **Insecure redirect URI or open redirect:** register specific URIs, match strictly, and avoid forwarding to targets arbitrarily supplied by users.
- **Token leakage:** do not put tokens in URLs, do not log tokens or authorization codes, do not place secrets in client code; transmit tokens only over HTTPS.
- **XSS and session hijacking:** reduce XSS surface, apply appropriate content policies, protect cookies, and limit browser-side token storage duration.
- **Token or issuer confusion:** verify signature, issuer, audience, expiration, and token type; do not use ID tokens instead of access tokens.
- **JWT/JWKS misconfiguration:** restrict algorithms, fetch keys only from trusted issuers, handle kid safely, and support rotation.
- **Refresh token theft:** secure storage, rotation, reuse detection, and family revocation upon signs of exposure.
- **Authorization server mix-up attacks:** bind transactions to the expected issuer, verify issuer in responses where supported by the protocol implementation, and configure redirects properly.
- **Overly broad permissions:** request minimal scopes, review consent, and enforce business authorization checks at the resource server.

TLS protects data in transit but cannot fix configuration, storage, or token validation flaws at either end. Similarly, PKCE protects the authorization code but does not stop XSS from reading a token after it has been issued. Each control must be matched to the exact risk it addresses.

## 12. End-to-End Example: Calendar App Accessing Calendar API

A calendar application wants to read a user's calendar. The client registers a specific redirect URI and requests the **calendar.read** scope. The client generates state, nonce, and a PKCE verifier, then redirects the user to the OpenID Provider. The user signs in, reviews consent, and approves. The client receives the authorization code, checks state, exchanges the code with the verifier for tokens, and verifies the ID token per OIDC.

Next, the client sends the access token to the calendar API. The API checks the issuer, audience, signature or token status, expiration, and scope. The API proceeds to verify whether the user is permitted to read the requested calendar. When the user revokes permissions, the authorization server invalidates the grant or refresh token within its capabilities; the application and API enforce policies so remaining valid tokens cannot continue allowing unintended access.

In this example, OAuth 2.0 handles granting API access permissions; OIDC confirms the sign-in identity for the client. The application remains responsible for managing sessions, protecting tokens, deciding permissions to read individual calendars, handling sign-out, and responding to permission revocation.

## 13. Key Points to Remember

- OAuth 2.0 is an authorization framework; OIDC adds a standardized identity authentication layer.
- Authorization Code + PKCE fits most web and mobile applications; public clients cannot keep a client secret.
- **state**, **nonce**, and PKCE protect different aspects of the transaction.
- Access tokens are for resource servers; ID tokens are for clients; refresh tokens are used to request new tokens.
- Scopes are one part of the authorization decision, while the API must check business permissions on each resource.
- Token verification must include signature or introspection, issuer, audience, expiration, token type, and permissions.
- Application sessions, consent, identity lifecycle, token storage, revocation, and monitoring still require policies and enforcement mechanisms at the application and organizational levels.

When designing an OAuth 2.0/OIDC integration, clearly establish who authenticates the user, who issues tokens, which API receives tokens, which principal a token represents, which permissions are granted, and which component is responsible for terminating access. Answering those questions helps prevent confusion between sign-in, authorization, and actual access control.

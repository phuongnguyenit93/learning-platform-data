# What Is OAuth 2.0 and the Access Delegation Problem

OAuth 2.0 is an authorization framework that allows an application to obtain limited access to protected resources via tokens. As a result, users can grant an application permission to read a calendar, view a profile, or download files without having to share their account password with that application. Granted permissions can be limited by scope, lifetime, and resources; the user or the system can also revoke permissions when they are no longer needed.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, and explore authorization code, PKCE, scope, access token and ID token, token validation, session management, consent, refresh and revocation, defense against attacks, as well as applying these mechanisms to web applications, mobile applications, and services. The concepts in this lesson are presented at the general protocol and security architecture level, independent of any specific programming language or framework.

## 1. The Authorization Problem OAuth 2.0 Solves

Suppose a user has calendar data on a service. They want to use a scheduling application to read upcoming events and suggest meeting times. The scheduling application needs permission to access the calendar, but it should not ask the user to provide the password for their calendar account.

If the user gives their password to the application, the application might gain broader permissions than actually needed: reading other data, changing settings, or accessing the account again later. The user has difficulty limiting permissions, knowing what the application has done, and often has to change their password to block the application. This approach also forces the third-party application to receive and protect high-value login credentials.

OAuth 2.0 solves this problem by separating account sign-in from granting resource access:

- The user signs in at the system responsible for managing accounts and access permissions.
- The user reviews and approves the permissions requested by the application, if consent is required.
- The application receives an access token representing the granted permissions.
- The application sends the token to the API protecting the resources. The API checks the token and only returns data or performs operations within the allowed permissions.

For example, the user can grant `calendar.events.read` so the application can view events, without granting `calendar.events.write` for the application to modify or delete events. The scope names in the example are illustrative only; each provider defines its own scopes and their specific meanings.

OAuth 2.0 therefore supports **limited and revocable delegation**. The framework defines how a client obtains permissions and uses tokens, but it does not decide on behalf of the API whether a user is allowed to read every record. The API must still check permissions on each resource according to the system's policies.

## 2. OAuth 2.0 Is an Authorization Framework

OAuth 2.0 is specified in RFC 6749 with the goal of enabling a client application (client) to obtain limited access to a protected HTTP service. Permissions may be granted on behalf of the resource owner or under the application's own authority, depending on the grant type.

OAuth 2.0 is a framework, not a complete sign-in product. It describes the roles, messages, endpoints, and how authorization information is exchanged. The provider still needs to implement the sign-in interface, consent policies, account management, token format, token lifetime, and permission enforcement rules suited to its system.

An important point is that **OAuth 2.0 does not by itself define a user identity authentication protocol**. The fact that a user has signed in to the authorization system does not mean an access token is standardized proof for another application to conclude who that person is. When an application needs to authenticate a user, OpenID Connect (OIDC) adds an identity layer on top of OAuth 2.0 and provides an ID token for that purpose. This distinction will be used throughout the module.

## 3. Roles in an OAuth 2.0 System

An OAuth 2.0 deployment typically has four primary roles:

| Role | Responsibility | Example in the calendar scenario |
|---|---|---|
| **Resource Owner** | Has the authority to grant access to protected resources. In the common case, this is the end user. | The owner of the account and calendar data. |
| **Client** | Requests access permissions and uses tokens to call APIs. | The scheduling application. |
| **Authorization Server** | Processes authorization requests, applies sign-in and consent policies, and then issues tokens. | The service that manages accounts and issues tokens. |
| **Resource Server** | Stores or provides APIs for protected resources; validates access tokens before processing requests. | The calendar API that returns events. |

The Authorization Server and Resource Server are two logical roles. They can be implemented by two separate systems or belong to the same provider. Regardless of how they are deployed, it is necessary to distinguish where tokens are issued from where tokens are received and decisions are made on whether to allow resource access.

The browser or system application typically acts as the **user-agent**: it directs the user to the authorization page and redirects back to the application after the authorization process completes. The user-agent facilitates interactive flows but does not replace the OAuth roles listed above.

### Public Clients and Confidential Clients

OAuth distinguishes clients based on their ability to keep their own credentials secret:

- **Confidential clients** have a server-side environment capable of protecting credentials, such as a web application with a backend operated by an organization. The client can authenticate with the Authorization Server at the token endpoint using protected credentials.
- **Public clients** cannot protect a static secret against the user or any party able to inspect the application, such as an application running in a browser or a native application installed on a user's device. A `client_secret` embedded in application code must not be considered a secure secret.

`client_id` is the client's identifier and is generally not a secret. `client_secret`, if used, is a credential of a confidential client; it is not the user's password and does not prove the identity of the end user. PKCE helps protect the authorization code flow for both public clients and confidential clients.

## 4. Common Components

| Component | Meaning |
|---|---|
| **Authorization endpoint** | The endpoint that receives authorization requests, usually opened via a browser so the user can sign in and approve permissions. |
| **Token endpoint** | The endpoint that receives an authorization code or refresh token to issue tokens. |
| **Redirect URI** | The registered address to which the Authorization Server redirects the browser after processing the request. |
| **Authorization code** | A short-lived code, typically single-use, that the client exchanges for tokens at the token endpoint. This is not yet an access token. |
| **Access token** | A credential representing the granted access permissions; the client sends this token to the Resource Server. |
| **Refresh token** | A credential used at the token endpoint to request a new access token when allowed. It is not used to call resource APIs. |
| **Scope** | The set of permissions requested by or granted to the client, typically represented as space-separated strings in an OAuth request. |
| **Consent** | The decision to approve or deny the granting of requested permissions. Policies may require user consent or allow skipping it in certain cases. |
| **State** | A random value generated by the client to bind an initiated request with the returning response, while also helping prevent CSRF in redirect flows. |
| **PKCE** | A mechanism that binds the authorization code to the client that initiated the request, using a `code_verifier` and `code_challenge` pair. |

An access token may be an opaque string that the Resource Server needs to look up, or a structured token such as a JWT. OAuth 2.0 does not require every access token to be a JWT. Clients should treat the token as data they cannot self-interpret unless the provider's contract explicitly specifies otherwise; the Resource Server is the party responsible for verifying the token according to its implementation.

## 5. The Authorization Code Flow and the Role of PKCE

For applications with interactive users, **Authorization Code** is the common flow. The application directs the user to the Authorization Server, receives an authorization code via the redirect URI, and exchanges the code at the token endpoint for tokens. Exchanging the code at the token endpoint prevents access tokens from passing through browser redirect URLs.

PKCE (Proof Key for Code Exchange, RFC 7636) adds proof that only the client that initiated the request can exchange the authorization code. This mechanism is especially important for public clients, where an embedded client secret cannot be relied upon to protect the code exchange.

At a conceptual level, an Authorization Code flow with PKCE proceeds as follows:

1. The client generates a random, unpredictable `code_verifier`. From this value, the client computes `code_challenge`, typically by applying a SHA-256 transformation and encoding it with Base64 URL-safe without padding. The client also generates a random `state` value to bind the response to the initial request.
2. The client redirects the browser to the authorization endpoint with parameters such as `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, `code_challenge`, and `code_challenge_method=S256`.
3. The Authorization Server processes the request, verifies the user using its sign-in mechanism, and applies authorization policies. If needed, the user is shown a consent screen to approve or deny scopes.
4. If the request is approved, the Authorization Server redirects the browser back to the registered redirect URI, along with the authorization code and the original `state` value. The client checks whether the received `state` matches the pending request.
5. The client sends the authorization code, `code_verifier`, and required information to the token endpoint. A confidential client also authenticates using its client authentication mechanism at this endpoint.
6. The Authorization Server checks that the code is valid, unused, and belongs to the corresponding client and redirect URI, and verifies whether `code_verifier` matches the previously received `code_challenge`. If valid, the server issues an access token and may issue a refresh token.
7. The client sends the access token to the Resource Server when calling the API. The Resource Server verifies the token and checks the scopes and relevant permission policies before returning data or performing operations.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant B as Browser
    participant AS as Authorization Server
    participant RS as Resource Server

    U->>C: Choose to connect account
    C->>C: Generate state and PKCE verifier/challenge
    C->>B: Open authorization endpoint
    B->>AS: Authorization request with scope, state, challenge
    AS->>U: Sign in and consent if needed
    AS-->>B: Redirect URI with authorization code and state
    B-->>C: Return response to client
    C->>C: Verify state
    C->>AS: Exchange code with code_verifier at token endpoint
    AS-->>C: Access token and refresh token if issued
    C->>RS: Call API with Bearer access token
    RS->>RS: Verify token and resource permissions
    RS-->>C: Return allowed result
```

An authorization code has a short lifetime and must be single-use. PKCE ensures that stealing the authorization code alone is insufficient to exchange it for tokens if the attacker does not have the `code_verifier`. PKCE does not replace other safeguards: the client still needs to check `state`, use HTTPS, register redirect URIs strictly, and protect tokens after receiving them.

## 6. Scopes and the Principle of Least Privilege

Scopes describe the types of permissions a client wants. For example, an API may define the following scopes:

| Illustrative scope | Requested capability |
|---|---|
| `profile.read` | Read certain profile information. |
| `calendar.events.read` | Read calendar events. |
| `calendar.events.write` | Create or update calendar events. |
| `files.read` | Read files within policy-permitted boundaries. |

Scopes are not a universal permission list imposed by OAuth. The Authorization Server and Resource Server must agree on the meaning of each scope. A broad scope such as `files.*` may cover more operations than a specific read scope; therefore, clients should request only the permissions needed for the feature being performed.

The **least privilege** principle requires granting only the minimum permissions sufficient to complete the job. If an application only needs to view a calendar, it should not request permission to edit the calendar. If a feature only needs access to a subset of resources, the system should limit the corresponding resource scope when possible.

Scopes also do not replace business-layer authorization checks. A token with `files.read` does not necessarily allow reading every file. The Resource Server must still check ownership, tenant, sharing relationships, resource state, and other access rules. Scopes can be understood as an API-level permission boundary, while business policies determine specific permissions on each object.

## 7. Access Tokens, Refresh Tokens, and the Access Lifecycle

### Access Tokens

An access token is a credential the client sends to the Resource Server, typically via an HTTP header:

```http
GET /api/calendar/events HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

With a Bearer token, any party holding the token can attempt to use it within its permission and lifetime limits. Therefore, tokens must be transmitted over TLS, not placed in URL query strings, not written to logs, and not placed in source code or public repositories. Applications must choose storage locations appropriate for the threat model of web, mobile, or backend environments.

The Resource Server needs to verify the token before processing the request. For a JWT, verification typically includes checking the signature using a trusted key, issuer, audience, expiration, and relevant claims. For an opaque token, the Resource Server can use introspection or a lookup mechanism supported by the provider. Simply decoding a JWT payload does not prove the token is valid; the content must be verified using trusted algorithms and keys.

### Refresh Tokens

A refresh token allows a client to request a new access token without forcing the user to repeat the entire authorization flow every time an access token expires. The client only sends the refresh token to the token endpoint. Refresh tokens are typically high-value and longer-lived than access tokens, so they must be protected more strictly.

The Authorization Server can apply refresh token rotation: on each successful refresh, the server issues a new refresh token and invalidates the old one. If an old token is reused, the server can detect signs that the token was copied and revoke the related token family according to policy. Some systems also bind tokens to a client or device key to reduce the chance of the token being used elsewhere.

### Consent, Expiration, and Revocation

Consent is the decision regarding which permissions an application is allowed to request. Consent should clearly express what the application wants to do and which permissions the user is granting. Consent does not replace Resource Server authorization checks, nor does it mean the application is entitled to keep tokens indefinitely.

Access can end when an access token expires, a refresh token is revoked, the user removes granted permissions, the client is disabled, or security policies change. OAuth has a token revocation mechanism specified in RFC 7009; how and how quickly a Resource Server recognizes revocation depends on the token type and deployment architecture. Short access token lifetimes help limit the window during which a leaked token can be abused, while revocation and state-checking mechanisms support earlier termination when needed.

## 8. How Does OAuth 2.0 Differ from OpenID Connect?

OAuth 2.0 answers the question: **Which resources is the application allowed to access, and with what scope of permissions?** OpenID Connect answers the question: **Who is the authenticated user in the context of the identity provider?**

OIDC builds on OAuth 2.0 and adds authentication rules, scopes, and the ID token. When requesting OIDC, the client uses the `openid` scope; the Authorization Server can issue an ID token alongside the access token according to the corresponding flow.

| Aspect | OAuth 2.0 | OpenID Connect |
|---|---|---|
| Primary goal | Resource access authorization. | User authentication and conveying authentication results. |
| Commonly referenced tokens | Access token; optionally refresh token. | ID token, often alongside an access token. |
| Token recipient | Resource Server receives the access token to protect APIs. | OIDC client (Relying Party) receives and verifies the ID token. |
| Question addressed | What is the client allowed to do? | Who is the signed-in user? |

An ID token is typically a JWT containing claims such as `iss` (issuer), `sub` (subject identifier within the issuer's scope), `aud` (intended recipient), `iat` (issued-at time), and `exp` (expiration time). Depending on the request, the ID token may also contain `nonce` so the client can bind the token to the initial authentication request. The OIDC client must verify the signature, issuer, audience, expiration, and nonce according to the specification.

Do not use an ID token in place of an access token to call APIs. An ID token is issued for the OIDC client to provide authentication information; an access token is issued for the Resource Server to accept access requests. Conversely, one should also not take an arbitrary OAuth access token and infer user identity from its contents. If an application needs both sign-in and API calls, it needs to implement OIDC for authentication and use an access token with the right audience for the API.

## 9. Common Grant Flows

OAuth 2.0 has multiple grant types to suit different usage contexts. Choosing a flow must be based on the client type, whether there is an interactive user, and the ability to protect credentials.

| Flow | Suitable scenario | Key things to remember |
|---|---|---|
| **Authorization Code + PKCE** | Web applications, mobile applications, and clients with interactive users. | The default choice for most user-facing applications; PKCE protects the authorization code exchange. |
| **Client Credentials** | A service calling an API using the client's own authority, not acting on behalf of an end user. | The client must be able to protect credentials; permissions need to be limited by service identity and API policies. |
| **Device Authorization** | Devices with constrained input interfaces, such as devices needing to display a code for the user to complete authorization on another device. | The device does not collect user passwords; it must adhere to time limits and polling intervals. |
| **Refresh Token** | A client that has been issued a refresh token needs to request a new access token. | This is a way to renew access at the token endpoint, not a way to sign in a new user. |

Legacy approaches such as the **Implicit Grant** and **Resource Owner Password Credentials Grant** are unsuitable for current security practices. RFC 9700 (OAuth 2.0 Security Best Current Practice) recommends avoiding the Implicit Grant and explicitly states not to use the Resource Owner Password Credentials Grant. New applications should prefer Authorization Code with PKCE when there is an interactive user.

## 10. Security Principles When Implementing OAuth 2.0

OAuth 2.0 helps standardize authorization, but misconfiguration can still leak tokens or allow unintended authorization. Foundational principles include:

1. **Use HTTPS for appropriate endpoints and redirects.** Do not transmit authorization codes, access tokens, or refresh tokens over unprotected connections.
2. **Prefer Authorization Code + PKCE with `S256`.** Generate a random verifier for each transaction and keep the verifier on the client that initiated the request.
3. **Verify `state` and callback responses.** Accept only responses matching a pending transaction; do not blindly trust incoming redirect parameters.
4. **Register and match redirect URIs strictly.** Avoid overly broad redirect URIs or redirect endpoints that could be abused to send codes/tokens to unintended locations.
5. **Request minimal scopes.** Request only permissions serving the current functionality and clearly explain those permissions to the user.
6. **Bind tokens to the right API.** The Resource Server needs to check the appropriate audience or resource identifier, along with the issuer, signature/status, and token expiration.
7. **Protect tokens throughout their lifecycle.** Limit access token lifetimes, protect refresh tokens, consider rotation or binding tokens to the client, and support revocation when needed.
8. **Do not put tokens in URLs or logs.** URLs can appear in browser history, server logs, analytics systems, and referrer headers; tokens must be transmitted via mechanisms designed for API authentication.
9. **Check permissions at the resource layer.** A valid scope does not automatically grant access to every record; the API needs to check ownership, tenant, and business policies.
10. **Separate authentication from authorization.** Use OIDC when identity authentication is needed; use access tokens to call the right Resource Server and do not treat the two token types as interchangeable.

These principles apply to web, mobile, and services. How tokens are stored or sessions are protected will vary by platform, but trust boundaries, token verification, minimal scopes, and access lifecycle management must remain consistent.

## 11. End-to-End Example: A Scheduling App Reading a Calendar

A scheduling application wants to display a user's upcoming appointments. The design can proceed as follows:

1. The application registers with the calendar provider and declares a valid redirect URI.
2. When the user chooses to connect their calendar, the application generates `state` and a PKCE pair, then requests a read-only scope for events.
3. The user signs in at the Authorization Server and reviews consent. If approved, the server returns an authorization code via the redirect URI.
4. The application checks `state`, sends the code along with `code_verifier` to the token endpoint, and receives an access token.
5. The application sends the access token to the calendar API. The API verifies the token, checks the read scope, and confirms the user has permission to view the requested events.
6. When the access token expires, the application can use a refresh token if one was issued and remains valid. If the user disconnects permissions, the application must stop using the tokens and handle deleting stored credentials according to policy.

In this design, the application does not need to know the calendar account password. The Authorization Server is responsible for granting access; the client is responsible for protecting the credentials it receives; the Resource Server is responsible for verifying tokens and enforcing access policies. If the application also needs to display the identity of the signed-in user within the application itself, it needs to use OIDC and verify the ID token separately according to OIDC rules.

## 12. Common Misconceptions to Avoid

- **“OAuth 2.0 is sign-in.”** OAuth 2.0 is an authorization framework. OIDC is what adds the identity authentication layer.
- **“Having an access token means knowing for sure who the user is.”** An access token represents access permissions; its format and claims depend on the system and do not by themselves establish a user authentication contract.
- **“Every token is a JWT.”** An access token can be opaque or structured. Clients must not assume a format unless the provider commits to it.
- **“A scope allows access to all resources.”** A scope is only one part of the authorization decision; the Resource Server still checks permissions on each resource.
- **“A client secret can be embedded in mobile or frontend apps.”** Public application code can be inspected and extracted; a static secret cannot be protected in that environment.
- **“Refresh tokens are used to call APIs.”** Refresh tokens are only sent to the token endpoint to request new access tokens; resource APIs receive access tokens.
- **“PKCE replaces all other protections.”** PKCE protects the authorization code exchange; redirect URIs, state, HTTPS, token verification, and session protection are still required.

## 13. Key Takeaways

OAuth 2.0 enables a client to obtain limited access to an API via an access token, allowing users to delegate access without sharing passwords with the application. The model consists of Resource Owner, Client, Authorization Server, and Resource Server; scopes express the boundary of permissions, an authorization code is an intermediate code to obtain tokens, and PKCE binds code exchange to the client that initiated the transaction. Access tokens are used at the Resource Server, refresh tokens are used at the token endpoint, and both must be protected throughout their lifecycle. When user authentication is needed, use OpenID Connect and ID tokens for their intended purpose.

## Standard References

- RFC 6749 — *The OAuth 2.0 Authorization Framework*.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 7009 — *OAuth 2.0 Token Revocation*.
- RFC 8628 — *OAuth 2.0 Device Authorization Grant*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Core 1.0 — specification of the authentication layer on top of OAuth 2.0.

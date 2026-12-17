# Client and the application requesting access

In OAuth 2.0, a **client** is an application that requests access to a protected resource. The application may call APIs on behalf of a user after the user grants permission, or represent a service itself in machine-to-machine communication. A client can be a server-side web application, a single-page application running in a browser (SPA), a mobile application, a desktop application, or a background process.

Client is a role in the protocol, not another name for the user, the authorization server, or the protected API. Identifying the role and trust boundaries accurately helps choose the right OAuth flow, protect credentials, and avoid misusing tokens. OAuth 2.0 focuses on **authorization**; when an application needs to authenticate users and receive identity information, OpenID Connect (OIDC) adds an authentication layer on top of OAuth 2.0.

## 1. Client in the OAuth 2.0 and OpenID Connect model

An OAuth 2.0 system typically has four main roles:

| Role | Responsibility | Example |
|---|---|---|
| Resource owner | Has authority to permit access to a protected resource. In user-facing applications, this role is usually the end user. | A user allows an application to read their calendar. |
| Client | Requests authorization, receives tokens, and uses tokens to call resources within the granted scope. | A calendar web app or mobile app. |
| Authorization server | Authenticates users when needed, handles authorization requests and consent, and issues tokens. | The organization's login and token-issuing service. |
| Resource server | Hosts protected APIs or data and validates access tokens before serving requests. | A calendar API checking the `calendar.read` permission. |

The browser or system app that opens the authentication page is the **user-agent**. It redirects the user between the client and the authorization server, but it is not necessarily the OAuth client. For an SPA, the JavaScript code in the browser is the client; for a web application with a backend, the backend is usually the client while the browser is primarily the user-agent.

In OIDC, the authorization server can simultaneously act as an **OpenID Provider (OP)**. The OP authenticates the user and issues an ID token to the client. The resource server typically only needs an access token to decide whether an API request is permitted. A single product may deploy multiple roles on the same infrastructure, but the responsibility and purpose of each role must still be kept distinct.

The basic trust flow proceeds as follows:

1. The client constructs an authorization request and redirects the user to the authorization server.
2. The authorization server authenticates the user, checks policies, and requests consent if needed.
3. The authorization server returns the result to the client's registered redirect URI, typically using an authorization code.
4. The client exchanges the code for tokens at the token endpoint. With the Authorization Code Flow, PKCE binds the code to the original request.
5. The client sends the access token to the resource server. The resource server validates the token, permissions, and access conditions before returning data.

The client does not unilaterally decide that the user has granted all the permissions the application wants. The authorization server decides which permissions are granted; the resource server enforces those permissions upon receiving a request.

## 2. Classifying clients by credential-protection capability

OAuth 2.0 distinguishes between **confidential clients** and **public clients** based on the client's ability to keep its credentials secret in its deployment environment.

| Client type | Characteristics | Common examples | How client authentication works |
|---|---|---|---|
| Confidential client | Runs in an environment controlled by the operator and can protect credentials from end users. | Web application backend, server-side service, internal integration worker. | Can use a protected client secret, `private_key_jwt`, mutual TLS, or another method supported by the authorization server. |
| Public client | Code and runtime environment reside on a device or browser that the user can inspect/control; cannot reliably keep a shared secret confidential. | SPA running directly in the browser, mobile or desktop app distributed to user devices. | Does not rely on a client secret embedded in the app; uses PKCE in the Authorization Code Flow. |

The platform name or programming language does not determine the client type. What decides it is who controls the runtime environment and who can read the credentials. A mobile app remains a public client even if the installation package is signed; users can analyze the app and extract secrets embedded inside. Similarly, environment variables or configuration files only protect a secret if the server and deployment process actually control access to them.

`client_id` is a public identifier so the authorization server knows which application is sending the request. `client_id` itself is not a password. `client_secret` is a credential intended for confidential clients; putting a secret into JavaScript code, mobile apps, desktop apps, or public source repositories destroys its confidentiality. Renaming a secret to an API key or obfuscating the code does not turn a public client into a confidential client.

For web applications with a backend, the backend typically holds tokens and credentials server-side. The browser may only hold an application session cookie. The Backend for Frontend (BFF) architecture is one way to implement this pattern: the browser communicates with the BFF, while the BFF manages tokens and calls APIs. Session cookies still require appropriate protective attributes such as `Secure`, `HttpOnly`, `SameSite`, and CSRF protection mechanisms.

## 3. What does a client register and declare?

Before using an authorization server, a client is typically registered to establish the application's identity and restrict allowed requests. Registration details may include:

- **Client ID:** an identifier used in authorization and token requests.
- **Redirect URI:** the address that receives the result after the user completes or declines the request. The authorization server must match the URI against registered values using strict rules; wildcards or loose checks can open the door to authorization code theft.
- **Client type and authentication method:** indicates whether the client is public or confidential and how it authenticates at the token endpoint, if applicable.
- **Allowed grant types/response types:** limits the flows the client is permitted to use.
- **Allowed requestable scopes:** defines the set of permissions the client may request.
- **Key or certificate information:** used with public-key-based authentication methods or mutual TLS.

Client registration does not mean the client has been granted access to all resources. The client can only request scopes permitted by policy; the authorization server also evaluates the user, consent, the relationship between client and resource, and organizational policies.

### Scope is a request for permissions

`scope` describes the permissions a client wants to obtain. For example, `calendar.read` may represent permission to read calendars and `files.write` may represent permission to write files. Specific scope names are defined by the system; the client and authorization server must agree on their meaning.

In OIDC, the `openid` scope requests OIDC authentication processing. Scopes such as `profile` and `email` request certain groups of profile attributes. These scopes do not automatically replace API access permissions. Clients should request the minimum permissions needed, clearly explain the purpose, and inspect the actual permissions granted in the response. If the authorization server grants fewer permissions than initially requested, the client must operate within the granted scope.

## 4. Client executing Authorization Code Flow with PKCE

For applications with an interactive user, Authorization Code Flow combined with PKCE is the appropriate choice for both public clients and confidential clients. PKCE is especially important for public clients because the application cannot protect a client secret. It also improves resistance against authorization code theft and reuse in applicable flows.

Before redirecting, the client generates per-request values:

- `state`: a random value to bind the response to the initiated request and prevent request forgery during the redirect flow.
- `code_verifier`: a random string retained by the client to use when exchanging the code.
- `code_challenge`: a value derived from the verifier, typically using the `S256` method, sent in the authorization request.
- `nonce`: a value generated by the client when using OIDC, to bind the received ID token to the initial authentication request and reduce token replay risk.

Condensed example of an authorization request:

```http
GET /authorize?
  response_type=code&
  client_id=web-portal&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_VERIFIER&
  code_challenge_method=S256
```

This is an illustrative example of the parameters; in actual HTTP traffic they typically appear on a single properly URL-encoded line. The client stores `state`, `nonce`, and `code_verifier` tied to the pending session or transaction. Do not put the verifier in the URL or send the verifier to the resource server.

After the user authenticates and completes consent, the authorization server redirects back to the redirect URI with the authorization code and `state`. The client verifies that `state` matches the pending transaction, handles errors if the user declined, and then sends the code along with `code_verifier` to the token endpoint. A confidential client also authenticates itself according to its registered method. The authorization server validates the code, redirect URI, and PKCE before issuing tokens.

An authorization code is short-lived and single-use. The client must protect the callback, avoid logging codes or tokens, reject responses from non-existent transactions, and handle errors safely. `state`, PKCE, and `nonce` serve different purposes: `state` binds the response to the request, PKCE protects the code exchange, and `nonce` binds the OIDC ID token to the authentication request.

## 5. Client managing access tokens and ID tokens for their intended purposes

Two tokens commonly appear when an application uses OIDC:

| Token | What is it used for? | Intended recipient | What the client should note |
|---|---|---|---|
| Access token | Authorizes API access within the granted scope. | The resource server targeted by the token. | Send the token to the API over TLS, usually in the `Authorization: Bearer` header. Do not assume the token is always a JWT or can be self-verified merely by decoding. |
| ID token | Carries information about the authentication result and user identity under OIDC. | The OIDC client with the corresponding `client_id` in the audience claim. | Verify the signature and claims per OIDC before creating a login session; do not use an ID token as a credential to call APIs. |

An ID token is typically a signed JWT. The client must verify that the token comes from a trusted issuer, that the signature is valid against published public keys, that `iss` is correct, `aud` contains the client ID, `exp` is still valid, and `nonce` matches the original request if a nonce was sent. Depending on the case, the client may also need to check `azp`, `iat`, `auth_time`, and other required conditions. Simply decoding the payload does not prove the token is valid.

An access token can be an opaque string or a JWT. The resource server is responsible for validating the access token according to the system's mechanism, such as verifying signatures and claims, introspection, or an equivalent mechanism. The resource server needs to check the issuer, audience, expiration, token status if applicable, and permissions required for the endpoint. The client must not treat an access token as valid simply because it looks like a JWT.

Do not swap the purposes of the two tokens: the ID token proves authentication information for the client; the access token authorizes calling protected resources. An API should reject an ID token sent in place of an access token, because the audience and purpose of the two token types differ. Similarly, the client should not use an access token as proof of login unless a protocol specifically defines that usage.

The client must protect tokens from exposure through logs, URLs, analytics, crash reports, or untrusted code. Browser applications must consider the risk of injected JavaScript (XSS) when storing tokens. Keeping short-lived tokens in memory or using a BFF to keep tokens server-side can reduce some risks; the specific choice must fit the architecture and threat model. No client-side storage mechanism replaces preventing XSS and limiting token permissions.

## 6. Common application types and usage flows

### Web application with a backend

The backend is a confidential client because it runs in infrastructure controlled by the operator. The user opens the browser, is redirected to the authorization server, and returns to the application's callback. The backend verifies `state`, exchanges the authorization code at the token endpoint, and keeps the tokens server-side. After verifying the OIDC result, the application can create its own session for the user using a secure cookie. When it needs to call an API, the backend sends the access token to the resource server.

The application session, the login session at the authorization server, and the token lifetime are three related but distinct states. Deleting the application cookie does not necessarily log the user out of the authorization server or revoke issued tokens. The system must clearly define logout, expiration, and revocation behavior according to security requirements.

### Browser-based SPA

An SPA is a public client because code running in the browser can be inspected by the user. The SPA uses the Authorization Code Flow with PKCE and does not embed a client secret. Redirect URIs must be registered and strictly controlled. The application validates `state`, exchanges the code using the verifier, validates the ID token if using OIDC, and sends the access token to the appropriate API.

Tokens stored in memory may be lost on page reload; persistently stored tokens are more convenient but increase the impact if XSS occurs. For applications with high protection requirements, a BFF helps keep access tokens and refresh tokens on the backend while the browser uses a session cookie. Regardless of the chosen architecture, the application must still defend against XSS, protect cookies, and limit scopes.

### Mobile or desktop application

An application installed on a user's device is a public client. The application should open the authentication page using an external user-agent or the system browser per platform guidelines, and then receive the callback via a suitable registered redirect URI. Authorization Code Flow with PKCE protects the code during redirection. Do not embed a client secret or shared private key in the installation package. Protect session data with the operating system's secure storage where appropriate and handle callbacks so other apps cannot spoof responses.

### Service-to-service communication

When a service calls an API using its own identity, the client can use the Client Credentials Grant. No end user participates in that request, so there is no interactive consent or ID token representing a user. The authorization server issues an access token based on the permissions of the service account or workload identity; the resource server checks permissions before serving. Each service should have its own identity, minimal scopes, and credentials that can be rotated or revoked. Do not share a single broad-privilege client secret across multiple services.

## 7. Consent and responsibility boundaries

Consent is the decision to allow a client to access a set of data or perform a set of actions. The authorization server may display a consent screen, remember prior choices, or apply preconfigured grant policies. A user's successful login does not mean they agreed to every scope. The client must display a reasonable purpose, request the fewest permissions possible, and handle cases where permission is denied or only partially granted.

| Component | Must be responsible for | Should not assume |
|---|---|---|
| Client | Initiating the flow properly, protecting `state`/verifier/nonce, handling the callback, protecting tokens, and requesting only necessary scopes. | That it can self-grant permissions, self-verify access token validity, or use an ID token to call APIs. |
| Authorization server / OP | Authenticating users per policy, validating the client and redirect URI, handling consent, and issuing tokens with the right audience and scope. | That every client can keep a secret or that every request will be approved. |
| Resource server | Validating access tokens, checking audience and permissions on each resource or action. | That it can simply trust the client because the client logged the user in. |
| User / resource owner | Deciding whether to grant permissions when consent is requested and managing access via provided mechanisms. | That logging in equates to granting every permission requested by the application. |

This boundary remains important when a single product combines multiple roles in the same service. For example, a backend may act as an OAuth client when calling external services and as a resource server when exposing APIs to other applications. Each interaction needs to be evaluated based on the role being performed, the token being received, and the resource being protected.

## 8. Common design mistakes

- **Embedding a client secret in a public application:** anyone who obtains the app can extract the secret. Register it properly as a public client and use PKCE.
- **Allowing overly broad redirect URIs:** attackers can redirect codes or responses to unintended addresses. Match registered URIs strictly and control callbacks.
- **Omitting `state`, PKCE, or `nonce`:** each mechanism protects a different boundary. Generate random values per transaction, store them securely, and validate them upon receiving the response.
- **Using an ID token to call APIs:** the ID token is intended for the client, while the API requires an access token with the appropriate audience. The resource server must reject tokens used for the wrong purpose.
- **Trusting JWT contents after decoding:** decoding does not verify the signature, issuer, audience, or expiration. Each party must validate tokens according to its role and protocol.
- **Requesting overly broad scopes:** excessive permissions increase damage if a token or client is compromised. Request and grant least privilege.
- **Treating application logout as token revocation:** session cookies, OP sessions, and tokens have separate lifecycles. Clearly design expiration, logout, and revocation workflows.

## 9. Checklist when designing a client

Before putting an application into production, determine:

1. Where does the application run, who controls the runtime environment, and is it a public or confidential client?
2. Which APIs does the client need to access, with what minimal scopes, and what audience must the token have?
3. Which redirect URIs are registered, how is the callback protected, and how is `state` checked?
4. Is Authorization Code Flow with PKCE `S256` used? If using OIDC, are `nonce` and ID token claims verified?
5. How are secrets, private keys, access tokens, and refresh tokens stored, rotated, logged, and revoked?
6. Does the resource server independently verify the access token and permissions for every request?
7. Have behaviors for user consent denial, reduced scopes, token expiration, and ended login sessions been handled?

By answering these questions, the development team can clearly identify whom the client represents, what permissions it is requesting, where tokens are sent, and which component is responsible for checking permissions. That is the foundation for deploying OAuth 2.0 and OIDC securely across web, mobile, desktop, and service architectures.

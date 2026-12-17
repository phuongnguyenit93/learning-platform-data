# OpenID Provider and Relying Party in OIDC

OpenID Connect (OIDC) adds an identity authentication layer on top of OAuth 2.0. In an OIDC transaction, the **OpenID Provider (OP)** is the party that authenticates the user and issues identity information; the **Relying Party (RP)** is the application that relies on that result to sign the user into its own system. Understanding these two roles clearly helps determine which party is responsible for authentication, which party must validate tokens, and where the trust boundaries lie.

OIDC is commonly used when a web or mobile application allows users to sign in with an account from an identity provider. For example, an HR portal can redirect users to the enterprise's identity provider. The provider authenticates the user and sends the result back to the HR portal; the HR portal validates the result and then creates its own application login session.

## 1. What roles does OIDC add to OAuth 2.0?

OAuth 2.0 defines roles for **resource access authorization**. OIDC reuses that foundation and adds rules so applications know a user has been authenticated.

| Role in OAuth 2.0 | Corresponding role in OIDC | Primary responsibility |
| --- | --- | --- |
| Resource Owner | End-User | The user who owns the resource or identity being used. |
| Client | Relying Party (RP), when the Client implements OIDC | Initiates the login request, receives and validates the authentication result. |
| Authorization Server | OpenID Provider (OP), when the server supports OIDC | Authenticates the user, processes requests, and issues tokens per OIDC. |
| Resource Server | May be a separate API | Protects resources and validates access tokens intended for that API. |

An OAuth Client does not automatically become an RP. A Client is only an RP in a transaction where it requests and processes authentication according to OIDC, such as sending the `openid` scope and validating the ID token. Similarly, an Authorization Server is only called an OP insofar as it provides OIDC capabilities.

The OP typically includes Authorization Server functionality along with additional OIDC capabilities. However, the OP does not necessarily store or serve all business data. APIs containing employee profiles, orders, or other data may be independent Resource Servers.

## 2. OpenID Provider (OP)

The OP is the identity provider in an OIDC transaction. The OP authenticates the End-User, processes login requests, applies authentication policies, and issues an ID token so the RP can verify identity. Depending on the request and policy, the OP may also issue an access token for the RP to call the UserInfo endpoint or access an authorized API.

### 2.1. Responsibilities of the OP

- **User authentication:** verifies credentials or registered authentication methods, potentially combining MFA, security keys, or other authentication mechanisms.
- **Managing the login session at the OP:** maintains single sign-on (SSO) state according to the provider's policy. The session at the OP is independent of the application session managed by the RP.
- **Handling requests and consent:** validates the client, redirect URI, scopes, and request parameters; displays consent when required by policy or access type.
- **Issuing tokens:** creates a signed ID token representing the authentication result; may issue an access token with appropriate scopes and target audience.
- **Publishing verification information:** provides OIDC metadata and corresponding public keys so RPs can discover endpoints and verify token signatures.
- **Protecting identity and key lifecycles:** safeguards accounts, signing keys, session information, and endpoints; supports key rotation and session termination or revocation mechanisms based on deployment capabilities.

The OP confirms the user according to the identity it manages. The OP does not automatically decide what the user is allowed to do inside every RP application. The RP must still apply its own business authorization policies.

### 2.2. Common endpoints and metadata

An OIDC OP typically publishes the following endpoints via a discovery document, usually at `/.well-known/openid-configuration` relative to the issuer:

| Component | Purpose |
| --- | --- |
| `issuer` | Unique identifier of the OP in OIDC configuration; this value must match the `iss` claim in the ID token exactly. |
| `authorization_endpoint` | Receives login/authorization requests from the RP via browser or user-agent. |
| `token_endpoint` | Exchanges an authorization code for tokens over a back-channel connection. |
| `jwks_uri` | Provides the public key set for the RP to verify ID token signatures. |
| `userinfo_endpoint` | Returns claims about the user when the RP sends a valid access token. |
| `end_session_endpoint` | Endpoint to terminate the session at the OP if the OP supports this mechanism. |

The RP must retrieve metadata from a preconfigured, trusted issuer. It should not accept an arbitrary issuer from a user-supplied parameter or untrusted source and automatically discover endpoints from that issuer. Doing so can cause the application to send codes or tokens to a spoofed server.

### 2.3. ID token and user identity

An ID token is a security object issued by the OP, usually in signed JWT format. It communicates to the RP that the OP authenticated a user within the context of an OIDC transaction. Key claims include:

| Claim | Meaning and how the RP uses it |
| --- | --- |
| `iss` | Issuer that issued the token. The RP compares this exactly against the configured issuer. |
| `sub` | Subject identifier of the user at the issuer. The RP should use the `(iss, sub)` pair as a stable identifier key within the integration scope. |
| `aud` | Audience of the token; must include the RP's `client_id`. |
| `exp` | Expiration time of the token; the RP rejects expired tokens. |
| `iat` | Time the token was issued; the RP may check the reasonableness of the issuance time. |
| `nonce` | Value binding the ID token to the initiated authentication request; the RP matches it against the nonce stored for that transaction. |
| `auth_time` | Time when the user was authenticated, if present in the token. |
| `acr`, `amr` | Information about authentication level or method, if issued by the OP and used by RP policy. |
| `azp` | Authorized party; must be checked per OIDC rules when this claim appears or when required by configuration. |

`sub` is an identifier issued by the OP and should not be assumed to be an email, username, or employee ID. An OP may use pairwise subjects to provide different `sub` values to different RPs or RP groups to limit the ability to correlate the same user's activity across applications. Therefore, RPs should not automatically link accounts based solely on email or display name.

An RP can request additional claims using scopes such as `profile` or `email`, but requesting a claim does not mean the OP always has the data or is always permitted to disclose it. The RP must handle missing claims and check verification attributes, such as `email_verified`, before using an email for a sensitive decision.

## 3. Relying Party (RP)

The RP is the application that trusts a configured OP to authenticate users. An RP can be a website, mobile app, desktop app, or a service component with an OIDC login flow. From an OAuth 2.0 perspective, the RP is a Client; from an OIDC perspective, it has the added responsibility of processing authentication results.

### 3.1. Responsibilities of the RP

- **Registering and configuring the OP:** stores the issuer, `client_id`, redirect URI, and client authentication method appropriate for the application type.
- **Initiating OIDC requests:** sends requests with the `openid` scope, chooses the appropriate flow, and generates transaction-binding values such as `state` and `nonce`.
- **Protecting the callback:** only accepts responses matching a pending transaction; verifies `state` and handles errors or unexpected responses.
- **Exchanging the authorization code:** sends the code to the token endpoint; for public clients, uses PKCE. Confidential clients should also use PKCE to improve resistance against authorization code theft or injection.
- **Validating the ID token:** checks signature, issuer, audience, expiration, nonce, and related conditions before accepting the login result.
- **Creating an application session:** after successful authentication, creates the RP's own session, applying appropriate lifetimes and session renewal/termination mechanisms.
- **Enforcing local authorization:** decides which features or data the user can access according to application policies.
- **Protecting tokens:** stores tokens in a location appropriate for the platform, restricts access permissions, avoids logging tokens, and prevents tokens from leaking via URLs or analytics scripts.

The RP is responsible for the security of the application and local session. Successful authentication by the OP only proves identity according to the verified OIDC result; it does not replace permission checks on individual RP resources.

### 3.2. Authorization Code Flow from the perspective of roles

The Authorization Code Flow is a popular choice for OIDC login. The following flow describes each party's responsibilities at a high level:

```mermaid
sequenceDiagram
    actor U as End-User
    participant B as Browser / User-Agent
    participant RP as Relying Party
    participant OP as OpenID Provider

    U->>B: Opens RP application
    B->>RP: Requests login
    RP->>RP: Generates state, nonce, and PKCE code_verifier/code_challenge
    RP-->>B: Redirects to authorization_endpoint
    B->>OP: Authorization request (scope=openid, state, nonce, code_challenge)
    OP->>U: Authenticates user and requests consent if needed
    U->>OP: Completes authentication / consent
    OP-->>B: Redirects to redirect_uri with authorization code and state
    B->>RP: Sends callback
    RP->>RP: Matches state against stored transaction
    RP->>OP: Sends code and code_verifier to token_endpoint
    OP-->>RP: Returns ID token and access token (if granted)
    RP->>RP: Validates ID token and creates application session
    opt Additional user claims needed
        RP->>OP: Calls userinfo_endpoint with access token
        OP-->>RP: Returns UserInfo claims
        RP->>RP: Verifies sub matches ID token
    end
    RP-->>B: Completes login
```

Values in the request serve specific purposes:

- `state` binds the callback response to the request initiated by the RP, helping defend against CSRF and transaction mix-ups. The RP must verify the returned value against the stored value.
- `nonce` binds the ID token to a specific authentication request, helping the RP detect replayed tokens or tokens injected into the wrong transaction.
- PKCE generates a `code_verifier` and `code_challenge` pair. The RP keeps the verifier secret in the transaction and sends the challenge in the authorization request; when exchanging the code, the RP sends the verifier for the OP to validate. An attacker who only intercepts the authorization code will struggle to exchange it without the verifier.

The authorization code travels through the browser, while the code-for-token exchange takes place between the RP and OP over the back-channel. The RP must use TLS, an exact registered redirect URI, and thoroughly validate the response. For mobile apps or other public clients, a client secret embedded in the app cannot be relied upon as a true secret; PKCE is a critical safeguard for the code flow.

### 3.3. How does the RP validate tokens?

The RP must not accept an ID token simply because it can decode the JWT payload. Decoding does not prove the token was signed by the OP or intended for the RP. Before creating a session, the RP must perform at least the following checks:

1. Fetch verification keys from the `jwks_uri` belonging to the configured OP; select the key matching `kid` and handle key rotation safely.
2. Verify the signature using an algorithm allowed by configuration. Do not blindly trust an algorithm arbitrarily proposed by the token, and do not accept unsigned tokens when signatures are required by the deployment.
3. Verify `iss` matches the trusted issuer exactly and `aud` includes the RP's `client_id`.
4. Check `azp` per OIDC rules when multiple audiences are present or when this claim appears; reject tokens that do not satisfy client conditions.
5. Check `exp`, `iat`, and related time bounds, accounting for small clock skew per policy.
6. Match `nonce` against the pending login transaction and only accept tokens belonging to that transaction.
7. If calling UserInfo, verify that the `sub` claim in the response matches the `sub` of the ID token.

The RP must also verify that the token is of the right type and for the right purpose. **The ID token is for the RP to confirm login; the access token is for the Resource Server to authorize API access.** Do not send an ID token to an API instead of an access token, and do not infer user identity solely by reading an access token unless the API protocol or contract explicitly specifies doing so.

## 4. Trust boundaries between OP, RP, and Resource Server

The OP and RP cooperate but do not share all security responsibilities. Each party has its own domain of control:

| Boundary | OP is responsible for | RP / Resource Server is responsible for |
| --- | --- | --- |
| Identity and authentication | Authenticating the End-User, managing authentication methods, and issuing OIDC results. | Validating OIDC results and linking external identities to local accounts per policy. |
| Tokens | Signing ID tokens, issuing tokens per request, and protecting signing keys. | Validating ID tokens; protecting received tokens; sending access tokens only to the right Resource Server. |
| Sessions | Managing the SSO session at the OP. | Managing local cookies/sessions, lifetimes, logout, and revoking access within the application. |
| Consent and scopes | Handling consent and limiting granted data/permissions per OP policy. | Requesting only necessary scopes, explaining usage purpose, and not exceeding granted permissions. |
| Business authorization | Providing claims or authentication information if permitted. | Deciding access rights to application/API features and data. |

Key points to keep clear in the design:

- **The front-channel is not an unconditionally trusted channel.** The browser redirects between the RP and OP; callback parameters can be tampered with. Thus `state`, exact redirect URIs, and PKCE are needed.
- **The back-channel also requires authentication and protection.** The RP exchanges codes/tokens over TLS and authenticates as a client when required by the client type. Do not log authorization codes, access tokens, refresh tokens, or client secrets.
- **A signature only confirms the issuer and integrity.** The RP still must check issuer, audience, expiration, nonce, and transaction context; a token with a valid signature issued for another application must still be rejected.
- **Claims are policy inputs.** Do not grant admin rights merely because a token contains a group name string or email. The RP needs to determine the source, trustworthiness, freshness, and mapping rules from claims to internal permissions.
- **OP sessions and RP sessions are independent.** A user logging out of one application is not necessarily logged out of the OP or other applications. The design needs to clearly define local logout, RP-initiated logout, and cross-channel logout mechanisms if any.

Access tokens may be JWTs or opaque format depending on the system. The Resource Server must validate tokens according to the Authorization Server's contract, such as verifying signatures and claims or calling introspection for opaque tokens. The RP should not assume every access token is a JWT or that every token can be read and verified in the same way.

## 5. Example: an HR portal using centralized login

An enterprise has a shared OP for multiple applications. The HR portal is an RP, and the employee profile API is a Resource Server.

1. An employee opens the HR portal and chooses to log in with their enterprise account.
2. The HR portal redirects the browser to the OP with `scope=openid`, `client_id`, `redirect_uri`, `state`, `nonce`, and a PKCE challenge.
3. The OP authenticates the employee per enterprise policy. If needed, the OP requires MFA or consent before continuing.
4. The OP returns an authorization code to the registered callback. The HR portal verifies `state`, exchanges the code using the PKCE verifier, and receives an ID token.
5. The HR portal validates the signature and required claims. It then looks up the local account using `(iss, sub)` and creates an application session.
6. When the employee opens their profile, the HR portal uses an appropriate access token to call the API. The API independently checks the token and data access permissions.

If the employee is already logged into the OP in another application, the OP may use the existing SSO session to reduce login steps. However, the HR portal must still process the callback, validate the token, and create its own session. If the employee's account is locked or permissions change, the system needs an appropriate policy to update status and terminate sessions; a previously issued ID token does not automatically reflect changes after issuance time.

## 6. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| OP and RP are two names for the same application. | These are two roles in an OIDC relationship. A product can perform both roles in different integrations, but each transaction must be distinguished clearly. |
| Once the OP authenticates, the RP can trust all returned data. | The RP must validate tokens and check claims against the exact issuer, audience, expiration, and transaction. |
| ID tokens and access tokens can be used interchangeably. | The ID token is for the RP; the access token is for the Resource Server and granted access scopes. |
| Having `email` in an ID token means the email is always unique and verified. | The RP must consider `email_verified`, OP policy, and account-linking rules; `(iss, sub)` is the proper OIDC identifier. |
| Logging out of the RP equals logging out of the OP and every application. | Local sessions and SSO sessions are separate; logout behavior depends on the implemented mechanisms. |
| A valid JWT signature is enough to accept an ID token. | You also have to check `iss`, `aud`, `exp`, `nonce`, and other OIDC conditions. |

## 7. Checklist when designing an integration

**For the OP:**

- Publish a stable OIDC issuer and metadata over TLS.
- Register exact redirect URIs and control which clients are allowed to use them.
- Protect authentication workflows, consent, signing keys, and SSO sessions.
- Issue ID tokens with appropriate claims; manage key lifecycles and rotation predictably.
- Provide session termination or token revocation mechanisms according to system capabilities and policies.

**For the RP:**

- Preconfigure the trusted issuer; do not automatically trust user-supplied issuers.
- Send `scope=openid`; use Authorization Code Flow with PKCE and generate distinct `state` and `nonce` values per transaction.
- Match callbacks against pending transactions and use only registered redirect URIs.
- Validate signature, `iss`, `aud`, `exp`, `nonce`, and `azp` where applicable; handle key changes from JWKS.
- Link accounts using `(iss, sub)`; do not use email as a sole unique identifier without an appropriate verification policy.
- Create and manage local sessions; protect tokens; enforce authorization at the RP and Resource Server.
- Clearly define how to handle token refresh, revocation, and logout so sessions do not persist longer than intended by policy.

When reviewing an OIDC integration, always be able to answer three questions: **Who authenticates the user? Who validates the authentication result? Who decides resource access permissions?** Typically, the OP answers the first question; the RP validates the result and manages the application session; and the RP together with the Resource Server are responsible for enforcing authorization on their resources.

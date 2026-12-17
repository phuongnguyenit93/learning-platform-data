# ID Token Issued at the Token Endpoint

In OpenID Connect (OIDC), an **ID token** is proof issued by an OpenID Provider to inform a client that an issuer has authenticated a subject within a specific login transaction. In the Authorization Code Flow, the client receives an authorization code via a browser redirect and then sends the code to the **token endpoint** to exchange it for tokens. When the request includes the `openid` scope and is approved, the token response from this endpoint contains an ID token alongside an access token; a refresh token may also be issued depending on policy.

The key point is that the ID token in the Code Flow is returned over the back-channel between the client and the token endpoint. The browser only carries the authorization code in the callback. The client verifies the ID token before establishing the user's identity and the application's login session. An access token serves a different purpose: it is sent to a resource server to call APIs. Do not use an ID token in place of an access token, and do not treat decoding a JWT as sufficient to trust an identity.

Within the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, this content helps distinguish OIDC authentication from OAuth 2.0 authorization, understand where the ID token is issued in the Authorization Code flow, and validate claims before creating a session. These principles apply broadly to web applications, SPAs, mobile apps, and services, independent of Java, Spring, or any specific framework.

## What Is an ID Token and Where Is It Issued?

OIDC adds an identity authentication layer on top of OAuth 2.0. When a client sends an authorization request with the `openid` scope, it is requesting an OIDC transaction. If the transaction succeeds, the OpenID Provider may issue an ID token according to OIDC rules.

In the Authorization Code Flow, the sequence has two main stages:

1. **Front-channel:** The client redirects the user agent to the authorization endpoint. After user authentication and consent handling, the authorization server redirects back to the callback with an authorization code and `state`.
2. **Back-channel:** The client verifies `state`, then sends the authorization code to the token endpoint along with the required parameters. The token endpoint verifies the code, client authentication if applicable, PKCE, and other constraints. If valid, it returns a token response containing the ID token.

An ID token is typically a JWT signed by the OpenID Provider. The token may be encrypted if the client and provider have negotiated support for encryption per OIDC. The client must properly handle the registered algorithm configuration and the issuer's metadata. A JWT's header and payload can be read without a key; that does not prove the signature is valid or that the token is trustworthy.

The ID token answers the question: **which issuer authenticated which subject, for which client, at what time, and under what authentication context?** It is not a blanket permit to access APIs. The token's scope of use is bounded by its issuer, audience, expiration, and OIDC validation rules.

## The Authorization Code Flow Receiving an ID Token at the Token Endpoint

The client typically starts with an authorization request containing `response_type=code`, `client_id`, `redirect_uri`, and a scope including `openid`. The client should also generate `state` and use PKCE with `S256`; in OIDC, it should generate `nonce` to bind the ID token to the ongoing transaction.

```mermaid
sequenceDiagram
    actor U as User
    participant C as OIDC client
    participant AS as OpenID Provider / Authorization Server
    participant API as Resource Server
    U->>C: Choose login
    C->>C: Generate state, nonce, code_verifier
    C->>AS: /authorize response_type=code, scope=openid, code_challenge
    AS->>U: Authenticate and handle consent
    U->>AS: Complete authentication
    AS-->>C: Redirect callback with code and state
    C->>C: Validate state and transaction
    C->>AS: /token with code, redirect_uri, code_verifier
    AS->>AS: Validate code, client, redirect URI, and PKCE
    AS-->>C: Token response containing ID token and access token
    C->>C: Verify ID token, check nonce
    C->>C: Create application login session
    C->>API: Call API with access token
    API-->>C: Return data according to granted permissions
```

Detailed steps:

1. **Initialize the transaction.** The client generates a random state bound to the current session or transaction. For OIDC, the client generates a random nonce and stores it for verification. The client generates a sufficiently strong `code_verifier` and computes `code_challenge` using `S256`.
2. **Send the authorization request.** The client requests `response_type=code`, `scope=openid`, and any other required scopes. The request includes `redirect_uri`, `state`, `nonce`, `code_challenge`, and `code_challenge_method=S256`.
3. **Authenticate at the provider.** The user logs in via the mechanism managed by the provider. The provider may apply MFA, re-authentication, or consent per organizational policy.
4. **Receive the callback.** The provider redirects the browser back to the redirect URI with the authorization code and state, or error details. The client validates state and the transaction before processing the code.
5. **Exchange the code at the token endpoint.** The client sends `grant_type=authorization_code`, the code, the matching redirect URI, and the code verifier. Confidential clients authenticate via their registered method; public clients cannot hold a shared client secret.
6. **Receive the token response.** The token endpoint returns the access token and ID token; it may also include a refresh token, expiration, and scope. Without requesting OIDC via `openid`, the client must not assume an ID token will be returned.
7. **Verify the ID token.** The client verifies the signature, issuer, audience, expiration, nonce if sent, and related OIDC conditions. Only after successful verification does the client use the claims to establish identity.
8. **Create a session and call APIs.** The application creates its own login session. When calling APIs, the client sends the access token to a resource server with the matching audience; never send the ID token as a substitute.

## Token Response at the Token Endpoint

A successful response in the OIDC Code Flow may contain the following fields:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 900,
  "id_token": "SIGNED_ID_TOKEN_VALUE",
  "refresh_token": "OPTIONAL_REFRESH_TOKEN",
  "scope": "openid profile email orders.read"
}
```

This is an illustrative example; not every response contains a refresh token or a scope field. Lifetimes, scopes, and additional fields depend on the grant, policy, and provider profile.

| Field | Meaning |
| --- | --- |
| `access_token` | Credential for the client to call a resource server within the granted scope. |
| `token_type` | Token type; for bearer tokens, the client sends the token in the Authorization header per RFC 6750. |
| `expires_in` | Lifetime of the access token in seconds, if returned. |
| `id_token` | OIDC ID token containing claims about issuer, subject, audience, and authentication context. |
| `refresh_token` | Optional token to obtain new access tokens under the granted authorization; must be protected as a high-value credential. |
| `scope` | Granted scope if the response needs to specify a scope different from the request or per the applicable profile. |

`id_token` only appears when the client makes a valid OIDC request with the `openid` scope. Pure OAuth 2.0 does not define an ID token. If an application only uses OAuth to access APIs, the token response may contain only an access token and related OAuth fields.

The token endpoint must be called over HTTPS. The token response contains credentials, so clients must not store it in logs, URLs, analytics, or error reports. The `Cache-Control: no-store` and `Pragma: no-cache` headers are typically used to prevent sensitive responses from being cached.

## Important Claims in an ID Token

An ID token is a JWT consisting of a header, payload, and signature. The payload contains claims. Common standard claims include:

| Claim | Meaning and Usage |
| --- | --- |
| `iss` | Issuer that issued the ID token. The client must match it exactly against the configured trusted issuer. |
| `sub` | Subject identifier of the user within the issuer's scope. The `(iss, sub)` pair is a more reliable linking identifier than email. |
| `aud` | Audience, which must contain the `client_id` of the receiving OIDC client. |
| `exp` | Expiration time. The client must not accept an expired ID token. |
| `iat` | Time when the token was issued. Can be used to detect abnormally issued or overly stale tokens per policy. |
| `nonce` | Value sent by the client in the authorization request; if the request had a nonce, the client must verify an exact match. |
| `auth_time` | Time when the user was authenticated, used when requested by the client or when policy needs to verify authentication freshness. |
| `azp` | Authorized party. When multiple audiences exist, the client must handle it per OIDC rules; if this claim is present, its value must match the client_id. |
| `acr` | Authentication Context Class Reference, describing the authentication context/level per provider and profile conventions. |
| `amr` | Authentication Methods References, describing the authentication methods used if issued by the provider. |
| `sid` | Session identifier of the provider session if supported, which may relate to logout/session management mechanisms. |
| `email`, `email_verified` | Email information and verification status if issued by the provider. Do not assume email is an immutable identifier. |

Not every ID token contains all of these claims. The client must know which claims are mandatory per OIDC Core, which only appear when requested or per policy, and which are provider-dependent. For example, `auth_time` has special significance when the client sends `max_age`; `acr` and `amr` should only be used for security decisions if their values and assurance levels have been agreed upon with the provider.

### Linking Accounts by Issuer and Subject

`sub` is a subject identifier within an issuer's scope. Two providers may issue the same `sub` value for two different people; a single provider may also assign different subject identifiers across clients if using pairwise subjects. Therefore, `sub` alone should not be used as a global key.

Applications should link accounts by the `(iss, sub)` pair. Email addresses, display names, or usernames may change, be unverified, or be recycled according to provider policy. If business logic needs to look up an account by email, check `email_verified` and enforce safe account-linking rules to avoid automatically merging two accounts just because their emails match.

## Verifying the ID Token Before Trusting Claims

Decoding a JWT merely reads the header and payload. The client must verify the signature and OIDC conditions before using an ID token for login. A structurally valid token could still be issued by a spoofed issuer, intended for another client, expired, or replayed.

Key verification steps:

1. **Identify the trusted issuer.** The issuer must come from managed configuration or verified onboarding. Do not take an arbitrary issuer from token contents to automatically select a provider.
2. **Fetch public keys for the right issuer.** Use the `jwks_uri` from discovery metadata verified over HTTPS. Select the appropriate key, typically by `kid`, and validate the key/algorithm against an allowlist. Do not trust arbitrary key URLs specified in the token header.
3. **Verify the signature.** Validate the JWS using the issuer's public key and an allowed algorithm. Never accept the `none` algorithm, weak algorithms, or skip signature verification.
4. **Verify `iss`.** The claim value must exactly match the configured issuer and trusted metadata.
5. **Verify `aud`.** The audience must contain the application's `client_id`. If multiple audiences exist, handle `azp` per OIDC rules; if `azp` is present, confirm it matches the current client.
6. **Verify time claims.** `exp` must be in the future; check other time constraints if defined by the token/profile. A small, explicitly configured clock skew may be allowed, without arbitrarily extending lifetimes.
7. **Verify nonce.** If the authorization request sent a nonce, the nonce claim in the ID token must match the value stored for that exact transaction. Once used, the transaction/nonce must not be reused.
8. **Verify authentication conditions.** If `max_age` was requested, check `auth_time`; if the business logic requires a specific authentication level, verify `acr`/`amr` per the profile and provider contract.
9. **Verify subject.** The `sub` claim must have a valid value and be scoped to the issuer. When calling UserInfo, the returned `sub` claim must match the `sub` in the ID token.

If any mandatory step fails, the client must reject the ID token and not create a login session from that token. Never ignore signature, issuer, or audience errors to "try continuing." When a key is not found because the provider recently rotated its JWKS, the client may refresh the JWKS under controlled caching and re-verify; never accept an unverified token.

## Nonce, State, and PKCE in the Same Transaction

The OIDC Code Flow typically uses state, nonce, and PKCE together. Each mechanism addresses a distinct risk:

| Value | Where Checked | Role |
| --- | --- | --- |
| `state` | Callback redirect before token exchange | Binds the response to the authorization request and helps prevent CSRF/login CSRF. |
| `code_verifier` | Token endpoint during code exchange | Proves the client exchanging the code holds the verifier corresponding to the original challenge. |
| `nonce` | ID token claim after token exchange | Binds the ID token to the OIDC authorization request, helping detect replayed or mismatched-transaction tokens. |

The client generates fresh random values for each transaction, stores them bound to the exact session/transaction, and deletes them upon completion or failure. `state` does not replace nonce; PKCE does not replace ID token verification either. A successful code exchange only indicates that the token endpoint accepted the grant; the client must still verify the ID token.

## How Is an ID Token Different from an Access Token?

Both tokens are often returned in the same token response but have different audiences and purposes.

| Criterion | ID token | Access token |
| --- | --- | --- |
| Purpose | Communicates the authentication result and subject identity to the OIDC client. | Allows the client to access the resource server/API within the granted scope. |
| Audience | The client that made the OIDC request. | The target API/resource. |
| Consumer | OIDC client. | Resource server. |
| Contents | Claims about issuer, subject, audience, and authentication context. | Permissions/scopes, subject, or API-specific info per the token profile. |
| Format | OIDC JWT, signed and optionally encrypted. | May be opaque or JWT; OAuth does not mandate a single format. |
| Validation | Verified by the client per OIDC rules. | Verified by the resource server per the API's access token contract/profile. |

Do not send an ID token in the `Authorization: Bearer` header to an API instead of an access token. An API should not accept an ID token simply because its signature is valid; the ID token's audience is typically the client, not the API. Conversely, the client should not use an access token to infer that a user has logged in via OIDC, because an access token may be opaque or represent a workload rather than a user.

In the pure Code Flow, the ID token is issued at the token endpoint in the token response. Hash claims like `c_hash` or `at_hash` typically apply to flows where the code/access token is returned via the front-channel; they are no reason to skip ID token verification steps in the Code Flow. If a provider/profile requires additional claims, the client must enforce that profile's specification.

## UserInfo Endpoint Supplements Profile Information

An ID token typically contains only a set of claims necessary to identify the subject and authentication outcome. If the client needs additional profile information, OIDC defines the UserInfo endpoint. The client sends an appropriate access token to this endpoint; the provider returns the claims the user is permitted to share.

An example UserInfo response might contain:

```json
{
  "sub": "user-83a1",
  "name": "Nguyen An",
  "preferred_username": "an.nguyen",
  "email": "an@example.com",
  "email_verified": true
}
```

The client must confirm that `sub` in the UserInfo response matches `sub` in the verified ID token. If they do not match, the profile information must not be attached to the current user session. UserInfo does not replace the ID token and does not itself grant business permissions for APIs.

## After Verifying the ID Token: Creating an Application Session

The ID token proves the authentication result within the OIDC scope; the application usually creates its own login session to maintain user state. For backend web apps, the server can issue a session cookie with appropriate `Secure`, `HttpOnly`, and `SameSite` attributes. For SPAs or mobile apps, session management and token storage depend on the architecture, platform protections, and whether a BFF is used.

Key principles:

- Create a session only after the ID token has been fully verified.
- Use `(iss, sub)` as the identity linking key with the provider.
- Rotate the session identifier upon login or privilege elevation to mitigate session fixation.
- Set application session lifetimes and inactivity policies; do not assume the application session must live as long as the ID token.
- Do not treat the ID token as a session cookie or use it as an API access token.
- On logout, handle the local session and refresh tokens according to policy; logout at the provider is a separate mechanism.
- If claims need updating or re-authentication is required, run the appropriate OIDC flow rather than trusting a stale ID token indefinitely.

An ID token has its own expiration. Once the application has verified it and created a session, it does not necessarily need to send the ID token on every application request. If re-authentication is required based on elapsed time or assurance level, the application can ask the provider to perform fresh authentication using appropriate OIDC parameters and verify the resulting claims.

## Common Errors When Receiving an ID Token

| Situation | Handling |
| --- | --- |
| Token response lacks `id_token` despite client requesting OIDC | Check the `openid` scope, grant, response, and provider configuration; do not fabricate an identity from the access token. |
| Invalid signature or key not found | Reject the token; perform controlled JWKS refresh when appropriate, then re-verify. |
| `iss` mismatch | Reject the token and investigate issuer/tenant mix-up. |
| `aud` does not contain client_id | Reject because the token was not issued for this client. |
| `exp` has passed | Reject the token; initiate fresh authentication per policy. |
| Nonce mismatch | Reject the token and transaction; do not create a session. |
| UserInfo `sub` differs from ID token `sub` | Refuse to merge profile data and log a security event. |
| Unverified email claim | Do not use email as account-linking proof if policy requires a verified email. |
| ID token sent to an API | The API rejects it if it is not an access token with the right audience/profile. |

Clients should classify provider configuration errors, token errors, and transaction errors to support operations. Do not log full ID tokens, access tokens, authorization codes, or refresh tokens. Use correlation IDs and non-sensitive error codes for investigation.

## Protecting the ID Token and Verification Keys

An ID token is high-value authentication data. If stolen, it could be abused in certain replay scenarios within its validity window if a system accepts tokens without additional binding controls. Clients must protect tokens and verification channels:

- Exchange tokens only over HTTPS and verify TLS certificates.
- Never put ID tokens in URLs, query strings, logs, analytics, or error messages.
- Store tokens appropriately for the architecture; for backend web apps, prefer keeping tokens server-side whenever possible. Session cookies need security attributes and proper CSRF protection.
- For SPA/mobile public clients, never embed a client secret; use Authorization Code + PKCE and platform-appropriate secure storage. Minimize how long tokens remain readable by JavaScript.
- Fetch JWKS from the verified issuer, cache with a bounded lifetime, and support key rotation. Never fetch keys from untrusted URLs inside a token header.
- Allow only evaluated algorithms; never downgrade or bypass signature verification on errors.
- Limit access token scopes and lifetimes to API needs; refresh tokens should have rotation/reuse detection if supported by the provider and be stored securely.
- Enforce `nonce`, `state`, and PKCE according to their respective roles; never treat one mechanism as a substitute for another.

## End-to-End Example: Logging into an Order Portal

An employee opens the order portal and chooses to log in via the organization's OpenID Provider. The portal app is the OIDC client, and the orders API is the resource server.

1. The client generates state, nonce, and a PKCE verifier; stores the transaction bound to the browser session.
2. The client redirects the browser to the authorization endpoint with `response_type=code`, `scope=openid profile orders.read`, `state`, `nonce`, and the PKCE challenge.
3. The provider authenticates the employee and handles consent/policy, then redirects back to the callback with code and state.
4. The client verifies state, consumes the transaction, and sends the code and verifier to the token endpoint. If the client is confidential, it authenticates using its registered method.
5. The token endpoint returns an ID token and an access token. The client verifies the ID token's signature, issuer, audience, expiration, and nonce. The `(iss, sub)` pair is used to link the employee account.
6. The client creates its own application session. When needing to view orders, it sends the access token to the orders API; the API verifies the audience, `orders.read` scope, and data access permissions by tenant/ownership.
7. If the client needs the user's name or email, it may call UserInfo with the access token and confirm the returned `sub` matches the ID token.

In this scenario, the ID token lets the client confirm the user logged in at the provider; the access token allows calling the API within granted permissions; the API still decides whether the employee is authorized to view each order.

## Implementation Checklist

Before putting OIDC Code Flow into production, verify:

| Area | Verification Item |
| --- | --- |
| Authorization request | Includes `response_type=code`, `openid` scope, registered redirect URI, state, and PKCE `S256`; nonce generated and stored if used. |
| Token exchange | Uses trusted issuer's token endpoint; sends code, matching redirect URI, and code verifier; authenticates confidential client properly. |
| Token response | Receives ID token when using OIDC; does not cache/log responses containing credentials. |
| Signatures and keys | Verifies signature via right issuer's JWKS, algorithm in allowlist, and supports key rotation. |
| Claims | Checks `iss`, `sub`, `aud`, `exp`, `iat`, nonce, and `azp` when applicable; checks `auth_time` if requested. |
| UserInfo | Uses appropriate access token and matches `sub` against the ID token. |
| Session | Creates session only after verification; uses `(iss, sub)`; protects cookies/tokens and manages logout separately. |
| API | Sends access token only to resource servers with matching audience; API independently validates token and resource permissions. |
| Errors | Rejects tokens with invalid signature/issuer/audience/nonce/expiration; never falls back to plain JWT decoding. |

## Common Design Mistakes

- **Thinking the ID token is returned from the authorization endpoint in the Code Flow.** In the Code Flow, the client receives a code via redirect and exchanges it at the token endpoint to receive the ID token.
- **Using an access token instead of an ID token to log in.** Access tokens are for resource servers and may be opaque or represent workloads. Use an OIDC ID token for client-side identity verification.
- **Using an ID token to call APIs.** An ID token's audience is typically the client. APIs require an access token intended for the resource server itself.
- **Decoding a JWT without verifying the signature.** Key, algorithm, issuer, audience, expiration, and nonce must be verified before trusting claims.
- **Checking only `sub` while ignoring `iss`.** Subject only has meaning within an issuer's scope; link accounts by the `(iss, sub)` pair.
- **Ignoring nonce even though it was sent in the request.** Nonce must match the ID token of the exact transaction; otherwise, reject the token.
- **Treating email as an immutable identifier.** Email can change or be unverified; use subject scoped by issuer and verify `email_verified` when needed.
- **Assuming every claim is always present.** Distinguish mandatory claims, requested claims, and provider/profile-dependent claims.
- **Failing to separate application sessions from provider sessions and tokens.** Manage expiration, refresh, and logout according to each lifecycle.

In the OIDC Authorization Code Flow, the ID token is issued at the token endpoint after the client exchanges the authorization code. The client must verify the token and its claims against issuer, audience, expiration, and nonce before creating a login session. The access token continues to be used for APIs according to the corresponding audience and scopes. Maintaining this boundary helps applications authenticate users accurately, avoid token confusion, and deploy OIDC safely across web, mobile, and services.

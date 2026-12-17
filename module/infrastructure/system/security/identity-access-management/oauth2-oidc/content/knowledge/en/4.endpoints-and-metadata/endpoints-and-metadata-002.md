# UserInfo, revocation, introspection, and end-session endpoints

OAuth 2.0 and OpenID Connect (OIDC) use multiple endpoints for components to exchange tokens, user information, authorization state, and session state. Each endpoint has a distinct purpose and caller. Clients typically call UserInfo or revocation; resource servers call introspection to check an access token; and OIDC applications initiate sign-out through the OpenID Provider's (OP) end-session endpoint.

Understanding these endpoints correctly enables web, mobile, and service applications to manage identity, access permissions, and login sessions consistently. OAuth 2.0 focuses on resource access authorization; OIDC adds user authentication and identity claim exchange. An endpoint is only an interface point: calling the right URL does not by itself prove that a token is valid or that a user is authorized to perform an action.

## 1. Authorization server endpoints and metadata

An endpoint is a protocol address that a participating component calls to perform a defined function. For instance, the authorization endpoint receives authorization requests, the token endpoint issues tokens, the UserInfo endpoint returns user claims, and the revocation endpoint receives token revocation requests.

Instead of guessing or concatenating URLs from a domain name, clients and resource servers should obtain endpoints from trusted configuration or provider-published metadata. In OIDC, OpenID Provider Discovery serves a JSON document at a discovery address derived from the issuer, typically of the form `https://id.example.com/.well-known/openid-configuration`. OAuth Authorization Server Metadata is defined separately in RFC 8414 and uses OAuth's discovery convention.

Example of a condensed OIDC metadata document:

```json
{
  "issuer": "https://id.example.com",
  "authorization_endpoint": "https://id.example.com/authorize",
  "token_endpoint": "https://id.example.com/token",
  "userinfo_endpoint": "https://id.example.com/userinfo",
  "jwks_uri": "https://id.example.com/.well-known/jwks.json",
  "revocation_endpoint": "https://id.example.com/revoke",
  "introspection_endpoint": "https://id.example.com/introspect",
  "end_session_endpoint": "https://id.example.com/logout"
}
```

This is an illustrative example; actual endpoints depend on the provider and supported features. Some fields are core components of OIDC metadata, whereas revocation, introspection, or end-session may be published when the OP/authorization server implements those corresponding features. Do not assume every provider exposes all endpoints.

| Endpoint | Typical caller | Purpose |
|---|---|---|
| `userinfo_endpoint` | OIDC client | Retrieve claims about the user using an access token. |
| `introspection_endpoint` | Resource server or component authorized to inspect tokens | Query the authorization server whether a token is still active and retrieve related attributes. |
| `revocation_endpoint` | OAuth client | Request the authorization server to revoke an access token or refresh token. |
| `end_session_endpoint` | OIDC relying party (RP), i.e., client application | Initiate session logout at the OP using the RP-Initiated Logout mechanism. |

When processing metadata, verify that `issuer` matches the configured or trusted issuer exactly. Fetch metadata only over HTTPS from trusted sources; verify that endpoints belong to the correct provider and do not allow arbitrary user-supplied issuer inputs to trigger unexpected outbound network requests. In multi-tenant systems, enforce an allowlist of issuers, permitted domains, and address resolution policies to prevent SSRF or provider mix-ups. Metadata and public keys can change over time, so controlled updates and key rotation must be supported.

## 2. UserInfo endpoint: retrieving user claims

The UserInfo endpoint is an OIDC protected resource. After completing authentication and receiving an access token, the client can send the token to this endpoint to obtain claims about the signed-in user. The OP decides which claims to return based on scopes, consent, policies, and available data.

Common OIDC scopes include:

- `openid`: required to request OIDC authentication and receive an ID token.
- `profile`: requests profile claims such as display name, given name, or profile picture if provided and permitted by the OP.
- `email`: requests the email claim and email verification status if supported.
- `address`, `phone`: requests the corresponding address or phone number claim groups.

Scopes only express requested claim groups; they do not guarantee the OP will return every claim in the group. User consent and OP policies may restrict data. Clients should request only the information required for application functionality.

Clients typically call UserInfo via HTTP GET and send the access token in the `Authorization` header:

```http
GET /userinfo HTTP/1.1
Host: id.example.com
Authorization: Bearer ACCESS_TOKEN
Accept: application/json
```

The response may be JSON containing claims:

```json
{
  "sub": "user-2481",
  "name": "Nguyen An",
  "given_name": "An",
  "email": "an@example.com",
  "email_verified": true
}
```

The values above are hypothetical data. The `sub` claim is the subject identifier issued by the OP and is a mandatory claim in an OIDC-compliant UserInfo response. If the client has received an ID token, it must compare the `sub` in the UserInfo response with the `sub` in the ID token. If the two values do not match, the client must reject the response because the data may not belong to the same user or issuer.

UserInfo does not replace ID token validation. The client must still verify the signature, issuer, audience, expiration, and required claims of the ID token before establishing a login session. An access token is sent to UserInfo; an ID token is not a bearer credential for calling this endpoint. Do not place access tokens in the query string because URLs can be recorded in logs, browser history, or analytics systems.

An access token may be an opaque token or a JWT; clients should not decode it and infer permissions from its contents unless the protocol specifies doing so. Clients must transmit tokens over TLS, handle `401`/`403` errors appropriately, and avoid logging tokens. If an access token is expired or revoked, the OP may reject the UserInfo request.

## 3. Introspection endpoint: checking access token state

Token introspection is defined in RFC 7662. A resource server sends a token to the authorization server's introspection endpoint to ask whether the token is active and receive additional metadata if permitted. This approach is useful for opaque tokens because the resource server cannot verify the token's contents locally by signature.

The introspection endpoint is a protected endpoint. The caller is typically a resource server or an authorized system; it must authenticate using the method required by the authorization server. Do not expose this endpoint publicly so that arbitrary users can probe token states. When a resource server calls it, the request is typically sent via HTTP POST with form-encoded data:

```http
POST /introspect HTTP/1.1
Host: id.example.com
Authorization: Basic BASE64_RESOURCE_SERVER_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

token=ACCESS_TOKEN&token_type_hint=access_token
```

The authentication method in the example is illustrative only. The resource server must use a method registered with and supported by the authorization server; do not assume all systems use HTTP Basic. Do not put the token in the URL or log requests containing tokens.

An active response may look like:

```json
{
  "active": true,
  "scope": "orders.read profile",
  "client_id": "orders-web",
  "sub": "user-2481",
  "aud": "orders-api",
  "iss": "https://id.example.com",
  "exp": 1796400000,
  "iat": 1796396400,
  "token_type": "Bearer"
}
```

If the token is invalid, expired, revoked, or unrecognized by the authorization server, the response typically indicates `active: false`. Additional fields may appear depending on token type and disclosure policy. Resource servers must not assume every field is always present.

`active: true` only indicates that the authorization server considers the token active at the time of introspection. The resource server must still verify that the token is intended for its API, that the scopes are sufficient for the endpoint, that the subject has permissions on the specific object, and that other access policies are satisfied. For example, an active token with only `orders.read` cannot be used to perform an order deletion operation.

Introspection is commonly used with opaque tokens or when the resource server needs the latest state from the authorization server. For signed JWTs, a resource server can verify them locally using public keys retrieved from `jwks_uri`, though this cannot reflect immediate revocation without an additional state mechanism. Introspection results can be cached to reduce load, but the longer the cache duration, the slower token state changes take effect. Cache duration must balance performance against rapid revocation requirements.

## 4. Revocation endpoint: requesting token revocation

The revocation endpoint is defined in RFC 7009. OAuth clients use this endpoint to ask the authorization server to invalidate issued tokens, typically a refresh token or an access token. Revocation is useful when a user logs out, disconnects an application, an administrator detects compromised credentials, or an application wants to terminate granted access.

A revocation request typically uses HTTP POST with the token in the body:

```http
POST /revoke HTTP/1.1
Host: id.example.com
Authorization: Basic BASE64_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

token=REFRESH_TOKEN&token_type_hint=refresh_token
```

Confidential clients must authenticate using their registered method. Public clients cannot use an embedded client secret; when not authenticating as a confidential client, the request must identify the client according to RFC 7009 rules and authorization server configuration. `token_type_hint` is only a hint about token type to help the server process efficiently and does not replace identifying the actual token.

According to RFC 7009, the endpoint typically returns a success response even if the submitted token is invalid or already revoked. This behavior prevents leaking to the caller whether a specific token exists. Therefore, clients should not interpret a success response as proof that a valid token was revoked for the first time; clients should delete local token copies and update session state according to policy.

Revoking a refresh token prevents the client from continuing to use that refresh token to request new access tokens. According to RFC 7009, when revoking a refresh token, the authorization server SHOULD also invalidate access tokens issued under the same authorization grant; when revoking an access token, the server MAY invalidate the associated refresh token. Exact implementation and effective timing must be verified against the provider's policies. If refresh token rotation is used, detecting reuse of an old token may cause the authorization server to revoke the entire family of related tokens.

Revocation and expiration are two distinct mechanisms. Expiration is the state where a token becomes invalid after its `exp` timestamp; revocation is an active action that renders a token unacceptable before or at expiration. With self-contained JWTs verified offline by a resource server, a revoked token may still be accepted until expiration unless the resource server checks state or receives revocation signals. Systems must therefore choose access token lifetimes, introspection, denylists, revocation events, or other mechanisms suited to sensitivity levels.

## 5. End-session endpoint: logging out of an OpenID Provider session

The end-session endpoint is published by an OP so a relying party (RP), i.e., an OIDC application, can initiate a logout flow according to the OpenID Connect RP-Initiated Logout specification. This endpoint is typically advertised in metadata as `end_session_endpoint`; not every OP implements or publishes this capability.

When a user chooses to sign out, the RP can redirect the browser to the end-session endpoint with appropriate parameters. Common parameters include:

- `id_token_hint`: previously received ID token, helping the OP identify the associated session or user. This parameter is recommended by the RP-Initiated Logout specification.
- `post_logout_redirect_uri`: URI to which the OP may redirect the user after logout. This URI must be registered and matched against the client's configuration.
- `state`: random value allowing the RP to correlate the post-logout response with the initiated request.
- `client_id`: may be used when appropriate per specification, such as when `id_token_hint` is omitted and the OP needs to identify the client.

Illustrative URL example:

```text
https://id.example.com/logout?
  id_token_hint=ID_TOKEN&
  post_logout_redirect_uri=https%3A%2F%2Fapp.example.com%2Flogged-out&
  state=RANDOM_LOGOUT_STATE
```

This is a conceptual example; applications must construct the URL based on metadata and parameter encoding rules. Do not allow redirects to arbitrary user-supplied URIs. Upon return, the RP must verify `state` if sent and accept only registered redirect URIs.

Logout spans multiple distinct scopes:

1. **Application (RP) logout:** the application clears its local session, session cookies, and user-bound authentication data.
2. **OP logout:** the end-session endpoint asks the OP to terminate the SSO login session according to OP policy. Whether the OP prompts the user for confirmation or enforces additional conditions depends on the implementation.
3. **Token revocation:** the client calls the revocation endpoint to request that tokens no longer be accepted. This is a separate operation and does not happen automatically simply because the browser left the application page or the OP ended the SSO session.

Accordingly, the RP should clear its local session immediately when processing a logout request while also initiating OP logout if needed. If the application needs to prevent access tokens or refresh tokens from continuing to be used, revocation must be performed per policy. Front-Channel Logout and Back-Channel Logout are mechanisms for coordinating logout between an OP and multiple RPs; they relate to session management but are separate specifications and should not be conflated with calling the end-session endpoint.

## 6. How endpoints coordinate in a real-world scenario

Suppose a user signs in to an ordering application using OIDC. The application receives an ID token and an access token. Next:

1. The application verifies the ID token and may call UserInfo to retrieve additional permitted claims.
2. The application sends the access token to the Orders API.
3. The Orders API calls the introspection endpoint if it needs to verify token status at the authorization server; it then still checks audience, scopes, and order-level permissions.
4. When the user disconnects the application or an administrator requests terminating access, the client calls the revocation endpoint for the refresh token and/or access token according to policy.
5. When the user signs out, the application clears its local session and may redirect the browser to the end-session endpoint to end the session at the OP.

The diagram below shows which parties call each endpoint. Depending on the system, some steps may be unnecessary or performed by a backend component instead of the browser.

```mermaid
sequenceDiagram
    participant RP as OIDC Client / RP
    participant OP as OpenID Provider
    participant API as Resource Server
    RP->>OP: Read discovery metadata
    OP-->>RP: userinfo, revocation, end_session, and issuer
    RP->>OP: UserInfo with access token
    OP-->>RP: User claims, including sub
    RP->>API: Call API with access token
    API->>OP: Token introspection (if applicable)
    OP-->>API: active and token metadata
    API-->>RP: API result after permission checks
    RP->>OP: Refresh/access token revocation (when needed)
    OP-->>RP: Revocation response
    RP->>OP: Redirect browser to end-session endpoint
    OP-->>RP: Complete logout flow / registered redirect
```

A key point is that introspection and revocation have different call directions: the resource server queries token state; the client requests token revocation. UserInfo returns user data to the client; the end-session endpoint coordinates session logout at the OP.

## 7. Security risks and common implementation pitfalls

- **Using the wrong token type:** sending an ID token to UserInfo or a resource server instead of an access token. Use access tokens for protected resources and ID tokens for the client to verify authentication results.
- **Ignoring `sub` in UserInfo:** the data may not match the user in the ID token. Compare both `sub` values and reject mismatched responses.
- **Trusting `active: true` without authorization checks:** a token may be active yet have the wrong audience or lack required scopes. The resource server must still verify the token is meant for the API and check permissions on the specific resource.
- **Exposing the introspection endpoint publicly:** attackers could probe token status or amplify load. Require resource server authentication, restrict caller permissions, and monitor access.
- **Writing tokens to logs or URLs:** tokens can be captured via proxy logs, browser history, monitoring systems, or referrers. Transmit tokens in headers/bodies over TLS and mask sensitive data when logging.
- **Assuming revocation immediately affects all APIs:** resource servers may cache results or verify JWTs offline. Design TTLs, introspection, or state mechanisms to match revocation latency requirements.
- **Treating OP logout as token revocation:** ending an SSO session does not necessarily invalidate previously issued tokens. Handle RP sessions, OP sessions, and token lifecycles separately.
- **Allowing arbitrary post-logout redirects:** attackers can abuse redirection to send users to phishing pages. Register and perform exact matching on redirect URIs.
- **Trusting metadata from an untrusted issuer:** the application might call endpoints controlled by an attacker. Verify the issuer and restrict metadata sources.

## 8. Endpoint operations checklist

Before deploying an integration to production, verify:

1. The issuer and metadata are retrieved from a trusted source over HTTPS, and `issuer` matches the expected configuration exactly.
2. The client calls UserInfo using an access token; verifies the ID token before creating a session; and compares UserInfo `sub` with ID token `sub`.
3. The resource server authenticates when calling introspection and validates `active`, issuer, audience, expiration, and scopes; cache duration matches revocation requirements.
4. The client calls the revocation endpoint using an authentication method appropriate for its client type; tokens are removed from local storage after processing the request.
5. The application distinguishes between refresh token revocation, access token revocation, token expiration, and SSO session termination.
6. The RP clears its local session, validates `state`, and uses only registered `post_logout_redirect_uri` values when calling the end-session endpoint.
7. Tokens, credentials, and sensitive data never appear in URLs, logs, telemetry, or error reports.
8. The system handles unavailable endpoints, metadata changes, key rotation, and authorization server errors gracefully.

By understanding which endpoint serves user data, which verifies token status, which revokes access, and which terminates the OP session, development teams can build consistent sign-in, API calling, disconnection, and sign-out flows across web, mobile, and backend services.

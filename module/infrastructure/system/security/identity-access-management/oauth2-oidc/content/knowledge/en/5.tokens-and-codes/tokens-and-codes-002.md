# Access Tokens and Resource Server Access Permissions

In OAuth 2.0, an access token is the credential a client uses to request access to a protected resource. The resource server receives the token, verifies it according to its trust contract with the authorization server, and then checks permissions on the specific API and resource. The access token is therefore the link connecting an authorization decision with permission enforcement in the system.

An access token is not a user password, authorization code, refresh token, or ID token. Each type has its own purpose and place of use. An authorization code is exchanged at the token endpoint; a refresh token is sent to the authorization server to request new tokens; an OpenID Connect (OIDC) ID token carries authentication information intended for the client; and an access token is sent to the resource server to access an API. Using the wrong token type can break the security boundary between authentication and authorization.

## What Permissions Does an Access Token Represent?

The authorization server issues an access token after a grant is approved according to policy. The token may represent permissions delegated by a resource owner to a client, or permissions of the client/workload itself. The permission contents depend on the grant type, client, user (if present), target resource server, and authorization server policy.

For example, a calendar app requests permission to read events. The authorization server may issue a token to the client with the `calendar.events.read` scope, restricted audience for the Calendar API, and a short lifetime. When the client calls the API, the token indicates which credential the request presents and which permissions were granted under the issuer's model. The resource server still needs to check whether the caller has permission to read the specific calendar requested.

Main parties in the flow:

| Role | Responsibilities Related to Access Tokens |
|---|---|
| Resource owner | May allow a client to access their data or functionality in user-involved flows |
| Client | Receives, protects, and sends the access token to the appropriate resource server |
| Authorization server | Evaluates grants and policies, and issues tokens with corresponding permissions |
| Resource server | Verifies the token and enforces scopes, object-level permissions, and API policies |

Not every access token is tied to an end user. In the Authorization Code Flow, the token typically represents permissions delegated by a user to the client. In Client Credentials, the token may represent a client or workload; one should not assume there is always an interactive user, consent, or a UI login session. The resource server must understand token semantics according to the grant and the contract agreed upon with the authorization server.

## Access Tokens Do Not Have a Single Mandatory Format

OAuth 2.0 does not require an access token to be a JWT. Two common forms are:

| Token Form | Characteristics | How the Resource Server Verifies |
|---|---|---|
| Opaque token | An unpredictable string without public claim structure that the client needs to read | Calls an introspection endpoint or uses a state-lookup mechanism agreed upon by both parties |
| JWT access token | A structured token with claims and a signature; can be verified locally by the resource server | Verifies the signature using trusted keys and checks issuer, audience, expiration, and relevant claims |

Clients should not rely on decoding a token string to infer permissions. If the token is a JWT, reading the payload only shows the data encoded in the structure; it does not prove that the signature is valid or that the token was issued by a trusted issuer. If the token is opaque, the client does not need to interpret its contents either. In both cases, the access token is a credential meant for the resource server.

A JWT access token following a common profile may contain claims such as `iss`, `sub`, `aud`, `exp`, `iat`, `jti`, `client_id`, and `scope`. The exact set of claims depends on the profile and agreement between the authorization server and resource server. Never assume every JWT has all of these claims or that every issuer uses the same claim name for scope.

Illustrative payload example—not a real token and not representative of a single configuration standard:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-4821",
  "aud": "https://api.example.com/calendar",
  "client_id": "calendar-mobile",
  "scope": "calendar.events.read",
  "iat": 1796400000,
  "exp": 1796400900
}
```

In this example, `iss` identifies the issuer; `sub` identifies the subject within the issuer's scope; `aud` identifies the intended recipient API; `client_id` identifies the client; `scope` describes the permission set; `iat` and `exp` represent the issuance and expiration timestamps. For tokens from Client Credentials, `sub` may represent a client or workload rather than a user. The resource server must interpret claims according to the issuer's profile and contract.

## Sending an Access Token to the Resource Server

For a bearer access token, the client typically sends the token in the HTTP `Authorization` header using the `Bearer` scheme over TLS:

```http
GET /v1/calendars/me/events HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

A bearer token has an important property: whichever party holds the token can attempt to use it without proving possession of an additional private key. Therefore, if the token is copied from logs, URLs, memory, or devices, an attacker can use the token within its validity limits and policies. Clients should not place tokens in query strings, fragments, URLs, error payloads, logs, or telemetry; these places are easily persisted and propagated unexpectedly.

Tokens must be transmitted over TLS and stored according to the platform's protection capabilities. A backend can keep tokens server-side; a mobile app should use OS-provided secure storage; an SPA needs to restrict token readability by JavaScript and may consider a backend-for-frontend. Architectural choices differ, but the goal is the same: reduce the chance of token theft and limit the impact if a credential is leaked.

In systems needing to reduce the replay risk of bearer tokens, **sender-constrained** access tokens can be used if supported by the authorization server and resource server. For example, mutual TLS binds the token to a client certificate; Demonstrating Proof of Possession (DPoP) requires the client to create a proof using a corresponding private key. These mechanisms add proof of key possession, but do not eliminate the requirement to verify the token, scopes, and resource permissions.

## How Does the Resource Server Verify a Token?

The resource server must verify the token according to its exact token type and trusted issuer metadata. A token must never be accepted merely because it appears well-formed, contains desired claims, or is accompanied by client-supplied scopes.

**For a JWT access token**, the verification process typically includes:

1. Accept only the token format and type the API expects; do not confuse an ID token with an access token.
2. Verify the signature using public keys retrieved from the JWKS of a pre-configured trusted issuer. Allow only signing algorithms on a configured safe allowlist; do not choose the algorithm solely based on the token header.
3. Verify that `iss` exactly matches the trusted issuer and `aud` contains the identifier of the current resource server.
4. Check `exp`, and `nbf` if present, applying a small, bounded clock skew tolerance. Do not accept expired tokens or tokens not yet valid.
5. Verify required claims according to the profile and policy, such as client, subject, scope, token type, or sender-binding information like `cnf` when applicable.
6. After the token is valid, check permissions on the specific endpoint, action, and object before executing the operation.

The resource server should handle key rotation by refreshing JWKS from trusted metadata, identifying `kid` in the valid key set, and maintaining an appropriate caching policy. If no matching key is found or the signature is invalid, the token must be rejected. Never skip signature verification when the key server is temporarily unreachable.

**For an opaque access token**, the resource server can call the authorization server's introspection endpoint over a protected server-to-server channel. Introspection requests are typically authenticated using the resource server's credentials. The response may include `active`, `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, and other details depending on policy. The resource server must only use responses from a trusted authorization server, verify that the token is active, and enforce audience, scope, expiration constraints, and resource permissions. Caching introspection results should be weighed to balance performance against token revocation latency.

Overview diagram:

```mermaid
sequenceDiagram
    participant C as Client
    participant RS as Resource server
    participant AS as Authorization server
    C->>RS: API request + access token
    alt JWT access token
        RS->>RS: Verify signature, iss, aud, exp, and claims
    else Opaque access token
        RS->>AS: Introspection over protected channel
        AS-->>RS: active and permission info
    end
    RS->>RS: Check scope and resource permissions
    alt Conditions met
        RS-->>C: Return data
    else Invalid or insufficient permissions
        RS-->>C: Appropriate 401 or 403
    end
```

## Scopes and Resource Permissions

Scopes represent groups of operations that a client is allowed to request or has been granted, per API convention. For example:

- `calendar.events.read`: read calendar events.
- `calendar.events.write`: create or update events.
- `files.upload`: upload files to storage.
- `reports.read`: read reports.

Specific scope names and meanings are agreed upon between the authorization server and resource server. A client may request many scopes, but the authorization server may grant fewer depending on consent, policy, client type, or the resource owner's permissions. The resource server must rely on the actual scopes of the verified token, not on a scope parameter sent by the client in an API request.

Scopes generally describe functional-level permissions and do not necessarily determine which specific objects can be accessed. A token with `calendar.events.read` does not automatically allow reading every calendar in the system. The API still needs to check the subject's permissions on the specific calendar, tenant or workspace, sharing relationships, account status, and business conditions. Skipping this step can lead to Broken Object Level Authorization (BOLA), also commonly known as IDOR.

Scopes are also not synonymous with roles. A role is an authorization concept within an application or organization, such as `workspace-admin`; a scope is a permission attached to an access token according to the protocol and API contract. A system may map scopes to application permissions, but the resource server must enforce policies explicitly and not infer administrative privileges merely from a similarly named scope.

## Responses When a Token Is Invalid or Lacks Permissions

The resource server needs to distinguish credential verification failures from cases where a credential is valid but lacks sufficient permissions:

| Situation | Typical Response | Meaning |
|---|---|---|
| Missing token, malformed, expired, or unverifiable | `401 Unauthorized` | The request lacks a valid credential for the resource server |
| Valid token but missing required scope or permissions | `403 Forbidden` | The subject has been identified by a credential, but is not permitted to perform the operation |

For Bearer tokens, the challenge may describe errors such as `invalid_token`; cases of missing permissions may return `insufficient_scope` according to applicable rules. Responses should not leak tokens, keys, internal verification details, or sensitive information. The client may need to request a new token when appropriate, but must not loop requests infinitely with the same token or self-elevate scopes without a valid authorization process.

## Expiration, Refresh, and Revocation

Access tokens typically have a short lifetime to limit the window in which an attacker can use a leaked token. When a token expires, the client can use a refresh token at the token endpoint if the authorization server issued one and policy permits. Refresh tokens must not be sent to the resource server. The API only accepts access tokens intended for that resource server.

When refresh token rotation is supported, the authorization server issues a new refresh token and invalidates the old one; detecting reuse of an old refresh token can help identify a copied credential. When a user revokes consent or the system detects risk, the authorization server may revoke refresh tokens and/or access tokens via the revocation endpoint if supported. With self-contained JWTs, a resource server may continue accepting a token until `exp` unless there is an additional state-checking mechanism or revocation list. Therefore, short lifetimes, introspection or state-checking mechanisms, and incident response procedures must be designed according to risk level.

Deleting an application session cookie does not automatically revoke a copied access token. Similarly, revoking a refresh token does not necessarily invalidate all already-issued access tokens immediately. The system must identify which state layers need to be terminated and understand the revocation latency of each token type.

## Example: Calendar API Checking Event Read Permissions

An connects a mobile calendar app to her account and grants permission only to read events:

1. The app completes the Authorization Code Flow with PKCE. The authorization server issues an access token with the event-reading scope and an audience targeted at the Calendar API.
2. The app sends the access token to the Calendar API over HTTPS in the `Authorization: Bearer` header.
3. The Calendar API verifies the JWT signature or introspects the opaque token according to its trust configuration. The API checks issuer, audience, expiration, and scopes.
4. The API checks whether An has permission to view the requested calendar. If the token is valid but the calendar belongs to another workspace that An cannot access, the API rejects the request.
5. If the token expires, the app can refresh it at the authorization server per policy. After receiving a new access token, the app retries the API call; the API still performs full verification and permission checks.

In this example, the token is proof of permissions granted to the client in a specific context. It does not replace permission checks for individual calendars, events, or workspaces.

## Principles for Protecting Access Tokens

- Only send access tokens to a resource server with the matching audience and over TLS.
- Do not place tokens in URLs, logs, analytics, error messages, or unprotected storage.
- Issue minimal scopes and lifetimes appropriate for the needed functionality.
- Verify signature, issuer, audience, expiration, and claims per profile; do not merely decode a JWT and trust its payload.
- Use introspection securely for opaque tokens and account for revocation latency when caching results.
- Check permissions on the object, tenant, and action at the resource server for every request.
- Consider DPoP or mutual TLS when tokens must be bound to a key-holding client.
- Protect refresh tokens separately; do not send refresh tokens to APIs.

These principles apply across web, SPA, mobile, and services. Token storage and client authentication methods differ by application type, but the resource server must still verify credentials and enforce permissions before granting data access.

## Self-Check

1. Why does OAuth 2.0 not require access tokens to be JWTs?
2. Besides the signature, what does a resource server need to check when receiving a JWT access token?
3. Why is the `calendar.events.read` scope not enough to allow reading every calendar?
4. What is the difference between `401 Unauthorized` and `403 Forbidden` when handling access tokens?
5. Why must refresh tokens not be sent to the resource server?

Learners master this topic when they can explain what permissions an access token represents, choose appropriate verification approaches for JWT or opaque tokens, and describe how a resource server checks both API-level permissions and permissions on specific resources.

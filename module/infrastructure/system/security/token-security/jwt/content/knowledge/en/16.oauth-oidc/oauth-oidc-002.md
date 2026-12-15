# Distinguishing Access Tokens, ID Tokens, and Refresh Tokens

## 1. Why Are the Three Token Types Easily Confused?

In an OpenID Connect (OIDC) login flow, a client can simultaneously receive an **ID token**, an **access token**, and sometimes a **refresh token**. All three are credentials exchanged as strings, can be transmitted in HTTP requests, and may relate to the same user. However, they serve three distinct purposes:

- **ID token:** conveys assertions about the authentication result and subject to the OIDC client.
- **Access token:** allows the client to request access to protected resources at a resource server within the granted scope.
- **Refresh token:** allows the client to request a new access token from the authorization server when policy conditions are met.

A common design mistake is sending an ID token to an API simply because it has a JWT signature and contains `sub`, or sending a refresh token to a resource server assuming every token can be used like a bearer access token. Both mistakes confuse **purpose and intended recipient**.

Remember:

```text
ID token       -> OIDC client
Access token   -> Resource server / API
Refresh token  -> Authorization server / token endpoint
```

**Do not choose a token based on whether it looks like a JWT. Choose based on purpose, audience, and the protocol-defined recipient.**

This article falls within the general **Security - JSON Web Token (JWT)** scope, focusing on security boundaries between credential types in OAuth 2.0 and OpenID Connect, independent of any programming language or framework.

## 2. Overview Comparison Table

| Criterion | ID Token | Access Token | Refresh Token |
| --- | --- | --- | --- |
| Purpose | Convey authentication result and subject claims to the client | Access protected resources | Obtain a new access token |
| Protocol/framework | OpenID Connect | OAuth 2.0 and the applicable access token profile | OAuth 2.0 |
| Primary recipient | OIDC client | Resource server/API | Authorization server |
| Typical audience | `client_id` of the OIDC client | API/resource server or resource audience | Authorization server/token endpoint per issuance mechanism |
| Format | JWT per OIDC; can be signed and optionally encrypted per profile | Can be opaque or JWT | Typically an opaque string; OAuth does not mandate JWT format |
| Contents | Issuer, subject, audience, timestamps, authentication info, and OIDC claims | Permissions/scope, subject or client, audience, timestamps, and profile metadata | Credential referencing authority to continue token issuance; not a business claims set for APIs |
| Verifier | OIDC client | Resource server | Authorization server |
| Where used | Processing login/identity result at the client | Header or access token transport mechanism to an API | Token request to the authorization server |
| Lifecycle | ID token expiration; tied to the authentication result | Typically short-lived | Typically longer-lived than access tokens; can be rotated and revoked |
| If compromised | Can expose authentication details and be abused if a client accepts it improperly | Can be used to access APIs within the token's scope | Can be used to obtain new access tokens; typically poses a longer-lasting risk |

Lifetime, format, claims, and revocation mechanisms depend on the authorization server's profile and policy. The table describes standard roles and does not impose a single implementation approach.

## 3. ID Token: Proof of Authentication Result for the Client

### 3.1. What Is an ID Token?

An ID token is defined in OpenID Connect Core 1.0. It is a JWT containing assertions about **user authentication and the subject** in an OIDC transaction. The authorization server acting as an OpenID Provider (OP) issues the ID token to the client after processing the authentication request.

The ID token answers questions such as:

- Which issuer issued the assertion?
- Who is the authenticated subject within that issuer's scope?
- Which client was the token issued for?
- When was the token issued and when does it expire?
- Is there a nonce or authentication time/method detail that must be checked?

An ID token **is not an API access authorization**. It informs the client of the authentication result per the OIDC protocol; resource servers must not accept ID tokens as access tokens by default.

### 3.2. Common Claims in an ID Token

Illustrative payload example:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user-2481",
  "aud": "shopping-client",
  "exp": 1893456900,
  "iat": 1893456000,
  "auth_time": 1893455900,
  "nonce": "login-request-nonce-91"
}
```

| Claim | Meaning |
| --- | --- |
| `iss` | Issuer that issued the ID token |
| `sub` | Subject identifier scoped to the issuer |
| `aud` | Client or clients for which the ID token is intended; typically must contain the verifying client's `client_id` |
| `exp` | Expiration time of the ID token |
| `iat` | Issued-at time of the ID token |
| `auth_time` | Time when the user was authenticated, when requested/returned |
| `nonce` | Value binding the ID token to the initial authentication request if the client sent a nonce |
| `acr`, `amr` | Information about authentication level or method, when provided |
| `azp` | Authorized party; checked per OIDC rules, especially when audience has multiple values |

Not every claim is mandatory in every ID token. The client must apply the exact requirements of OIDC Core and the parameters in the authentication request.

### 3.3. Who Verifies the ID Token?

The **OIDC client** verifies the ID token before using its claims to establish or update local login state. Key checks typically include:

1. Obtaining the issuer and keys from trusted OIDC configuration/metadata.
2. Verifying the signature using an allowed algorithm and key.
3. Matching `iss` against the expected issuer.
4. Checking that `aud` contains the client's `client_id`.
5. Checking `exp`, `iat`, and timing constraints.
6. If the authentication request sent `nonce`, matching the value in the ID token against the stored nonce for that request.
7. If `azp` is present, verifying that it matches `client_id`; when `aud` has multiple values, handling per OIDC requirements.
8. Checking additional conditions such as `auth_time`, `at_hash`, or `c_hash` when required by the flow/profile.

Merely decoding the payload to read `sub` is insufficient. The client may only trust claims after verifying the ID token and binding it to the proper authentication request.

### 3.4. An ID Token Does Not Prove the Bearer Is the Subject

An ID token is an assertion issued by the OP to the client. If the token is copied, a valid signature does not prove that the party submitting the token is the original user. The client must protect the ID token, bind the response to the request using `state` and `nonce` where applicable, and manage the local session according to policy.

Nor should an ID token be sent across multiple APIs as a shared credential. Its audience is the client, not every resource server.

## 4. Access Token: Credential for Accessing APIs

### 4.1. What Is an Access Token?

An access token is a credential issued in OAuth 2.0 for the client to present to a resource server when requesting access to resources. The token represents granted authorization within a specific scope, audience, and lifetime.

An access token may represent:

- A user who authorized the client.
- The client itself or a workload in a flow without a direct user.
- Another identity/principal depending on the grant and profile used.

Therefore, not every access token is tied to a user login session.

### 4.2. An Access Token Can Be Opaque or JWT

OAuth 2.0 does not require access tokens to be JWTs.

| Access Token Form | Characteristics | How the Resource Server Validates It |
| --- | --- | --- |
| **Opaque/reference** | Reference string that does not expose claims directly | Looks up state or calls introspection per RFC 7662 / trusted data store |
| **JWT access token** | Carries claims, typically signed with JWS | Verifies signature, issuer, audience, lifetime, token type, and policy |

If the authorization server issues JWT access tokens per [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068), that profile specifies how to represent and validate them. For example, the header might be:

```json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "as-signing-key-01"
}
```

Illustrative payload:

```json
{
  "iss": "https://authorization.example.org",
  "sub": "account-42",
  "aud": "https://api.example.org/orders",
  "client_id": "shopping-client",
  "iat": 1893456000,
  "exp": 1893456900,
  "jti": "access-token-7f31",
  "scope": "orders:read"
}
```

This is an illustrative example, not a signed token. `scope` and other claims are interpreted according to the profile and agreement between the authorization server and the resource server. One cannot assume an arbitrary payload with `iss`, `sub`, and `aud` is an RFC 9068-compliant JWT access token.

### 4.3. Who Verifies the Access Token?

The **resource server/API** verifies the access token. When the token is a JWT, the process typically includes:

1. Confirming the token belongs to a supported access token type/profile.
2. Matching the issuer against a trusted authorization server.
3. Selecting the verification key from a trusted source; `kid` only helps select a key within the established set.
4. Accepting only configured algorithms and verifying the signature.
5. Checking that the audience matches the receiving resource server.
6. Checking lifetime and mandatory claims.
7. Evaluating scope/permissions together with permissions on the specific resource.
8. Checking revocation status or sender constraints if required by the system.

For opaque tokens, the resource server can query the authorization server via Token Introspection or look up state using a supported mechanism.

### 4.4. An Access Token Does Not Automatically Permit Every Operation

Suppose an access token has:

```json
{
  "aud": "orders-api",
  "scope": "orders:read"
}
```

The token may be appropriate for requesting to read orders, yet the API must still verify whether the subject has permission to view the **specific order**. Scope is one condition of the policy, not an absolute license across all resources.

An access token also does not necessarily prove how the user authenticated. If the API requires information about authentication level, it must rely on an agreed profile/claims and verify from the proper source rather than inferring it from the fact that the token is a JWT.

### 4.5. How an Access Token Is Presented

For a bearer access token, the client typically sends:

```http
GET /orders HTTP/1.1
Host: api.example.org
Authorization: Bearer <access-token>
```

Per RFC 6750, a bearer token is a credential that any possessor can present to use. Therefore, HTTPS/TLS, secure storage, avoiding logging tokens/putting them in URLs, and limiting scope/audience/lifetime are necessary. Some systems use sender-constrained tokens such as DPoP or mutual TLS; in those cases, the resource server must validate the binding proof as well, not just the token string.

## 5. Refresh Token: Credential for Requesting a New Access Token

### 5.1. What Is a Refresh Token?

A refresh token is used by a client to request a new access token from the authorization server. It enables the client to continue access without repeating the entire login flow, provided the refresh credential and associated session/policy remain valid.

A refresh token:

- Is sent to the **authorization server/token endpoint**.
- Is not sent to a resource server to call business APIs.
- May be an opaque string; OAuth 2.0 does not require it to be a JWT.
- Has its own lifetime, scope, client binding, and revocation policy.
- Can be rotated to limit the reuse of copied tokens.

### 5.2. Refresh Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>RS: API request + access token
    RS-->>C: Access token expired / invalid
    C->>AS: Token request + refresh token
    AS->>AS: Validate refresh token, client, and policy
    alt Refresh token valid
        AS-->>C: New access token (+ new refresh token if applicable)
        C->>RS: API request + new access token
        RS-->>C: Authorized response
    else Refresh token invalid or revoked
        AS-->>C: Deny token issuance
        C-->>C: Require re-authentication per policy
    end
```

A refresh token does not "extend the signature" on an old access token. The authorization server performs a fresh issuance decision and may issue an access token with new claims, audience, scope, and lifetime.

### 5.3. Refresh Tokens Usually Carry High Risk

A compromised access token typically allows resource access within that token's scope and lifetime. A compromised refresh token can allow an attacker to repeatedly request new access tokens, extending their access window. Therefore:

- Send refresh tokens only to the authorization server as prescribed by the protocol.
- Store them securely and restrict read access.
- Bind them to the client/session if supported by the protocol.
- Set appropriate lifetime, idle timeout, and absolute lifetime limits.
- Revoke them upon detecting compromise or when the session ends.
- Consider rotation and reuse detection.

### 5.4. Refresh Token Rotation

With rotation, after the current refresh token is successfully used, the authorization server issues a new refresh token and invalidates the old one. If the old token is reused, the system can treat that as an indication of token theft/duplication and revoke the associated token family/session per policy.

Rotation requires storing the relationship between issuances and having rules for handling cases where a client resubmits an old token. Merely changing the token string without tracking state does not establish a reliable reuse-detection mechanism.

## 6. Three Tokens in the OpenID Connect Authorization Code Flow

A common OIDC flow uses the Authorization Code Flow. The client requests the `openid` scope, often along with other scopes such as `profile` or `email`. When exchanging the authorization code at the token endpoint, the client can receive an ID token and an access token; a refresh token may be issued depending on conditions and policy.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as OIDC Client
    participant OP as OpenID Provider / Authorization Server
    participant API as Resource Server
    U->>C: Start login
    C->>OP: Authorization request (scope=openid, state, nonce, PKCE)
    OP->>U: Authenticate user / consent if needed
    U->>OP: Complete authentication
    OP-->>C: Redirect with authorization code + state
    C->>OP: Token request (code + PKCE verifier)
    OP-->>C: ID token + access token (+ refresh token if issued)
    C->>C: Validate ID token per OIDC
    C->>API: API request + access token
    API->>API: Validate access token and permissions
    API-->>C: Data or denial
    Note over C,OP: Refresh token (if present) is sent only to OP/token endpoint
```

Role of each token:

1. **ID token:** verified by the client to recognize the authentication result and subject per OIDC.
2. **Access token:** presented by the client to the resource server to access resources.
3. **Refresh token:** sent by the client to the authorization server when a new access token is needed.

Not every OIDC response must contain all three tokens. Refresh tokens depend on the grant, scope, policy, and issuance conditions. An access token may be opaque or a JWT. An ID token per OIDC is a JWT.

## 7. Distinguishing Audience and Recipient

Audience is one of the most important indicators distinguishing an ID token from an access token.

| Token Type | Typical Intended Audience | Primary Verifier |
| --- | --- | --- |
| ID token | OIDC client, typically `client_id` | OIDC client |
| Access token | Resource server/API or protected resource | Resource server |
| Refresh token | Used in exchange with the authorization server; not a token sent to business APIs | Authorization server |

Example:

- The ID token has `aud: "shopping-client"`.
- The access token has `aud: "orders-api"`.

If the client sends the ID token to `orders-api`, the API must reject it because the token was not issued for the API's audience and is not the access token type required by the API. The fact that both tokens are signed by the same issuer does not make them interchangeable.

If the access token is opaque, the audience and scope can be provided via introspection or another lookup mechanism. The resource server must still validate them according to the contract.

## 8. Comparing Lifecycle and Expiration Behavior

| Event | ID Token | Access Token | Refresh Token |
| --- | --- | --- | --- |
| Expiration | The client does not continue using that token as a fresh authentication result | The resource server rejects it per timing policy | The authorization server rejects the refresh request |
| Issuing a new token | Usually requires a new authentication/token flow per OIDC | Can be requested via a refresh token or another grant | Can be replaced by a new refresh token during rotation |
| Revocation | OIDC may have related logout/session mechanisms, but the ID token itself has no universal instant revocation mechanism | Can use revocation, introspection, or additional state depending on token type | Can be revoked at the authorization server |
| Logout | The client ends the local session and may coordinate OIDC logout | Already-issued access tokens may remain valid until `exp` if the API does not check revocation | Should be revoked or invalidated per policy |

Logging out at one client does not automatically guarantee that all issued access tokens across all resource servers become invalid immediately. If immediate blocking is required, the architecture must have a revocation/state mechanism checked by the resource servers.

## 9. Common Token Usage Mistakes

| Mistake | Why Is It Wrong? | Correct Approach |
| --- | --- | --- |
| Sending an ID token to an API | ID tokens are for the client; the audience is typically `client_id` | Send an access token with the right audience |
| Using an access token to confirm user identity at the client | An access token is a resource access credential, not a replacement for an OIDC ID token | Validate the ID token per OIDC when handling authentication results |
| Sending a refresh token to a resource server | A refresh token does not grant permission to call business APIs | Send refresh tokens only to the authorization server/token endpoint |
| Assuming access tokens are always JWTs | OAuth 2.0 does not mandate an access token format | Validate according to the format/profile published by the authorization server |
| Parsing a JWT and trusting claims | Parsing does not verify signature, issuer, audience, or timing | Validate according to the profile and policy |
| Using an ID token directly as a session cookie without verification | The token might not be verified or bound to the request | Fully validate, then create/manage a local session per policy |
| Storing refresh tokens in easily readable locations | Attackers can obtain new access tokens | Protect storage, use rotation, reuse detection, and revocation |
| Assuming access token expiration means the user must log in again | The refresh token or OP session may still be valid | Attempt refresh per protocol; require re-authentication when conditions are no longer met |

## 10. Checklist for Each Party

### OIDC Client

- [ ] Clearly distinguishes ID tokens, access tokens, and refresh tokens.
- [ ] Validates ID tokens per OIDC: signature, `iss`, `aud`, `exp`, `iat`, `nonce` when applicable, and `azp` when present.
- [ ] Uses ID tokens only to process authentication results at the client.
- [ ] Sends access tokens only to the appropriate resource servers.
- [ ] Sends refresh tokens only to the authorization server.
- [ ] Protects tokens in storage and transit and does not log raw tokens.
- [ ] Uses Authorization Code Flow with PKCE for applicable clients per current recommendations.

### Authorization Server / OpenID Provider

- [ ] Issues the right token types according to request and profile.
- [ ] ID tokens have OIDC-compliant claims, audience, and signature.
- [ ] Access tokens have appropriate audience/scope/lifetime for the resource.
- [ ] Refresh tokens have clear client binding, lifecycle, and revocation policies.
- [ ] Has procedures for protecting and rotating signing keys.
- [ ] Implements rotation/reuse detection if refresh token rotation is used.

### Resource Server

- [ ] Accepts only the expected access token type/profile.
- [ ] Does not use ID tokens or refresh tokens in place of access tokens.
- [ ] Checks issuer, audience, signature/active status, lifetime, and scope.
- [ ] Checks permissions on the specific resource and operation.
- [ ] Handles revocation, sender constraints, and key incidents as required.

## 11. End-to-End Example

A user logs into a shopping application via OIDC. After completing the Authorization Code Flow:

- The client receives an ID token with `aud: "shopping-client"`. The client verifies the token and uses `sub` to identify the subject within the issuer.
- The client receives an access token with audience `orders-api` and scope `orders:read`. The client sends this token to the orders API.
- The client receives a refresh token. When the access token expires, the client sends the refresh token to the token endpoint to request a new access token.

If the client sends the ID token to the orders API, the API rejects it due to wrong type/audience. If the client sends the refresh token to the orders API, the API also rejects it because a refresh token is not a resource access credential. If the client sends the access token to the token endpoint as a refresh token, the authorization server will not process it as a refresh credential.

Each token is used only in its proper place and for its proper purpose:

```text
OIDC Client:
  verifies the ID token
  holds the access token to call APIs
  holds the refresh token to request new tokens

Resource Server:
  verifies the access token
  enforces resource-level permissions

Authorization Server:
  issues tokens
  verifies the refresh token
  issues new access tokens per policy
```

## 12. Conclusion

ID tokens, access tokens, and refresh tokens are three credential types with distinct purposes and audiences:

- **ID token** is a JWT under OIDC, intended for the client to verify the authentication result and subject.
- **Access token** is intended for the resource server to access resources; it can be a JWT or opaque depending on the profile.
- **Refresh token** is intended for the authorization server to request new access tokens; OAuth 2.0 does not require it to be a JWT.

The most important boundary is the **recipient**: the client verifies the ID token, the resource server verifies the access token, and the authorization server processes the refresh token. Using the right token type, right audience, and right validation rules avoids confusion between authentication, authorization, and credential lifecycle management.

## Standards and Further Reading

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, and authorization grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): using bearer access tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and resource server validation rules.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, claims, and client-side validation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): inspecting the status of opaque/reference access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access tokens and refresh tokens.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT security best practices.

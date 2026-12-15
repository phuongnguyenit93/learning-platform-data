# The Role of JWT in OAuth 2.0 and OpenID Connect

## 1. Where Does JWT Appear in OAuth 2.0 and OpenID Connect?

When learning about OAuth 2.0 and OpenID Connect (OIDC), several tokens are often mentioned together: access token, refresh token, ID token, JWT, authorization code, and client assertion. They are related, yet they do not serve the same function.

Key points to understand first:

- **OAuth 2.0** is an authorization framework. It defines roles, how a client requests access, how an authorization server issues an access token, and how the client uses the token to access resources. OAuth 2.0 does not require an access token to use the JWT format.
- **OpenID Connect** is an identity/authentication layer built on top of OAuth 2.0. OIDC uses an **ID token**, represented as a JWT, to convey claims about the authentication result to the client.
- **JWT** is a token data format carrying claims. It can be used for an access token, an ID token, or certain types of assertions under a specific profile; JWT itself does not define the entire OAuth or OIDC protocol.

Therefore, do not equate them:

```text
OAuth 2.0       != JWT
Access Token    != always a JWT
OpenID Connect  != just JWT
ID Token        = JWT following OIDC rules
```

One system may implement OAuth 2.0 with opaque access tokens; another may use JWT access tokens following a profile such as RFC 9068. When implementing OIDC, the client receives a JWT ID token to verify the authentication result; the accompanying access token may still be either a JWT or opaque depending on the design.

This article falls within the general **Security - JSON Web Token (JWT)** scope, focusing on the roles and boundaries between the token format and authorization/identity protocols, independent of any programming language or framework.

## 2. OAuth 2.0: Authorization Framework and Roles

OAuth 2.0 is specified in [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749). Its primary goal is to allow a client to obtain access to protected resources through an authorization server.

### 2.1. Four Core Roles

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource Owner** | Entity capable of granting access to a resource; typically a user | Owner of an account and order data |
| **Client** | Application requesting access and using the access token | Web application or mobile application |
| **Authorization Server (AS)** | Processes authorization requests and issues tokens | Authorization/identity service |
| **Resource Server (RS)** | Hosts protected resources and accepts/rejects requests based on the access token | Orders API |

A client may request access on behalf of a user. The authorization server decides whether to issue a token according to the flow and policy. The resource server validates the access token and then enforces policy for the specific resource.

### 2.2. OAuth 2.0 Does Not Standardize a Single Login Method

OAuth 2.0 specifies how authorization and message exchange work, but it does not define a single universal user login method for all systems. An authorization server can authenticate the resource owner via password, multi-factor authentication, security keys, or another mechanism according to its own policy.

Consequently:

- An access token indicates that the client is presenting access granted under the protocol.
- An access token does not by itself prove that the user logged in via a specific method.
- OAuth 2.0 does not by itself provide the client with a standard contract for identifying the end user the way OIDC does.

OIDC adds the identity/authentication layer that OAuth 2.0 does not provide.

## 3. Access Tokens in OAuth 2.0: Either JWT or Opaque

### 3.1. An Access Token Represents Granted Access

An access token is a credential presented by a client to a resource server to request access to resources within the granted scope. It is typically associated with factors such as:

- The client to which access was granted.
- The resource server or audience permitted to accept the token.
- The granted scope or permissions.
- The token's lifetime and status.
- The user or client the token represents, depending on the grant and profile.

OAuth 2.0 **does not mandate a single internal format for access tokens**. The resource server needs to know how to validate the token according to the agreement and mechanism supported by the authorization server.

### 3.2. Two Ways to Represent an Access Token

| Access Token Type | How It Works | How the Resource Server Validates It |
| --- | --- | --- |
| **Opaque/reference token** | A reference string that does not expose claims directly | Looks up state or calls the introspection endpoint per RFC 7662 / trusted data store |
| **JWT access token** | Carries claims inside the token, typically signed with JWS | Verifies signature with a trusted key; checks issuer, audience, expiration, token type, and policy |

Opaque tokens can help the authorization server control state centrally and revoke records. JWT access tokens can enable local verification at the resource server, reducing central lookups on every request. Both carry trade-offs regarding latency, availability, key management, caching, and revocation.

### 3.3. JWT Profile for OAuth 2.0 Access Tokens

[RFC 9068](https://www.rfc-editor.org/rfc/rfc9068) defines a standard profile for **JWT access tokens in OAuth 2.0**. This profile specifies how to create and validate access tokens in JWT format, including requirements for headers, claims, and validation procedures.

An RFC 9068-compliant JWT access token typically has a header such as:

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
  "client_id": "shopping-app",
  "iat": 1893456000,
  "exp": 1893456900,
  "jti": "access-7f31",
  "scope": "orders:read"
}
```

These are illustrative components, not a signed token. Under the RFC 9068 profile, claims and validation must satisfy the specification; an arbitrary payload containing `iss`, `sub`, and `exp` must not be treated as a profile-compliant JWT access token.

Key points to note:

- `typ: "at+jwt"` helps distinguish a profile-compliant JWT access token from other types of JWTs.
- `iss` identifies the issuing authorization server.
- `aud` binds the token to the intended resource server.
- `sub` identifies the subject represented by the token in context.
- `client_id` identifies the client to which the token was issued.
- `iat` and `exp` represent the issued-at and expiration times as `NumericDate`.
- `jti` identifies the token; supporting revocation or replay protection by ID requires an additional state mechanism.
- `scope` represents the granted scope according to the profile and policy.

The resource server must verify the signature, issuer, audience, lifetime, token type, and other required conditions per RFC 9068. Do not merely parse the payload and trust the claims.

### 3.4. Using Access Tokens

For a bearer access token, the client typically sends the token in the header:

```http
GET /orders HTTP/1.1
Host: api.example.org
Authorization: Bearer <access-token>
```

Bearer token rules are described in [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750). Any party that captures a bearer token can attempt to use it within its granted scope, so the token must be protected over HTTPS/TLS, stored securely, and constrained by scope/audience and lifetime.

Not all access tokens are bearer tokens. Some architectures use sender-constrained tokens, such as DPoP or mutual TLS under the appropriate profile. In such cases, the resource server must also verify the binding proof.

## 4. Refresh Tokens in OAuth 2.0

A refresh token is a credential sent by the client to the authorization server to request a new access token when the current access token expires or is no longer suitable. It **is not a credential for calling a resource server**.

A refresh token may be an opaque string or another format depending on design; OAuth 2.0 does not require refresh tokens to be JWTs. If a refresh token is represented as a JWT, the system must still enforce dedicated policies for audience, purpose, revocation, and reuse prevention.

### 4.1. Basic Refresh Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>RS: API request + access token
    RS-->>C: Token expired / no longer valid
    C->>AS: Token request + refresh token
    AS->>AS: Verify refresh credential and policy
    alt Re-issuance permitted
        AS-->>C: New access token (optionally with new refresh token)
        C->>RS: API request + new access token
        RS-->>C: Authorized response
    else Re-issuance denied
        AS-->>C: Reject
    end
```

Refresh tokens are typically high-value credentials because they can be used to obtain additional access tokens. They must be strictly protected, sent only to the authorization server, scoped appropriately, and paired with rotation/reuse detection when required by policy. Access token expiration does not necessarily mean the user must log in again if the refresh credential and session remain valid.

## 5. OpenID Connect: Identity Layer on Top of OAuth 2.0

### 5.1. What Does OIDC Add?

OpenID Connect (OIDC) is an identity layer built on top of OAuth 2.0. OIDC standardizes how a client requests authentication, receives the authentication result, and interprets claims about the user.

An important indicator: the client requests the **`openid`** scope. When using OIDC, the authorization server can return an **ID token** containing claims about the authentication event and the subject. The ID token is represented as a JWT.

OIDC does not turn every access token into a JWT, nor does it turn an access token into an ID token. OIDC separates the two purposes:

- **ID token:** intended for the client, describing the authentication result and subject.
- **Access token:** intended for the resource server, authorizing access to protected resources.

### 5.2. The ID Token Is a JWT

According to OpenID Connect Core 1.0, an ID token is a JWT structure signed with JWS and optionally encrypted with JWE in accordance with OIDC rules.

Illustrative ID token payload example:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user-2481",
  "aud": "shopping-client",
  "exp": 1893456900,
  "iat": 1893456000,
  "auth_time": 1893455900,
  "nonce": "request-nonce-91"
}
```

Key claims:

| Claim | Role in the ID Token |
| --- | --- |
| `iss` | OIDC issuer that issued the token |
| `sub` | Subject identifier scoped to the issuer |
| `aud` | Client or clients the token is intended for; typically includes the requesting party's `client_id` |
| `exp` | Expiration time of the ID token |
| `iat` | Issued-at time of the ID token |
| `auth_time` | Time when the user was authenticated, when requested/returned per OIDC |
| `nonce` | Value binding the ID token to the initial authentication request when the client sent a nonce |
| `acr`, `amr` | Information about authentication level or method, when provided |
| `azp` | Authorized party; when present, must match `client_id`; if `aud` has multiple values, the client must check `azp` per OIDC rules |

Not every claim is required in every ID token. The client must validate according to OIDC Core requirements and the parameters of the authentication request.

### 5.3. An ID Token Is Not an Access Token

This is a critical boundary:

| Criterion | ID Token | Access Token |
| --- | --- | --- |
| Purpose | Convey authentication result/claims about the subject to the client | Access a resource server |
| Intended recipient | OIDC client | Resource server/API |
| Audience | Typically `client_id` | Resource server or resource audience |
| Format | JWT per OIDC | Can be JWT or opaque |
| Primary verifier | OIDC client | Resource server |
| Governing rules | OIDC Core | OAuth 2.0 and the access token profile used |

Do not send an ID token to an API as if it were an access token. The resource server must require an access token with the appropriate audience and permissions for the API. Conversely, the client must not use an access token as proof of user authentication in place of an ID token.

## 6. Authorization Code Flow with OpenID Connect

The Authorization Code Flow is a common flow for web applications and native applications. When combined with OIDC, the client requests the `openid` scope and can receive an ID token alongside an access token at the authorization code exchange step.

### 6.1. Conceptual Flow

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as OIDC Client
    participant AS as Authorization Server / OP
    participant RS as Resource Server
    U->>C: Initiate login / request access
    C->>AS: Authorization request (scope=openid, response_type=code, state, nonce, PKCE)
    AS->>U: Authenticate user and request consent if needed
    U->>AS: Complete authentication / consent
    AS-->>C: Redirect with authorization code + state
    C->>AS: Token request (code + PKCE verifier)
    AS-->>C: ID token + access token (+ refresh token if issued)
    C->>C: Validate ID token per OIDC
    C->>RS: API request + access token
    RS->>RS: Validate access token and permissions
    RS-->>C: Authorized data
```

The diagram simplifies the steps; endpoints, client authentication, PKCE, redirect URI, and responses must comply with the corresponding OIDC/OAuth profile.

### 6.2. Roles of Flow-Protection Parameters

| Parameter | Purpose |
| --- | --- |
| `scope=openid` | Signals that the client is requesting an OpenID Connect flow |
| `response_type=code` | Requests an authorization code |
| `state` | Binds the response to the initial request and mitigates CSRF/correlation risks |
| `nonce` | Binds the ID token to the authentication request, helping the client detect tokens replayed in an inappropriate context |
| PKCE `code_challenge` / `code_verifier` | Binds authorization code exchange to the client that initiated the request |
| `redirect_uri` | Specifies the endpoint permitted to receive the authorization response |

`state`, `nonce`, and PKCE solve different problems; they must not be treated as interchangeable. `state` is not a mandatory JWT claim. `nonce` can appear in the ID token when sent in the request and required by OIDC.

### 6.3. The Response May Include Multiple Credential Types

In an OIDC code flow, the token response may contain:

- **ID token:** a JWT for the client to verify the authentication result.
- **Access token:** a credential for the resource server.
- **Refresh token:** may be issued if conditions and policies are met; used to request new tokens from the authorization server.

All three values may appear together in a single response, yet they do not share the same audience or purpose. The client must store and use each credential in the right place.

## 7. What Role Does JWT Play at Each Point in the Architecture?

| Location | How JWT Can Be Used | Party That Must Verify |
| --- | --- | --- |
| Authorization server → client | ID token in OIDC; possibly a JWT access token if an appropriate profile is used | Client verifies ID token; client protects and forwards access token |
| Client → resource server | JWT access token following a supported profile | Resource server |
| Client → authorization server | Refresh token if the system chooses JWT representation; not a general requirement | Authorization server |
| Client authentication → token endpoint | JWT client assertion per RFC 7523 in supported profiles | Authorization server |
| JWT bearer authorization grant | JWT assertion used as an authorization grant per RFC 7523 where supported | Authorization server |

### 7.1. JWT Client Assertion Is a Different Role

[RFC 7523](https://www.rfc-editor.org/rfc/rfc7523) defines a profile for using JWTs in OAuth 2.0 for **client authentication** and **authorization grants**.

In client authentication, the client can generate a JWT assertion and send it to the token endpoint to prove the client's identity according to a registered mechanism. In a JWT bearer authorization grant, a JWT assertion is submitted as a grant using the standard identifier in RFC 7523.

These assertions **are neither access tokens nor OIDC ID tokens**. They are JWTs used in a different protocol role, with their own audience, lifetime, issuer/subject, and validation rules.

Not all OAuth 2.0 systems use JWT client assertions or JWT bearer grants. Use them only when the authorization server supports them and the parties have configured the corresponding profile.

## 8. Validating JWT Access Tokens at the Resource Server

If the authorization server issues JWT access tokens per RFC 9068, the resource server needs to validate them according to the agreed profile and policy.

Conceptual steps:

1. **Identify the correct token type:** check the format and `typ` per the profile, such as `at+jwt` when applying RFC 9068.
2. **Identify a trusted issuer:** match `iss` against the configured authorization server.
3. **Select a trusted key:** use a public key from a verified JWKS/metadata source; `kid` only helps select a key within the trusted set.
4. **Enforce the algorithm:** accept only algorithms permitted by policy; do not let the token dictate the algorithm.
5. **Verify the signature:** validate the JWS using the proper key and algorithm.
6. **Validate the audience:** `aud` must match the receiving resource server.
7. **Validate timing:** check `exp`, `nbf` if present, and token age constraints per the profile.
8. **Validate claims and permissions:** scope/permission must match the request; also check permissions on the specific resource.
9. **Perform additional state checks when needed:** revocation, account status, sender constraint, or business rules.

If a token has a valid signature but its audience is intended for a different API, the resource server must reject it. If the scope is sufficient but the subject lacks permission on the specific resource, the API must also reject the request.

## 9. Validating ID Tokens at the OIDC Client

A client receiving an ID token must validate it according to OIDC Core. Key steps typically include:

1. Obtain the issuer and keys from trusted OIDC configuration/metadata.
2. Verify the signature using an accepted algorithm.
3. Verify that `iss` matches the expected issuer.
4. Verify that `aud` contains the client's `client_id`.
5. Check `exp` and timing constraints; check `iat` per policy.
6. If the client sent a `nonce`, match the value in the ID token against the value stored for the authentication request.
7. If `azp` is present, verify that it matches `client_id`; when `aud` has multiple values, check `azp` as required by OIDC Core.
8. Check additional conditions depending on the flow and request, such as `auth_time`, `at_hash`, or `c_hash` when applicable.

Do not simply decode the payload to read `sub` and consider the user logged in. The client may only use the claims after successfully verifying the ID token and matching it against the authentication request.

## 10. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| OAuth 2.0 requires access tokens to be JWTs | OAuth 2.0 does not mandate a single access token format; it can be opaque or JWT |
| Every JWT in an OAuth system is an access token | A JWT can be an ID token, client assertion, bearer grant, or another token type per profile |
| An ID token can be sent to an API as an access token | An ID token is for the client; an API requires an access token with the right audience and permissions |
| An access token proves the user logged in | An access token represents granted access; an OIDC ID token provides authentication assertions to the client |
| OIDC is just a type of JWT | OIDC is an identity layer on OAuth 2.0; JWT is the format of the ID token and can also be used for access tokens per profile |
| Having a `scope` means access to every resource is allowed | Scope is one input; the resource server also checks audience and resource-level permissions |
| Signed JWTs do not need revocation | JWTs may require a denylist, introspection, or additional state mechanisms |
| Refresh tokens are sent to the resource server | Refresh tokens are sent to the authorization server to obtain new access tokens |
| `state`, `nonce`, and PKCE are one mechanism | They address different risks and bindings |
| A JWT client assertion is an access token | An assertion is a credential for client authentication or an authorization grant per RFC 7523 |

## 11. Choosing the Right Token Type for the Purpose

| Purpose | Appropriate Type | Recipient |
| --- | --- | --- |
| Access the orders API | Access token (JWT or opaque) | Resource server |
| Client receives user authentication result per OIDC | JWT ID token | OIDC client |
| Obtain a new access token | Refresh token | Authorization server |
| Client proves identity at the token endpoint via assertion | JWT client assertion per RFC 7523 | Authorization server |
| Use a JWT as an authorization grant | JWT bearer assertion per RFC 7523 | Authorization server |

Do not choose based solely on token name or appearance. Check the **profile, audience, issuer, purpose, and recipient**.

## 12. Secure Implementation Checklist

### For the Authorization Server

- [ ] Decided whether access tokens are opaque or JWT and clearly published the profile for resource servers.
- [ ] If using JWT access tokens, defined mandatory claims/headers per the profile, such as RFC 9068.
- [ ] Constrained audience, scope, and lifetime to the required permissions.
- [ ] Protected private signing keys and established key rotation/revocation procedures.
- [ ] Established appropriate refresh token, rotation, reuse detection, and revocation policies.
- [ ] If using OIDC, ensured ID tokens meet signature, claims, and audience requirements.

### For the Client

- [ ] Distinguishes between ID tokens, access tokens, and refresh tokens.
- [ ] Uses ID tokens solely to process authentication results per OIDC.
- [ ] Sends access tokens only to the appropriate resource servers.
- [ ] Sends refresh tokens only to the authorization server.
- [ ] Validates ID tokens per OIDC, including issuer, audience, timing, and nonce when applicable.
- [ ] Uses Authorization Code Flow with PKCE as recommended for applicable clients.
- [ ] Protects tokens in storage and transit, and avoids logging raw tokens.

### For the Resource Server

- [ ] Accepts only the expected access token type/profile.
- [ ] Verifies the signature and algorithm using trusted keys.
- [ ] Validates issuer, audience, timing, and mandatory claims.
- [ ] Does not accept ID tokens in place of access tokens.
- [ ] Checks scope/permissions along with resource-level authorization.
- [ ] Handles revocation, sender constraints, and key incidents according to risk requirements.

## 13. Conclusion

JWT is a token format that can participate in OAuth 2.0 and OpenID Connect, but **the role of a JWT depends on the token type and profile in use**.

- In OAuth 2.0, an access token may be opaque or a JWT; RFC 9068 standardizes a JWT access token profile.
- In OIDC, an ID token is a JWT intended for the client to convey assertions about the authentication result.
- A refresh token is a credential intended for the authorization server to issue new access tokens; it is not inherently a JWT.
- JWTs can also be used as client assertions or authorization grants under RFC 7523, which is a distinct role from access tokens and ID tokens.

When implementing, clearly define **which token is sent to whom, under which profile it is issued, what its audience is, and what conditions the recipient must verify**. Properly distinguishing these roles prevents token confusion and establishes clear security boundaries between client, authorization server, and resource server.

## Standards and Further Reading

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, authorization grants, access tokens, and refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): usage of bearer access tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and validation rules.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): inspecting the state of opaque/reference tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT client assertions and JWT bearer authorization grants.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, claims, and OIDC validation.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT security best practices.

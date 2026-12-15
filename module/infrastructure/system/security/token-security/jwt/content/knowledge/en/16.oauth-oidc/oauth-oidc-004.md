# Why ID Tokens Must Not Be Used Instead of Access Tokens at APIs

## 1. Both Are JWTs, Yet Their Purposes Differ

In OpenID Connect (OIDC), a client often receives both an **ID token** and an **access token** in the same token issuance flow. Both can be long character strings; both can even be represented as JWTs and signed by the same OpenID Provider. Consequently, a common mistake is sending the ID token to an API assuming that a valid signature and a `sub` claim are enough.

This is misuse. The two tokens are issued for **two different recipients and two different purposes**:

- **An ID token** is intended for the OIDC client. It conveys assertions about the authentication result and subject for the client to verify, after which the client can create or update an application login session.
- **An access token** is intended for the resource server/API. It represents granted resource access that the client presents when calling the API.

Keep the boundary clear:

```text
ID token       -> OIDC client -> verify authentication result
Access token   -> Resource API -> verify resource access authorization
```

**An API must not accept an ID token in place of an access token**, even if the ID token has a valid signature, was issued by the same issuer, or contains user information. The signature is only one part of verification; the API must also check token type, audience, purpose, and permissions under the resource server's contract.

This article falls within the general **Security - JSON Web Token (JWT)** scope, explaining the boundaries between the JWT format, OIDC authentication, and OAuth 2.0 authorization, independent of any programming language or framework.

## 2. Two Tokens Designed to Answer Different Questions

| Question | ID Token | Access Token |
| --- | --- | --- |
| Who is the authenticated subject of the OIDC transaction? | Yes — this is a primary purpose of the ID token | May represent a subject depending on grant/profile, but is not an ID token contract for the client |
| Can the client verify the login result? | Yes — the client verifies the ID token per OIDC Core | Do not use an access token in place of an ID token |
| Does it authorize calling an API? | Does not itself grant API access | Yes — within the granted audience and permissions |
| Who is the primary recipient? | OIDC client | Resource server/API |
| What is the typical audience? | `client_id` of the OIDC client | The API or resource server permitted to accept it |
| Format | JWT per OIDC | Can be opaque or JWT |
| Primary verifier | OIDC client | Resource server |
| Governing specification | OpenID Connect Core | OAuth 2.0 and the access token profile used |

Example: a user logs into a shopping application. The ID token tells the application that the OpenID Provider issued an assertion for `user-2481` to client `shopping-client`. When the application wants to read orders, it needs an access token with the appropriate permissions and an audience targeting `orders-api`.

**Authenticating a user at the client does not mean the API has granted access to resources.** These are two separate security decisions.

## 3. ID Token: Intended for the OIDC Client

### 3.1. What Is an ID Token?

According to OpenID Connect Core 1.0, an ID token is a JWT structure containing claims about the authentication event and subject. It is issued by an OpenID Provider (OP) to a client during an OIDC transaction.

The ID token helps the client check:

- Which issuer issued the assertion?
- Which subject is identified within that issuer's scope?
- Which client was the token issued for?
- When was the token issued, and when does it expire?
- Is the response tied to the original authentication request?
- Is there authentication time or level information that must be verified?

Illustrative ID token payload example:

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

Meaningful claims:

| Claim | Meaning in an ID Token |
| --- | --- |
| `iss` | OpenID Provider that issued the token |
| `sub` | Subject identifier scoped to the issuer |
| `aud` | Client or clients for which the ID token is intended; the verifying client must be in the audience per OIDC rules |
| `exp` | Expiration time of the ID token |
| `iat` | Issued-at time of the ID token |
| `auth_time` | Time when the user was authenticated, when requested or returned |
| `nonce` | Value binding the ID token to the initial authentication request when the client sent a nonce |
| `acr`, `amr` | Information about authentication level or method, when provided |
| `azp` | Authorized party; checked per OIDC rules, especially when audience has multiple values |

Not every claim is mandatory in every ID token. The client must apply the requirements of OIDC Core and the parameters in the authentication request.

### 3.2. How Does the Client Verify an ID Token?

The OIDC client needs to verify the ID token before using claims to establish identity or create a local login session. Key steps include:

1. Obtaining the issuer and keys from trusted OIDC configuration/metadata.
2. Verifying the signature using an allowed algorithm and key.
3. Matching `iss` against the expected issuer.
4. Checking that `aud` contains the client's `client_id`.
5. Checking `exp`, `iat`, and timing constraints.
6. If the client sent `nonce`, matching the value in the ID token against the stored nonce for that request.
7. If `azp` is present, verifying that it matches `client_id`; when `aud` has multiple values, handling per OIDC requirements.
8. Checking additional conditions such as `auth_time`, `at_hash`, or `c_hash` when required by the flow/profile.

Merely decoding the payload to read `sub` is insufficient. Even a valid signature is insufficient if the issuer, audience, nonce, or expiration fails.

### 3.3. An ID Token Is Not an API Access License

An ID token may contain information about the subject, authentication time, or authentication method. That information helps the client understand the authentication result. It **does not automatically become an API scope or access permission**.

For example, the client receives an ID token containing:

```json
{
  "sub": "user-2481",
  "aud": "shopping-client",
  "amr": ["mfa"]
}
```

This may inform the client that the subject met a certain authentication level under OIDC. It does not mean `user-2481` is allowed to read all orders or call every API. The resource server must receive an appropriate access token and enforce its own authorization policy.

Even if an organization adds custom claims like `roles` or `groups` to an ID token, an API should not interpret those claims as access permissions without a dedicated profile/contract clearly defining purpose, audience, trust source, and permission mapping. The standard approach remains using an access token intended for the API.

## 4. Access Token: Intended for the Resource Server/API

### 4.1. What Is an Access Token?

An access token is a credential presented by the client to a resource server to request access to protected resources. The token reflects permissions granted according to the grant, audience, scope, lifetime, and profile constraints.

An access token may represent a user or the client/workload itself, depending on the OAuth 2.0 flow. Therefore, not every access token means a user has just logged in.

### 4.2. Access Tokens Are Not Necessarily JWTs

OAuth 2.0 does not mandate that access tokens be JWTs. Two forms are common:

| Form | Characteristics | How the Resource Server Validates It |
| --- | --- | --- |
| **Opaque/reference access token** | Reference string that does not expose claims directly | Looks up state or uses Token Introspection per RFC 7662 |
| **JWT access token** | Carries claims per JWT, typically protected with JWS | Verifies signature, issuer, audience, lifetime, token type, and permissions per profile |

If the authorization server uses [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068), a JWT access token may have a header:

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
  "iss": "https://identity.example.org",
  "sub": "user-2481",
  "aud": "https://api.example.org/orders",
  "client_id": "shopping-client",
  "iat": 1893456000,
  "exp": 1893456900,
  "jti": "access-token-7f31",
  "scope": "orders:read"
}
```

These are illustrative components, not a signed token. The RFC 9068 profile specifies concrete headers/claims and validation steps; an arbitrary payload with `iss`, `sub`, and `exp` cannot be considered profile-compliant.

### 4.3. Resource Server Access Token Validation

When receiving a JWT access token, the resource server typically needs to:

1. Confirm the token is of a supported access token type/profile.
2. Match the issuer against a trusted authorization server.
3. Select the verification key from a trusted source; `kid` is only a hint for selecting a key within the established set.
4. Accept only algorithms within the permitted policy and verify the signature.
5. Verify that the audience matches the receiving API.
6. Check `exp`, `nbf`, and mandatory claims per the profile.
7. Evaluate scope/permissions and permissions on the specific resource.
8. Check revocation status or sender constraints if required by the system.

For opaque access tokens, the resource server can call introspection or look up state according to the agreed mechanism.

### 4.4. An Access Token Does Not Equal Absolute Permission

For example, an access token has `aud: "orders-api"` and `scope: "orders:read"`. This may allow the client to request reading orders, yet the API must still verify whether the subject has permission to view a specific order.

Access decisions may depend on:

- Scope/permissions in the access token.
- The subject or client represented by the token.
- Audience and token type.
- Resource ownership relationships.
- Current account status and business data.
- Additional organizational constraints.

**An access token is an input to an authorization decision; it does not bypass the API's resource policy.**

## 5. Why Must APIs Not Use ID Tokens Instead of Access Tokens?

### 5.1. Different Audiences

Audience is a critical boundary:

- An ID token is issued to an OIDC client, typically having `aud` containing `client_id`.
- An access token is issued for a resource server/API to receive, with an audience corresponding to the protected resource.

Example:

| Token | `aud` | Intended Recipient |
| --- | --- | --- |
| ID token | `shopping-client` | OIDC client |
| Access token | `https://api.example.org/orders` | Orders API |

If `orders-api` receives an ID token with audience `shopping-client`, the API must reject it because the token was not issued for that API and is not the credential type the API requires.

Do not verify only the signature and ignore the audience. The same issuer can issue tokens for multiple clients and multiple APIs; sharing an issuing source does not make tokens interchangeable.

### 5.2. Different Claim Purposes and Semantics

An ID token describes an authentication result under OIDC. An access token describes resource access authorization under OAuth/profile.

For example:

- `auth_time` in an ID token states when authentication occurred.
- `amr` can describe authentication methods.
- `scope` in an access token represents granted permission scope under a contract/profile.
- `aud` in an access token identifies the intended resource server.

An authentication claim does not automatically become an access permission. APIs need to check the claims and policies defined for access tokens.

### 5.3. Preventing Token Substitution and Cross-JWT Confusion

If an API accepts any JWT with a valid signature and `sub`, an attacker can try sending a token issued for another purpose — such as an ID token — to deceive the API.

This is a form of **token substitution / cross-JWT confusion**: a token valid in context A is misused in context B.

To prevent it:

- Clearly distinguish token types and profiles.
- Validate audience against the exact resource server.
- Check `typ` or profile classification markers when specified.
- Use separate validation rules for ID tokens and access tokens.
- Avoid using a single overly permissive validator for all JWTs.
- Never infer API permissions solely from subject, signature, or authentication claims.

RFC 8725 recommends explicit typing and mutually exclusive validation rules when needed to avoid confusion across JWT types. RFC 9068 also defines an access token profile with type `at+jwt`.

### 5.4. A Valid Signature Does Not Prove the Token Is Fit for Purpose

Suppose an ID token is signed with a valid OpenID Provider key. The API holds the corresponding public key, so signature verification succeeds. That only proves the content is protected with that key; it **does not prove the token was issued to call the API**.

The resource server needs to verify all of the following:

1. A trusted issuer.
2. The token belongs to the right access token type/profile.
3. The audience is intended for the resource server.
4. Claims and lifetime satisfy requirements.
5. Scope/permissions are sufficient for the operation.

Without contextual checks, signature verification alone can introduce vulnerabilities.

## 6. Proper Flow: Client Verifies ID Token, API Verifies Access Token

In the OIDC Authorization Code Flow, the client requests the `openid` scope. After the user completes authentication, the client exchanges the authorization code at the token endpoint and can receive an ID token, an access token, and a refresh token if issued.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as OIDC Client
    participant OP as OpenID Provider / Authorization Server
    participant API as Resource Server
    U->>C: Start login
    C->>OP: Authorization request (scope=openid, state, nonce, PKCE)
    OP->>U: Authenticate user
    U->>OP: Complete authentication
    OP-->>C: Authorization code
    C->>OP: Token request (code + PKCE verifier)
    OP-->>C: ID token + access token (+ refresh token if issued)
    C->>C: Validate ID token per OIDC
    C->>C: Create/update application session
    C->>API: API request + access token
    API->>API: Validate access token and permissions
    API-->>C: Data or denial
    Note over C,OP: Refresh token is sent only to the token endpoint
```

This flow separates two responsibilities:

1. **Client verifies the ID token:** confirms the authentication result and subject per OIDC, then applies the application's session policy.
2. **Resource server verifies the access token:** confirms the credential issued for the API and checks resource access permissions.

The client does not need to send the ID token to the API to "prove the user is logged in." If the API needs to identify the subject, the access token can carry the subject per the profile and the API verifies the token under the contract. If the system needs to convey additional authentication details, a dedicated trustworthy mechanism must be defined instead of reusing an ID token with the wrong audience.

## 7. Concrete Example: Why Sending an ID Token by Mistake Is Rejected

Suppose the authorization server issues:

**ID token**

```json
{
  "iss": "https://identity.example.org",
  "sub": "user-2481",
  "aud": "shopping-client",
  "exp": 1893456900,
  "iat": 1893456000,
  "nonce": "n-91"
}
```

**JWT access token per a supported profile**

```json
{
  "iss": "https://identity.example.org",
  "sub": "user-2481",
  "aud": "orders-api",
  "client_id": "shopping-client",
  "exp": 1893456900,
  "iat": 1893456000,
  "scope": "orders:read"
}
```

Both may be signed by the same issuer. However:

| Request | ID Token | Access Token |
| --- | --- | --- |
| Client uses to verify login | Appropriate purpose | Does not replace ID token |
| Sent to `orders-api` | Wrong type and audience | Appropriate purpose if all other checks pass |
| Uses `sub` claim to identify subject | Client may use after verification | API may use per profile after verification |
| Uses `scope: orders:read` to check permissions | Not the purpose of an ID token | Can be an input to policy |

If the client sends the ID token to the API:

```http
GET /orders HTTP/1.1
Host: api.example.org
Authorization: Bearer <id-token>
```

The API must reject it because the token is not an access token intended for `orders-api`. If the API only checks the signature and `sub`, it could accidentally accept a token issued for a different client.

Correct request:

```http
GET /orders HTTP/1.1
Host: api.example.org
Authorization: Bearer <access-token>
```

The API verifies the access token against its profile, audience, and policy before checking order-read permissions.

## 8. What If Both the ID Token and Access Token Are JWTs?

The two tokens can have the same JWS compact serialization appearance:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Appearance alone is insufficient to distinguish their purpose. Several fields may overlap:

- Same issuer `iss`.
- Same subject `sub`.
- Close issuance timestamps.
- Same signing algorithm.
- Same key or JWKS source.

Yet these shared fields do not make them the same credential type. The verifier must rely on the **token profile and context**:

| Check | Client with ID Token | API with Access Token |
| --- | --- | --- |
| Issuer | Configured OP | Configured authorization server |
| Audience | Client ID | Resource server/API |
| Token type | ID token per OIDC | Access token per profile, e.g. `at+jwt` if using RFC 9068 |
| Signature | Per OIDC Core | Per access token profile |
| Time claims | `exp`, `iat`, and related conditions | `exp`, `nbf` if present, and profile conditions |
| Specific constraints | `nonce`, `auth_time`, `azp` when applicable | Scope, client, audience, sender constraint, and state if applicable |
| Final decision | Authentication/client session | Resource access authorization |

### 8.1. Do Not Rely Solely on `typ`

The `typ` header can aid token classification. RFC 9068 uses `at+jwt` for profile-compliant JWT access tokens. However, one must not inspect a single header value and skip signature, issuer, audience, and mandatory claims.

Similarly, one must not rely on a single claim such as `sub`, `scope`, or `nonce` to identify a token. The full dedicated verification rule set must be applied for each type.

## 9. Are There Any Cases Where an API Can Accept an ID Token?

In standard design, **a resource server does not use an ID token as an access token**. An ID token is for the OIDC client and its audience is the client. An API requires an access token appropriate for the resource server.

It is possible for one component to act both as an OIDC client and provide APIs. For example, a web application verifies an ID token to establish a login session for itself, and subsequent requests to its internal APIs are protected by a session cookie or a separate access token. Receiving an ID token in the capacity of a client does not automatically entitle that application's APIs to accept that ID token.

Only when a system defines a dedicated profile with explicit audience, token type, permissions, and validation rules for another purpose can it use a JWT under that contract. Even then, it should be called by its proper credential/profile name and not treated as a standard OIDC ID token substituting for an access token.

## 10. Common Design Mistakes

| Mistake | Risk | Proper Handling |
| --- | --- | --- |
| API only verifies ID token signature and accepts it | Accepts token with wrong purpose/audience | Check access token type, issuer, audience, and profile |
| Client sends ID token to every API | Token used in wrong context | Send access token appropriate for the resource server |
| Using `sub` in ID token as proof of API permissions | Confuses identity with authorization | API validates access token and enforces policy |
| Believing the same issuer means tokens are interchangeable | Client tokens can be accepted at APIs | Validate audience and token type |
| Checking only `typ` | May miss invalid signature, audience, or claims | Use full validation per profile |
| Accepting ID tokens with custom `roles` as API permissions | Claims lack an explicit authorization contract | Define a dedicated access-token profile and authorization policy |
| Using access tokens instead of ID tokens at the client | Bypasses the OIDC authentication contract | Validate ID tokens per OIDC Core |
| Treating an ID token as a session cookie | Bypasses session management, logout, and revocation | After verifying the ID token, create a local session per policy |

## 11. Distinguishing Token Validation Errors from Authorization Errors

The resource server needs to distinguish an invalid token from a valid token with insufficient permissions.

| Situation | Interpretation | Common Response |
| --- | --- | --- |
| Sending ID token instead of access token | Wrong token type/audience or fails profile requirements | Reject as invalid credential |
| Expired access token or invalid signature | Invalid token | `401 Unauthorized` with `invalid_token` error in bearer context |
| Valid access token but missing scope | Valid credential but insufficient permissions | `403 Forbidden`, optionally with `insufficient_scope` per RFC 6750 |
| Valid access token but no permission on specific order | Not authorized to access that resource | Reject per API policy |

Do not return overly detailed errors that expose keys, internal issuers, or sensitive token information to attackers. Internal logs can record error codes and necessary context without logging raw tokens.

## 12. Checklist for Clients and Resource Servers

### OIDC Client

- [ ] Validates ID tokens per OpenID Connect Core.
- [ ] Checks signature, issuer, audience, lifetime, and nonce when applicable.
- [ ] Checks `azp` when present per OIDC rules.
- [ ] Uses ID tokens solely to process authentication results/subjects at the client.
- [ ] Does not send ID tokens to resource servers in place of access tokens.
- [ ] Protects ID tokens and other credentials in storage, transit, and logging.
- [ ] Creates/manages application sessions per policy after the ID token is verified.

### Resource Server / API

- [ ] Accepts only the expected access token type/profile.
- [ ] Does not accept ID tokens solely because the signature is valid.
- [ ] Checks issuer and audience matching the API.
- [ ] If using JWT access tokens, verifies signatures with trusted keys and allowed algorithms.
- [ ] If using opaque tokens, checks status via introspection/authoritative source.
- [ ] Checks timing, scope/permissions, and mandatory claims.
- [ ] Checks permissions on the specific resource and operation.
- [ ] Has policies for revocation, sender constraints, and incident handling as needed.
- [ ] Does not log raw tokens.

## 13. Conclusion

An ID token and an access token can be issued together in the same OIDC flow, signed by the same issuer, and even both represented as JWTs. Yet they have **different audiences, purposes, and validation rules**:

- An ID token is intended for the OIDC client to verify the authentication result and subject.
- An access token is intended for the resource server/API to enforce resource access authorization.

APIs must not use ID tokens in place of access tokens because doing so breaks the boundary between authentication and authorization and introduces risks of token substitution or cross-JWT confusion. Resource servers must validate the right access token type, issuer, audience, lifetime, scope, and resource-level permissions.

**A valid signature does not turn a token into an appropriate credential everywhere.** Always check who a token was issued for, for what purpose, and under which profile.

## Standards and Further Reading

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, claims, and client-side validation rules.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens and the role of resource servers.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting and handling bearer access tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and validation rules.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): explicit typing, validation rules, and preventing JWT confusion.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): inspecting the state of opaque/reference access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access tokens and refresh tokens.

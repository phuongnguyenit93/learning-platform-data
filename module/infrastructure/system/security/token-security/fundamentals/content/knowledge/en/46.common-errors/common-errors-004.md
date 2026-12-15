# Calling APIs With an ID Token

## 1. Common Error: Using an ID Token as a Bearer Token

In applications using OpenID Connect (OIDC), after a user logs in, the client typically receives an **ID token** and may also receive an **access token**. Both tokens may be encoded as JWTs, issued by the same Authorization Server, and carry valid signatures. As a result, developers sometimes put the ID token into the `Authorization: Bearer` header to call an API.

This is a token purpose confusion error. **An ID token informs the OIDC client about the authentication result and user identity. An access token grants access to a resource server according to its issued scope and audience.** An API requires an access token for the specific resource; an ID token does not become an access token merely because it is a validly signed JWT.

If an API only verifies the signature and issuer without checking the token type, audience, and profile, it may mistakenly accept an ID token. In doing so, the API treats login proof intended for a client as a resource access credential, creating a token substitution vulnerability and blurred trust boundaries.

This lesson explains why ID tokens must not be used to call APIs, how to distinguish ID tokens from access tokens in OAuth 2.0/OIDC, how to fix the API calling flow, and how to test to prevent recurrence.

After this lesson, learners will be able to:

- Distinguish the purpose, audience, and usage of ID tokens, access tokens, and refresh tokens.
- Explain why a valid JWT signature does not prove a token is appropriate for an API.
- Validate `iss`, `aud`, `azp`, `exp`, and `nonce` in the proper OIDC client role.
- Send access tokens to resource servers and handle rejected tokens properly.
- Design APIs that only accept access tokens with the right issuer, audience, token profile, and scope.
- Write tests verifying that ID tokens are rejected, valid access tokens are accepted, and insufficient permissions return appropriate errors.

## 2. How Do ID Tokens and Access Tokens Differ?

| Criterion | ID Token | Access Token |
| --- | --- | --- |
| Standard/Context | OpenID Connect | OAuth 2.0 |
| Purpose | Communicates authentication result to an OIDC client | Grants permission to access a resource server |
| Primary Recipient | OIDC client with matching `client_id` | Specified API/resource |
| Audience | Typically contains the OIDC client's `client_id` | Audience/resource per Authorization Server policy |
| Typical Data | `iss`, `sub`, `aud`, `exp`, `iat`, possibly `auth_time`, `nonce`, `azp` | Scope/permission, subject/client, and audience needed by the API per the access token profile |
| Usage | Client verifies it and establishes login state/session | Client sends it to the API via `Authorization: Bearer` |
| Format | JWT per OIDC Core | Can be a JWT or an opaque/reference token |
| Should Resource Server accept it? | Do not use in place of an access token | Yes, if valid and sufficiently privileged |

Both tokens can be JWTs, yet **format does not determine purpose**. A JWT with a valid signature can still be the wrong token type for an endpoint. An opaque access token can also be valid for calling an API if the resource server verifies its state via introspection or a configured trust mechanism.

A refresh token serves yet another purpose: the client sends it to the token endpoint to request a new access token under a refresh grant. Never send refresh tokens to business APIs.

## 3. Correct OIDC Flow: ID Token for Client, Access Token for API

Consider a web application with `client_id=shop-web`, an API with audience `orders-api`, and required scope `orders.read`.

```mermaid
sequenceDiagram
    participant B as Browser / User
    participant C as OIDC Client (shop-web)
    participant AS as Authorization Server
    participant API as Resource Server (orders-api)
    B->>C: Initiate login
    C->>AS: Authorization Code + PKCE, scope=openid orders.read
    AS->>B: Redirect to callback with authorization code
    B->>C: Authorization code
    C->>AS: Exchange code at token endpoint
    AS-->>C: ID token + access token
    C->>C: Verify ID token, create login session
    C->>API: GET /orders, Bearer access token
    API->>API: Verify access token, audience, and scope
    API-->>C: Authorized order data
    C-->>B: Display result
```

The ID token is used by the client to confirm that the user logged in under the registered issuer and client. The access token is sent to the API so the API can verify permissions. The client must not use the ID token as a credential to call business endpoints.

In applications using a Backend for Frontend (BFF), the browser typically holds only a secure session cookie; the BFF stores tokens server-side and uses the access token to call APIs. This does not change token semantics: the BFF verifies/maintains the session by design, while the resource server receives an access token with the right audience.

## 4. An ID Token's Audience Is the Client, Not the API by Default

An ID token might have an illustrative payload:

```json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "shop-web",
  "exp": 1795428300,
  "iat": 1795428000,
  "auth_time": 1795427900,
  "nonce": "client-generated-nonce"
}
```

In this example, `aud` is `shop-web`: the token was issued for the OIDC client. The `orders-api` API must not accept this token as an access token just because they trust the same issuer.

An access token intended for the API may have a different structure:

```json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders.read",
  "iat": 1795428000,
  "exp": 1795428300
}
```

This is an illustrative payload for a JWT-formatted access token; real access tokens may use a different claim profile or be opaque tokens. Do not assume all access tokens must have these exact claims. The resource server must enforce the profile and configuration of the Authorization Server it trusts.

### 4.1. Meaning of `aud` and `azp` in an ID Token

- `aud` identifies the audience of the ID token; per OIDC, the client must verify that `aud` contains its own `client_id`.
- If the ID token has multiple audiences, the client should check `azp` per OIDC rules. If `azp` is present, the client must verify that its value matches its own `client_id`.
- `azp` (authorized party) identifies the party authorized/represented by the token in certain multi-audience cases; it does not turn an ID token into an access token for an API.
- The API must check the audience of the **access token** against the resource the API represents. Do not use the ID token's `azp` as a substitute for audience authorization.

If an application accidentally configures `orders-api` as an audience of an ID token, that still does not create API access permissions. Review the issuer/client design and use an access token issued properly for OAuth resource access. Do not fix the error by adding `client_id` or `azp` to the API's audience allowlist.

## 5. Why Must an API Reject ID Tokens?

There are multiple independent reasons:

1. **Wrong recipient:** an ID token is issued to an OIDC client, whereas the API is a resource server. `aud` typically does not match the API's audience.
2. **Wrong semantics:** an ID token proves an authentication event to a client; it is not an authorization contract for calling endpoints.
3. **Missing authorization context:** an ID token does not necessarily contain the scopes/permissions the API needs. Identity claims do not replace access permissions.
4. **Token substitution risk:** if an API only verifies signature/issuer, a caller can present a valid JWT issued for a different client or purpose.
5. **Broken client/resource boundary:** the API might inadvertently trust claims meant only for the client, conflating login state with data access permissions.

The resource server should require an access token matching the profile agreed upon with the Authorization Server. For JWT access tokens per RFC 9068, the token type can be checked per profile—such as a `typ` header of `at+jwt`—alongside signature, issuer, audience, and mandatory claims. However, do not rely on `typ` alone; validate the full profile and trust configuration.

## 6. Verifying ID Tokens in the Right Place: At the OIDC Client

ID tokens still require strict verification, but that occurs at the OIDC client when processing the login response.

Key steps per OIDC Core:

- Verify the signature or corresponding protection mechanism using keys from the trusted issuer; check allowed algorithms.
- Match `iss` exactly against the configured issuer.
- Verify `aud` contains the client's `client_id`.
- If `azp` is present, verify it matches `client_id`; handle multiple audiences per OIDC requirements.
- Check `exp` and related time conditions.
- If the authorization request sent a `nonce`, verify that `nonce` in the ID token matches the value stored for that login session.
- If `max_age` was requested, verify `auth_time` per policy.
- Bind the response to the authorization transaction, `state`, and PKCE per the active flow.

`state` is a correlation/CSRF parameter for the authorization response, not a claim replacing `nonce`. `nonce` binds the ID token to the client's authentication request. Do not skip these checks merely because the token has a valid signature.

After verification, the client may use permitted identity claims to display a name or establish a session. There is no need to forward the raw ID token to every internal service. If a service needs user identity, use an appropriate access token or a clearly designed delegation/token exchange mechanism.

## 7. Calling an API Properly With an Access Token

Example of a client receiving an access token from the token endpoint and calling an API:

```http
GET /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_FOR_ORDERS_API>
Accept: application/json
```

The API verifies:

- The token was issued by a trusted issuer.
- The token is genuinely an access token matching the supported profile.
- The audience/resource contains `orders-api`.
- The signature or opaque token state is valid.
- `exp`, `nbf`, and mandatory claims satisfy policy.
- Scope includes `orders.read`.
- The subject/tenant has permissions on the accessed orders.

Do not send an ID token in the header above. If the client only receives an ID token without an access token, check whether the authorization request asked for the necessary scopes/resources and whether the token endpoint returns an access token for that flow. Never try to convert an ID token into an access token on the client.

### 7.1. The UserInfo Endpoint Also Uses an Access Token

In OIDC, the UserInfo endpoint is called using an access token with appropriate permissions, typically including the `openid` scope along with required profile/email scopes. Do not send an ID token to the UserInfo endpoint instead of an access token. The ID token has already been received and verified by the client in the authentication response; UserInfo is a protected resource.

## 8. Distinguishing 401 and 403 Errors When an API Receives the Wrong Token

If an API receives an ID token instead of an access token, the typical handling is to reject credential authentication:

| Scenario | Expected Result | Explanation |
| --- | --- | --- |
| No token sent | `401 Unauthorized` | Request is unauthenticated |
| ID token with valid signature but `aud=shop-web` | `401 Unauthorized`, `invalid_token` per Bearer contract | Wrong token type/context or audience not intended for the API |
| ID token of another client | `401 Unauthorized` | Wrong audience and does not belong to the expected client/resource |
| Access token with bad signature/expired | `401 Unauthorized` | Invalid access token |
| Access token with right audience but missing `orders.read` | `403 Forbidden`, `insufficient_scope` where appropriate | Valid token but insufficient permissions |
| Access token with sufficient scope accessing another tenant's order | `403` or `404` per data policy | Resource-level authorization denied |

Do not return `403 insufficient_scope` for an ID token merely because it lacks a scope. The API does not yet have a valid access token to evaluate permissions; the root error is that the token is unsuitable for the resource server. Use a consistent response contract without leaking internal token details.

## 9. Resource Server Configuration and Testing Examples

### 9.1. Access Token Verification Policy

Illustrative pseudoconfiguration for an API:

```yaml
resource_server:
  accepted_token_profile: oauth_access_token
  trusted_issuer: https://identity.example.test
  expected_audience: orders-api
  accepted_signing_algorithms:
    - RS256
  required_scopes:
    GET:/api/orders:
      - orders.read
    POST:/api/orders:
      - orders.write
  reject_id_tokens: true
```

`reject_id_tokens` here represents illustrative policy intent, not a standard built-in property across every framework. The actual implementation is to accept only the access token profile and validate issuer, audience, signature, expiration, token type, and scope. Do not create a branch that accepts ID tokens and attempts to infer permissions from identity claims.

### 9.2. Test Matrix Against Mixing Up ID Tokens and Access Tokens

| Test Case | Token Sent to API | Result |
| --- | --- | --- |
| Valid access token | `aud=orders-api`, scope `orders.read` | Allow GET if resource permissions pass |
| ID token of the right web client | `aud=shop-web` | Reject |
| ID token with same issuer and signature as access token | `aud=shop-web`, not an access-token profile | Reject |
| ID token with `azp=shop-web` | `azp` matches client, yet token is still an ID token | Reject |
| ID token with tampered payload | Invalid signature | Reject |
| Access token with wrong audience | `aud=billing-api` | Reject |
| Expired access token | `exp` in the past | Reject |
| Access token with right audience but missing scope | Insufficient scope | `403` per contract |
| Active opaque access token | Introspection confirms active and matching audience | Allow if scope/resource policy passes |
| Refresh token | Sent to resource API | Reject |

The most important test is **a cryptographically valid ID token used for the wrong purpose**. If tests only use forged tokens with invalid signatures, they fail to prove that the API distinguishes ID tokens from access tokens.

### 9.3. Integration Test Pseudocode

The example below illustrates HTTP tests through a real resource server. `TokenFixture` signs tokens with a test key and creates an ID token and an access token sharing the same issuer to prove that a valid signature alone is insufficient:

```java
@Test
void rejectsValidIdTokenWhenCallingOrdersApi() throws Exception {
    String idToken = TokenFixture.signedIdToken()
        .issuer(TRUSTED_ISSUER)
        .subject("user-42")
        .audience("shop-web")
        .expiresAt(clock.instant().plusSeconds(300))
        .signWith(testPrivateKey);

    mockMvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + idToken))
        .andExpect(status().isUnauthorized());
}

@Test
void acceptsAccessTokenForOrdersApiWithReadScope() throws Exception {
    String accessToken = TokenFixture.signedAccessToken()
        .issuer(TRUSTED_ISSUER)
        .subject("user-42")
        .audience("orders-api")
        .scope("orders.read")
        .expiresAt(clock.instant().plusSeconds(300))
        .signWith(testPrivateKey);

    mockMvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken))
        .andExpect(status().isOk());
}
```

The helpers and setup in this example are pseudocode and must be replaced with your project's token library and fixtures. What matters is that both tokens are genuinely signed with a test key, sent via the Bearer header, and processed by the real decoder. Never mock `JwtDecoder` in tests verifying token profiles.

### 9.4. Testing on the OIDC Client Side

In addition to resource server tests, the client needs tests verifying ID tokens:

- ID token with `aud` containing the exact `client_id` → passes audience validation.
- ID token with another client's audience → rejected.
- `azp` present but does not match client → rejected.
- `nonce` does not match authorization request → rejected.
- Wrong `iss` or invalid signature → rejected.
- Expired `exp` or `auth_time` exceeding `max_age` → handled per policy.
- Authorization response with wrong `state` → transaction rejected.

Thus, the test suite verifies both sides: the client accepts only ID tokens meant for it; the API accepts only access tokens meant for the resource.

## 10. Common Error Variants and Fixes

**Extracting the `sub` field from an ID token and sending the token to an API.** `sub` identifies the subject within the issuer, but it does not grant API access. Use an access token and let the API verify the subject in the resource context.

**API checks only the JWT signature.** A valid signature does not prove the audience or token profile is appropriate. Add checks for issuer, audience, timestamps, token type, and scope.

**Adding `shop-web` to the API's audience allowlist to stop 401 errors.** This blurs client/resource boundaries and can cause the API to accept ID tokens. Fix the client to send an access token with audience `orders-api`.

**Decoding the ID token at the gateway to extract roles.** Decoding is not verification, and an ID token is not an authorization source for APIs. Use an access token or a trusted policy service.

**Using an ID token to call the UserInfo endpoint.** UserInfo is a protected resource that accepts an access token. Send an access token with the right scope.

**Storing the ID token and access token in a generic `token` variable.** Ambiguous variable names easily lead to misuse. Use explicit names such as `idToken`, `accessToken`, and `refreshToken`, and distinct types/abstractions where possible.

**Putting the ID token into a cookie and having the backend use that cookie as a Bearer token for internal APIs.** A cookie can serve as an application session credential, but it does not turn an ID token into an access token. The backend should verify the session and then retrieve an appropriate access token to call APIs.

**Accepting a token because it shares the same issuer.** A single issuer can issue multiple token types for many clients/resources. Always verify the token profile and audience.

## 11. OIDC and API Flow Review Checklist

- [ ] The OIDC client uses Authorization Code Flow with PKCE when appropriate.
- [ ] ID tokens are verified only by the client per OIDC Core.
- [ ] The client validates signature, issuer, audience, timestamps, `nonce`, and `azp` when applicable.
- [ ] The API receives an access token with the right resource/audience.
- [ ] The API validates signature or introspection, issuer, audience, timestamps, and token profile.
- [ ] The API checks scopes/permissions and resource-level authorization.
- [ ] ID tokens are not used to call APIs or the UserInfo endpoint.
- [ ] Refresh tokens are not used at the resource server.
- [ ] Tests exist ensuring a validly signed ID token with the wrong audience is rejected.
- [ ] Tests exist ensuring an access token with the right audience/scope is accepted.
- [ ] Tests distinguish invalid tokens (`401`) from insufficient scope (`403`).
- [ ] Logs do not record raw ID tokens, access tokens, or refresh tokens.

## 12. Self-Check Questions

**1. Can an ID token with a valid signature be used to call an API?**

No. A signature only verifies integrity and issuer origin under a trusted key. An ID token is issued for an OIDC client; an API requires an access token with the right audience and permissions.

**2. Who does `aud` in an ID token typically represent?**

It contains the `client_id` of the OIDC client to which the ID token was issued. An API must check the access token's audience against the API's own resource identifier.

**3. If both the ID token and access token are JWTs, how are they distinguished?**

By issuance semantics and profile, audience, claims, profile-specific token type, and issuer policy—not merely by whether they can be decoded or have a signature.

**4. Does `azp` turn an ID token into an access token?**

No. `azp` helps identify the authorized party in an ID token, especially when multiple audiences exist. It does not grant resource access permissions for an API.

**5. What error should an API return when receiving an ID token instead of an access token?**

Typically `401 invalid_token` because the credential is invalid for the resource server. `403 insufficient_scope` is for a valid access token lacking required permissions per contract.

**6. Which token should the client send to the UserInfo endpoint?**

An access token with appropriate scopes, not an ID token.

## Standard References

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token semantics, `aud`, `azp`, `nonce`, `auth_time`, and verification procedure.
- [RFC 6749 – The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, and protected resources.
- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sending access tokens and Bearer errors.
- [RFC 9068 – JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT profile for OAuth access tokens, including `typ=at+jwt`.
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security practices.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): discovery metadata and OpenID Provider endpoints.

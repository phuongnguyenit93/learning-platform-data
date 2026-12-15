# Testing the Client Credentials Flow

## 1. Purpose and Scope

The OAuth 2.0 Client Credentials Grant allows a **confidential client** to obtain an access token to call APIs on behalf of the application/service itself. This flow fits service-to-service communication when no end user participates in token issuance. The client authenticates with the Authorization Server, requests a token for specific scopes and optionally a resource/audience, and sends the access token to the Resource Server.

Integration testing must prove the entire chain works properly: the client authenticates using its registered method; the Authorization Server grants only scopes and resources permitted to that client; the token has the appropriate lifetime and type; the Resource Server verifies the token and enforces permissions; invalid requests are rejected; and secrets and tokens are not leaked into logs.

The scope of this lesson is **testing the client credentials flow** within the token security model. Coverage includes requests/responses at the token endpoint, client authentication, validating JWT or opaque access tokens, calling protected APIs, negative scenarios, token caching, and protecting test data. This lesson does not use Client Credentials to simulate user login, consent, or user-specific permissions.

## 2. Understanding the Client Credentials Flow

Per RFC 6749, the Client Credentials Grant uses `grant_type=client_credentials`. The client must be a confidential client capable of protecting its credentials. The Authorization Server authenticates the client and checks granted permissions before issuing an access token.

```mermaid
sequenceDiagram
    participant S as Service Client
    participant AS as Authorization Server
    participant API as Resource Server
    S->>AS: POST /token + client authentication + grant_type
    AS->>AS: Authenticate client and check scope/resource policy
    alt Valid client and granted permissions
        AS-->>S: Access token + expires_in + scope
        S->>API: Request + Authorization: Bearer token
        API->>API: Verify token and client permissions
        API-->>S: Response per granted permissions
    else Invalid client or request
        AS-->>S: OAuth error, no token issued
    end
```

Unlike the Authorization Code Flow, this flow has no browser redirects, authorization codes, PKCE, user login, or user consent. The token subject represents the client/service according to the Authorization Server's profile and configuration. Do not infer a user exists merely because the access token contains a `sub` claim; claim semantics follow the issuer contract and token profile.

Client Credentials usually does not return a refresh token. The client can obtain a new access token by re-authenticating when the old token expires. Per RFC 6749, an Authorization Server should not issue a refresh token for this grant. Tests should catch accidental refresh token issuance if the implementation contract forbids it.

## 3. Preparing Test Fixtures

Before calling the token endpoint, define fixtures and expected permissions clearly. Never use production credentials or real tokens in tests.

| Fixture | Illustrative Configuration | Purpose |
| --- | --- | --- |
| Valid client | `inventory-worker` | Confidential client permitted to call the token endpoint. |
| Client credential | Test secret or test private key | Authenticates the client using its registered method. |
| Permitted scope | `inventory.read` | Read permission on inventory data granted to the client. |
| Disallowed scope | `inventory.admin` | Verifies the server does not grant administrative privileges outside policy. |
| Target resource/API | `https://inventory.api.example.test` | Binds the token to the exact API if the Authorization Server supports resource/audience. |
| Resource Server | Inventory API in the test environment | Verifies tokens and enforces scopes. |
| Another client | `reporting-worker` | Verifies credentials and permissions cannot be used across clients. |

Ensure the Authorization Server explicitly configures client IDs, client types, authentication methods, granted scopes, allowed resources, and token lifetimes. Test fixtures should produce repeatable data and clean up after each test suite.

## 4. Sending a Valid Token Request

The example below uses `client_secret_basic` and synthetic data. In real environments, client ID and secret must be encoded per OAuth HTTP Basic rules (form-encode each component before concatenating `client_id:client_secret` and Base64-encoding), transmitted over TLS, and managed in a secret store.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
```

If the Authorization Server supports Resource Indicators (RFC 8707), the request may specify the resource:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read&resource=https%3A%2F%2Finventory.api.example.test
```

`resource` is not a mandatory parameter on every Authorization Server. If the system uses `audience` via a specific profile or extension, tests must match the configured contract. Do not send multiple variants at once hoping the server picks one; test the exact parameters and profile published by the system.

A successful response typically looks like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
```

These values are illustrative only. Actual lifetime, scopes, and token format depend on Authorization Server policy. If the granted scope differs from the requested scope, the response must reflect the actual granted scope per OAuth rules; the client must not assume the server granted every requested scope.

## 5. Inspecting the Response and Access Token

Do not stop tests at HTTP 200. Inspect the response body and issued token:

- `access_token` is present and non-empty.
- `token_type` matches how the client sends the token to the API, typically `Bearer` in this example.
- `expires_in` is a positive number within the test policy bounds.
- Effective scope matches granted scopes, not exceeding what the client is permitted.
- No `refresh_token` is present if the system's Client Credentials contract specifies none is issued.
- The token is bound only to the intended resource/audience; an Inventory API token cannot be used to call an admin API or another API.

### If the Access Token Is a JWT

When the system issues JWT access tokens, tests should verify the signature using a key from the trusted JWKS, an allowlisted algorithm, issuer, audience, expiration, and claims per token profile. Illustrative payload example:

```json
{
  "iss": "https://auth.example.test",
  "sub": "inventory-worker",
  "aud": "https://inventory.api.example.test",
  "client_id": "inventory-worker",
  "scope": "inventory.read",
  "iat": 1900000000,
  "exp": 1900000300,
  "jti": "access-8f31"
}
```

These are sample claims; not every claim is mandatory in every JWT. If applying the JWT Access Token Profile (RFC 9068), verify all corresponding profile requirements, including token type and profile-mandated claims. Never just Base64-decode a JWT and trust the payload; decoding does not verify the signature.

### If the Access Token Is Opaque

An opaque token does not allow the Resource Server to self-read claims. The Resource Server may use an introspection endpoint per RFC 7662 or a trusted internal state verification mechanism. Integration tests must confirm the token is active, client identity, scope, and audience/resource are returned properly. Also test behavior when the token is inactive, expired, or introspection times out per the system's fail-open/fail-closed policy.

## 6. Calling the Resource Server with the Issued Token

After obtaining the access token, the client calls the target API:

```http
GET /v1/inventory/items HTTP/1.1
Host: inventory.api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Success must prove that the API accepts tokens with the right issuer, audience, expiration, and scope. If the endpoint requires `inventory.read`, a token carrying this scope should be accepted when all other conditions hold.

Next, use the same token to call an endpoint requiring `inventory.admin` or an API with a different audience. The Resource Server must reject it. This is a critical part of integration testing: it proves scopes and audiences are enforced at the API, rather than merely appearing in the token endpoint response.

If the token is a Bearer token, anyone possessing it can use it within its lifetime, so tests must protect tokens and verify TLS. For systems requiring sender-constrained tokens, such as mTLS-bound access tokens per RFC 8705, tests must confirm the token works only with the bound client certificate/key.

## 7. Success and Failure Test Matrix

| Case | How to Execute | Expected Result |
| --- | --- | --- |
| Valid client, valid scope | Authenticate client and request `inventory.read` | Access token issued per policy. |
| Wrong client secret | Use secret not matching client ID | Token endpoint rejects; no token issued. |
| Missing client authentication | Omit Authorization header or required auth method | Request rejected. |
| Nonexistent client ID | Send unregistered client credentials | Client authentication rejected. |
| Disabled client | Use valid credentials of a disabled client | Token issuance rejected. |
| Wrong authentication method | Use `client_secret_post` when client is registered only for `client_secret_basic` | Rejected; do not fall back silently to another method. |
| Missing `grant_type` | Send request without grant type | Request rejected per OAuth error contract. |
| Unsupported grant type | Send a grant other than `client_credentials` | Rejected; no token issued. |
| Permitted scope | Request scope in client's allowlist | Only permitted scopes granted. |
| Over-privileged scope | Request `inventory.admin` when client only has read | Rejected or scope-filtered per published OAuth policy; never grant privileges exceeding policy. |
| Empty scope | Omit scope | Grant minimal default scope only if explicitly configured; otherwise reject. |
| Disallowed resource | Request token for admin API | Rejected with appropriate error, e.g., `invalid_target` when using RFC 8707. |
| Expired token | Call API with expired token | Resource Server rejects. |
| Wrong audience | Use Inventory token against Billing API | Resource Server rejects. |
| Missing API-required scope | Use token with only `inventory.read` for admin action | Resource Server rejects. |
| Tampered token signature | Alter JWT payload without re-signing | Resource Server rejects. |
| Inactive opaque token | Introspection returns `active=false` | Resource Server rejects. |
| Revoked token | Revoke via system mechanism then call API | Token no longer accepted within revocation SLA. |
| Refresh token usage | Attempt to use a refresh token from Client Credentials | No refresh token issued per normal policy; cannot refresh with an invalid token. |
| Another client uses token | Use another service's token or credentials | Privileges and audience are not expanded; only policy-permitted actions allowed. |

For client authentication errors, OAuth token endpoints commonly use `invalid_client`; unsupported grant types typically return `unsupported_grant_type`; invalid scopes typically return `invalid_scope`; unsupported target resources typically return `invalid_target` when RFC 8707 applies. Assertions should check contract error codes without over-relying on human-readable message text.

## 8. Integration Test Structure Example

The snippet below is JUnit-style pseudocode. Helpers such as `tokenClient`, `resourceApi`, `validClient`, `invalidClient`, and `assertNoSecretsInLogs` must be provided by the project's test harness:

```java
@Test
void clientCredentialsIssuesLeastPrivilegeTokenAndCallsApi() {
    TokenResponse token = tokenClient.requestClientCredentials(
        validClient(), Set.of("inventory.read"),
        "https://inventory.api.example.test");

    assertNotNull(token.accessToken());
    assertEquals("Bearer", token.tokenType());
    assertTrue(token.expiresIn() > 0);
    assertTrue(token.scopes().contains("inventory.read"));
    assertFalse(token.scopes().contains("inventory.admin"));
    assertNull(token.refreshToken());

    ApiResponse read = resourceApi.getInventory(token.accessToken());
    assertEquals(200, read.status());

    ApiResponse admin = resourceApi.performAdminAction(token.accessToken());
    assertEquals(403, admin.status());
}

@Test
void clientCredentialsRejectsInvalidClientSecret() {
    OAuthError error = tokenClient.requestAndCaptureError(
        invalidClient(), Set.of("inventory.read"));

    assertEquals("invalid_client", error.code());
    assertNull(error.accessToken());
}
```

The pseudocode demonstrates two key flows: a valid client receives a least-privilege token and uses it within its permissions; an invalid client receives no token. In real tests, avoid hardcoding HTTP status assumptions for every error if your framework or server contract specifies otherwise; per OAuth, token endpoints often return HTTP 401 for client authentication errors where appropriate, but assertions must match the standard implementation and actual configuration.

Do not mock the Authorization Server or Resource Server in the primary integration tests. Use a test server, container, or ephemeral environment with equivalent configuration so tests traverse client authentication, token issuance, token validation, and API authorization. Separate unit tests remain useful for parsers, validators, and scope policies.

## 9. Testing Client Authentication Methods

OAuth permits multiple confidential client authentication methods. Tests must match the method registered for each client:

| Method | What to Verify |
| --- | --- |
| `client_secret_basic` | Client ID/secret are properly encoded in HTTP Basic; wrong or missing secret is rejected. |
| `client_secret_post` | Accepted only if both server and client are registered for this method; do not log secret-bearing bodies. |
| `private_key_jwt` | Assertion is signed with the right key and contains `iss`, `sub`, `aud`, `exp`, `jti` per profile; expired assertion or bad signature is rejected. |
| Mutual TLS | Client certificate is verified against trust configuration; invalid or mismatched certificate is rejected. |

Do not allow a client to try multiple authentication methods until one succeeds if doing so weakens authentication configuration. Changing methods must be a controlled configuration change. For secrets, rotation tests must confirm the old secret is invalidated on schedule, the new secret works, and secrets never appear in logs.

## 10. Client-Side Token Caching and Lifecycle

Service clients often cache access tokens to avoid calling the token endpoint on every API request. Cache keys must bind client identity, scope, resource/audience, and token-binding attributes. Do not share one token across multiple services merely because they run in the same application.

Critical tests:

- When a token is still valid and scope/resource match, the client reuses the token per cache policy.
- When a token is close to expiration, the client fetches a new token before sending requests or handles expired responses safely.
- When scope or resource changes, the client does not reuse a token with mismatched permissions or audience.
- When the client secret or key rotates, the client uses the new credential and does not keep caching old tokens beyond policy bounds.
- When the token endpoint times out or returns transient errors, the client uses bounded retries/backoff without creating a continuous call loop.
- Never write access tokens to unprotected shared caches; bound lifetime and cache read permissions.

With Client Credentials, clients obtain a new token by re-running the grant after client authentication. Do not treat refresh tokens as a default mechanism for this flow.

## 11. Protecting Secrets and Test Data

Client secrets, private keys, client assertions, access tokens, and introspection data can grant API access. Test harnesses must protect them as sensitive data:

- Use credentials dedicated to the test environment; never copy production secrets into config files, source code, or pipeline logs.
- Load secrets from a secret manager or protected environment variables; never commit real values to the repository.
- Never log `Authorization` headers, secret-bearing request bodies, access tokens, or private keys.
- Disable or scrub HTTP wire logging on clients that might capture credentials or tokens.
- Use TLS for connections to the token endpoint and Resource Server; never disable certificate verification in integration tests outside intentional test CA configurations.
- When testing JWTs, use dedicated test keys and protect the private key; public keys/JWKS can be supplied to the Resource Server via test configuration.
- Clean up credentials, tokens, caches, and fixture data after tests; restrict read access to CI artifacts.

If correlation is needed, use request IDs, test client IDs, and error codes. Do not print tokens for debugging; safely designed fingerprints can be logged if token correlation is required in the test environment.

## 12. Acceptance Criteria

- [ ] Valid confidential clients authenticate successfully using their exact registered method.
- [ ] Wrong secrets, missing credentials, disabled clients, and wrong auth methods are all rejected.
- [ ] Token requests use `grant_type=client_credentials` and policy-compliant scopes/resources.
- [ ] Access tokens have appropriate lifetime, token type, scope, and audience/resource.
- [ ] JWTs have signatures, issuer, audience, and timestamps verified; opaque tokens have status checked via introspection or a trusted mechanism.
- [ ] Resource Server permits authorized operations and rejects mismatched scopes/audiences.
- [ ] No scopes exceeding client permissions are issued; no user context or delegated permissions are fabricated.
- [ ] No refresh token is issued if Client Credentials policy forbids refresh tokens.
- [ ] Token caches are keyed by client, scope, and resource; expiration and rotation are handled properly.
- [ ] Tokens, secrets, assertions, and private keys never appear in logs or CI artifacts.
- [ ] Integration tests traverse both the real token endpoint and Resource Server in the test environment.

**Key Takeaway:** Client Credentials proves an authenticated application/service is acting within the permissions granted to that client itself. A complete test verifies both token issuance and target API behavior, while proving the client cannot request extra scopes, audiences, or user identities outside policy.

## References

- IETF, **RFC 6749 — The OAuth 2.0 Authorization Framework**, especially Section 4.4 on Client Credentials Grant and Section 2.3 on Client Authentication. <https://www.rfc-editor.org/rfc/rfc6749>
- IETF, **RFC 7662 — OAuth 2.0 Token Introspection**: checking opaque access token status. <https://www.rfc-editor.org/rfc/rfc7662>
- IETF, **RFC 8707 — Resource Indicators for OAuth 2.0**: binding tokens to target resource servers. <https://www.rfc-editor.org/rfc/rfc8707>
- IETF, **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens**: client authentication and certificate-bound tokens. <https://www.rfc-editor.org/rfc/rfc8705>
- IETF, **RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants**: JWT client assertions. <https://www.rfc-editor.org/rfc/rfc7523>
- IETF, **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens**: JWT access token profile. <https://www.rfc-editor.org/rfc/rfc9068>

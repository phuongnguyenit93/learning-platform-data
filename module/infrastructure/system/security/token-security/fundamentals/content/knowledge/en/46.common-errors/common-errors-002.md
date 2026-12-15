# Trusting a Token Just Because It Can Be Decoded

## 1. Common Error: Reading a JWT and Assuming It Is Valid

A common security mistake when working with JSON Web Tokens (JWT) is **decoding the header and payload and then concluding the token is valid**. Compact JWTs typically use Base64URL to represent data; anyone holding the token string can split and read the header/payload of a JWS without knowing the private key that signed it.

For example, a token might contain:

```json
{
  "iss": "https://auth.example.com/",
  "sub": "alice",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1795400300,
  "tid": "acme"
}
```

The claims above look trustworthy, yet an attacker can forge a different payload with `sub=admin`, `scope=admin:*`, or `tid=northwind`. If an application only decodes the JSON and trusts those values, the attacker can declare their own identity and permissions.

**Decoding only answers "what data is inside the token?". Verification answers "was the data signed by an issuer we trust and is it still valid under policy?".** Even after verifying the signature, the Resource Server must still check the issuer, audience, expiration, token type, scope, tenant, and resource permissions.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this error is directly tied to trust models and token lifecycles: JWTs, opaque tokens, access tokens, refresh tokens, OAuth 2.0/OIDC, claims, scopes, audiences, revocation, and preventing token theft or replay.

## 2. How Are Decoding and Verification Different?

| Operation | What does it do? | Does it prove the token is trustworthy? |
|---|---|---|
| **Decode header/payload** | Base64URL-decodes the data segments | No |
| **Parse JWT** | Checks structure and reads claims | Does not prove the signature on its own |
| **Verify signature** | Checks the signature using a trusted key and algorithm | Yes, if key/algorithm/trust chain are correct |
| **Validate claims** | Checks `iss`, `aud`, `exp`, `nbf`, token profile, etc. | Confirms the token fits the context |
| **Authorize request** | Checks scope, role, tenant, ownership, and business policy | Decides whether the principal is allowed to perform the action |

A compact JWS JWT typically has three dot-separated parts:

```text
BASE64URL(protected-header).
BASE64URL(payload).
BASE64URL(signature)
```

The first two parts are not secretly encrypted. Base64URL is just encoding. A recipient does not need a key to read them. The signature is computed over the header and payload data; modifying any claim after signing causes the signature to no longer match.

For example, a decoded payload might show `"role":"ADMIN"`. That **does not mean** the sender has the ADMIN role. Only when the signature is verified with a public key/secret belonging to a trusted issuer can the claim be considered issued by that issuer. Afterward, the application must still decide whether that role is permitted for the current endpoint and resource.

### 2.1. JWS Is Not the Same as JWE

JWT is a claims format; it can be protected with JWS (signature/MAC) or JWE (encryption), and it can have a nested structure per profile.

- **Compact JWS:** typically has 3 parts; the payload can be read after Base64URL-decoding.
- **Compact JWE:** typically has 5 parts; the content is encrypted and requires the appropriate decryption key to read.
- **Nested JWT:** a JWT can be wrapped inside another JWT, for example signed then encrypted; the exact profile and processing order must be followed.

Do not assume that "JWTs are always secret." Standard JWS protects integrity and signing origin; it does not conceal the payload. Do not put passwords, private keys, refresh tokens, or sensitive data into claims just because the payload is signed.

## 3. Illustrating How Attackers Exploit Decode-Only Handling

Suppose an API has flawed handling like this:

```java
// INSECURE: pseudocode
Map<String, Object> claims = decodeJwtPayload(token);
String subject = (String) claims.get("sub");
String role = (String) claims.get("role");

if ("ADMIN".equals(role)) {
    allowAdminOperation();
}
```

An attacker does not need to steal the signing key. They can craft a forged token:

```json
{
  "sub": "attacker",
  "role": "ADMIN",
  "aud": "admin-api",
  "exp": 1999999999
}
```

Then they encode the header/payload into a JWT string and send it to the API. If the server only reads claims, it will trust data fabricated by the attacker.

The correct flow must be:

1. Receive the token through an allowed transport mechanism, typically `Authorization: Bearer`.
2. Select the issuer and key set from the API's trusted configuration.
3. Parse the untrusted header only to extract a selector such as `kid`.
4. Check allowed algorithms and corresponding key types.
5. Verify the signature using the right public key/secret.
6. Validate the issuer, audience, timestamps, token type, and profile.
7. Convert verified claims into a principal.
8. Check scope/authority and resource-level policies.

**Never use unverified claims to select a tenant, open a database connection, choose a key URL, or make authorization decisions.**

## 4. Why Must a Signature Be Verified With a Trusted Key?

A valid signature is only meaningful when the verifier knows **which issuer owns that key and what purpose it is allowed to serve**.

With asymmetric signatures such as RS256, PS256, or ES256:

- The Authorization Server holds the private signing key.
- The Resource Server receives the public verification key via JWKS or a trusted key registry.
- The Resource Server verifies signatures without having the ability to sign new tokens using only the public key.

With symmetric signatures such as HS256:

- The issuer and verifier share the HMAC secret.
- Any component holding the secret can generate a valid signature.
- If multiple Resource Servers share the secret, a single compromised service could gain the ability to sign forged tokens.

When multiple APIs only need to verify tokens, asymmetric signing usually establishes clearer permission boundaries. Algorithm choice also depends on the Authorization Server, libraries, profiles, and threat model; the mandatory requirement is **a fixed algorithm allowlist and compatible keys**, never letting the token dictate the algorithm.

### 4.1. Keys Must Come From Trust Configuration

A secure workflow:

- Configure the exact issuers that the API accepts.
- Retrieve the JWKS URI from metadata/configuration of the trusted issuer.
- Cache public keys according to policy; handle rotation and unknown `kid` with rate/fetch limits.
- Do not fetch public keys from an arbitrary URL supplied by the token or request.
- Do not trust a key just because `kid` has a name matching a tenant or client.
- Do not share the same key namespace across different issuers without explicit mapping and validation.

The JWT header is **unverified** data. `kid` is only a hint to locate a key within an already-trusted key set, not proof of identity.

### 4.2. Do Not Fetch Arbitrary `jku` or `x5u`

A JOSE header may contain parameters such as `jku` or `x5u` in certain profiles. If a Resource Server automatically fetches a URL provided by the token, an attacker can cause the server to access internal hosts (SSRF) or download an attacker-controlled public key and use it to verify forged tokens.

The verifier should use a configured JWKS URI or discovery from a trusted issuer. If a profile requires processing URLs in headers, strict allowlist rules and controls must be enforced; never fetch arbitrary URLs by default.

### 4.3. Unknown `kid` and JWKS Refresh

When `kid` is not in the cache, the Resource Server may refresh JWKS from the trusted endpoint once using a bounded mechanism. If the key still does not exist, reject the token. Rate limiting or single-flight deduplication is required so a flood of forged tokens with random `kid` values cannot trigger a JWKS refresh storm.

During normal rotation, the issuer publishes the new public key before signing new tokens and keeps the old key during an overlap period until old tokens expire per policy. On key compromise, the old key may need to be removed sooner alongside coordinated cache invalidation/revocation.

## 5. Claims to Validate per Token Profile

There is no single mandatory claim list identical across all JWTs. JWT core defines many registered claims as optional; OAuth/OIDC profiles and system contracts may require a specific subset. The Resource Server needs to clearly define the profile it accepts.

| Claim/Attribute | What to check | Common error if omitted |
|---|---|---|
| `iss` | Exact match against configured trusted issuer | Accepting tokens from another issuer |
| `aud` | Contains the current resource server | Tokens meant for another API used cross-service |
| `exp` | Not expired, accounting for clock skew per policy | Expired tokens still accepted |
| `nbf` | Token has reached its valid-from time | Tokens not yet permitted for use accepted |
| `iat` | Reasonable per policy; not unusually far in the future | Tokens with unreasonable issuance times accepted |
| `sub` | Matches subject semantics of the issuer/profile | Confusing user, client, or service identity |
| `scope` | Maps accurately to endpoint scope/authority | Valid token but overly broad permissions granted |
| `client_id` | Matches client semantics when required by policy | Confusing workload/client |
| `jti` | Used for audit/revocation/replay policy if implemented | Missing token identifier to handle certain incidents |
| `typ` | Distinguishes token profile, e.g., JWT access token | Mistaking an ID token or other JWT type |
| Tenant claim | Matches verified tenant context | Cross-tenant token substitution |

Not every claim is always mandatory. For example, `jti` does not prevent replay on its own if the server does not store/check state. `iat` does not replace `exp`. `scope` does not on its own prove the user has permissions on every object.

### 5.1. Issuer Must Match Exactly

Do not check the issuer with a loose string check such as `contains("auth.example.com")` or by comparing only the hostname when the policy requires the full issuer URI. Scheme, host, path, and trailing slash can all be part of the configured issuer identifier.

Tokens from staging, another tenant issuer, or a different identity provider must not be accepted just because the signature uses the same algorithm. If the system accepts multiple issuers, there must be an explicit list and a mapping rule: issuer → key set → audience/profile.

### 5.2. Audience Must Target the API Receiving the Token

An access token intended for `inventory-api` is not automatically valid at `orders-api`. Verifying only the signature while skipping `aud` enables token substitution across resource servers.

If `aud` is an array, verify that the current API is in the array per profile. Do not use substring matching. Do not add an audience yourself by editing the payload; only the Authorization Server/STS has authority to issue a new token with the appropriate audience.

### 5.3. Expiration and Clock Skew

Check `exp` and `nbf` using a controlled clock. Allow a small clock skew per policy to avoid errors from clock drift between machines, but do not arbitrarily extend token lifetimes. Tests should cover just-expired, just-before `nbf`, within-skew, and outside-skew cases.

## 6. Avoiding Confusion Between Access Tokens, ID Tokens, and Refresh Tokens

A JWT with a valid signature can still be **the wrong token type for the API**.

| Token | Purpose | Should it be used as a Bearer access token for a Resource Server? |
|---|---|---|
| OAuth access token | Accesses a resource server | Yes, if issuer/audience/profile/claims are valid |
| OIDC ID token | Communicates authentication result to an OIDC client | Do not use in place of an access token |
| Refresh token | Requests a new access token at the Authorization Server | No |
| Client assertion | Authenticates an OAuth client or serves as a grant per profile | Not by default |
| JWT-SVID/workload assertion | Proves workload identity under a dedicated trust profile | Only if the API/STS has a contract accepting that type |

An OIDC ID token usually has `aud` set to the OIDC client receiving the login result, not an API resource server. Do not accept an ID token as an access token just because it was signed by the same issuer.

For JWT access tokens per RFC 9068, the token profile may use `typ=at+jwt` along with profile-mandated claims. The Resource Server should enforce a specific profile and not accept arbitrary JWTs just because they have a valid signature.

A refresh token should generally only be sent to the token endpoint under a valid grant. If a business API receives a refresh token, it is a sign that token type boundaries are broken.

## 7. `alg` Confusion and Signature Verification Errors

Some common implementation mistakes:

- Allowing `alg=none` or algorithms outside the allowlist.
- Choosing the algorithm based solely on the unverified header.
- Using an HMAC secret as an RSA public key or mixing up key types across algorithms.
- Using the same key for multiple token profiles without separating issuer/audience/type.
- Accepting tokens signed by keys that are no longer trusted.
- Failing to check key usage/algorithm compatibility against configuration.
- Writing custom crypto functions or insecure signature comparisons instead of using a maintained JOSE library.

The verifier should configure allowed algorithms server-side. Key type, curve/modulus, and algorithm must be compatible. `alg` in the header is only input data to check against policy; it has no authority to broaden policy.

Principle example:

```text
trusted issuer = https://auth.example.com/
allowed algorithms = { RS256 }
trusted JWKS URI = configured metadata for that issuer

JWT header says alg=RS256, kid=key-2026-01
    -> locate key-2026-01 in trusted JWKS
    -> verify using configured RS256
    -> validate issuer/audience/time/token profile
otherwise reject
```

## 8. Opaque Tokens Cannot Be Processed Like JWTs

An opaque access token is typically a string without a JWT structure that can be verified offline. Do not attempt to split the string on dots or Base64URL-decode it to infer claims.

For opaque tokens, the Resource Server typically calls the introspection endpoint per RFC 7662:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-client-credentials>

token=<opaque-access-token>
```

Illustrative response:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.com/",
  "exp": 1795400300,
  "sub": "alice"
}
```

The Resource Server must verify `active` and required metadata per contract: issuer, audience, scope, expiry, tenant, and subject. `active=true` does not mean the token automatically has permission to call every endpoint. If introspection times out or returns a malformed response, never assume the token is active.

JWTs can also be introspected if the architecture requires centralized revocation checks. Conversely, opaque tokens should never be decoded like JWTs.

## 9. Spring Security Example: Let the Framework Verify JWTs

In a Spring Security Resource Server, use the `JwtDecoder` and validators provided by the framework/JOSE library. Never manually decode payloads inside a controller to build a principal.

Illustrative issuer URI configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.com/
```

If the API requires a specific audience, configure an additional validator. Java example using Spring Security/Nimbus:

```java
@Bean
JwtDecoder jwtDecoder() {
    String issuer = "https://auth.example.com/";
    NimbusJwtDecoder decoder =
            (NimbusJwtDecoder) JwtDecoders.fromIssuerLocation(issuer);

    OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audience = jwt -> {
        if (jwt.getAudience().contains("orders-api")) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                        "invalid_token",
                        "Token audience is not orders-api",
                        null));
    };

    decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                    issuerAndTime,
                    audience));

    return decoder;
}
```

This is a validator configuration example; adjust imports and beans to match your Spring Security version. `issuer-uri` enables the framework to discover metadata/JWKS and verify the configured issuer; the audience validator above adds verification for `orders-api`. The application still needs to configure scope/authority mapping, token profile/type, and resource-level authorization.

Do not log raw tokens when the decoder throws an exception. Error responses should be standardized; do not return internal exception details or key metadata to the client.

### 9.1. Scope Mapping Is Not Signature Verification

Spring Security can map the `scope` or `scp` claim to authorities such as `SCOPE_orders:read`. Mapping is only meaningful **after the token has been verified**. If the application decodes claims itself and creates `GrantedAuthority` instances, an attacker can grant themselves permissions.

### 9.2. JWT Decoder Tests Differ From Decode Helper Tests

Tests that use a helper to construct a `Jwt` or mock `JwtDecoder` can verify authorization logic, but they do not prove that real signatures are verified. To test authentication, sign a JWT with a test private key, publish the test public key via JWKS, and send the request through the real Security Filter Chain.

## 10. Proper Verification Pipeline at the Resource Server

A pipeline should have a clear order:

1. **Extract:** extract the Bearer token from the header per the HTTP/OAuth contract.
2. **Parse safely:** check token structure, enforce size limits, and parse the header; do not trust claims yet.
3. **Resolve trust:** select the issuer/key set from trusted configuration, not from a URL declared by the token.
4. **Verify cryptography:** check the signature using an allowlisted algorithm and appropriate key.
5. **Validate profile:** check issuer, audience, expiry, not-before, token type, and profile-mandated claims.
6. **Build principal:** use only verified claims; normalize subject/client/tenant.
7. **Authorize:** check scope, role, tenant, object ownership, actor/delegation, and business policy.
8. **Observe safely:** record sanitized outcome/reason codes; do not log tokens or private data.

Diagram:

```mermaid
flowchart TD
    A["Bearer token"] --> B["Parse structure only"]
    B --> C["Trusted issuer and key set"]
    C --> D["Verify signature / algorithm"]
    D -->|"Invalid"| X["401 invalid_token"]
    D -->|"Valid"| E["Validate iss, aud, exp, nbf, typ"]
    E -->|"Invalid"| X
    E -->|"Valid"| F["Create verified principal"]
    F --> G["Check scope, tenant, resource policy"]
    G -->|"Denied"| Y["403 / policy response"]
    G -->|"Allowed"| Z["Execute operation"]
```

Each step may be implemented by different frameworks/filters, but the logical order must be preserved. Controllers should never receive a principal object constructed from unverified claims.

## 11. Error Handling and Status Codes

| Error | Classification | Typical HTTP Status |
|---|---|---|
| Missing Bearer token when endpoint requires it | Missing authentication | 401 |
| Malformed token or invalid signature | Invalid credential | 401 |
| Wrong issuer/audience/token type | Token not meant for this resource/profile | 401 |
| Expired/not-yet-valid token | Invalid credential | 401 |
| Active token but missing scope | Authorization denial | 403 |
| Token has right scope but wrong tenant/object | Authorization denial | 403 or 404 per anti-enumeration policy |
| Introspection/JWKS/STS timeout | Authentication dependency unavailable | 503/502 per API contract, never accept by default |
| Valid token, sufficient permissions | Authorized | 2xx or business response |

For Bearer tokens, a 401 response typically includes `WWW-Authenticate: Bearer` and error `invalid_token` where appropriate per RFC 6750. A 403 can use `insufficient_scope` for missing scopes; not every 403 is a scope error.

Do not turn dependency errors into "token invalid" if the system can distinguish them. A client receiving 401 may unnecessarily prompt for login or refresh tokens; a client receiving 503 can retry according to policy.

## 12. Dangerous Decode-Only Variants

### 12.1. Trusting `role` or `scope` Claims

An attacker edits the payload to `role=ADMIN` or adds `admin:write`. If the server does not verify the signature, privileges can be escalated. Use authorities derived from verified tokens and server-side policies.

### 12.2. Trusting the `tid` Claim to Select a Tenant

An attacker changes `tid=acme` to `tid=northwind`. If the server chooses a database or key set based on an unverified claim, it may access the wrong tenant. Tenant context must be resolved from a trusted source and then compared against the verified tenant claim.

### 12.3. Trusting `aud` Because It Lists the API Name

An attacker sets `aud=admin-api` themselves. Audience is only trustworthy after signature verification and must be matched against the current resource server.

### 12.4. Trusting `exp` Declared by the Payload

An attacker sets `exp` far into the future. If the server does not verify the signature and check timestamps, a forged token can remain valid indefinitely at the attacker's discretion.

### 12.5. Trusting `kid` or Fetching Keys From the Token

An attacker sets `kid` to select an unintended key or adds `jku` pointing to a host they control. Key resolvers must be restricted to trusted issuers/JWKS.

### 12.6. Using an ID Token at an API

An ID token has a valid signature, but its audience is the OIDC client. An API must not accept that token as an access token merely because it parses and verifies under the same issuer.

### 12.7. Using a Refresh Token as a Bearer Token

Refresh tokens serve a different purpose and usually carry more sensitive permissions. Only the token endpoint is allowed to process refresh grants per client/session policy; business APIs must reject them.

## 13. Testing to Prove the Server Does Not Merely Decode

A test suite should include positive and negative cases:

| Test Case | Setup | Result |
|---|---|---|
| Valid JWT | Correct key, issuer, audience, expiry, and token profile | Authentication succeeds |
| Payload modified after signing | Keep old signature, change `sub` or `scope` | 401 |
| Self-signed token with attacker key | Header `kid` matches valid key but public key does not match | 401 |
| Wrong issuer | Valid signature but `iss` differs from configuration | 401 |
| Wrong audience | Valid signature but `aud` is for another API | 401 |
| Expired | `exp` is in the past | 401 |
| Not yet valid | `nbf` in the future beyond clock skew | 401 |
| Disallowed algorithm | `alg=none` or unpermitted algorithm | 401 |
| Unknown `kid` | Key not in trusted JWKS | Bounded refresh then 401 |
| ID token | Token has OIDC client profile/audience | API rejects |
| Refresh token | Sent to resource endpoint | API rejects |
| Missing scope | Valid JWT without required scope | 403 |
| Tenant mismatch | Signed claim differs from tenant context | 403/404 per policy |
| Active opaque token | Introspection returns `active=true`, valid metadata | Passes authentication |
| Inactive opaque token | Introspection returns `active=false` | 401 |
| Introspection outage | Timeout/5xx | Fail closed, dependency error |
| Log redaction | Send canary token | Raw token does not appear in logs/traces |

The key test is **a JWT with an invalid signature whose payload is still readable**. If the API still accepts the request, it is trusting decoded data rather than verifying the signature.

### 13.1. Tampering Test Example

Test procedure:

1. Use a test private key to sign a valid JWT with `sub=alice`, `scope=orders:read`.
2. Send the token to the API and verify the request is authenticated.
3. Decode the payload in the test harness, change `sub=admin` or add `admin:write`.
4. Re-encode the header/payload while keeping the old signature.
5. Send the modified token to the API.
6. Verify the API returns 401 and does not invoke the business service.

Never use production tokens for tampering tests. Create dedicated test key pairs and issuers; canary tokens must have no real permissions.

## 14. Code Review Checklist for Fixing Decode-Only Bugs

1. Search for every call to `decode`, `parseClaims`, `getPayload`, or manual token splitting used to create a principal.
2. Determine whether the decode helper is only used for display/debugging or is making authentication/authorization decisions.
3. If used for security decisions, replace it with a JOSE/JWT verifier or Resource Server framework configured with issuer/key trust.
4. Configure an allowlist of algorithms and key types; reject `none` and algorithm confusion.
5. Fetch JWKS from a configured trusted issuer; never fetch URLs supplied by the token/request.
6. Validate issuer, audience, expiry, not-before, and token profile.
7. Distinguish access tokens, ID tokens, refresh tokens, client assertions, and workload assertions.
8. Only map scopes/roles after the token is verified.
9. Compare the verified tenant claim against trusted tenant context; check resource ownership.
10. For opaque tokens, use introspection or an agreed verification mechanism; never assume the token is a JWT.
11. Ensure dependency outages do not fail open and 401/403/503 errors are classified accurately.
12. Add regression tests for token payload tampering, forged signatures, wrong issuer/audience, wrong token type, and token expiry.
13. Never log raw tokens or paste production tokens into public decoding tools.

**Core principle:** Decoding only reveals token contents. Only a signature verified with a key belonging to a trusted issuer, combined with claims/profile validation and authorization policies, allows a Resource Server to rely on a token to grant access.

### Standard References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): creating and verifying JWS signatures.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWT/JWE and encrypted content.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key representation and JWKS.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT compact serialization and registered claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithms, issuer/audience validation, and preventing JWT confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token introspection and `active` status.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security recommendations.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT verification in a Resource Server.

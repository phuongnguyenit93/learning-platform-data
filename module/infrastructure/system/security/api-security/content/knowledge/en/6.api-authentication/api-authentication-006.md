# JWT Signature, Issuer, Audience, and Expiry

JSON Web Tokens (JWTs) are commonly used to carry authentication information from a token-issuing system to an API. Having a structurally valid token or decoding Base64URL into readable JSON does not prove a token is trustworthy. An API may only use claims after verifying the signature with a trusted key and confirming the token was issued by the expected issuer, intended for the right API, still within its validity window, and compliant with an accepted system profile.

Within the scope of `SECURITY_API_SECURITY`, authentication must be designed per endpoint and business flow. JWTs carry identity and some coarse-grained permissions; they do not automatically prove the caller may access every object or every field. After authenticating the token, the API must still enforce authorization over resources, actions, and business state.

## 1. What Does a JWT Solve and What Does It Not Solve?

JWT is a format for representing claims as JSON. A JWT can be protected by signature or encryption. Two common variants are:

- **JWS (JSON Web Signature):** protects integrity and issuer authenticity of the signed content. The payload is typically Base64URL-encoded, not encrypted confidentially; anyone holding the token can read its claims.
- **JWE (JSON Web Encryption):** protects confidentiality of content through encryption. JWE has a different structure from JWS and requires a corresponding decryption workflow.

JWT access tokens in APIs are typically JWS. Three parts are separated by dots:

```text
BASE64URL(protected-header).
BASE64URL(payload).
BASE64URL(signature)
```

Example decoded header and payload:

```json
{
  "alg": "RS256",
  "kid": "signing-key-2026-01",
  "typ": "at+jwt"
}
```

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-1842",
  "aud": ["https://api.example.com/orders"],
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000900,
  "jti": "a7d4...",
  "scope": "orders:read orders:update"
}
```

This is illustrative data. `alg` specifies the JWS protection algorithm; `kid` hints at the corresponding signing key; `iss` is the issuer; `sub` is the subject; `aud` is the target API; `iat`, `nbf`, `exp` are timestamps; `jti` is the token identifier; `scope` expresses functional permissions per system convention. Exact claim names and profiles must be agreed upon between the issuer and the resource server.

Base64URL is not encryption. Never put passwords, private keys, API keys, refresh tokens, payment data, or confidential secrets in the payload merely because the JWT is signed. Signatures detect tampering and verify the signer; they do not conceal contents.

JWTs are also commonly bearer tokens: anyone who obtains a valid token can use it within its validity period unless the system adds mechanisms binding the token to the sender. Therefore, tokens must be protected in transit and storage; for high-risk systems, consider sender-constrained tokens such as mTLS or DPoP under an appropriate OAuth architecture.

## 2. JWT Verification Flow in an API

The resource server should process tokens in an ordered pipeline. Claims may be used to construct a principal or make permission decisions only after the signature and trust conditions are verified.

```mermaid
flowchart TD
    A[Receive Bearer token] --> B[Check size and structure]
    B --> C[Read header to select trusted key config]
    C --> D[Verify signature using allowed algorithm]
    D --> E[Verify issuer]
    E --> F[Verify audience and token profile]
    F --> G[Verify exp, nbf, and iat policy]
    G --> H[Create authenticated principal]
    H --> I[Authorization by object, action, field, workflow]
    I --> J[Execute endpoint]
```

These checks may be performed by a library inside a single `decode` call, but from a security standpoint ensure that:

1. Token structure and size are within limits.
2. Signing algorithm is in the server's configured allowlist.
3. Verification key comes from a trusted source configured for the issuer.
4. Signature is valid before trusting the payload.
5. `iss`, `aud`, timestamps, and token profile satisfy the API's policy.
6. Only then construct an authentication principal and evaluate permissions.

Never take `iss`, `jku`, `x5u`, or any URL from an unverified token to automatically fetch keys or metadata from an arbitrary address. Doing so can turn verification into SSRF or let an attacker pick their own trust source. With multiple issuers, maintain a registry of allowed issuers and corresponding key configurations; tokens may only be matched against an issuer already in the trusted list.

## 3. Verifying Signatures and Algorithms

### 3.1. What Does a Signature Prove?

With JWS, the issuer signs the protected header and payload. The resource server uses the matching key to verify the signature. If the payload or header is altered, the signature becomes invalid. When verification succeeds with a trusted key, the API has assurance that the token was created by the party holding the corresponding signing key and its contents have not been modified.

A valid signature does not prove all claims are business-valid. A token may still have an unacceptable issuer, an audience intended for another API, be expired, or carry permissions revoked after issuance. Hence, signature verification is only one step in authentication.

### 3.2. Configuring Algorithms on the Server

The API must explicitly configure allowed JWS algorithms, such as `RS256` or `ES256` depending on standards and key ecosystem. Never let the token dictate which algorithm the server uses. The `alg` header is sender-supplied data; the server must check it against a configured allowlist and confirm the key is compatible with that algorithm.

Mistakes to avoid:

- Accepting `alg: none`, meaning an unsigned token without signature protection.
- Trusting any `alg` value accepted by a library without restricting algorithms.
- Mistakenly using a public key as an HMAC secret due to confusion between asymmetric and symmetric algorithms.
- Reusing a single key across unrelated purposes or unrelated token types.
- Rolling custom signature verification logic or parsing JWS with ad-hoc string manipulation.

With HMAC such as `HS256`, the issuer and every verifying resource server must share the same secret. Any service possessing the secret can mint tokens itself. Secrets must have high entropy, be stored in an appropriate secret manager/KMS, follow a rotation process, and never be hard-coded into source code or logs.

With asymmetric algorithms such as `RS256` or `ES256`, the issuer holds the private key for signing while resource servers only need the public key for verification. This usually fits when multiple APIs must verify tokens without being permitted to issue tokens. Private keys should be protected by KMS/HSM or equivalent key management. Choose algorithms based on library support, cryptographic policy, and operations; never automatically fall back or downgrade algorithms when verification fails.

### 3.3. Handling `kid` and JWKS Safely

`kid` (Key ID) is a hint for selecting a key from an issuer's key set. It is not proof that a key is trusted. The API should:

- Fetch JWKS from a fixed URI or metadata endpoint of an already trusted and pre-configured issuer.
- Select a key with matching `kid`, appropriate `kty`/use/key operations, and compatible algorithm.
- Reject the token if no matching key is found or the signature is invalid.
- Never concatenate `kid` into file paths, SQL queries, or arbitrary URLs.
- Never fetch `jku`/`x5u` declared by the token unless that URL is explicitly permitted by trusted configuration.
- Limit token/header/JWKS sizes, timeouts, and JWKS refresh frequency.

When encountering an unknown `kid`, the resource server may refresh JWKS from the configured source once under rate limits and retry verification. Never refresh unboundedly on every request, as an attacker could send many random `kid` values to generate load or trigger a DoS. If still no matching key exists, reject the token.

### 3.4. Key Rotation

When rotating signing keys, the issuer must publish the new public key before issuing tokens signed with the new private key. During the transition period, JWKS can contain both the old and new keys. Resource servers must refresh JWKS under a reasonable cache policy to continue verifying valid tokens issued with the old key while they remain within their lifetime.

A basic rotation procedure:

1. Generate a new key in KMS/HSM or the key management system.
2. Publish the new public key in JWKS with a new `kid`.
3. Wait for resource servers to fetch and cache the new public key.
4. Switch the issuer to sign with the new private key.
5. Keep the old public key until all tokens signed with it have expired, plus appropriate clock skew and cache windows.
6. Remove the old key after the transition period; if a key is compromised, run emergency revocation and invalidate related tokens.

If a private key is compromised, waiting for tokens to expire may not suffice. Stop signing with that key immediately, remove it from trusted sources via emergency procedures, evaluate issued tokens, and apply revocation/denylist or re-authentication measures as severity warrants.

## 4. Verifying Issuer (`iss`)

The issuer identifies the system that issued the token. The `iss` claim must exactly match the issuer trusted by the API. Do not merely check that the claim exists or resembles a valid domain.

For example, if the API trusts:

```text
https://identity.example.com
```

it must reject other issuers such as:

```text
https://identity.example.net
https://identity.example.com.attacker.invalid
http://identity.example.com
```

Compare issuers against configured values and protocol rules; do not arbitrarily strip schemes, change casing, drop paths, or compare using `contains`. An issuer can be a URI with a path; the API must match the exact value agreed between issuer and resource server.

### 4.1. Multiple Issuers

If an API serves multiple identity providers, do not take `iss` from an unverified token and fetch metadata/JWKS from that URL. Instead, build a static or governed registry:

| Trusted Issuer | JWKS URI | Allowed Audience |
|---|---|---|
| `https://id-a.example.com` | Configured JWKS URI for A | `orders-api`, `profile-api` |
| `https://id-b.example.com` | Configured JWKS URI for B | `billing-api` |

The workflow reads `iss` as an untrusted hint, looks up the issuer in the registry, and uses only the key configuration of that matched issuer to verify the signature. If no matching issuer exists, reject the token. After the signature is valid, verify that the `iss` claim matches the issuer in that configuration.

Do not assume every tenant is a separate issuer. In multi-tenant systems, a single issuer may issue tokens for many tenants; the tenant claim must be verified as issued by a trusted issuer and checked against tenant policies. Never allow clients to select tenants simply by editing a request body.

## 5. Verifying Audience (`aud`)

Audience indicates which intended recipient the token was issued for. The API must verify that the audience contains the exact identifier of this API or resource server. A token intended for another API must not be accepted merely because its signature and issuer are valid.

Example token containing:

```json
{
  "aud": ["https://api.example.com/orders"]
}
```

The Orders API can accept it if this identifier matches its configured audience. The Billing API must reject it if its audience is `https://api.example.com/billing`.

Per JWT specifications, `aud` may be represented as a single string or an array of strings. Validators must handle both forms via the library while requiring the expected audience to appear as an exact match in the set of values. Never use substring, prefix, or fuzzy matching.

### 5.1. Why Does Audience Prevent Token Substitution?

If multiple APIs accept any token issued by a common issuer without checking audience, a token originally intended for API A can be presented to API B. API B may misinterpret the token and grant permissions based on claims not designed for it. This is a form of token substitution/confusion.

Each resource server should have its own audience or a clearly defined set of audiences. The issuer should grant audiences only for resources the client is permitted to request. The API must verify audience on every authenticated endpoint, including internal endpoints or endpoints reached via a gateway.

### 5.2. Do Not Confuse ID Tokens with Access Tokens

In OpenID Connect, an ID token describes a user authentication result intended for the client application. An access token is issued to call a resource server. Do not accept an ID token as an access token merely because both are JWTs with valid signatures.

Distinguish tokens by profile, audience, issuer, token type (`typ`), and appropriate claim rules. When using JWT access tokens under an OAuth profile, follow the chosen profile, such as `at+jwt` per the JWT Profile for OAuth 2.0 Access Tokens. Never infer token type solely from the `sub` claim or the presence of `email`.

## 6. Checking Expiry and Time Claims

JWT uses NumericDate for standard time claims. NumericDate is the number of seconds since the Unix epoch, optionally with a fractional part; it is not milliseconds.

| Claim | Meaning | Validation Rule |
|---|---|---|
| `exp` | Expiration time | Current time must be before `exp`; at or after `exp`, the token is expired |
| `nbf` | Not-before time | Do not accept the token before this time |
| `iat` | Issued-at time | Can be used to detect future-dated tokens and enforce max token age |

### 6.1. `exp` Must Be Checked

The `exp` claim specifies when a token is no longer accepted. For access tokens, require `exp` and set a short lifetime matched to the API's sensitivity. Never check only the signature while ignoring expiration.

Example:

```json
{
  "iat": 1795000000,
  "exp": 1795000900
}
```

The span between the two timestamps in this example is 15 minutes. This is only an example, not a universal default for all systems. Tokens granting high privileges or financial operations may require shorter lifetimes, additional verification, or sender constraints.

### 6.2. `nbf` and `iat`

`nbf` prevents a token from being used before its effective start time. `iat` records when the token was issued, though `iat` itself does not expire a token. If the system requires tokens not to be too old, check `iat` against an explicitly defined maximum token age limit.

Tokens with `iat` too far in the future relative to server clock can be rejected. This helps detect anomalous tokens or clock drift. Do not treat `iat` as sole proof that the user just authenticated; this claim is signed by the issuer and reflects when the issuer created the token.

### 6.3. Clock Skew

Machines can experience minor clock drift. Validators typically allow a bounded clock skew to avoid falsely rejecting tokens right at time boundaries. The skew tolerance must be small, intentionally configured, and paired with time synchronization via NTP or an equivalent mechanism.

Do not configure a huge clock skew just to "fix" clock errors. Allowing a 10-minute skew permits expired tokens to remain accepted for that extra duration. Evaluate total token usability window across lifetime, skew, cache, and revocation propagation.

### 6.4. Practical Time Claim Checks

- Reject tokens missing `exp` if the system's access token profile requires it.
- Reject expired tokens or tokens not yet at `nbf`, accounting for small configured clock skew.
- Verify `iat` is not further in the future than allowed.
- If a max token age policy exists, verify `now - iat` does not exceed the limit.
- Use UTC and vetted JWT libraries; never parse NumericDate by guessing units.
- Test near `exp`/`nbf` boundaries, including acceptable and excessive clock skew.

## 7. Other Claims and JWT Limitations

After signature, issuer, audience, and timestamps are valid, the API can use other claims per its profile:

| Claim | Common Purpose | Notes |
|---|---|---|
| `sub` | Subject identifier | Interpreted within issuer namespace; do not assume it is an email |
| `jti` | Token identifier | Can be used for denylists, replay detection, or audit |
| `scope` | Functional-level permissions | Does not automatically grant access to all objects |
| `client_id` | Application/client issued the token | Useful for applying client-specific policies |
| `tenant_id` or equivalent claim | Tenant scope | Trust only after token verification; still verify membership/policy |
| `roles` | Roles per custom profile | Restrict issuance source and map clearly to API permissions |

### 7.1. Claims Do Not Replace Authorization

For example, a token with scope `orders:read` does not mean the user can read every order. The API must still verify which scope the object ID belongs to, whether the user has appropriate ownership/sharing relationships, and which fields may be returned. Similarly, an `ADMIN` role in a token must not automatically bypass tenant boundaries, separation of duties, or workflow controls.

Authorization should combine:

- **Function-level:** whether the actor can invoke actions such as `orders:read` or `orders:refund`.
- **Object-level:** whether the actor has rights on the exact order/customer/project.
- **Property-level:** which fields the actor may read or modify.
- **Workflow-level:** whether current state permits the action and business conditions are satisfied.

### 7.2. Token Revocation and Changing Permissions

JWTs are commonly designed for local verification without looking up a session on every request. The trade-off is that a signed token remains valid until `exp` even if the user is locked, a role is revoked, or access permissions change after issuance.

Options to shrink the lifespan of stale privileges:

- Use short access token lifetimes with protected refresh tokens, rotation, and reuse detection.
- Check account or session status where near-immediate revocation is required.
- Use a denylist by `jti` or token identifier during the token's remaining lifetime for targeted revocation incidents.
- Revoke signing keys when compromised, while assessing impact on all tokens signed by that key.
- Design sensitive permissions to be re-checked at operation time rather than relying solely on stale roles in tokens.

Denylists or state lookups reduce statelessness and add operational cost; apply them according to revocation requirements and risk levels. Avoid packing frequently changing permission state into overly long-lived JWTs.

### 7.3. Preventing Token Confusion

A system may issue multiple JWT types: access tokens, ID tokens, password reset tokens, email verification tokens, service-to-service tokens, or tokens for other audiences. Never share a single loose validator across all types.

Separate profiles using factors such as:

- Appropriate issuer and audience.
- Allowed algorithms and key sets.
- `typ` or agreed profile classification claims.
- Required claims and distinct lifetimes.
- Intended purpose and endpoints accepting the token.

For instance, a password reset token should only be accepted at the password reset endpoint, with tightly constrained audience, type, lifetime, and permissions. Never allow it to call normal data APIs.

## 8. Illustrative Spring Security Configuration

The example below illustrates a resource server accepting only `RS256`-signed JWTs issued by a configured issuer and intended for audience `orders-api`. The JWKS URI is a trusted application configuration, never taken from the token header.

```java
@Configuration
class JwtSecurityConfiguration {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${security.jwt.issuer}") String issuer,
            @Value("${security.jwt.jwk-set-uri}") String jwkSetUri,
            @Value("${security.jwt.audience}") String audience) {

        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(jwkSetUri)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> issuerAndTimeValidator =
            JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
            jwt.getAudience().contains(audience)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Required audience is missing",
                        null
                    )
                );

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            issuerAndTimeValidator,
            audienceValidator
        ));

        return decoder;
    }
}
```

This is an illustrative configuration for a single issuer and single audience. `createDefaultWithIssuer` provides Spring Security's default issuer and timestamp validators; the decoder verifies the signature using JWKS and the specified algorithm before the token is accepted. API names may differ across Spring Security versions, so verify against your project's actual library version.

In production, add policies specific to your profile:

- Require `exp` and mandatory claims of the active access token profile.
- Check `nbf`, `iat`, max token age, and clock skew per requirements.
- Check `typ`/token profile if the system uses multiple JWT types.
- Verify tenant, client, or scope claims per the issuer contract.
- Configure timeouts, caching, TLS, refresh, and JWKS access limits.
- Ensure all protected endpoints pass through the same resource server configuration.

Never build a custom JWT verifier by Base64URL-decoding and comparing payloads yourself. Use maintained libraries, configure algorithms and validators explicitly, and update libraries promptly when security patches are released.

## 9. Attack Scenarios and Defenses

| Scenario | Risk | Required Control |
|---|---|---|
| Modifying `sub`, `role`, `tenant_id` in payload | Identity or privilege spoofing | Verify signature before trusting claims |
| `alg: none` or algorithm outside allowlist | Bypassing or downgrading verification | Pin algorithms on server, reject `none` |
| Confusing HMAC secret with public key | Token forgery | Bind algorithms strictly to matching key types |
| Spoofed `iss` or untrusted issuer | Accepting tokens from rogue parties | Exact issuer match against trusted registry |
| Token for API A sent to API B | Token substitution | Exact audience validation |
| Expired token still accepted | Using stale credentials | Validate `exp`, `nbf`, `iat`, and clock skew |
| `kid`/`jku` controlling key fetch | SSRF, file read, or DoS | Select keys from configured JWKS, rate-limit refreshes |
| ID token used as access token | Token purpose confusion | Check audience, `typ`, and profile |
| Permissions revoked while JWT still valid | Stale permissions remain active | Short lifetimes, denylist, or appropriate state checks |
| Token stolen | Bearer token replay | Protect tokens, TLS, short lifetimes, sender constraints when needed |

### 9.1. SSRF via Dynamic Key Sources

A severe vulnerability occurs when the server reads a URL from an unverified JWT header, such as `jku` or `x5u`, and automatically fetches keys from it. An attacker can supply a URL pointing to loopback, cloud metadata endpoints, or internal hosts, turning the resource server into an SSRF proxy.

Pin JWKS sources to configured trusted issuers. If an architecture strictly requires dynamic metadata, restrict allowed domains, schemes, target DNS/IPs, redirects, timeouts, and response sizes, and never let tokens freely alter destination addresses. SSRF controls must also be enforced at the HTTP client and network layers.

### 9.2. JWT Does Not Replace TLS

JWS does not encrypt payloads, and bearer tokens can be reused if stolen. Always enforce TLS for APIs and key distribution channels. Never log tokens in access logs, exceptions, analytics, or URL query strings. If tokens must pass between services, use protected credential-passing mechanisms and narrow audience to the receiving service.

## 10. Testing JWT Authentication

Testing must confirm valid tokens are accepted and invalid tokens are rejected at the exact right stage. Do not test solely with a dev-signed JWT.

| Category | Test Case | Expected Outcome |
|---|---|---|
| Structure | Missing segment, invalid Base64URL, oversized token | Rejected; does not cause 500 error or excessive resource usage |
| Signature | Payload modified after signing | Rejected |
| Signature | Signed with key not belonging to trusted issuer | Rejected |
| Algorithm | `alg: none` or algorithm outside allowlist | Rejected |
| Key | Nonexistent `kid` | Bounded JWKS refresh, then rejected |
| Issuer | Missing `iss` or different from configured issuer | Rejected |
| Audience | Missing `aud`, wrong API, or contains only another audience | Rejected |
| Audience | `aud` array containing the exact allowed audience | Accepted if other checks pass |
| Time | `exp` in the past | Rejected |
| Time | Before `nbf` | Rejected |
| Time | `iat` in the future or token too old per policy | Rejected |
| Profile | ID token or password reset token sent to data API | Rejected |
| Revocation | `jti` present in denylist | Rejected per revocation policy |
| Authorization | Valid token lacking required scope | Action rejected, typically `403` |
| Object | Valid token and right scope, but object belongs to another user/tenant | Rejected per object policy, possibly `404` to hide existence |
| Operations | JWKS endpoint timeout or unavailable | Does not accept unverified keys; handles cache/fail-closed per policy |

For time checks, write tests right around `exp` and `nbf` boundaries, including clock skew within and beyond limits. For key rotation, test tokens signed with both old and new keys during the transition window, then confirm the old key is retired at the scheduled time.

### 10.1. Negative and Positive Testing

Negative tests verify invalid tokens are rejected. Positive tests ensure valid tokens from trusted issuers, with proper audience and valid timestamps, can still call endpoints the actor is allowed to use. Having only rejection tests can leave overly strict validators undetected and break all integrations.

Test through the real HTTP/security filter chain rather than calling validator functions directly. Verify status codes and error responses do not disclose signatures, issuers, internal key IDs, JWKS configs, or raw tokens. Invalid tokens are typically surfaced as `401` authentication failures; valid tokens lacking functional permissions are typically `403`, unless resource-hiding policies dictate `404`.

## 11. Monitoring and Operations

Authentication logs should capture outcomes and minimal investigative context:

- Timestamp, endpoint, HTTP method, and correlation ID.
- Registry-mapped issuer (if applicable), client ID, or principal type.
- Verification outcome: success, invalid signature, issuer/audience mismatch, expired, or key not found.
- `kid` at the level needed for operational debugging; never log full tokens or sensitive payloads.
- Post-authentication authorization result, action type, and resource scope in sanitized form.

Never log access tokens, refresh tokens, private keys, HMAC secrets, full claims, or unnecessary personal data. Authentication logs must have restricted read permissions, retention limits, and tamper monitoring.

Track these signals:

- Sudden spikes in invalid signatures or unsupported algorithms.
- High volume of requests with invalid issuers/audiences.
- Repeated random `kid` values triggering JWKS refreshes.
- JWKS endpoint failures, TLS certificate anomalies, or undistributed new keys.
- Spikes in expired or future-dated tokens, which may indicate clock drift.
- The same token or `jti` appearing from anomalous sources, where observability safely supports it.
- Unusual spikes in `401`/`403` rates or repeated cross-tenant access attempts.

Establish alerts and runbooks for signing key compromise, issuer outages, JWKS unavailability, clock drift, and token revocation. When JWKS is temporarily unreachable, cached public keys still within their trusted policy window may be used; never accept tokens with unverified signatures or fetch keys from untrusted sources to maintain availability.

## 12. JWT Review Checklist for APIs

- [ ] API accepts only published token types and profiles.
- [ ] Signatures are verified with a vetted library before using claims.
- [ ] Algorithms are pinned via a configured allowlist; `none` and out-of-policy algorithms are rejected.
- [ ] Keys come from trusted issuers/JWKS; `kid`, `jku`, `x5u` do not control arbitrary fetch sources.
- [ ] `iss` exactly matches the configured issuer or registry.
- [ ] `aud` contains the exact identifier of the receiving API.
- [ ] ID tokens, reset tokens, and access tokens are distinguished by profile, audience, and type.
- [ ] `exp` is required and validated; `nbf`, `iat`, max age, and clock skew have explicit policies.
- [ ] NumericDate values are handled in seconds; system clocks are synchronized.
- [ ] Claims are trusted only after valid signature verification; scopes/roles do not replace object and field authorization.
- [ ] Key rotation plans, JWKS caching, unknown `kid` handling, and revocation procedures exist for key compromise.
- [ ] Tokens contain no unnecessary secrets and never appear in logs/URLs.
- [ ] Tests cover valid tokens, forged tokens, wrong issuer/audience, expiration, key rotation, and object permissions.
- [ ] Monitoring tracks verification failures, JWKS refreshes, timestamp anomalies, and unauthorized access.

A JWT is trustworthy only when the entire verification chain is executed properly: valid signature under a trusted key, matching issuer, audience targeting the API, active validity window, and matching token purpose. After that authentication step, the API must still enforce permissions at the object, field, function, and workflow levels. This design prevents accepting forged tokens, tokens issued for other systems, expired tokens, or valid tokens used beyond their granted permissions.

# Allowed Algorithm Enforcement

A JWT may carry the header `"alg": "RS256"`, `"HS256"`, `"ES256"`, or even `"none"`. **The `alg` value supplied by the token sender must never automatically become the API's security policy.** The resource server must enforce an **algorithm allowlist** derived from trusted issuer configuration, token type, verification keys, and the OAuth 2.0/OpenID Connect (OIDC) contract. Only when the algorithm is in policy **and** the signature verifies with the right key type may claims be used for authentication and authorization.

For example: an API is configured to accept only **RS256** access tokens from `https://auth.example.com`. A request carrying a token with header `alg=HS256` or `alg=none` must be rejected, **even if the payload contains `sub`, `scope`, and `aud` that look valid**. The API must also reject RS256 tokens with invalid signatures, issued by another issuer, or meant for a different API.

In the **Token validation** chapter of the token security module, we will distinguish JWS/JWE, design allowlists for JWTs and key types, explain *algorithm confusion* vulnerabilities, implement with Java/Spring Security, handle JWKS rotation, and build a test suite blocking forged, stolen, or out-of-context tokens.

## 1. Where does the algorithm live in a JWT?

A JWT commonly appears in **JWS Compact Serialization**, consisting of three Base64url segments:

~~~text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
~~~

An illustrative protected header:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "signing-key-2026-11"
}
~~~

Each field serves a different role:

| Field | Function | What the API must do |
| --- | --- | --- |
| `alg` | Declares the JWS algorithm used to create/verify signature or MAC | Compare against **configured allowlist**; never let the header dictate policy |
| `kid` | Key ID hint to locate a key in a trusted key set | Look up **only inside the trusted issuer's key set**, verifying compatible `kty`/`use`/`alg` |
| `typ` | Hint for JWT object type, e.g., `at+jwt` in access-token profile | Enforce token-type validation per profile to prevent ID/access token confusion |
| `cty` | Inner content-type hint, commonly seen in nested JWTs | Process per configured profile; never treat as pre-authenticated |
| `crit` | Lists extended protected-header parameters that must be understood | Reject if the application **cannot understand/process** required extensions |

The header may be parsed **before** verifying the signature in order to select candidate keys, but at that moment **its contents are untrusted**. Even though the header is covered by the JWS signing input, letting an unverified header control verification method choice still introduces design flaws.

### 1.1. Being able to read a JWT does not make it valid

Payload:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/payments",
  "scope": "payments.read",
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

This is merely **illustrative JSON**, not a signed JWT. An attacker can construct any payload. Claims like `iss`, `aud`, `scope`, `roles`, or `tenant_id` gain security value only after the token is verified under the resource server's **trust model**.

Even a valid signature is insufficient to permit a request: the API must still validate **issuer, audience, token type, timestamps, scope, and resource permissions**.

## 2. Which algorithms are commonly used to sign tokens?

JWS algorithms fall into two main signature-authentication families:

| JWS algorithm | Algorithm family | Who can create signature/MAC? | What does verifier need? | Notes |
| --- | --- | --- | --- | --- |
| **HS256** | HMAC-SHA-256, symmetric | Anyone holding the **shared secret** | The same shared secret | A verifier holding the secret could also forge tokens if compromised |
| **RS256** | RSA + SHA-256, PKCS#1 v1.5 signature | Holder of **RSA private key** | **RSA public key** | Suits multi-API verification, provided key size and management meet policy |
| **PS256** | RSA-PSS + SHA-256 | Holder of private key | RSA public key | Distinct from RS256; never accept implicitly just for sharing an RSA key |
| **ES256** | ECDSA on P-256 + SHA-256 | Holder of EC private key | P-256 EC public key | Requires spec-compliant ECDSA/JOSE implementation |
| **EdDSA** | Edwards-curve signature, e.g., Ed25519 | Holder of private key | Matching public key | Accept only when profile, library, and policy support it |
| **`none`** | Unsecured JWS | No signature required | No signature verification | **Never accept for bearer access/ID tokens requiring origin authentication** |

**There is no universally "best" algorithm for every system.** The choice depends on threat model, partner requirements, key-protection capability, internal standards, and AS/RS support. However, **an API must know precisely which algorithms it accepts**.

For example:

- If the AS holds an RSA private key while APIs hold only public keys, **RS256/PS256** lets APIs verify without gaining token-minting capability.
- If the AS and API share an **HS256** secret, any party holding that secret can produce a valid MAC; compromise of one API requires careful blast-radius analysis.
- If the issuer uses **ES256**, JWTs can be shorter than 2048-bit RSA signatures, yet **never switch algorithms solely to shrink size** while dropping key-compatibility and profile controls.

**Key length, algorithm, and key usage are independent properties that must align.** For instance, HS256 requires sufficient secret entropy (at least 256 bits per JWA requirements for HMAC SHA-256), not a guessable password; RSA/EC keys must meet profile and library security requirements.

### 2.1. JWS differs from JWE: do not apply the same interpretation to `alg`

In **JWS**, `alg` denotes the signing/MAC algorithm such as `RS256`, `ES256`, or `HS256`.

In **JWE**, `alg` denotes the **encryption key-management/wrapping algorithm** (e.g., `RSA-OAEP-256`), while `enc` denotes the **content encryption algorithm** (e.g., `A256GCM`). Compact JWE has five segments:

~~~text
protected-header.encrypted-key.iv.ciphertext.authentication-tag
~~~

Example JWE header:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT"
}
~~~

**JWE does not turn `alg=RSA-OAEP-256` into an RS256 signature.** If an application requires a JWT to be **both signed by the issuer and encrypted for the client**, it must verify **every layer** of the nested JWT per policy. Successful decryption does not automatically prove the sender is the expected issuer unless the key model and profile guarantee it.

This lesson focuses on **JWS signing/MAC algorithm allowlists** for authentication/authorization tokens. If deploying JWE, maintain **separate allowlists for both `alg` and `enc`**.

## 3. Why must you not trust the algorithm chosen by the token?

A resource server receives tokens from potentially attacker-controlled channels: HTTP headers, cookies, or proxies. If the server reasons "the token says `alg=X`, so let's verify using X" without checking policy, several vulnerabilities can emerge:

1. **Unsecured token acceptance:** a library accepts `alg=none` and skips signature checks.
2. **Symmetric/asymmetric algorithm confusion:** the same key bytes are misused between HMAC and RSA/EC.
3. **Untrusted key selection:** the token points to an external key not belonging to a trusted issuer.
4. **Weak algorithm downgrade:** legacy/weak algorithms are accepted outside the authorization server's commitment.
5. **Token type/issuer confusion:** tokens from other issuers or types pass through an overly broad generic policy.

~~~mermaid
flowchart LR
    A["Bearer token sent by caller"] --> B["Read protected header,\nuntrusted"]
    B --> C{"alg in allowlist\nfor issuer/profile?"}
    C -->|No| REJ["Reject token"]
    C -->|Yes| D{"Select key from\nconfigured issuer;\nmatches kty/use/alg?"}
    D -->|No| REJ
    D -->|Yes| E{"Verify JWS\nsignature/MAC"}
    E -->|Invalid| REJ
    E -->|Valid| F{"Validate iss, aud,\ntyp, exp, nbf,\nclaims & policy"}
    F -->|Invalid| REJ
    F -->|Valid| G["Evaluate scope and\nresource permissions"]
~~~

Satisfying **`alg` in allowlist** does not mean the token is valid. It merely permits **starting signature verification with the right method**. Only after both signature/MAC and claims pass verification is there a basis to trust the principal.

## 4. The `alg=none` vulnerability: bypassing cryptographic proof

An unsigned JWS JWT can use the header:

~~~json
{
  "alg": "none",
  "typ": "JWT"
}
~~~

An attacker can alter the payload to `"sub": "admin"`, `"scope": "payments.write"`, and a future `"exp"`, then submit a token without a signature. If a misconfigured verifier accepts unsecured JWTs, the application can establish a principal **from self-asserted data**.

**Prevention rules for OAuth access tokens and OIDC ID tokens requiring origin authentication:**

- **Never** include `none` in the allowlist.
- **Never** fall back to unsigned JWT parsing when signature verification fails.
- **Never** treat any JWT with two dots and a readable payload as a valid credential.
- Use a maintained JOSE/OIDC library, properly configuring issuer, algorithms, and keys.

JOSE standards describe unsecured JWTs for **explicitly designed contexts**, which **never authorizes** a resource server to accept `alg=none` by default on Bearer-protected APIs.

## 5. Algorithm confusion: confusing HS256 with RS256

This classic flaw occurs when a verifier allows too many algorithms and feeds **the same key variable** into verification branching on the token's `alg`.

### 5.1. Correct design

AS and RS:

~~~text
Authorization Server:
  signing algorithm = RS256
  signing key       = RSA PRIVATE key

Resource Server:
  accepted algorithm = RS256
  verification key   = trusted issuer's RSA PUBLIC key
~~~

The API uses the public key to verify RSA signatures. Public keys can be published in JWKS without **exposing the AS's private key**.

### 5.2. Flawed design

A hypothetical misconfigured verifier:

~~~text
accepted algorithms = [RS256, HS256]           (too broad)
verificationKey = sameKeyMaterialForEverything (flawed design)

if token.header.alg == "RS256":
    verify_RSA(token, verificationKey)
else if token.header.alg == "HS256":
    verify_HMAC(token, verificationKey)
~~~

If code allows **using the RSA public key as an HMAC secret**, an attacker who knows the public key bytes can compute a matching MAC under that flawed verifier; a forged token can pass verification. **This attack arises from broken implementation**, not an inherent flaw in modern libraries that properly separate key types.

Mitigations:

1. For an RS256 issuer, **accept only RS256** or an explicitly negotiated/approved set of algorithms.
2. Use **RSA keys** strictly for policy-approved RSA algorithms; **never** reuse public key material as an HMAC secret.
3. Bind each key to **a compatible algorithm family and usage**, checking `kty`, `use`, `key_ops`, and `alg` when present.
4. When changing algorithms, follow a controlled config change, testing, and rollout process—**never** rely on arbitrary per-token selection.

**Rotating keys does not mean changing algorithms.** An AS can rotate from RSA key A to RSA key B while keeping RS256; `kid` changes, yet the `RS256` allowlist does not need to add `HS256`.

## 6. Selecting keys from JWKS must bind issuer and algorithm

Resource servers commonly obtain public keys from the issuer's **JWKS (*JSON Web Key Set*)**. A JWKS can contain multiple keys to support rotation.

Simplified JWKS example (key values are placeholders only):

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-key-2026-11",
      "alg": "RS256",
      "n": "<base64url-rsa-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

In an RSA JWK, `n` and `e` are the public key parameters; the example **lacks real data for verifying actual signatures**. The JWKS must be fetched from metadata/configuration **for the right issuer over a trusted HTTPS channel**.

### 6.1. `kid` is only a lookup hint

A JWS header has:

~~~json
{
  "alg": "RS256",
  "kid": "signing-key-2026-11"
}
~~~

Correct workflow:

1. The API already knows the **trusted issuer** and its JWKS URI from controlled configuration/discovery.
2. Locate the candidate key matching `kid` inside **that issuer's JWKS**.
3. Confirm the key has compatible type, usage, and algorithm per policy.
4. Verify the RS256 signature, then validate `iss`, `aud`, `exp`, `typ`, and remaining conditions.

**`kid` is not a credential, not a trusted certificate, and must never become an arbitrary file path.** If `kid` is missing or matches ambiguous candidates, the verifier must handle it safely—never accepting the token while skipping signature verification.

### 6.2. Do not automatically trust `jku` or `x5u` from tokens

An attacker-supplied header can point to a JWKS/certificate URL under their control:

~~~json
{
  "alg": "RS256",
  "kid": "attacker-key",
  "jku": "https://attacker.example/jwks.json"
}
~~~

**Wrong:** the API downloads keys from any `jku` in the token and verifies signatures with them. An attacker can self-sign JWTs and serve the matching public key; beyond token forgery, this creates **SSRF** risk if the library fetches internal URLs.

**Right:** fetch JWKS from the **preconfigured issuer address**, never from caller-controlled URLs. If a profile employs advanced key discovery, strictly allowlist sources, control redirects, TLS, caching, and trust boundaries. Similarly, `x5c` certificate chains do not automatically prove trust; verify against PKI policy and bind to an allowed issuer.

### 6.3. Key rotation should never force disabling algorithm checks

When an AS rotates signing keys:

~~~text
Phase 1: JWKS has K1 (RS256); new tokens use kid=K1
Phase 2: JWKS has K1 + K2 (both RS256); new tokens use kid=K2
Phase 3: tokens using K1 have expired; retire K1 per policy
~~~

The API must support bounded cache/TTL JWKS refreshes to pick up new keys. **Never "fix" a missing `kid` by accepting `alg=none`, skipping signatures, or downloading arbitrary keys.**

With multiple issuers, maintain **one trust configuration per issuer**. Matching JWKS or `kid` values across two distinct issuers do not make them the same trust source.

## 7. Define algorithm allowlists per issuer, audience, and token type

A system may accept multiple JWTs, yet must not apply a single "every algorithm the library supports" list to every request.

| Context | Illustrative policy | Why isolate? |
| --- | --- | --- |
| Access token for Payments API from internal AS | `iss=https://auth.example.com`, `aud=payments-api`, JWS **RS256** | API trusts only that issuer and registered RSA signing keys |
| OIDC ID token for web RP | `aud=web-client`, JWS **RS256** per client registration | RP verifies login; API **does not accept ID tokens** |
| Access token from approved partner IdP | `iss=https://partner.example`, `aud=partner-api`, JWS **ES256** | Partner's key type/algorithm does not widen permissions for internal AS |
| Opaque access token | No JWS `alg` for client/API to read | Verified via introspection, TLS, and trusted metadata |
| JWE for confidential data | `alg`/`enc` in dedicated JWE allowlist | Encryption is distinct from signature verification |

**Never guess an issuer from an unverified JWT's `iss` and open connections to arbitrary issuers.** For multi-issuer setups, read issuer only **to select from a fixed registry of trusted issuers**; then verify signature and match `iss` exactly. Never add issuers dynamically from caller input.

### 7.1. Token type confusion

An ID token may be signed by the same issuer using the same algorithm as an access token. If an API checks only "valid signature and `alg=RS256`" before accepting, an attacker can feed an **ID token** into an endpoint expecting an access token.

The API must:

- Match **`aud`** to the resource server, not an OIDC `client_id`.
- Verify **token type/profile**, such as `typ=at+jwt` in the JWT access-token profile when required.
- Match issuer, expiry, scope, and valid claims; never map email/roles from an ID token into API access permissions.

Likewise, an RS256-signed **client assertion JWT** for client authentication is not an API access token, even with a valid signature. **A valid algorithm is only one of several necessary conditions.**

## 8. Safe verification workflow for JWS

General workflow for an API receiving bearer JWT access tokens:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant API as Resource Server
    participant CFG as Trusted Issuer Config / JWKS
    participant DB as Authorization Policy / DB
    C->>API: GET /payments + Bearer JWT
    API->>API: Parse JOSE header, do not trust payload yet
    API->>CFG: Load configured issuer/audience/profile policy
    CFG-->>API: Allowed alg=RS256, trusted JWKS
    API->>API: Reject alg outside allowlist
    API->>API: Select compatible RSA signing key (kid)
    API->>API: Verify JWS signature
    API->>API: Validate iss, aud, typ, exp, nbf, claims
    API->>DB: Check scope, tenant, ownership, resource policy
    DB-->>API: Allow / deny
    API-->>C: Data or 401/403 per policy
~~~

Exact execution order may vary slightly by library, provided two invariants hold:

1. **Never derive a trusted principal/authority from a token before full crypto and claims verification.**
2. **Never use caller-supplied headers to expand configured algorithm/key policies.**

### 8.1. Checks that must work together

| Check group | Question | Error example |
| --- | --- | --- |
| **Algorithm policy** | Is `alg` in the allowed set? | HS256 in a system accepting only RS256 |
| **Key compatibility** | Do `kty`, key usage, and key material match the algorithm? | Using an RSA public key as an HMAC secret |
| **Signature/MAC** | Was the token genuinely created with the trusted key? | Tampered payload decoded regardless |
| **Issuer** | Does `iss` match the configured AS/OP? | Staging token replayed in production |
| **Audience** | Does `aud` include this specific API? | Profile API token sent to Payments API |
| **Type/profile** | Is this a JWT access token or an ID token/client assertion? | ID token used to call resource API |
| **Time** | Are `nbf`, `exp`, `iat` valid per profile? | Expired or not-yet-valid token |
| **Scope/authorization** | Permitted to act on this resource? | Has `payments.read` but modifies payment |
| **Revocation** | Is token/grant still valid by design? | Unexpired JWT after permissions were revoked |

Do not turn "algorithm allowlisting" into writing cryptographic algorithms by hand. Use a mature JOSE/JWT library with **explicit allowlist** configuration, issuer/JWKS controls, and API-specific validators.

## 9. Java/Spring Security: pinning RS256 for a JWT resource server

Suppose the Payments API:

- Accepts only JWT access tokens from `https://auth.example.com`.
- Accepts only **RS256** at the JWS layer.
- Requires `aud` to include `https://api.example.com/payments`.
- After token authentication, endpoints check `SCOPE_payments.read` or `SCOPE_payments.write`.

Java example using Spring Security Resource Server:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class PaymentsJwtDecoderConfig {
    private static final String ISSUER = "https://auth.example.com";
    private static final String JWKS_URI =
        "https://auth.example.com/.well-known/jwks.json";
    private static final String AUDIENCE =
        "https://api.example.com/payments";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(JWKS_URI)
            // Pin allowed algorithm directly on the verifier.
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            if (jwt.getAudience() != null &&
                    jwt.getAudience().contains(AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token",
                    "Unexpected audience", null)
            );
        };

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(ISSUER),
            audienceValidator
        ));
        return decoder;
    }
}
~~~

**Key point:** `.jwsAlgorithm(SignatureAlgorithm.RS256)` configures the verifier to allow RS256 in the example. **Never** read `alg` from the JWT and pass it directly into the decoder builder. The JWKS URI also comes from trusted configuration, **never** from `jku` in the token.

Requirements not fully shown in the snippet:

- Must verify **token type/profile**, such as RFC 9068 JWT access tokens with `typ=at+jwt` or `application/at+jwt`, per library/version behavior.
- Must manage key rotation, expiry/revocation, mandatory claims, scope, and tenant context if used by the API.
- Must explicitly verify **library default allowed algorithms** to avoid opening an unintended verification path; for example, explicitly configure RS256 instead of trusting "whatever `alg` appears in JWKS."
- If accepting multiple issuers, configure **separate decoders/validators per registered issuer** and select appropriately via a trust registry.

**This snippet defines an explicit `JwtDecoder` bean.** If the project also configures `issuer-uri` properties, understand that a custom bean can override Spring Boot's auto-configured decoder; always test all active validators.

### 9.1. SecurityFilterChain and API permissions

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class PaymentsApiSecurity {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/payments/**")
                    .hasAuthority("SCOPE_payments.read")
                .requestMatchers(HttpMethod.POST, "/api/payments/**")
                    .hasAuthority("SCOPE_payments.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt -> {}))
            .build();
    }
}
~~~

Spring Security can map trusted JWT scopes to `SCOPE_` authorities. **Do not use `hasRole("payments.read")` in place of `hasAuthority("SCOPE_payments.read")`**: `hasRole` normally looks for the `ROLE_` prefix, not `SCOPE_`. For POST endpoints, CSRF configuration depends on architecture: pure Bearer APIs without cookies differ from session/cookie web apps. **Do not disable CSRF out of habit**; evaluate credential sources and request paths.

Even when `SCOPE_payments.write` is present, the service must check **payment ownership, tenant, transaction state, and business policy**. A valid algorithm does not make every record editable.

## 10. How to verify if the system uses HS256?

HMAC is not inherently bad. However, if HS256 is used, the secret must have adequate entropy, secure storage, clear sharing scope, and **never be mixed with RSA public keys**. Example for an internal system with one issuer and a verifier configured with a secret from a vault:

~~~java
import javax.crypto.SecretKey;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

public JwtDecoder hs256Decoder(SecretKey trustedSecretKey) {
    return NimbusJwtDecoder.withSecretKey(trustedSecretKey)
        .macAlgorithm(MacAlgorithm.HS256)
        .build();
}
~~~

Notes:

- `trustedSecretKey` must come from a **secret manager or secure configuration**, never from the JWT, query parameter, or user input.
- Must add validators for issuer, audience, time, and profile token type just like asymmetric JWTs; the snippet only illustrates pinning the HMAC algorithm.
- Never embed shared secrets into SPAs, mobile apps, or user-distributed applications.
- If multiple APIs share the same HS256 secret, compromising one API can enable **forging tokens** for another. Consider asymmetric signatures to limit signing capability.

**Never let the same decoder try HS256 and automatically fall back to RS256** based on what algorithm the token advertises. When a real algorithm transition is necessary, use an explicit migration policy, clear key binding, and negative tests for every state.

## 11. Allowed algorithms across multiple issuers and migrations

### 11.1. One issuer, multiple algorithms: when is it acceptable?

Occasionally an AS must migrate from RS256 to ES256 or PS256. To avoid downtime, a resource server can temporarily accept an **approved set of algorithms**, provided each algorithm is bound to matching key types/keys and a bounded migration window.

A sound plan:

1. **Register new policy:** issuer, profile, audiences, key sets, old/new algorithms, support window.
2. **Deploy verifier with updated allowlist** through controlled config; never adjust dynamically from incoming JWTs.
3. **Issue new tokens with new key/algorithm**, continuing to verify old tokens during the published TTL window.
4. **Monitor active algorithms and `kid` values** without logging tokens.
5. **Tighten the allowlist** once old tokens have expired and clients/AS have completed migration.

Accepting two algorithms is not inherently a vulnerability if **algorithm–key binding** is enforced properly, though it expands configuration surface and test scope. Never leave migration windows open indefinitely.

### 11.2. Multi-tenant, issuer federation

A SaaS platform might trust issuer Acme using RS256 and issuer Globex using ES256. The registry must explicitly specify:

| Trusted issuer | JWS algorithm | JWKS/key source | API audience |
| --- | --- | --- | --- |
| `https://login.acme.example` | `RS256` | Configured JWKS for Acme | `invoice-api` |
| `https://login.globex.example` | `ES256` | Configured JWKS for Globex | `invoice-api` |

The API must not "try every issuer until one verifies" while forgetting to check `iss` and tenant mapping. Ensure external identities map to the right internal tenant and real permissions; matching `kid` values across two issuers **never** create a shared trust domain.

### 11.3. API gateway and microservices validating algorithms

A gateway can verify tokens and pass identity down to services. However:

- If a service accepts Bearer tokens directly, it must validate tokens per policy or share a strong trust boundary with the gateway.
- If the gateway passes user/role via headers like `X-User-Id`, services must ensure external clients cannot spoof those headers; enforce network isolation, strip client-sent headers, use trusted channels/mTLS, and enforce access control.
- If services verify tokens independently, issuer/algorithm/audience policies must be synchronized via secure config distribution.
- Never use "the gateway already checked `alg`" as an excuse to drop object-level authorization inside services.

**A valid signature at the gateway does not grant access to every downstream resource.**

## 12. Algorithms, token size, and lifecycle

Algorithm selection affects signature size, CPU cost, and key governance:

| JWS algorithm | Typical binary signature length | Practical impact |
| --- | ---: | --- |
| HS256 | 32 bytes | Compact JWT, but symmetric secret must be securely shared |
| ES256 | 64 bytes per JOSE signature format | Shorter JWT than 2048-bit RSA; requires sound EC implementation |
| RS256 with 2048-bit RSA | 256 bytes | Public/private keys separated; longer signatures |
| PS256 with 2048-bit RSA | 256 bytes | RSA-PSS; distinct from RS256 even with the same key size |
| EdDSA Ed25519 | 64 bytes | Requires compatible key types and algorithm support |

**Never trade away secure algorithms to save a few hundred bytes.** If JWTs grow too large, trim unneeded `groups`/`roles`/profile claims, tighten scope/audience, or consider opaque tokens + introspection/BFF. HTTP header limits enforced by CDNs/gateways can still reject valid oversized tokens.

### 12.1. Revoking signing keys and tokens

If a private signing key is compromised:

- Disable/rotate the key at the issuer and JWKS per incident response procedures.
- Ensure resource servers update trust stores/caches promptly; have a strategy to reject tokens signed by revoked keys.
- Consider revoking or invalidating previously issued tokens/grants if forgery risk exists; assess impact across audiences/scopes.
- Monitor anomalies by `kid`, issuer, and signing method **without** logging full JWTs.

**Removing a key from JWKS does not always make every verifier stop trusting it immediately** because caches may exist. Rotation/revocation procedures must meet the system's timing requirements.

### 12.2. Algorithm allowlists do not stop stolen tokens

A valid RS256 token can be stolen and replayed as a Bearer token while unexpired; its signature remains valid. Algorithm allowlists prevent **forged tokens created via unauthorized methods**, but do not directly stop **replay of genuinely issued credentials**.

Additional controls needed:

- HTTPS, keeping tokens out of URLs/logs/analytics, and storing tokens safely.
- Short token lifetimes, minimal scope/audience, and timely revocation.
- XSS/CSRF defenses appropriate for browsers, cookies, and BFF models.
- Consider **sender-constrained tokens** via DPoP or mTLS when appropriate.
- Monitor anomalous behavior and reissue credentials upon compromise.

## 13. Distinguishing algorithm errors from other token errors

| Situation | Outcome | Typical HTTP response |
| --- | --- | --- |
| `alg=none`, API accepts RS256 only | Not in allowlist, reject | `401 Unauthorized`, `invalid_token` if using Bearer challenge |
| `alg=HS256`, RS256 policy | Wrong algorithm | `401` |
| `alg=RS256`, invalid signature | Crypto verification fails | `401` |
| `alg=RS256`, `kid` not in trusted JWKS | No matching key | `401` |
| Valid signature but wrong `iss` | Wrong issuer | `401` |
| Valid signature but `aud` is another API | Wrong audience | `401` |
| Valid signature but past `exp` | Expired token | `401` |
| Valid signature but missing scope | Missing granted permission | Typically `403 Forbidden` / `insufficient_scope` |
| Valid signature and scope, but record belongs to another user/tenant | Missing object-level authorization | `403` or `404` per policy |
| Opaque token passed to JWT decoder | Wrong handler/format | Reject; do not attempt decoding |

Example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

**Never return sensitive details** like internal key IDs, raw tokens, JWKS cache state, or overly detailed verification rules to untrusted callers. In server logs, record standardized error codes such as `alg_not_allowed`, `unknown_kid`, `invalid_signature`, or `wrong_audience` for diagnostics, without logging complete JWTs.

## 14. Required test suite

Suppose the API allows only RS256 from issuer A for the Payments API audience. Tests can be structured as:

| Test case | Expected |
| --- | --- |
| RS256 JWT signed by issuer A with trusted key and valid claims | Verified successfully, proceed to policy |
| JWT with `alg=none` and forged payload `sub=admin` | Reject |
| JWT with `alg=HS256` using RSA public key bytes as secret | Reject via allowlist/key binding |
| JWT with `alg=ES256` under RS256 policy | Reject |
| JWT with `alg=PS256` even with the same RSA issuer key | Reject if PS256 is not configured |
| RS256 JWT with tampered payload not validly re-signed | Reject signature |
| RS256 JWT signed with attacker's private key | Reject because key does not belong to issuer |
| JWT with `jku` pointing to attacker domain | Do not fetch key from arbitrary URL; reject |
| JWT with `kid` containing path traversal, URL, or unusual characters | No file reads/SSRF; never establish key trust from input |
| JWT with unknown `kid` after rotation | Safe rejection, bounded JWKS refresh |
| JWT from issuer B also signed with RS256 | Reject if issuer B is not trusted for this API |
| OIDC ID token from same issuer and alg, wrong audience/type | Reject at resource API |
| Expired JWT access token or before `nbf` | Reject |
| JWT with `crit` requiring unsupported extension | Reject |
| Malformed token, extra/missing dots, invalid JSON header | Reject safely without crashing |
| Opaque access token with introspection `active=false` | Reject; never guess `alg` |
| Valid signature and claims, missing scope | Deny authorization |
| Sufficient scope, lacking permission on another tenant's resource | Return no data |

### 14.1. Integration tests matter more than mocking authorities alone

A Spring Security test using `jwt()` or mocking `Authentication` can **bypass the real decoder and signature check**, verifying only `hasAuthority`. That **does not prove the algorithm allowlist works**.

Test at two layers:

1. **Decoder integration tests:** generate test tokens with dedicated test keys varying `alg`, `kid`, issuer/audience/time; verify the production-configured decoder rejects everything out of policy.
2. **API authorization tests:** using verified tokens, test scope, tenant, ownership, object state, and endpoint permissions.

Pseudocode test suite example:

~~~java
// Pseudocode: uses test keys and production-configured JwtDecoder.
assertDoesNotThrow(() -> decoder.decode(validRs256AccessToken));

assertThrows(
    JwtException.class,
    () -> decoder.decode(unsignedAlgNoneToken)
);
assertThrows(
    JwtException.class,
    () -> decoder.decode(hs256TokenSignedWithAttackerMaterial)
);
assertThrows(
    JwtException.class,
    () -> decoder.decode(rs256TokenWithUntrustedKey)
);
assertThrows(
    JwtException.class,
    () -> decoder.decode(rs256TokenForOtherAudience)
);
~~~

`JwtException`, `decoder`, and the test tokens here are illustrative; actual tests require proper imports/libraries, fixtures, and JOSE key configuration. **Never place test private keys in production environments.**

### 14.2. Monitoring algorithm mismatches

Suggested metrics/logs:

- Rejection counts by category: disallowed algorithm, bad signature, key not found, invalid issuer/audience.
- Occurrence ratios of old/new `kid` during rotation, without logging raw credentials.
- Unusual spikes in `alg=none` or malformed tokens, which can signal vulnerability scanning.
- JWKS refresh latency/failures, failed JWKS request counts, and rate/DoS risk.

Limit JWT/header sizes, harden JSON parsers, and constrain caching to prevent resource-exhaustion attacks. Never refresh JWKS endlessly on random attacker-supplied `kid` values.

## 15. Common misconceptions

| Misconception | Why is it wrong? | Correct understanding |
| --- | --- | --- |
| "The JWT header says RS256, so that proves RSA." | Header is sent by caller | Trust only after verifying with key and allowlist |
| "Every algorithm supported by the library is allowed." | Library capability is not issuer/API policy | Pin algorithms per trust contract |
| "`alg=none` is valid JWT, so the API must accept it." | Unsecured JWT proves no signing origin | Reject in bearer authentication |
| "Enabling both RS256 and HS256 improves compatibility." | Can enable algorithm confusion if key handling is wrong | Permit only genuinely registered algorithms bound to keys |
| "Matching `kid` means the same trusted key." | `kid` is only a key-set lookup ID | Bind keys to issuer, JWKS, and algorithm |
| "`jku` in the header is where keys must be fetched." | Attacker controls the URL/SSRF | JWKS URI must come from trusted configuration |
| "Once signature is verified, `aud` isn't needed." | Token might be meant for another API | Verify audience and token type |
| "ID tokens and access tokens both use RS256, so they're interchangeable." | Purposes and audiences differ | OIDC clients verify ID tokens; APIs accept access tokens |
| "Switching from RS256 to ES256 just means letting clients choose." | Trust policy and key types must change together | Execute a controlled migration |
| "Algorithm allowlists prevent bearer token replay." | Stolen genuine tokens still have valid signatures | Combine TTL, storage protection, sender constraints, and revocation |
| "Opaque tokens have no `alg`, so they need no validation." | Opaque tokens remain credentials subject to forgery/replay | Introspection/lookup, audience, scope, and policies |

## 16. Production deployment checklist

1. **Define the trust contract:** which issuers, token types, audiences, and algorithms are permitted.
2. **Use a minimal allowlist:** disallow `none`; never enable extra algorithms just to "make it work."
3. **Bind algorithm–key:** use sufficiently high-entropy secrets for HMAC, and matching key types, usages, and profiles for RSA/EC/OKP.
4. **Pin JWKS sources:** fetch from trusted issuers, secure TLS/cache/rotation; never trust `jku`, `x5u`, or `kid` as intrinsic trust sources.
5. **Verify signature/MAC:** never fall back to unsigned JWT parsing or construct principals from unverified payloads.
6. **Prevent token substitution:** issuer, audience, `typ`/profile, and ID/access/client-assertion purposes must match.
7. **Verify timestamps:** `exp`, `nbf`, `iat` per profile and bounded clock skew.
8. **Enforce authorization:** scope, tenant, principal type, membership, and ownership; a valid algorithm never grants permissions by itself.
9. **Manage credentials:** key rotation, revocation on key compromise, refresh/access token protection, short lifetimes, and safe logging.
10. **Negative testing:** `none`, HS/RS confusion, disallowed algorithms, attacker keys, unknown `kid`, out-of-trust `jku`, wrong `aud`/`iss`.
11. **Monitoring:** rejection reasons, JWKS cache/refresh health, malformed token volume, unexpected algorithm shifts.
12. **Verify live config:** confirm which decoder is injected, which validators are active, and that gateway and services share trust policies.

## 17. References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): protected headers, `alg`, `kid`, `crit`, and JWS signature verification.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): defines HS256, RS256, PS256, ES256, JOSE algorithms, and key requirements.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWKS, `kty`, `use`, `key_ops`, `kid`, and key parameters.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): token claims, JWT processing, and unsecured JWTs.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): validating algorithms, preventing cross-JWT confusion, requiring key binding to algorithms and issuers.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile, `typ`, issuer, audience, and validation.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): `alg`/`enc` for encryption and nested JWTs.
- [RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037): EdDSA/OKP JOSE in supporting systems.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque tokens via the AS.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): limiting privileges, protecting bearer/refresh tokens, and mitigating OAuth risks.
- [Spring Security — Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): configuring decoders, trusted algorithms, validators, and `JwtAuthenticationToken`.

**Remember:** `alg` in a JOSE header is **data to be validated**, not an instruction allowing the API to switch cryptographic policies. **Accept only algorithms configured for the right issuer/token profile, use only matching keys from trusted sources, and verify signatures and claims before granting access.** Blocking `alg=none`, algorithm confusion, and key injection is the foundation; you still need audience, scope, tenant, lifetime, revocation, and replay defenses across the full token lifecycle.

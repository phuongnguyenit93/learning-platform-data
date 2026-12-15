# Relying on vetted cryptographic libraries

A backend team writes a custom `verifyJwt(String token)` function: split the string on dots, Base64URL-decode the payload, read `sub` and `role`, and return "login successful". It works cleanly across thousands of test JWTs. Yet **there is no signature check**, no restriction on `alg`, and no issuer, audience, or token-type checks. An attacker crafts a payload `{"sub":"admin","role":"admin"}` and accesses the API without knowing the signing key.

After the incident, the team adopts a popular JWT library. That step is **necessary yet insufficient**: if application code still calls "decode" rather than "verify", trusts a key declared inside the JWT header, or ignores `aud`, a sound library still ends up misintegrated. **Relying on vetted cryptographic libraries** means picking trustworthy cryptographic components, honoring their API and security contracts, and keeping them patched and tested throughout the system lifecycle—not installing a famous package and assuming automatic safety.

This lesson belongs to the **Cryptography** chapter in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The module covers trust models and lifecycles of JWTs, opaque access tokens, refresh tokens, and OAuth 2.0/OIDC; issuance and verification of claims, scopes, and audiences; storage, revocation, and protection against token theft/replay. Here the focus is **selecting, integrating, governing, and testing cryptographic libraries and providers** in token security instead of inventing custom algorithms. No additional scope notes apply.

**Learning objectives**

- Distinguish **peer-reviewed algorithms**, **maintained implementations**, **evaluated/certified modules**, and **correct application integration**.
- Select Java crypto/JOSE/OAuth APIs based on threat models, maintenance, vulnerability records, configurability, and interoperability.
- Understand **JCA/JCE, security providers, JOSE/JWS/JWE, JWT verifiers, OAuth resource servers, introspection**, and each layer's responsibilities.
- Configure **algorithm/key allowlists, issuers, audiences, token types, lifetimes, scopes, and trust anchors**; never trust key or algorithm parameters from unverified tokens.
- Use `SecureRandom`, AEAD, MAC/KDF, signatures, and key-handling libraries for their intended roles; avoid nonce reuse, parser confusion, and secret leaks.
- Apply dependency pinning/locking, SBOMs, vulnerability monitoring, provenance checks, and dependency upgrades backed by negative tests.
- Design key rotation, provider migration, failure handling, and incident response without weakening security checks.
- Recognize anti-patterns via case studies, a test matrix, and a production checklist.

## 1. "Vetted" must be understood accurately

In practice, no single label "vetted crypto library" guarantees security for every application. Evidence comes in distinct tiers:

| Tier | Available evidence | What must **not** be inferred |
| --- | --- | --- |
| Standardized algorithm / protocol | AES-GCM, HMAC, HKDF, RSA-PSS, ECDSA, JWT/JWS, OAuth RFCs | That every code implementation is bug-free |
| Widely used, maintained, reviewed implementation | Security policy, test suites, code reviews, advisory history, release discipline | Absence of bugs or supply-chain compromise |
| Certified cryptographic module | E.g., **FIPS 140-3 validation** for a specific module, build, and mode | That the entire application or every library feature is "FIPS validated" |
| Guardrailed APIs | Key-size checks, nonce/tag length enforcement, rejecting bad signatures | That the caller validated issuer, audience, scope, and authorization |
| Product-tested integration | Negative tests, threat modeling, dependency inventories, key ops | Elimination of token theft, policy drift, or revocation risks |

**A popular package is not automatically a FIPS-validated module, nor does a validated module prove an application's JWT authorization logic is right.**

### 1.1. Distinguishing "well-vetted" from "formally validated"

**Well-vetted** is a pragmatic engineering assessment: standard algorithms, reputable source/implementation, transparent maintainers and release governance, thorough tests, and active advisory handling. **Formally validated** must specify the exact *certification program, certificate, module boundary, version/build, operational environment, and approved mode*. When legal or procurement rules mandate certification, compliance teams verify exact certificates rather than trusting dependency marketing.

### 1.2. Even a vetted library depends on configuration

For example, a single JOSE library often supports both:

- Approved strong algorithms and legacy compatibility algorithms.
- Unverified decoding intended for display or debugging.
- JWTs signed with asymmetric keys as well as symmetric MACs.
- JWE encryption across diverse key-management modes.

If a caller invokes the wrong API, **a compliant library executes the unsafe operation faithfully**. Security reviews must inspect the *caller contract*, not merely dependency names.

## 2. Trust model for token-security applications

A backend typically trusts an **authorization server (AS)** to issue access tokens and operates a **resource server (RS)** to protect APIs. An OIDC Relying Party (RP) consumes ID tokens to confirm authentication events.

```mermaid
flowchart LR
    OP[OP / Authorization server] -->|Signed JWT AT| API[Orders resource server]
    OP -->|ID token for client| RP[OIDC Relying Party]
    OP -->|Opaque AT record / introspection| INT[Introspection endpoint]
    CLIENT[OAuth client] -->|Bearer access token| API
    API -->|Trusted JOSE/JWT library| VERIFY[Signature + claims validation]
    API -->|Opaque token| INT
    VERIFY --> POLICY[Audience / scope / owner / tenant policy]
    INT --> POLICY
    POLICY --> DATA[(Orders data)]
```

**Critical boundaries:**

1. Any token arriving in an HTTP request is **untrusted input** until verified.
2. JWT headers and payloads **can be parsed prior to verification yet must never be trusted**.
3. A valid signature only proves integrity and key origin within a trust profile; **it never proves the token was intended for this API**.
4. An AS/OP may sign multiple token types with the same key; APIs must **distinguish access tokens from ID tokens, password-reset tokens, and other JWT assertions**.
5. Verified scopes/claims do not replace **tenant, owner, and object-level authorization**.
6. Libraries cannot automatically know a user was disabled, a refresh family was revoked, or an offline JWT was denylisted; explicit state, expiry, and revocation policies remain required.

### 2.1. Two models for validating access tokens

| Token type | Core verifier | RS responsibilities |
| --- | --- | --- |
| **Signed JWT access token** | JOSE/JWT verifier + trusted signing keys | Signature, `typ`/profile, `iss`, `aud`, `exp`, `nbf`, scope, policy |
| **Opaque access token** | Authenticated RFC 7662 introspection client | `active`, intended resource, scope, expiry, cache freshness, user/tenant policy |

**Never feed an opaque token into a JWT decoder**, and never treat `active=true` as blanket authorization across every API.

## 3. Which layers should rely on libraries?

| Layer | Examples | Recommended approach |
| --- | --- | --- |
| **Cryptographic primitives** | CSPRNG, AES-GCM, HMAC, RSA/ECDSA/EdDSA, digests | Use JCA/JCE/vetted security providers; never hand-roll primitives |
| **Encoding / key parsing** | Base64URL, PEM/DER, ASN.1, JWK/JWKS | Use standard APIs with strict input size and syntax limits |
| **JOSE** | JWS signing/verification, JWE encryption/decryption, JWK lookup | Use a maintained JOSE library with strict validation |
| **JWT token validation** | `iss`, `aud`, `typ`, `exp`, profile, claims | Use trusted validators configured with explicit **app policy** |
| **OAuth/OIDC protocol** | Authorization Code + PKCE, token endpoint, discovery, state/nonce | Use established OAuth client and resource-server frameworks |
| **Transport / identity** | HTTPS, mTLS, certificates, PKIX chains | Use proven TLS/PKI stacks with proper trust anchors |
| **Keys / secrets** | KMS/HSM, rotation, ACLs, auditing | Use scoped key management; never hard-code secrets |
| **Business authorization** | Scope-to-endpoint mapping, owner, tenant, privileges | Application code/policy engine—**not a crypto primitive** |

No single "crypto library" covers everything from SHA-256 up to full OAuth/OIDC flows. Pick the **right abstraction tier**. When a sound OAuth resource-server framework already exists, **avoid hand-parsing `Authorization` headers and wiring `Signature.verify()` manually** without compelling justification.

### 3.1. A token parser is not a token verifier

A **parser** reads JSON/JWT structure. A **verifier** checks the cryptographic signature/MAC or active token state alongside validation rules. A decoder meant for displaying claims **cannot authenticate users**.

```text
parseBase64Url(jwt.payload)                 # Decodes wire representation only
jsonParse(payload)                         # Produces an untrusted object only

verifySignature(issuerKey, allowedAlg, jwt) # Verifies signature under profile
validateClaims(iss, aud, exp, nbf, typ, ...)# Confirms intended purpose/constraints
authorize(scope, tenant, owner, resource)  # Enforces business decision
```

**Never confuse methods named "decode" or "parse" with verifying a token**: exact API semantics vary across libraries and versions, so consult the matching official documentation.

## 4. The Java ecosystem: JCA, JCE, providers, and frameworks

**Java Cryptography Architecture (JCA)** supplies interfaces such as `SecureRandom`, `MessageDigest`, `Signature`, `Mac`, `KeyPairGenerator`, and key APIs. **Java Cryptography Extension (JCE)** adds encryption and key-agreement APIs such as `Cipher` and `KeyGenerator`. Underlying algorithms are implemented by **security providers** governed by runtime configuration.

Example:

```java
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.Mac;
import java.security.Signature;

// Primitive/provider-tier APIs only.
// They do NOT build an OAuth resource server on their own.
SecureRandom rng = new SecureRandom();
Cipher aead = Cipher.getInstance("AES/GCM/NoPadding");
Mac hmac = Mac.getInstance("HmacSHA256");
Signature verifier = Signature.getInstance("SHA256withRSA");
```

**These objects only show API selection**—no keys or nonces are initialized and nothing is verified yet. `SHA256withRSA` maps to RSA PKCS#1 v1.5 in many providers, whereas RSA-PSS uses a separate algorithm/parameter contract. Never arbitrarily switch signature algorithms on issued tokens; **accepted algorithms must match the AS profile and security policy**.

### 4.1. What do providers handle?

Providers implement primitives, handle keys, and can integrate HSM or FIPS modules. Security reviews must confirm:

- Supported JDK/runtime versions and patching cadence.
- The active provider at runtime along with supported algorithms and parameters.
- Provider priority ordering, operational modes, key storage, and fallback behavior.
- Open security advisories, interoperability bugs, and performance constraints.
- When compliance mandates it, the **exact validated module/configuration**, not merely a class name.

Never call `Security.insertProviderAt` or swap providers ad hoc to "clear errors" without understanding the trust model; provider precedence and fallbacks impact security guarantees.

### 4.2. JOSE/JWT libraries in Java

Common ecosystem options include **Nimbus JOSE + JWT**, **jose4j**, **JJWT**, and **Spring Security OAuth2 Resource Server/Client**. These are **ecosystem examples**, not a ranking, version endorsement, or claim that any package/version is free of CVEs.

Library selection must evaluate:

- **Use-case fit**: JOSE/JWS/JWE, token verification, OAuth resource server, or OIDC login?
- Explicit algorithm, key, issuer, and audience checks plus typed error handling.
- Transparent security advisories, release history, and maintenance commitments.
- Support for key rotation, JWKS caching, and trusted issuer discovery per profile.
- Parser bounds, untrusted-header defenses, invalid-claim handling, and negative test support.
- Clean framework integration without introducing a weaker secondary JWT verifier alongside it.

**Never copy an API snippet from an older major version and assume identical security defaults.** Always consult documentation for the exact version deployed.

## 5. Verifiable criteria for choosing dependencies

Threat-model evaluation template:

| Criterion | Verification question | Evidence to keep |
| --- | --- | --- |
| **Use-case fit** | Do you need JWS verify, JWE decrypt, OAuth client, or RS introspection? | Requirements/threat model, supported profiles |
| **Standards alignment** | Which RFCs/profiles are implemented? How are `alg`, `typ`, `crit`, `aud` handled? | Docs and conformance test results |
| **Maintenance** | Active maintainers, release cadence, supported branches, security policy? | Project metadata and release notes |
| **Known vulnerabilities** | Any unpatched advisories in direct or transitive dependencies? | SCA scans and advisory triage records |
| **Config safety** | Permissive defaults or legacy algorithms enabled out of the box? | Effective configuration review |
| **Key management** | How are HSM/KMS, JWKS, rotation, and private keys handled? | Architecture and test plans |
| **Operational behavior** | Timeouts, parser limits, provider outage behavior, and logging? | Fault-injection test results |
| **Supply chain** | Provenance, signatures/checksums, trusted repos, lockfiles? | Build manifests, SBOMs, verification logs |
| **Licensing / compliance** | Compatible license? FIPS/module certifications needed? | Legal and compliance review |
| **Upgradeability** | Clear migration paths, deprecation rules, test coverage? | Dependency-upgrade runbook |

**Never declare a library "vetted" based solely on GitHub stars or download counts.** Popularity signals adoption, never security history, active maintenance, or safe application wiring.

### 5.1. Record the architecture decision

A helpful Architecture Decision Record (ADR) might state:

```text
Decision: Use maintained JOSE/JWT verifier through OAuth RS framework
Scope: Orders API access tokens issued by trusted AS
Trust: fixed issuer and trusted JWKS endpoint
Accepted profile: signed JWT access token, expected resource audience
Algorithms: explicit allowlist agreed with AS
Claims: iss, aud, exp, nbf, scope, typ as profile requires
Rejected: ID tokens, refresh tokens, other-API tokens, alg=none
Operations: JWKS rotation, SCA, negative security tests, incident runbook
Owner: security + platform + Orders API maintainers
```

**This is an illustrative record template**, not a specific library config; real values come from your production architecture.

## 6. Never hand-write crypto primitives or opaque "smart wrappers"

Components you should never re-implement simply to avoid a dependency:

- AES, AES-GCM, ChaCha20-Poly1305, or RSA/ECDSA/EdDSA implementations.
- HMAC, HKDF, password hashing/KDFs, or CSPRNG/DRBG engines.
- ASN.1/DER decoders, certificate validation, or PKIX chain verification.
- JWS/JWE serialization, canonical Base64URL rules, or JOSE signing-input assembly.
- Custom TLS handshakes, mTLS trust validation, or ad-hoc certificate pinning.

Even a **crypto wrapper** becomes dangerous when it:

1. Reads the algorithm from an untrusted JWT header to configure the verifier.
2. Silently falls back from strict verification to decode-only parsing.
3. Catches exceptions and returns `true` or defaults to an admin principal.
4. Accepts any issuer or audience by default for "compatibility".
5. "Auto-fixes" key sizes by zero-padding, truncating IVs, or changing cipher modes.
6. Dumps raw tokens, keys, or plaintext into exceptions or logs.

### 6.1. What belongs in a thin adapter layer?

A small adapter adds real value when it:

- Pins **trusted issuers, allowed algorithms, expected audiences, and token profiles**.
- Maps low-level exceptions to stable error categories (`invalid_token`, dependency unavailable, etc.).
- Emits **secret-free telemetry**.
- Bridges framework authentication to resource and tenant authorization policies.
- Exposes clean test seams for key rotation and AS outage simulation.

An adapter **must never re-implement cryptographic primitives** or offer a weaker verification path than the underlying library.

## 7. JWTs: separate signing from verification cleanly

A JWT is typically a three-part JWS (`header.payload.signature`). A JSON payload holding `sub`, `scope`, and `exp` **proves nothing on its own**. An RS must:

1. Enforce the **expected token type/profile** for the API.
2. Pin **trusted issuers and key sets**.
3. Allow only configured algorithms compatible with the expected key types.
4. Verify the signature/MAC per JOSE specifications.
5. Validate audience, `exp`/`nbf`, issuer, and mandatory claims.
6. Enforce scopes and object-level authorization.

```mermaid
flowchart TD
    IN[HTTP Bearer token] --> PARSE[Bounded JOSE parser]
    PARSE --> TYPE{Matches access-token profile?}
    TYPE -->|No| NO[Reject]
    TYPE -->|Yes| ISS{Issuer allowed?}
    ISS -->|No| NO
    ISS -->|Yes| KEY[Select key inside trusted key set]
    KEY --> SIG{Signature + allowed algorithm valid?}
    SIG -->|No| NO
    SIG -->|Yes| CLAIM[Validate aud, exp, nbf, claims]
    CLAIM -->|No| NO
    CLAIM -->|Yes| SCOPE[Scope + tenant + object policy]
    SCOPE -->|Unauthorized| NO
    SCOPE -->|Authorized| OK[Allow API operation]
```

**Never fall back to "if signature fails, decode claims anyway and proceed."**

### 7.1. `alg=none` and algorithm confusion

JOSE specs define `alg=none` for unsecured JWTs in limited contexts. **An OAuth resource server requiring signed access tokens must reject unsecured tokens.** Never let a JWT header decide whether signature verification runs.

Another critical failure mode is **algorithm confusion**: failing to bind key type, issuer, and algorithm lets an attacker coax a weakly configured verifier into treating a public key as a symmetric HMAC secret. Rely on strict libraries/frameworks with **explicit algorithm–key binding**, never auto-selecting algorithms from untrusted inputs.

### 7.2. `typ` and cross-JWT confusion

**RFC 9068** defines the JWT profile for OAuth access tokens using JOSE `typ` values like `at+jwt` (or `application/at+jwt`), helping RSs tell access tokens apart from ID tokens. Since not every deployment adopts RFC 9068, align with your AS **token contract**.

**A valid ID token signature meant for an OIDC client does not turn it into an Orders API access token**, even when both share the issuer and JWKS. RSs must verify resource `aud` and access-token profile/type rather than admitting ID tokens as Bearer API credentials.

### 7.3. `crit`, extensions, and parser behavior

JOSE supports **critical header parameters** in specific profiles. Verifiers must **understand and process required `crit` headers** or reject outright—never skip them silently. Similarly, just because a library supports JWE/JWS compression or multiple serializations does not mean your API should accept arbitrary formats.

### 7.4. Token size and nesting bounds

JWTs are untrusted HTTP inputs. Enforce max token lengths, HTTP header caps, JSON nesting depth and claim limits, JWKS key counts, and timeouts. Bounding avoids parser and memory DoS, **yet never silently truncate JWTs**, which invites validation ambiguity—reject oversized inputs cleanly.

## 8. JWKS and discovery: anchor trust to configured issuers

ASs typically publish a **JSON Web Key Set (JWKS)** for JWS verification. Libraries often handle fetching and caching automatically, provided the **JWKS source derives from a trusted issuer configuration**.

```text
Trusted AS config:
    issuer = https://login.example.com
    jwks_uri = https://login.example.com/.well-known/jwks.json
    audience = https://api.example.com/orders

Untrusted JWT header:
    kid = "key-2026"
    alg = "RS256"
    jku = "https://attacker.invalid/keyset.json"
```

**`kid` is solely a key-lookup hint inside an already trusted key set**, never authentication proof. Header `jku`/`x5u` fields in an unverified token are **untrusted data**; auto-fetching them invites SSRF and key injection.

### 8.1. Proper trust sequence

1. Configure RS with an explicit **issuer allowlist** and vetted metadata/JWKS endpoints.
2. Fetch/refresh JWKS over TLS with full hostname and discovery validation.
3. Use the JWT header only to **locate a candidate key in the trusted set**, checking key type, algorithm, and `use` per contract.
4. Verify the signature via the cryptographic library.
5. Validate `iss`, `aud`, token type, time claims, and policies.

In multi-issuer setups, pick the issuer/JWKS using a **registered tenant/route/trust policy**, never arbitrary URLs suggested by the token.

### 8.2. Key rotation and `kid` caching

An AS may publish a new public key ahead of activating signing and keep the old key until existing tokens expire per policy. RSs need bounded JWKS caching/refresh/retry logic and **must fail closed** when an unknown `kid` persists or fetches fail.

| Situation | Expected behavior |
| --- | --- |
| `kid` matches trusted key; signature valid | Proceed to claims validation |
| `kid` missing from trusted JWKS | Controlled JWKS refresh per rate/budget policy, then reject if still absent |
| Signature fails under trusted key | Reject; never follow untrusted `jku` |
| JWKS endpoint times out | Use still-valid cached trusted keys per policy, otherwise fail closed |
| AS rotates signing keys | Sync keys cleanly and monitor verification metrics |
| Key is compromised | Trigger incident response, update trust/denylist, audit issued ATs/RTs |

**Never disable signature verification to work around a JWKS outage.**

## 9. JWT access tokens, ID tokens, and opaque tokens cannot share validators blindly

| Credential | Intended recipient | Typical trust check | Common integration bug |
| --- | --- | --- | --- |
| **OIDC ID token** | OIDC Relying Party (`aud` = client ID) | OIDC `iss`/`aud`/`nonce`/signature/time validation | Presenting ID token as an API Bearer token |
| **JWT access token** | Designated resource server/API | JWS verification + access-token profile + policy | Decoding payload only; skipping audience/type |
| **Opaque access token** | Resource server/API | Trusted AS introspection/lookup, `active`, resource binding | Sending to JWT parser; failing open |
| **Refresh token** | Authorization server / token endpoint | AS-tracked grant, rotation, state | Sending to an RS as an access token |
| **Authorization code** | OAuth token endpoint | Single-use code + client/PKCE binding | Sending code directly to an RS |
| **DPoP proof JWT** | Resource server for one HTTP request | Proof signature, `htm`, `htu`, `ath`, `jti`, key binding | Treating DPoP proof as an access token |

A JWT library can technically parse any JWT, yet **parseability never implies substitutability**. For example, an `id_token` signed by the OP with `aud=orders-web-client` is not meant for `https://api.example.com/orders`—the RS must reject it.

### 9.1. Opaque tokens and introspection

For opaque access tokens, use RFC 7662:

```http
POST /oauth2/introspect HTTP/1.1
Host: login.example.com
Authorization: Basic <resource-server-authentication>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

```json
{
  "active": true,
  "iss": "https://login.example.com",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-web",
  "scope": "orders.read",
  "exp": 1795000600
}
```

`active` is the core boolean; other fields **are not guaranteed in every introspection response**. The RS needs a clear issuer/resource contract whenever metadata fields vary. During AS outages, **never equate HTTP 503 or timeouts with `active=true`**.

### 9.2. Introspection caches do not guarantee permanence against revocation

A cached `active=true` entry goes stale once a token is revoked. Cache TTLs in libraries or adapters must stay bounded by `exp`, AS cache directives, and the **revocation-latency budget**, keyed by issuer/RS/audience—never caching "allow every endpoint" instead of authorization. Cache hits must still enforce scopes, owner/tenant rules, and sender proofs if key-bound.

## 10. "Verify signature" does not finish authorization

Suppose Orders API receives a JWT access token:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "exp": 1795000600
}
```

Even after the library verifies signature and claims, `GET /orders/9001` must check:

- Does the user belong to the tenant owning order 9001?
- Are special record locks or sensitivity rules active on the order?
- Is the client authorized for this endpoint with exact scope `orders.read`?
- Has the token been revoked, or does it carry `cnf` sender bindings or logout constraints?

**Never mistake a crypto library for an authorization engine.** Validation proves the token conforms to its trust profile; business authorization governs whether the subject may act on that specific resource.

### 10.1. Never read privileges from unverified claims

```java
// WRONG: payload is unverified input.
String role = jsonParser.decode(jwtPayload).get("role");
if ("admin".equals(role)) {
    allowRefund();
}
```

**Sound architecture:** read claims solely from the **verified access-token context** produced by the framework/validator, then evaluate scopes, tenant, ownership, and policy. Never trust a custom `role` field in any signed JWT unless mapped under an authorized access-token issuer contract.

## 11. Java `SecureRandom`: use provided CSPRNGs instead of custom generators

When generating opaque access tokens, refresh tokens, PKCE `code_verifier`, OAuth `state`, or high-entropy recovery tokens, use a **cryptographic RNG** from a trusted Java provider. Never use `java.util.Random`, `ThreadLocalRandom`, `Math.random()`, system clocks, or process IDs for bearer secrets.

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class TokenSecrets {
    private static final SecureRandom RNG = new SecureRandom();

    /** 32 random bytes, Base64URL no padding (43 characters). */
    public static String newOpaqueSecret() {
        byte[] raw = new byte[32];
        RNG.nextBytes(raw);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(raw);
    }
}
```

**When provider and OS entropy behave properly**, 32 uniform random bytes yield an ideal \(2^{256}\) keyspace. Base64URL only changes **wire representation**, adding zero entropy. This helper alone omits token metadata, persistence, grant binding, expiry, scopes, and authorization.

### 11.1. Why never seed manually with timestamps?

```java
// WRONG: predictable seed, generator not suited for cryptographic secrets.
java.util.Random random = new java.util.Random(System.currentTimeMillis());

// UNACCEPTABLE for tokens:
String token = Long.toHexString(random.nextLong());
```

Nor is `SecureRandom.setSeed(...)` license to substitute timestamps for real entropy. Avoid custom deterministic seeds—especially with container/VM clones, test harnesses, and snapshot restores. Rely on the **OS-backed security provider** and audit platform behavior across VM snapshots and process clones.

### 11.2. Is `getInstanceStrong()` always best?

No. `SecureRandom.getInstanceStrong()` picks a JVM-configured algorithm that may block or add latency depending on platform sources. `new SecureRandom()` picks the platform default provider; evaluate actual runtime implementations. **Never invoke `getInstanceStrong()` per request "for extra security"**, and never downgrade to plain PRNGs on RNG errors.

### 11.3. Never write `nextByte() % N` for user codes

Taking modulo 256 over a smaller alphabet introduces **modulo bias**. For human-entered codes (OTP, device `user_code`), use bounded `SecureRandom.nextInt(bound)` or proper rejection sampling alongside rate limits, short TTLs, and active-transaction caps. Even a uniform 6-digit code carries only ~19.93 bits of entropy—unsuitable as a long-lived refresh token.

## 12. Authenticated encryption: let libraries enforce AEAD and authentication tags

When data requires both **confidentiality and integrity**, prefer a **standardized AEAD** such as AES-GCM or ChaCha20-Poly1305 matching provider capabilities and policy. **Never glue AES-CBC to a custom checksum**, never use ECB on sensitive data, and never skip tag checks.

### 12.1. Java JCE AES-GCM record example

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

// ABBREVIATED PSEUDOCODE: key provisioned safely via KMS/key management.
final class ProtectedRecord {
    private static final SecureRandom RNG = new SecureRandom();

    static EncryptedEnvelope encrypt(
            SecretKey key,
            byte[] plaintext,
            String recordId
    ) throws Exception {
        byte[] nonce = new byte[12]; // 96-bit IV, must be unique per key
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(recordId.getBytes(StandardCharsets.UTF_8));

        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new EncryptedEnvelope(nonce, ciphertextAndTag);
    }
}
```

`EncryptedEnvelope` is an illustrative type, not part of Java SE. **Never drop this snippet into production as an encryption service** without full key management, per-key IV allocation, versioned envelope framing, crash recovery, per-key invocation limits, authenticated decryption, and threat review.

### 12.2. Invariants libraries cannot decide for you

- **Keys:** proper 128/192/256-bit AES key material per profile—never pad a password into a key.
- **Nonces/IVs:** never repeat under the **same key**; random 96-bit IVs carry birthday collision limits as encryption counts climb, requiring invocation caps and rotation.
- **Tags:** must verify before touching plaintext; tag mismatch exceptions must reject cleanly.
- **AAD:** binds contextual metadata like record ID/tenant/type; decryption must pass the **exact same bytes**.
- **Envelopes:** store algorithm/version, key reference, nonce, and ciphertext/tag in a bounded, unambiguous format.
- **Authorization:** decrypting a record never proves the caller owns it; enforce tenant/owner checks.

### 12.3. Never silently downgrade when decryption fails

```text
WRONG:
  try AES-GCM decrypt
  catch TagException:
      return plaintextFromLegacyBase64()

RIGHT:
  validate envelope version + key policy + AEAD tag
  fail closed on authentication failure
  allow legacy migration only through explicitly scoped, audited plan
```

A crypto library detects bad tags. **If application code swallows that exception and returns unverified data, integrity guarantees collapse.**

## 13. MACs, digests, and KDFs: choose the right primitive and library

### 13.1. A digest is not a MAC

`SHA-256(message)` is a public digest offering zero proof the sender holds a secret key. To authenticate messages using a shared secret, use **HMAC** or a profiled MAC:

```java
import javax.crypto.Mac;
import javax.crypto.SecretKey;

byte[] macForMessage(SecretKey key, byte[] message) throws Exception {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(key);
    return mac.doFinal(message);
}
```

**Never substitute `SHA256(secret || message)` or `SHA256(message || secret)` for HMAC** when protocols call for a MAC; manual concatenations risk length-extension flaws or domain ambiguity depending on the construction.

### 13.2. Safe MAC comparison

When comparing secret tags/MACs directly, use an appropriate byte-comparison API like `MessageDigest.isEqual` or a vetted library verifier rather than comparing strings and returning at the first mismatch. Practical side-channel resilience still depends on input lengths, JDK/provider/runtime behavior, error branches, and adjacent code paths.

**Never promise "100% constant-time" merely because a method implies timing safety.** Inspect the actual implementation contract and keep public errors consistent when preventing oracles.

### 13.3. HKDF and domain separation

When deriving subkeys from high-entropy key material, use **HKDF (RFC 5869)** or a standardized KDF from a vetted implementation with explicit context:

```text
derived_key_for_token_fingerprint =
    HKDF(master_key, salt, info="token-fingerprint/v1", length=32)

derived_key_for_audit_integrity =
    HKDF(master_key, salt, info="audit-integrity/v1", length=32)
```

This is a **conceptual illustration**: distinct labels alone do not solve key-lifecycle or trust issues. Validate parameter bounds, salt semantics, and master-key handling per library/profile. Better still, provision **distinct KMS-managed keys** per purpose whenever feasible.

### 13.4. Password hashing vs. high-entropy token hashing

Passwords carry **low entropy** and need dedicated slow/memory-hard password KDFs (such as Argon2id per policy, or ecosystem-approved options). High-entropy 256-bit CSPRNG opaque tokens can often be stored via **hash/HMAC fingerprints** for lookup without slow password KDFs.

| Objective | Primitive / method | Rationale |
| --- | --- | --- |
| Authenticate integrity with a secret | HMAC / approved MAC | Proves possession of shared secret |
| Fingerprint high-entropy opaque tokens | SHA-256 / HMAC per threat model | Lookup without storing raw bearer credentials |
| Hash user passwords | Slow password KDF resisting offline guessing | Passwords are often weak/guessable |
| Derive multiple subkeys | HKDF / approved context-bound KDF | Enforces domain separation |
| Verify JWT JWS | JOSE library + Signature/MAC provider | Exact signing input and algorithm handling |
| Encrypt sensitive token store fields | AEAD + key management | Confidentiality and integrity |

**A vetted hashing library will not save password security or signature verification if you pick the wrong primitive.**

## 14. Signature algorithms: use JOSE libraries to prevent encoding and key bugs

**RS256**, **PS256**, **ES256**, and **EdDSA** denote distinct JOSE signature families. Permit only algorithms and profiles **agreed between AS and RS and safely implemented by your provider**. Never assume every algorithm fits all keys, hardware modules, or compliance mandates.

### 14.1. Pitfalls when hand-writing JWS verifiers

- Adding Base64URL padding or re-serializing JSON and verifying the wrong **JWS signing input**.
- Confusing JOSE's raw `R || S` ECDSA signature format with a provider's ASN.1 DER encoding.
- Treating an RSA public key as an HMAC secret via algorithm confusion.
- Accepting `alg=none` on endpoints requiring signed tokens.
- Ignoring `crit` header extensions.
- Skipping key usage, key type, and signature algorithm parameter checks.
- Skipping issuer, audience, and timestamp checks after signature pass.

**Let JOSE libraries handle serialization and signature encoding**, freeing the application to enforce trust profiles and authorization. Any custom profile demands official test vectors and expert review rather than bespoke parsing.

### 14.2. RSA-PSS vs. PKCS#1 v1.5

`PS256` (RSA-PSS) and `RS256` (RSASSA-PKCS1-v1_5) differ in **encoding and parameter semantics**. Never swap algorithm identifiers via string edits or invoke `Signature.getInstance(...)` with default provider parameters hoping verifiers agree.

### 14.3. ECDSA nonces and asymmetric signing

ECDSA relies on an ephemeral signing nonce `k` with strict secrecy and uniqueness invariants. Weak entropy or reuse of `k` can expose the private signing key. Always rely on vetted cryptographic providers—never generate `k` yourself. Even with RFC 6979 deterministic ECDSA, standardized derivation requires proper implementation, never weak `Random`.

### 14.4. MAC signatures vs. asymmetric signatures

Under `HS256`, every verifier holding the **shared symmetric secret** can mint tokens if compromised or permitted access to that secret. Under `RS256`/`PS256`/`ES256`/`EdDSA`, RSs hold only **public verification keys**, while the AS protects the private signing key.

**Never scatter an HS256 signing secret across many resource servers** if only the AS should mint tokens. Choosing between HMAC and asymmetric signing is a threat-model and key-distribution decision, not merely "which algorithm is faster".

## 15. OAuth/OIDC libraries: protocol flow matters beyond primitives

Authorization Code + PKCE + OIDC enforces **many protocol constraints beyond JWT signatures**:

- `state` ties the authorization response to the active browser session/transaction.
- High-entropy `code_verifier` and `code_challenge_method=S256` verified by the AS on token exchange.
- OIDC `nonce` checked against the ID token when sent/mandated by profile.
- Exact `redirect_uri`, issuer, and callback bindings per OAuth/OIDC specs.
- Separation of access tokens, ID tokens, and AS-only refresh tokens.
- Scopes actually granted (which may narrow scopes requested) enforced at the RS.

A JOSE library provides zero **CSRF protection, redirect validation, or PKCE enforcement** if callers only run JWS verification.

```mermaid
sequenceDiagram
    participant U as Browser
    participant RP as OAuth/OIDC client framework
    participant AS as Authorization server
    participant API as Resource API
    RP->>RP: CSPRNG state + PKCE verifier (+ nonce)
    RP-->>U: Authorization redirect + S256 challenge
    U->>AS: Login / consent
    AS-->>U: Authorization code + state
    U->>RP: Callback
    RP->>RP: Validate state, issuer/callback context
    RP->>AS: Code exchange + PKCE verifier
    AS-->>RP: ID token for RP + access token for API
    RP->>RP: OIDC ID-token validation + create local session
    RP->>API: Access token (not ID token)
    API->>API: Resource-server validation + authorization
```

### 15.1. Library support for `state` does not mean automatic correctness

Some frameworks manage transaction state internally; others require callers to persist state/nonce or wire callbacks explicitly. Know your **exact library version's contract** and test negative paths: missing/bad `state`, login CSRF, wrong issuer, duplicate code exchange, timeouts, and PKCE mismatches.

### 15.2. Use an OAuth resource-server framework rather than manual HTTP header parsing

Frameworks handle Bearer extraction, challenge responses, and token-validation hooks. Your application still configures:

```text
resource_server:
    trusted_issuer: https://login.example.com
    intended_audience: https://api.example.com/orders
    accepted_token_profile: OAuth access token as issued by this AS
    accepted_algorithms: explicit reviewed list
    verify_signature_or_introspect: according to token format
    endpoint_permissions:
        GET /orders: orders.read
        POST /orders: orders.create
    resource_policy: tenant + owner + business restrictions
```

This is **pseudoconfig**. Frameworks and versions may omit default `aud`, `typ`, or custom-claim validators—always verify effective runtime validators instead of guessing.

## 16. Spring Security, Nimbus, and adapters: Java architectural illustration

Conceptual layer for Orders API:

```java
// CONCEPTUAL PSEUDOCODE, not copy-paste Spring configuration.
final class OrdersAuthenticationPolicy {
    private final TrustedJwtVerifier jwtVerifier;
    private final TrustedOpaqueIntrospector opaqueIntrospector;
    private final OrderPolicy orderPolicy;

    VerifiedAccessContext authenticate(HttpRequest request) {
        String raw = request.requireBearerCredential();

        // Pick a single valid token profile from AS configuration;
        // never inspect untrusted token headers to fall back.
        VerifiedAccessContext token = tokenValidationProfile
                .verifyOrIntrospect(raw, jwtVerifier, opaqueIntrospector);

        token.requireIssuer("https://login.example.com");
        token.requireAudience("https://api.example.com/orders");
        token.requirePurpose("oauth_access_token");
        token.requireUnexpired();
        return token;
    }

    OrderDetails readOrder(VerifiedAccessContext token, Order order) {
        token.requireGrantedScope("orders.read");
        if (!orderPolicy.canRead(token.subject(), token.clientId(), order)) {
            throw new Forbidden();
        }
        return orderPolicy.allowedView(order, token);
    }
}
```

Types above are **hypothetical interfaces**, not Java SE/Spring APIs. The point is enforcing a **strict token profile**—never writing `if (jwtVerifyFail) return claimsWithoutVerify`.

### 16.1. Framework responsibilities

In a proper Spring Security OAuth2 Resource Server deployment, the framework supplies authentication filters and JWT/opaque integration. Even so, **audience validators, access-token type checks, scope mapping, claim normalization, and tenant policies** must be verified against your exact version and configuration.

### 16.2. Never invent unbounded validator fallback chains

Anti-pattern:

```text
try verify as JWT using issuer A
if fails: try as opaque at issuer B
if fails: try as OIDC ID token
if fails: allow local session
```

This causes **token-type confusion and trust downgrades**. Define **accepted credential types** per route/security contract. With multiple issuers/profiles, enforce disjoint trust rules and **never turn a verification error into permission to retry a weaker check**.

## 17. Key management: strong libraries cannot save leaked keys

JWT signing keys, HMAC secrets, AES keys, TLS private keys, and KMS credentials outlive individual access tokens and carry far wider blast radii.

| Key type | Who holds the secret? | Suggested storage | Exposure impact |
| --- | --- | --- | --- |
| AS JWT asymmetric private key | Signing service / trust boundary only | KMS/HSM or protected key store | Impersonates issuer tokens |
| RS JWT public key | RS/gateway (may be public) | Trusted JWKS cache | Broken trust config invites key injection |
| HMAC signing key | All verifying/signing parties | Secret manager; restrict distribution | Any holder can forge MAC tokens |
| AEAD encryption key | Authorized encrypt/decrypt services | KMS/HSM/envelope key management | Exposes plaintext / allows tampering if abused |
| Audit/token fingerprint HMAC key | Scoped audit / AS services | Secret manager / KMS | Links identifiers or forges audit tags |
| Raw refresh token | OAuth client / AS issuance path | Secure client storage; AS holds digest when suitable | Mints new access tokens without consent |

### 17.1. Core key management principles

- Never hard-code secrets or private keys in source code, images, CI logs, or deployed test fixtures.
- Separate **who can sign** from **who can verify**; isolate duties and resources.
- Track key owners, purposes, algorithms, versions, issuance/expiry dates, rotation, and incident procedures.
- Enforce least-privilege KMS/HSM ACLs and audit key calls/exports.
- Keep private keys and bearer tokens out of exceptions and tracing.
- Align verification-key retention with token lifetimes and revocation policies.

### 17.2. Envelope encryption does not waive nonce or validation rules

A KMS can wrap data-encryption keys, yet callers encrypting data locally still enforce AES-GCM nonce uniqueness, AAD binding, key references/versions, and tag checks. When KMS offers a **high-level encrypt/decrypt API**, it reduces primitive misuse provided data-size, context, and security needs fit.

### 17.3. When a signing key is compromised

Treat signing-key compromise as a broader incident than one leaked access token. Pinpoint affected issuers, key IDs, and token sets; rotate and disable the compromised key; flush JWKS/validators; and assess issued tokens, refresh grants, and RS caches. **Avoid blindly rotating unrelated keys or nuking every session** without scoping unless emergency policy dictates otherwise.

## 18. Dependency supply chain: "vetted" must be sustained across updates

Cryptographic dependencies are built, published, resolved, and upgraded like any other software. Risk enters via **direct dependencies**, **transitive dependencies**, build plugins, artifact repositories, provenance gaps, and runtime providers.

### 18.1. Inventories must cover transitive dependencies

An application dependency graph may span:

```text
Orders application
  -> OAuth resource-server framework
     -> JWT/JOSE library
     -> JSON parser
     -> HTTP client / TLS provider
  -> Cryptographic provider / JDK security APIs
```

If a vulnerability hits the underlying JSON parser or JWK loader, auditing only the top-level OAuth library name misses it. Likewise, JDK and crypto-provider updates are essential to security posture, not merely Maven library bumps.

### 18.2. Core supply-chain hygiene

1. Fetch only from **trusted artifact repositories**, never ad-hoc web mirrors or random ZIPs.
2. Choose actively maintained versions and track upstream security advisories.
3. Enforce **dependency locking / reproducible builds** alongside checksum, signature, and provenance checks where supported.
4. Generate **SBOMs** (such as CycloneDX or SPDX) and retain build metadata.
5. Run **Software Composition Analysis (SCA)** in CI and continuously monitor shipped releases.
6. Triage findings by exploitability, reachable code paths, profiles, severity, and exposure.
7. Ship upgrades paired with negative security tests and rollback plans.
8. Never silence SCA across the board with global ignores over one false positive.

### 18.3. Why "pin versions forever" is also unsafe

Version pinning prevents unreviewed changes during builds, yet **failing to patch vulnerable libraries** accumulates severe risk. Combine:

- **Deterministic builds** per release.
- **Scheduled security reviews** and advisory alerts between releases.
- **Expedited patching** when advisories impact token verification or key parsing.
- **Compatibility and security tests** ahead of rollout.

A security patch can alter parser strictness, key selection, algorithm defaults, or exception types. Always accompany dependency upgrades with **negative tests across trust boundaries**.

## 19. Vulnerability triage: look deeper than CVE identifiers

When an advisory affects a library or provider:

| Question | Why it matters |
| --- | --- |
| Which exact versions/builds are impacted? | Avoid assuming all versions fail identically |
| Which component path is impacted? | JWS verify, JWE decrypt, key parser, ASN.1, or HTTP client? |
| Does an attacker control the input? | Public HTTP tokens, untrusted JWKS, or malformed certs? |
| Is the vulnerable code path reachable at runtime? | Reachability and active feature flags |
| Is it remotely exploitable? | Attack surface and urgency |
| Are pre-upgrade mitigations safe? | Disable risky features, tighten alg/issuer, cap inputs |
| Is a patched version tested? | Compatibility and regression risk |
| Could keys or secrets have leaked? | Need for rotation, revocation, or compromise hunting |
| Can exploitation be detected? | Redacted logs and forensic telemetry |

**Never declare a library "currently CVE-free" without verifying exact deployed versions and timestamps.** "Vetted" is an **ongoing lifecycle discipline**, never a one-time stamp.

### 19.1. Example vulnerability scenario

Suppose a JSON/JWK parser allows CPU/memory DoS on oversized input. Even if RSA math is sound, the RS can go down **before signature verification starts**. Defenses:

- Bound HTTP token/header lengths and JSON nesting depth.
- Never fetch JWKS from attacker-controlled URLs.
- Patch the affected library or provider.
- Maintain malformed and untrusted token tests.
- Monitor CPU/memory, parse failures, and rate limits.

### 19.2. Never mask upgrade failures by loosening security

Never treat "JWT verification started failing after an upgrade" by setting:

```text
allowAlgNone = true
skipAudienceValidation = true
acceptAnyIssuer = true
fallbackToUnverifiedDecode = true
```

If an upgrade breaks compatibility, diagnose the **profile, configuration, or key mismatch**, fix cleanly with tests, or roll back safely per policy—never turn production fail-open.

## 20. FIPS, compliance, and security claims: verify exact scope

When an organization requires **FIPS 140-3**, verify the exact **validated cryptographic module**, operational environment, build, and approved mode. Calling JCA from Java does not mean a validated module runs underneath; algorithm names like AES or SHA-256 never imply FIPS compliance by themselves.

### 20.1. Compliance questions to answer

1. Which exact validation standard and jurisdiction apply?
2. Which cryptographic module, certificate number, and version/build?
3. Do the runtime JDK and active security provider execute inside that validated boundary?
4. Is the application running strictly in the **approved mode and configuration**?
5. Do key generation and storage stay within the certified boundary?
6. Are unapproved algorithms, key lengths, or features disabled?
7. Do release artifacts, test logs, and audits prove configuration conformance?

Never claim "FIPS compliance" simply by pulling a dependency whose name includes `FIPS`. Conversely, never reject a well-vetted library over a certification your **system does not actually require**.

### 20.2. Match assurance depth to the use case

A local low-sensitivity CLI tool and a financial refresh-token issuer face different assurance demands. Even in small demos, **never demonstrate hand-rolled AES or broken JWT verification as production patterns**—use lightweight configurations that still uphold sound primitives and validation boundaries.

## 21. Source code and artifacts: go beyond happy-path testing

Libraries handle valid JWTs effortlessly. Proving **your application integrates them safely** requires testing negative scenarios:

- `alg=none`, bad signatures, unknown `kid` values.
- Wrong `iss`/`aud`, ID tokens, or access tokens for sibling APIs.
- Expired tokens, future `nbf`, missing scopes, disabled subjects.
- `jku`/`x5u` pointing to attacker hosts, unsupported `crit` parameters.
- Malformed JSON/JWS, duplicate/ambiguous headers, oversized tokens.
- Key rotation, JWKS outages, introspection timeouts, stale caches.
- HMAC/AEAD key mismatches, corrupted AES-GCM tags, nonce-reuse checks.
- Dependency upgrades altering exceptions or validator defaults.

**Correct integration is proven by what the system rejects**, not merely returning 200 OK on valid tokens.

### 21.1. Test vectors and conformance

Adopt official standard or library test vectors without copying production secrets into fixtures. For JOSE, test wire serialization, algorithm enforcement, key selection, and failure modes. Cross-provider interoperability tests between real AS and RS stacks help, yet **"both libraries accepted the token" never proves authorization policies are sound**.

### 21.2. Can error responses leak sensitive details?

Cryptographic exceptions can carry raw ciphertext fragments, claims, or key details depending on the stack. For HTTP APIs:

- Return **401** on invalid access tokens per Bearer specifications.
- Return **403** when a valid token lacks required scope/permissions.
- Consider **503** or contract-compliant failure codes on key/introspection dependency outages—never **allow**.
- Omit internal key IDs, subjects, or token payloads from public error bodies unless required.

Internal telemetry should record **error categories and correlation IDs**, never raw bearer credentials.

## 22. Cryptographic agility: rotate algorithms safely without accepting everything

**Crypto agility** is the controlled ability to swap algorithms, keys, providers, or token profiles as standards, policies, or threats evolve. It **never means** accepting whatever `alg` header a caller sends in a JWT.

An upgrade workflow might:

1. Define approved algorithms and profiles in trusted configuration.
2. Provision new signing keys and announce public keys/JWKS inside a rotation window.
3. Issue new tokens under the approved target profile/algorithm.
4. Temporarily accept a **narrow set of reviewed old and new algorithms/keys** during migration.
5. Track traffic still signed under the older key/profile.
6. Retire older keys/algorithms once transition concludes—or earlier under an incident plan.
7. Audit policy changes and rollback events.

```text
Migration window (example):
  accepted_issuers = [trusted-issuer]
  accepted_token_types = [access-token-profile]
  allowed_signature_algorithms = [old-reviewed-alg, new-reviewed-alg]
  trusted_keys = [known-old-key, known-new-key]
  allowed_audiences = [orders-resource]

After window:
  allowed_signature_algorithms = [new-reviewed-alg]
  trusted_keys = [known-new-key]
```

This is a **policy skeleton**, not license to retain legacy algorithms indefinitely. Actual algorithm identifiers depend on AS/RS support, key types, compliance, and rollout plans.

### 22.1. Never auto-discover trust from headers

Switching `alg` within a **pre-configured allowlist** is worlds apart from reading a JWT header and accepting arbitrary algorithms, key URLs, or certificates. **Untrusted inputs must never dictate trust anchors.**

### 22.2. Tie policy versions into cache keys

JWT/JWKS caches, introspection caches, and verification results can become stale across migrations. Include policy versions in cache scopes where needed, and invalidate whenever issuer/key/algorithm rules change. Never keep `verified=true` cached indefinitely after key revocation.

### 22.3. Rollbacks must preserve security invariants

If a new provider fails to verify existing tokens:

- Inspect signature encodings, key types, allowed algorithms, trust sources, and token profiles.
- Distinguish issuer/JWKS rotation glitches from library regressions.
- Scope rollbacks narrowly with sunset dates and security sign-off.
- Never turn on `skipSignature=true`, `acceptAnyAudience=true`, or unverified decoding fallbacks.

## 23. Monitoring and incident runbooks for libraries and providers

Key telemetry to track:

| Metric / telemetry | Purpose | Never record |
| --- | --- | --- |
| `jwt_verification_failures_total` by category | Signatures, expiry, bad audience, unknown key | Raw JWTs, PII claims |
| `jwks_refresh_errors_total` | Trust-source or key-rotation failures | Private keys, secret-bearing URLs |
| `crypto_provider_errors_total` | Missing algorithms, sign/decrypt failures | Secret material, plaintext |
| `introspection_errors_total` | AS 401/429/5xx/timeouts | Raw bearer tokens or form bodies |
| `dependency_version_inventory` | Exact deployed build/runtime versions | No user/token identifiers |
| `sca_findings_open` | Unresolved known vulnerabilities | Never dump secrets in build logs |
| `token_type_rejections_total` | ID tokens or reset tokens sent as ATs | No raw token contents |
| `key_rotation_status` | Old/new key rollout, unknown `kid` rates | Never print private JWKs |
| `aead_tag_verification_failures` | Ciphertext/AAD/key mismatches or tampering | Plaintext, raw sensitive AAD |
| `audit_redaction_failures` | Secrets leaking into observability sinks | Alerts carry category/correlation IDs only |

### 23.1. Security advisory response runbook

1. Identify affected **artifacts, exact deployed versions, and environments**, including transitive and runtime providers.
2. Map impacted code paths: JWS verification, JWE decryption, JWKS parsing, TLS, etc.
3. Assess exploitability based on attacker-controlled inputs and trust boundaries.
4. Apply **non-downgrading mitigations** (disable features, tighten alg/URL rules, bound inputs, pause risky endpoints).
5. Build patched artifacts through trusted CI with provenance and lockfile checks.
6. Run negative, interoperability, performance, and reliability tests.
7. Roll out reversibly while watching key, issuer, and profile validation errors.
8. If compromise is plausible, execute key rotation, token revocation, and forensics.
9. Record decisions, timestamps, owners, and verification evidence.

### 23.2. When token issuance must pause

If a CSPRNG or signing provider becomes untrustworthy, **failing closed** may require halting new token issuance. That does not always force APIs to stop verifying already-issued tokens if trusted verification paths hold; analyze **signing vs. verification boundaries independently**.

### 23.3. "Sound crypto" does not eliminate side channels

TLS termination, timing variance, parse errors, key-usage telemetry, cache states, and response messages can expose oracles even with strong primitives. Apply input limits, uniform error shaping, resource protections, and side-channel reviews matched to real exposure.

## 24. Case study 1 — JWT decoder used as a verifier

**Context:** Orders API uses a popular JWT library. A developer calls a payload-decoding helper, reads `sub` and `role`, and builds an authenticated user.

```java
// WRONG — generic method names, not an actual library API.
String payloadJson = jwtDecoder.decodeBase64Payload(bearerToken);
String subject = parseJson(payloadJson).get("sub");
return new AuthenticatedUser(subject);
```

**Attack:** A client crafts an arbitrary payload without a valid signature. Because signature checks never execute, the API grants access.

**Right design:**

- Call the library/framework's **verified JWT access-token validation API**.
- Configure trusted issuer/JWKS outside the token.
- Enforce allowed algorithms, `typ`, `aud`, expiry, and scopes.
- Enforce resource policy checks for owner and tenant.
- Test that forged payloads, corrupted signatures, `alg=none`, and wrong audiences all fail.

**Lesson:** Installing a solid crypto library **does not guarantee you invoked verification**.

## 25. Case study 2 — JWT `jku` leads the RS to fetch attacker keys

**Context:** A custom verifier reads `jku` from the JWT header, downloads that JWKS, and validates the signature. The developer reasons "the token carries a valid signature against a key in JWKS."

**Attack:** An attacker generates a key pair, self-signs a JWT, and points `jku` to their own JWKS. The verifier downloads the attacker's public key and accepts the signature. Unrestricted fetches also open **SSRF**.

**Right design:**

1. Pin the issuer and **trusted JWKS URI** from vetted registration/discovery.
2. Treat `kid` purely as a lookup hint inside the trusted key set.
3. Ignore or forbid untrusted `jku`/`x5u` headers.
4. Restrict JWKS client redirects, response size, key count, and caching.
5. Enforce `iss`, `aud`, token type, and expiry after signature checks.
6. Test malicious `jku` URLs and unknown `kid` values negatively.

**Lesson:** A JWS validly signed with an **attacker-selected key** proves nothing about a trusted issuer.

## 26. Case study 3 — Upgrading a library and disabling audience checks to "fix breakage"

**Context:** After a dependency upgrade, Orders API sees rising 401 errors because the newer version runs stricter validators blocking Billing tokens. The team sets `disableAudienceValidation=true` to restore traffic.

**Risk:** Billing tokens signed by the same trusted issuer get accepted at Orders API, enabling **cross-resource token substitution**.

**Right design:**

- Fix token issuance contracts with the AS: resource indicators and expected `aud`.
- Run scoped migrations ensuring Orders clients obtain proper Orders tokens.
- Add negative tests sending Billing tokens to Orders API.
- Never weaken validators; rely on safe feature gates or controlled rollbacks if needed.
- Document policy updates via ADRs and security reviews.

**Lesson:** **Stricter library behavior may be exposing a pre-existing security bug**, not creating a bug to bypass.

## 27. Case study 4 — HS256 secret distributed across all resource servers

**Context:** An AS signs access tokens with HS256 and shares the HMAC secret with 20 microservices just to verify tokens. One microservice is breached.

**Risk:** Because the HMAC verification key doubles as the signing key, compromising any secret-holding RS lets the attacker forge valid MAC tokens under compatible policies—creating **excessively broad signing authority**.

**Right design:**

- Switch to asymmetric JWS signatures: the AS protects the private key while RSs hold only public keys.
- Where HMAC is unavoidable, partition trust domains, tighten secret access, and explicitly accept the trust model.
- Rotate compromised keys and validate issuer, audience, `typ`, and scopes at every RS.
- Never treat public JWK strings as shared HMAC secrets.

**Lesson:** A standard algorithm can still create major risk through **flawed key distribution**.

## 28. Case study 5 — Right AES-GCM provider with reused IVs

**Context:** A service uses `Cipher.getInstance("AES/GCM/NoPadding")` from a maintained provider, yet encrypts every refresh-token record using the exact same 12-byte IV under one AES key.

**Risk:** Reusing a `(key, nonce/IV)` pair in AES-GCM severely breaks confidentiality and authenticity. **Providers cannot enforce nonce uniqueness if the caller supplies identical IVs.**

**Right design:**

- Pair key management with per-key unique IV generation.
- Enforce per-key volume/counter caps, crash recovery, and multi-instance nonce allocation.
- Always verify the authentication tag before reading plaintext.
- Maintain key rotation and forensic playbooks for nonce reuse.
- Write unit/integration tests with deterministic fake IVs to catch reuse early.

**Lesson:** Reputable crypto libraries **cannot rescue violated caller invariants**.

## 29. Case study 6 — Top-level OAuth library patched while transitive parser lags behind

**Context:** A team upgrades the main JOSE library without upgrading a vulnerable transitive JSON parser/HTTP client exposed to untrusted keys. No SBOM exists, and staging runs only happy-path logins.

**Risk:** Attacker-controlled input reaches the unpatched code path. Lacking an inventory or negative tests, nobody realizes which dependency version actually loads at runtime.

**Right design:**

1. Inventory **direct and transitive dependencies** alongside JDK providers.
2. Lock versions, check artifact provenance, and generate SBOMs.
3. Triage advisories along reachable runtime code paths.
4. Patch exact impacted versions and resolve multi-version conflicts cleanly.
5. Test malformed JWTs, unexpected headers, size caps, JWKS rotation, and outages.
6. Monitor rollouts and prepare controlled rollbacks.

**Lesson:** **A dependency chain is only as trustworthy as every artifact and configuration active at runtime.**

## 30. Case study 7 — "FIPS provider present" while runtime skips approved mode

**Context:** A project bundles a FIPS-capable provider and declares itself "FIPS 140-3 validated". At runtime, JWT signing runs on a default unvalidated provider with unreviewed algorithm settings.

**Risk:** Inaccurate compliance claims built on unverified assumptions.

**Right design:**

- Confirm exact certificate, module version, build, and operating environment.
- Inspect the live Java provider order and approved configuration at runtime.
- Audit key lifecycles, RNGs, algorithm/key sizes, and security policies.
- Document application components living **outside** the validated module boundary.
- Never claim certification before verifying runtime conformance.

**Lesson:** **Module certification never automatically extends to the surrounding application.**

## 31. Case study 8 — Validly signed tokens dumped verbatim into logs

**Context:** OIDC login and JWT verification use maintained libraries properly, yet the gateway logs `Authorization: Bearer <access-token>` in access logs while APM captures token-endpoint responses containing refresh tokens.

**Risk:** Anyone reading logs skips breaking RSA or AES entirely and steals live bearer credentials for replay or refresh abuse.

**Right design:**

- Redact `Authorization` headers, cookies, token payloads, and URL tokens at the source.
- Log protected references or correlation IDs instead of raw credentials.
- Restrict log retention/ACLs and audit exports.
- Enforce short access TTLs, refresh rotation/sender constraints, and revocation plans per threat model.
- Write negative telemetry tests verifying exceptions never leak raw secrets.

**Lesson:** Sound crypto libraries cannot substitute for **secret hygiene**.

## 32. Case study 9 — Gateway enables every supported algorithm to "maximize compatibility"

**Context:** A gateway's JOSE dependency supports signed JWTs, encrypted JWTs, unsecured JWTs, key-confusion variants, and multiple issuers. For convenience, engineers write a universal parser trying every mode until one succeeds.

**Problem:** The gateway ends up accepting client ID tokens, password-reset JWTs, or cross-tenant issuer tokens. Validation profiles are no longer **mutually exclusive**, letting strict failures fall back into weak paths.

**Right design:**

1. Define per-route **accepted credential types, issuers, audiences, algorithms, and key sets**.
2. Never fall back from AT validation failures to unverified parsing or ID-token validation.
3. Isolate multi-profile routing strictly; test identical issuers/keys carrying wrong purposes.
4. Forbid untrusted key URLs and algorithm downgrades.
5. Log safe reason categories without raw JWTs.

**Lesson:** "Supported by the library" describes **capability**, never **policy approval for every token type**.

## 33. Anti-patterns when selecting and integrating crypto dependencies

| Anti-pattern | Risk | Remediation |
| --- | --- | --- |
| Writing JWT parser + signature check from scratch | JOSE serialization, algorithm, and trust bugs | Adopt a maintained JOSE/OAuth framework |
| Using decoder instead of verifier | Trusts forged attacker claims | Enforce mandatory signature and claims verification |
| Trusting `jku`/`x5u` from JWT headers | Key injection and SSRF | Pin trusted JWKS URIs in issuer configuration |
| Letting JWT header pick `alg` | Algorithm confusion and downgrades | Enforce explicit algorithm allowlists |
| Accepting `alg=none` for signed ATs | Authentication bypass | Mandate signed access-token profiles |
| Using public keys as HMAC secrets | Algorithm-key confusion | Bind key types, algorithms, and issuers |
| Ignoring `aud` when signature matches | Cross-resource token substitution | Require exact resource audiences |
| Accepting ID tokens as access tokens | Cross-JWT confusion | Separate types, profiles, and audiences |
| Parsing expired JWTs without `exp` check | Stale credential acceptance | Enforce claims and timestamp validation |
| Skipping scopes/tenants after signature verify | BOLA / privilege escalation | Enforce per-resource authorization |
| Allowing requests on introspection timeout | Fail-open authentication | Fail closed / return 503 per contract |
| Caching introspection indefinitely | Revoked tokens remain valid | Cap TTL ≤ `exp` and revocation budget |
| Writing manual AES-GCM tag comparisons | Broken integrity | Let AEAD `doFinal` enforce tag verification |
| Reusing AES-GCM IVs | Confidentiality and integrity loss | Enforce unique per-key IVs and invocation caps |
| Generating custom RSA/ECDSA nonces | Private key recovery | Rely on standard Signature providers |
| Encrypting with AES-ECB | Pattern leakage | Use AEAD aligned with threat model |
| Substituting `SHA256(secret+message)` for HMAC | Broken MAC construction | Use `Mac.getInstance("HmacSHA256")` |
| Minting refresh tokens via `Random` | Predictable secrets | Use `SecureRandom` from a trusted provider |
| Hardcoding crypto keys in source | Key theft and brittle rotation | Store in KMS/HSM/secret manager |
| Sharing HS256 secrets across all RSs | Every RS gains signing capability | Use asymmetric signing and least privilege |
| Pinning dependencies indefinitely without patching | Unpatched known CVEs | Lock builds + monitor advisories + patch safely |
| Pulling JARs from unverified sources | Supply-chain compromise | Use vetted artifact repositories and provenance |
| Scanning only direct dependencies | Missed transitive CVEs | Build full SBOMs and scan the entire graph |
| Blindly ignoring all SCA alerts | Missed critical bugs | Triage by reachability with bounded exceptions |
| Disabling validators after upgrades | Silent security regression | Fix issuance/profiles and keep negative tests |
| Equating popular packages with FIPS validation | False compliance claims | Verify exact certified modules and modes |
| Catching crypto exceptions and returning `true` | Bypass on error | Fail closed with typed error handling |
| Logging raw tokens or keys | Credential theft | Enforce redaction and safe audit references |
| Granting admin roles straight from valid signatures | Over-broad access | Enforce resource, tenant, and owner policies |
| Running only happy-path unit tests | Undetected token confusion | Add negative, conformance, and fault tests |
| Building a "universal JWT verifier" | Cross-token acceptance | Enforce mutually exclusive validation profiles |

## 34. Matrix of 60 test scenarios

Execute test cases only in **authorized environments** using synthetic keys and tokens—never put live user bearer tokens in fixtures or probe unauthorized systems. Each test should document the **issuer, audience, token profile, security provider, and dependency versions** under test.

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | AS-signed JWT access token with valid issuer/audience/scope/expiry | RS verifies and proceeds to object authorization |
| 2 | Forged JWT payload claiming `role=admin` without valid signature | RS rejects and never reads `role` as authority |
| 3 | JWT specifying `alg=none` on API requiring signed AT | RS rejects |
| 4 | JWT declaring `alg` outside allowlist | RS rejects |
| 5 | Attacker passes RSA public key as HS256 HMAC secret | RS rejects algorithm/key confusion |
| 6 | JWT with single-byte signature mutation | RS rejects |
| 7 | Valid signature with `iss` differing from trusted issuer | RS rejects |
| 8 | Valid issuer/signature with `aud=Billing` presented to Orders | RS rejects |
| 9 | OIDC ID token presented as an Orders access token | RS rejects wrong token profile |
| 10 | Email-verification or password-reset JWT sent to Orders | RS rejects wrong token purpose |
| 11 | RFC 9068 access token with `typ` mismatching configured profile | RS rejects per profile |
| 12 | JWT past `exp` | RS rejects |
| 13 | JWT with future `nbf` beyond clock-skew tolerance | RS rejects |
| 14 | Valid signature/time missing `orders.read` scope | API denies Orders read access |
| 15 | Valid scopes for an order owned by another tenant | Object policy denies access |
| 16 | JWT header sets `jku` to attacker host | Never fetches or trusts that key |
| 17 | JWT header sets `x5u` to internal metadata service | SSRF prevented |
| 18 | `kid` missing from trusted JWKS | Controlled refresh per policy, then reject if unresolved |
| 19 | Trusted JWKS key mismatches key type, `use`, or `alg` | RS rejects key selection |
| 20 | JWT includes unsupported `crit` header parameter | RS rejects |
| 21 | Malformed Base64URL/JSON/JOSE token | Parser rejects cleanly without crashing |
| 22 | Oversized JWT/JWKS or deeply nested JSON | Size and nesting caps stop DoS |
| 23 | Malicious duplicate or ambiguous JOSE headers | Rejected or handled unambiguously by strict parser |
| 24 | AS rotates keys and publishes new trusted JWK | RS refreshes cache and verifies new tokens per profile |
| 25 | Spike of requests with unknown `kid`s | Rate-limited / single-flight JWKS refresh |
| 26 | JWKS endpoint times out while valid cached key exists | Uses valid cache per policy or fails closed |
| 27 | JWKS endpoint fails with no trusted cached key | Fails closed; never falls back to unverified |
| 28 | Signing key marked compromised | RS updates trust/denylist per incident runbook |
| 29 | OAuth client callback receives mismatched transaction `state` | Client rejects |
| 30 | OIDC ID token fails `nonce` check when nonce was sent | RP rejects |
| 31 | Authorization Code + PKCE verifier mismatches challenge | AS rejects exchange |
| 32 | Static/hardcoded PKCE `code_verifier` across flows | Security test/review flags defect |
| 33 | Valid opaque AT introspects `active=true` | RS evaluates resource, scope, and tenant |
| 34 | Opaque token introspects `active=false` | RS rejects |
| 35 | Introspection returns 200 OK omitting `active` | RS rejects malformed schema |
| 36 | Introspection returns 503 or times out | Never fails open; handles per outage policy |
| 37 | Introspection `active=true` with wrong resource `aud` | RS rejects |
| 38 | Cached introspection hit past token `exp` | RS rejects |
| 39 | Stale cached metadata after revocation | Access stops within revocation-latency budget |
| 40 | Validator fails and code attempts unverified decode fallback | Negative test blocks fallback |
| 41 | `SecureRandom` produces 32 unpadded Base64URL bytes | Valid 43-char encoding; format check (not formal entropy proof) |
| 42 | `java.util.Random` / timestamp seeds refresh token generation | Static review/test blocks deployment |
| 43 | RNG provider throws error | Token issuance fails closed without weak fallback |
| 44 | AES-GCM decrypt with right key, nonce, and AAD | Succeeds after tag validation |
| 45 | One-byte mutation in AES-GCM ciphertext | Tag check fails; zero plaintext exposed |
| 46 | Mutated AES-GCM AAD | Tag check fails |
| 47 | Reused AES-GCM IV under test key in fake-key harness | Nonce tracking catches violation pre-prod |
| 48 | Invalid AES-GCM key length or algorithm spec | Rejected by provider/policy |
| 49 | Standard HMAC vector with valid key and input | Expected MAC produced instead of bare digest |
| 50 | Wrong HMAC key or altered message | Verification rejects |
| 51 | Password hashed with fast SHA-256 instead of password KDF | Security review/test rejects |
| 52 | Private signing key committed to repo or build logs | Secret scanner blocks build |
| 53 | RS holds shared HS256 secret against key policy | Architecture/security review catches violation |
| 54 | DPoP-bound access token missing proof or key binding | RS rejects regardless of AT signature |
| 55 | SBOM omits transitive JOSE/JSON parser version | Pipeline inventory check fails |
| 56 | SCA reports reachable vulnerable dependency | Triaged and patched per risk/severity |
| 57 | Maven/Gradle dependency bumped outside lockfile/review | Build policy detects unauthorized drift |
| 58 | Library upgrade alters audience/algorithm defaults | Regression suite blocks rollout until resolved |
| 59 | App claims FIPS while using unvalidated runtime provider | Compliance gate fails claim |
| 60 | Raw token or private JWK appears in traces or errors | Redaction test catches and blocks leak |

### 34.1. Test layering

- **Unit tests:** typed validator responses, algorithm allowlists, issuer/audience checks, MAC/tag rejections, config policies.
- **Integration tests:** AS-issued tokens, JOSE/JWKS interop, OIDC callback/PKCE, opaque introspection, key rotation.
- **Conformance tests:** official JWT/JWS/JWE/JOSE vectors per profile, exact byte serialization, parser edge cases.
- **Security negative tests:** token substitution, bad `typ`/`aud`, rogue `jku`, parser DoS, forged signatures, fail-open fallbacks.
- **Supply-chain tests:** lockfiles/SBOMs, advisory alerting, provenance checks, upgrades, and rollbacks.
- **Fault-injection tests:** unavailable OS providers, JWKS timeouts, stale caches, invalid certs, compromised-key drills.
- **Operational tests:** key expiry, overlap windows, zero secret logging, effective runtime config, and audit permissions.

### 34.2. Essential negative-test assertions

```text
assert valid_access_token_passes_cryptographic_validation
assert unverified_claims_never_create_authenticated_identity
assert unexpected_algorithm_is_rejected
assert untrusted_key_url_is_never_used
assert wrong_issuer_audience_token_type_is_rejected
assert crypto_failure_never_falls_back_to_allow
assert bearer_token_and_private_keys_never_appear_in_logs
assert dependency_upgrade_preserves_all_security_invariants
assert every_allowed_request_still_passes_object_authorization
```

**Passing tests do not prove a library has zero undiscovered bugs.** These suites validate your **application's exact security contract**, complementing dependency governance, code review, and incident response.

## 35. Production checklist for relying on cryptographic libraries

1. **Clear threat model?** Know whether you need signing, verification, encryption, MAC, KDF, or OAuth flows instead of picking packages by name.
2. **Standard primitives?** Never re-implement AES, HMAC, JWT signatures, DRBGs, TLS, or certificate validation.
3. **Maintainer/library review?** Verified release discipline, security policies, support windows, and vulnerability history?
4. **Runtime/provider verified?** JDK, active providers, supported algorithms, and fallback behavior checked?
5. **Pinned trusted issuers/keys?** Never auto-fetch `jku`/`x5u` from unverified JWTs?
6. **JOSE algorithm allowlist?** Key-type/algorithm binding explicit, with `alg=none` rejected on signed ATs?
7. **Isolated JWT profiles?** ID tokens, access tokens, password-reset JWTs, and DPoP proofs kept strictly separate?
8. **Clear `typ`/`crit` policy?** Validators enforce the exact AS profile in use?
9. **Issuer, audience, and time checks?** Signature verification never grants authorization alone?
10. **Per-request scope and object policy?** Tenant, owner, business rules, and live entitlements enforced?
11. **Proper opaque introspection?** `active`, AS trust, audience/resource binding, and bounded cache/revocation latency?
12. **OAuth client handles full transactions?** `state`, PKCE, `nonce`, redirect, and issuer bindings verified under test?
13. **Trusted `SecureRandom`?** No timestamps, `Random`, or deterministic production seeds?
14. **AEAD invariants upheld?** GCM tag validation, per-key nonce uniqueness, AAD, valid key sizes, volume limits?
15. **Right MAC/KDF choice?** Standard HMAC over custom hashes; password KDFs for passwords; hashes/HMACs for high-entropy token lookup?
16. **Managed keys?** Signing keys, HMAC secrets, AEAD keys, and private certs managed in KMS/HSM/secret managers rather than hardcoded?
17. **Key rotation & runbooks ready?** Tested JWKS rollovers, compromised keys, algorithm migrations, and overlap expiry?
18. **Zero weak crypto fallbacks?** Exceptions never produce authenticated principals or accept arbitrary issuers?
19. **Bounded token parsing?** Input size, JSON depth, JWKS size, HTTP timeouts, and rate limits enforced?
20. **Artifact provenance?** Trusted repos, checksum/signature verification where supported, lockfiles, reproducible builds?
21. **SBOM/SCA running?** Direct and transitive crypto/JOSE/JSON/HTTP providers inventoried and monitored?
22. **Active patching cadence?** Owners, scheduled updates, emergency patching paths, negative tests, and safe rollbacks?
23. **Accurate FIPS claims?** Certificate/module/build/approved mode verified whenever required?
24. **Secrets redacted?** Raw tokens, private keys, auth headers, cookies, and plaintext excluded from logs, APM, CI, and errors?
25. **Mandatory regression tests?** Algorithm confusion, cross-JWT misuse, bad `aud`, rogue JWKS, AEAD tag failure, AS/key outages?
26. **Providers fail closed?** Never mint weak tokens or skip verification for uptime?
27. **Safe observability?** Categorized metrics, alerts, and audit trails free of unnecessary credentials and PII?
28. **Live production config audited?** Verify actual runtime issuers, validators, key paths, and provider ordering beyond code review?
29. **Named incident owners?** Clear authority to rotate keys, revoke grants, update AS/RS configs, and notify stakeholders?
30. **Documented ADR?** Captures trust boundaries, limitations, security contracts, and ownership?

## 36. Frequently asked questions

**Q1. Is adopting a popular JWT library enough to secure my API?**  
No. Libraries implement JWS properly yet still rely on you to **call verification APIs rather than decoders**, pin trusted issuers/keys, enforce algorithm allowlists, and verify `typ`, `aud`, expiry, scopes, and data permissions—plus safe token storage and revocation.

**Q2. Should I implement AES myself since "it's just a few lines of Java"?**  
No. Use maintained providers and high-level AEAD APIs. Rolling primitives or wiring modes, padding, and MACs/IVs manually breeds subtle flaws.

**Q3. Are JCA/JCE themselves a JWT library?**  
No. JCA/JCE supply primitive APIs and providers; a **JOSE/JWT library** handles JWS/JWE/token formats; and an **OAuth/OIDC framework** manages protocol flows, trust, and security context. Choose the matching tier.

**Q4. Does `Cipher.getInstance("AES/GCM/NoPadding")` guarantee complete encryption security?**  
Not by itself. Callers must supply **valid keys, unique per-key nonces, consistent AAD, and tag checks**, plus key rotation, bounded framing, and authorization checks; nonce reuse can be catastrophic.

**Q5. Why not let the JWT header `alg` pick the verification algorithm?**  
Because headers are **untrusted inputs** before verification. Accepting arbitrary algorithms or mixing key types enables algorithm confusion and downgrades. Constrain algorithms via **trusted policy** and token profiles.

**Q6. Does `kid` prove the AS issued the key?**  
No. It is only an identifier hint. Keys must come from **trusted issuer JWKS/key stores**. Never download keys from `jku`/`x5u` headers inside unverified JWTs.

**Q7. When is it okay to call a library's decode-payload helper?**  
Controlled inspection/debugging of **untrusted data**, never for creating authenticated identities or granting access. Claims are authoritative only after full signature and profile validation.

**Q8. Do I still need to check `aud` when the signature is valid?**  
Yes. Signatures authenticate the signing issuer key, not whether the token targets **this resource server**. An RP's ID token may share the exact same OP signature.

**Q9. Are open-source or commercial crypto libraries "more vetted"?**  
License alone proves nothing. Assess standards compliance, code quality, security responsiveness, artifact provenance, tests, key handling, your threat model, and compliance needs.

**Q10. Does zero known CVEs mean a library is bug-free?**  
No. CVEs track **known disclosed flaws**, never proving zero undiscovered bugs exist. Continuous advisory tracking and strong integration guards remain essential.

**Q11. Should we pin exact versions or always auto-pull the latest release?**  
Pair **version locking for reproducible builds** with **controlled upgrades for security patches**. Pulling unvetted releases blindly or freezing dependencies indefinitely both carry serious risk.

**Q12. If a package says "FIPS compatible", is the application FIPS 140-3 validated?**  
No. Verify the exact **certificate, module, build, runtime environment, and approved mode** within scope, and identify parts of the application outside the module boundary.

**Q13. Does a validly verified JWT ever still need introspection?**  
Depending on your AS/RS contract and revocation requirements. JWTs allow offline verification per profile; when rapid pre-`exp` revocation matters, pair with introspection, denylists, or state checks—never failing open on introspection errors.

**Q14. Does putting keys in KMS solve all cryptographic risks?**  
No. KMS protects key custody and operations, yet applications must still pick sound algorithms, isolate keys, enforce nonces/AAD, rotate keys, enforce resource policies, and monitor usage. Exporting key bytes into app memory also weakens isolation.

**Q15. If a library upgrade breaks login, may we temporarily turn off signature verification?**  
No. That removes the core trust boundary. Diagnose the issuer/JWKS/profile mismatch or execute a controlled rollback without ever admitting unverified tokens.

**Q16. Can one JOSE verifier handle all issuers and token types?**  
Only when structured into **strictly isolated, unambiguous profiles** per trust contract. A generic parse-and-accept path mixing ID tokens, access tokens, DPoP proofs, and reset tokens is hazardous.

**Q17. Is JCA `MessageDigest` right for authenticating messages with a secret?**  
Not when a MAC is needed. Use **HMAC or an approved MAC** via `Mac` or a vetted library instead of manually hashing `secret || message`.

**Q18. Should we write custom constant-time comparisons for signature tags?**  
Prefer **library/provider verification APIs**. When comparing raw secret tags/bytes, pick platform-provided timing-safe byte primitives appropriate to your threat model rather than fragile hand-written loops, while also evaluating length and error-timing side channels.

## 37. Summary: trust libraries conditionally and verify how they are wired

```mermaid
flowchart TD
    NEED[Threat model: token, OAuth/OIDC, key use] --> LIB[Select maintained, fitting library/provider]
    LIB --> TRUST[Configure trust: issuer, keys, algorithms, profile]
    TRUST --> PRIM[Safe primitive usage: CSPRNG, AEAD, MAC, signatures]
    PRIM --> VALID[Protocol validation: signature, aud, typ, exp, state/PKCE]
    VALID --> AUTHZ[Resource authorization: scope, tenant, owner]
    AUTHZ --> OPS[Key rotation + SBOM/SCA + updates + incident response]
    OPS --> TEST[Negative tests + monitoring + review]
    TEST -->|Re-evaluate after changes| LIB
```

**Relying on vetted cryptographic libraries** is an **architectural and operational lifecycle commitment**, not just adding a dependency line. Build on peer-reviewed primitives and protocols, select actively maintained implementations/providers, pin **trust anchors, key types, and algorithms**, and enforce every OAuth/JWT boundary: **issuer, audience, token type, signature/status, timestamps, scopes, and resource authorization**.

Even the strongest library fails when miswired—skipping verification, fetching attacker key URLs, reusing AES-GCM nonces, leaking private signing keys, or disabling audience validation after upgrades. Maintain **negative test suites, proper key lifecycles, lockfiles/SBOM/SCA, advisory triage, safe migrations, log redaction, and incident runbooks**. The aim is not merely "no custom crypto code", but ensuring **zero unauthorized access paths whenever cryptographic inputs, dependencies, or runtime conditions deviate from expectations**.

## References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signatures/MACs and JOSE headers.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWT/JOSE encryption and key-management parameters.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key metadata.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): signature, MAC, key-management, and encryption algorithm identifiers.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and issuer/audience/expiry/JWT ID semantics.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm/key validation, cross-JWT confusion, typing, and security controls.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `at+jwt` token profile, RS validation, and audience rules.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth client/AS/RS roles, tokens, grants, and scopes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer scheme, `invalid_token`, and `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token state and metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): lifecycle and revocation semantics.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier`, `S256`, and transaction binding.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): trusted discovery, issuer, and metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): designating intended target resources.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): PKCE, redirects, audiences, refresh tokens, and client security.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender constraining, proof JWTs, and anti-replay controls.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS key/certificate binding.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function (HKDF)](https://www.rfc-editor.org/rfc/rfc5869): KDFs and purpose separation.
- [RFC 5116 — An Interface and Algorithms for Authenticated Encryption](https://www.rfc-editor.org/rfc/rfc5116): AEAD API contracts and nonce invariants.
- [RFC 6979 — Deterministic Usage of DSA and ECDSA](https://www.rfc-editor.org/rfc/rfc6979): deterministic ECDSA nonce generation.
- [NIST SP 800-38D — GCM and GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final): AES-GCM nonce/IV and integrity mandates.
- [NIST SP 800-57 Part 1 — Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycles and security strengths.
- [NIST SP 800-90A Rev. 1 — Deterministic Random Bit Generators](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final): CSPRNG/DRBGs.
- [NIST SP 800-90B — Entropy Sources](https://csrc.nist.gov/pubs/sp/800/90/b/final): entropy-source assumptions.
- [Java SE Documentation — Java Cryptography Architecture (JCA)](https://docs.oracle.com/en/java/javase/21/security/java-cryptography-architecture-jca-reference-guide.html): provider model, primitives, and JCA APIs.
- [Java SE API — SecureRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html): CSPRNG provider selection and methods.
- [NIST Cryptographic Module Validation Program](https://csrc.nist.gov/projects/cryptographic-module-validation-program): checking exact FIPS-validated module boundaries.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): primitive/key/IV choices and storage hygiene.
- [OWASP JSON Web Token for Java Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html): JWT validation/storage and common bugs.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth tokens, scopes, PKCE, and resource checks.
- [OWASP Dependency-Check Project](https://owasp.org/www-project-dependency-check/): dependency vulnerability scanning.
- [CycloneDX Specification](https://cyclonedx.org/specification/overview/): SBOM format for dependency inventories.

# Caching by Token Hash

## 1. Scenario: why not use the raw access token as the cache key?

An `orders-api` system is an **OAuth 2.0 Resource Server (RS)** built with Spring Boot / Spring Security. A client sends an **opaque access token**:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_T1
Accept: application/json
```

The RS cannot reliably read permissions from the opaque string. It calls **token introspection (RFC 7662)** to the Authorization Server (AS):

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_T1&token_type_hint=access_token
```

The AS responds:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "sub": "orders-sub-7c2",
  "scope": "orders.read",
  "exp": 1893456000
}
```

If the same access token is sent multiple times, calling the AS for every request costs **network latency, connection pool, and AS capacity**. The RS can cache **valid verification results** for a short period. However, the naive approach:

```java
// Không khuyến nghị: raw bearer token được dùng làm cache key.
cache.put(rawAccessToken, introspectionMetadata);
```

turns the cache key into **a copy of the bearer credential**. Cache debug dumps, metrics, heap dumps, logs, or cache management APIs can leak active tokens.

A safer approach is to compute a **fingerprint that cannot be used directly as a Bearer token**, such as **HMAC-SHA-256** with an RS-private key, and then use the fingerprint as part of the cache key. It must be emphasized: **a hashed key does not make introspection results more accurate**, does not automatically revoke tokens, and does not resolve mismatched audience/scope. It mainly reduces the risk of **storing/exposing raw tokens in the lookup structure**.

The lesson **“Caching by Token Hash”** belongs to the **Introspection caching** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The goal is to choose the right hashing method, separate environments/issuers/audiences, bound **TTL, expiration, revocation, cache consistency, and privacy**, and implement it with Spring Security without accidentally **failing open** when the AS is unavailable.

> **Principle:** **A cache key is a lookup identifier, not proof of authorization.** Cache only metadata that has been verified by the AS and passed RS policy, keyed by **token and trust context**, for a **bounded duration**. When there is no valid evidence, **do not grant access**.

## 2. Four artifacts easily mislabeled as “token hash”

| Artifact | Where commonly used | Purpose | Should they be identical? |
| --- | --- | --- | --- |
| **Raw opaque access token** | Client, RS on receiving request, AS on token lookup | Bearer credential capable of accessing APIs | Do not put into logs/public cache keys |
| **AS token lookup digest** | Token state store on the AS side | Compare/look up tokens issued by the AS | Has its own policy and key; not shared by default with the RS |
| **RS introspection cache fingerprint** | Cache on the Resource Server side | Look up verified metadata for a token | Prefer a separate domain/key from the AS |
| **Telemetry correlation fingerprint** | Controlled logs/audit | Correlate events within an appropriate window | Should use a different key/domain/retention from the cache |

Example:

```text
raw token:
  otk_example_T1                 # bearer credential, cực kỳ nhạy cảm

AS lookup key:
  HMAC(K_AS_lookup, raw_token)   # chỉ ví dụ mô hình lưu token ở AS

RS cache key:
  HMAC(K_RS_cache, context || raw_token)

Telemetry key:
  HMAC(K_telemetry, context || raw_token)
```

**Do not assume `hash(token)` on the AS and RS must be equal.** The two components have different privileges, risks, and key lifecycles. The RS only needs a stable fingerprint to look up the cache within the policy-allowed window; the AS may use a different digest/HMAC to manage token state.

**Do not send the RS cache HMAC key to the Client, do not include it in AS introspection requests**, and do not use the fingerprint as a substitute access token.

## 3. Hash-based cache flow in Spring Security

```mermaid
flowchart TD
    C[Client: Authorization Bearer T1] --> F[Spring BearerTokenAuthenticationFilter]
    F --> I[Cached OpaqueTokenIntrospector decorator]
    I --> H[HMAC token với domain và trust context]
    H --> K{Cache hit còn TTL?}
    K -- Có --> V[Metadata snapshot đã xác minh]
    K -- Không --> A[Trusted AS RFC 7662 introspection]
    A --> P{active + issuer/aud/exp + policy hợp lệ?}
    P -- Không --> D[Reject / không cache positive]
    P -- Có --> T[Giới hạn TTL và cache metadata cần thiết]
    T --> V
    V --> Z[Spring Authentication / GrantedAuthority]
    Z --> B[Scope, sender binding, object authorization]
```

Steps:

1. `BearerTokenResolver` extracts the token **intact** from the HTTP Authorization header.
2. The cache layer computes a **token-derived key** before looking up the cache; do not log the raw token.
3. A **cache hit** is used only if the entry still has remaining TTL and a matching trust/policy epoch.
4. A **cache miss** calls the AS via the standard `OpaqueTokenIntrospector`; the AS checks the token and returns metadata.
5. The decorator/RS policy checks **active, issuer, audience, expiration, scope contract, token type, and principal** according to the contract.
6. The RS stores minimal metadata with TTL not exceeding the limit; the cache key is a **fingerprint**, not a raw credential.
7. Each request still checks **route scope, tenant/object rights**, and **DPoP/mTLS proof if the token is sender-constrained**.

**Do not** treat a cache hit as automatically allowing step 7 to be skipped. Permissions on an order can change even when the access token and `sub` stay the same.

## 4. Why does a raw token key create risk?

A cache implemented as `Map<String, Principal>` can inadvertently store credentials in many places:

- **Heap dumps, crash dumps, and support bundles** may contain map keys.
- **Cache debug instrumentation** may record `key.toString()`.
- **Metrics** may attach keys to tags/labels, creating high-cardinality labels and leaking tokens.
- **Distributed cache monitoring** may expose full keys to operators.
- **Error messages** from the cache client may include the serialized key.
- **Backups/snapshots/replication** carry keys across multiple nodes/regions.
- **Incident tickets** pasting cache entries may contain unexpired access tokens.

With a standard Bearer token, **anyone holding an active raw token can try to use it** if there is no sender-binding or other control. Therefore, leaked log/cache keys are not only a privacy issue, but also **credential theft**.

Hashing the key reduces the risk that **a party reading the key can immediately replay that value**. However:

- The raw token **still traverses the HTTP request and introspection POST**.
- The delegate/HTTP client may retain the raw token in memory.
- The cache value may contain **PII/claims**.
- If an attacker reads **raw HTTP traffic** or controls the process, hashing the key **does not protect** the token.
- A stable hash fingerprint still allows **linking multiple uses of a token**.

**A token hash is not an end-to-end encryption mechanism for the authentication path.** TLS, secret management, access control, redaction, TTL, and audit are still required.

## 5. Basic requirements for a cache-key hash

A hash/digest used as an introspection lookup key needs to be:

1. **Deterministic:** The same raw token and the same trust context produce the same key within a key version period.
2. **Hard to invert:** It must not be easy to recover the raw token from the key when the token has sufficient entropy or the HMAC key remains secret.
3. **Collision resistant:** Two different tokens are extremely unlikely to produce the same key.
4. **Preserve meaningful bytes:** Do not arbitrarily lowercase/trim/re-encode the token.
5. **Domain separated:** The RS cache key is not confused with an AS storage hash or telemetry ID.
6. **Trust-context separated:** Issuer/resource/caller/tenant/policy govern how the cache is reused.
7. **Versioned:** Enables rotating the HMAC key without misusing old entries.
8. **No raw secret in representation:** Cache keys/diagnostic logs do not dump the raw token.

**A hash itself does not prove which AS a token belongs to.** With an opaque token, the issuer is usually known only after introspection. Trust-context parameters used before introspection must come from **trusted configuration or authenticated routing**, not from the unverified token string.

## 6. Plain SHA-256 or HMAC-SHA-256?

Two options are commonly considered:

```text
SHA-256:
  key = SHA256(rawToken)

HMAC-SHA-256:
  key = HMAC(K_cache, domain || context || rawToken)
```

| Criterion | Unkeyed SHA-256 | Keyed HMAC-SHA-256 |
| --- | --- | --- |
| Same input → same output | Yes | Yes with the same key |
| Requires secret key management | No | **Yes** |
| Protection when raw token has high entropy | Usually sufficient against practical preimage attacks | Adds a layer restricting fingerprint computation without the key |
| Resisting offline guessing of weak tokens | **Poor** if tokens are guessable | Better while the HMAC key is not leaked |
| Allowing third parties to compute the fingerprint themselves | Yes | No if the key is kept secret |
| Domain/environment separation | Must encode context explicitly | Encodes context **and** can separate keys |
| Rotating the fingerprint namespace | Change domain/context or algorithm | Change key version/secret |
| Risk if key is leaked | No key to leak | Parties with the key can compute/correlate fingerprints |

An opaque token **should be a high-entropy random string** generated by the AS using a CSPRNG. For genuinely high-entropy tokens, SHA-256 already makes recovering the raw token from the digest infeasible in practice. **HMAC does not replace the requirement that tokens be hard to guess**, but it helps reduce the ability of a party with cache read access **to generate digests themselves to test a list of guessable tokens** or perform out-of-scope correlation.

In a system with sound key management, the pragmatic choice is **HMAC-SHA-256** for RS introspection cache keys, with **a separate key per workload/trust domain**. If plain SHA-256 is chosen, document the threat model and verify that token entropy is strong enough; do not merely claim “it is hashed so it cannot be leaked”.

## 7. Do not use unsuitable hashes or homegrown “encryption”

Approaches to avoid:

```text
key = rawToken.substring(0, 12)         # Mất entropy, leak prefix token
key = rawToken.toLowerCase()            # Làm thay đổi token có phân biệt case
key = Base64Encode(rawToken)            # Encoding đảo ngược được
key = MD5(rawToken)                     # Không phù hợp lựa chọn bảo mật mới
key = SHA1(rawToken)                    # Không phù hợp lựa chọn bảo mật mới
key = JavaString.hashCode(rawToken)     # 32-bit non-cryptographic hash
key = encryptionWithFixedIV(rawToken)   # Tự chế nguy hiểm và có thể đảo ngược
```

`String.hashCode()` has a small space and trivial collisions, and **must not be used as a security identifier for a token**. A cache that only checks `hashCode` can return the wrong metadata between two different tokens: the consequence is **cross-token authentication** if the code does not perform a full key comparison.

**Do not solve key length by truncating SHA-256 down to a few bytes** just to shorten keys. With large token counts and high traffic, collision probability grows via the birthday effect. Use the **full 256-bit digest** or a truncation level independently analyzed for scale/sensitivity; for typical auth caches, **truncation is unnecessary**.

## 8. Threat model: what does a hash protect and what does it not?

| Attacker capability | Raw token key | SHA-256 key | HMAC key |
| --- | --- | --- | --- |
| Read **cache keys** only | Can replay token | Cannot replay directly using the digest | Cannot replay directly using the digest |
| Read **cache keys** only, knows some weak/guessable tokens | Accesses token if key is raw | Can offline-guess and match digests | Cannot match digests themselves without knowing the HMAC key |
| Read **cache values** containing `sub`/scope | Leaks metadata | Still leaks metadata | Still leaks metadata |
| Read **request/HTTP client logs** containing raw token | Token exposed | Token exposed | Token exposed |
| Read **RS HMAC key** but has no raw token | — | — | Can compute fingerprints of guessed inputs; cannot recover strong raw tokens |
| Control RS process/memory | Can extract raw tokens being processed | Can extract raw tokens being processed | Can extract raw tokens and the HMAC key |
| Write forged cache entries into a trusted cache | Can forge validation | Can forge validation | Can forge validation if there is no integrity/access control |
| View metrics with stable keys | Links requests by token | Enables correlation | Enables correlation |

**An HMAC cache key does not authenticate the contents of the cache value** and does not stop an attacker with cache write access from altering `active:true`/authorities. Cache **write/flush/replicate** permissions must be controlled as a **security-critical dependency**, especially when using Redis/distributed caches.

## 9. Domain separation: a fingerprint dedicated to the RS cache

Do not use the same HMAC input/key across multiple functions. A clear design:

```text
HMAC input:
  domain = "oauth2:opaque:introspection-cache:v1"
  trusted_issuer_id
  resource_server_id
  validation_policy_version
  raw_token_bytes

HMAC key:
  K_orders_cache_v3
```

**Domain separation** reduces the risk that a digest from another system is misinterpreted as an orders-api cache token key. The **context fields** must be encoded unambiguously:

```text
Không an toàn nếu delimiter mơ hồ:
  "ab" + ":" + "c"  và  "a" + ":" + "bc"
  có thể bị hiểu sai nếu parser ghép/lược delimiter.

Ưu tiên:
  versioned, length-prefixed binary encoding,
  hoặc canonical structured encoding với schema cố định.
```

A pattern that can separate:

```text
cacheKey = (
  key_version,
  trusted_issuer_reference,
  rs_reference,
  tenant_trust_partition,
  policy_epoch,
  HMAC(K_cache, domain || context || rawToken)
)
```

Not every context field needs to be embedded into **both the HMAC input and the cache key tuple**. However, **uniqueness, trust isolation, invalidation, and logging** must be defined in the design. Avoid creating overly long keys containing raw PII.

## 10. Choosing a trust context when the issuer is not yet in the opaque token

Opaque tokens often do not contain readable issuer information. If an RS must call multiple ASs, the question is: **which issuer should be hashed before introspection?**

Acceptable approaches when properly designed:

- Each **SecurityFilterChain/trusted ingress** is already bound to a specific **issuer/AS configuration**.
- An **authentication manager routing layer** uses information from an **authenticated request/trusted gateway contract** to select the trust domain.
- An organization-managed **AS broker** handles token lookup and returns issuer/audience after verification.
- Separate caches completely per **introspector/AS client** so there are no cross-issuer lookups.

**Do not take an `iss` declared by the Client in a query/header and concatenate an introspection URL**; this easily causes SSRF or sends raw tokens/RS secrets to unauthorized endpoints.

Example:

```text
orders-api / issuer A:
  cache partition = "AS_A__ORDERS__policy3"
  token T1 => HMAC K_A(...)

billing-api / issuer A:
  cache partition = "AS_A__BILLING__policy2"
  token T1 => HMAC K_B(...)

orders-api / issuer B:
  cache partition = "AS_B__ORDERS__policy1"
  token T1 => HMAC K_C(...)
```

Even if ASs issue tokens with the same raw string (which is rare, or intentionally duplicated in test data), the cache must still never **reuse metadata from another issuer**. Trust-context separation is a logical barrier, not merely relying on “random tokens being unlikely to collide”.

## 11. Hashing must preserve the bytes/value of the opaque token

Bearer token values are typically **case-sensitive**. Hashing must be consistent with the value the AS uses for lookup:

```text
T1 = "Opaque_AbC"
T2 = "Opaque_aBc"

T1 != T2
HMAC(T1) != HMAC(T2)  # với xác suất áp đảo
```

Do not:

- `toLowerCase()`, `toUpperCase()`, or Unicode-normalize tokens outside the contract.
- `trim()` a raw token to “fix” a malformed Client request and thereby turn it into a different token.
- Hash the full `"Bearer otk_T1"` in one layer but only `"otk_T1"` in another.
- Use the platform default charset; use **explicit UTF-8** for token strings per contract.
- Convert query tokens into a header fallback if not permitted.

Encoding example:

```java
byte[] tokenBytes = rawToken.getBytes(java.nio.charset.StandardCharsets.UTF_8);
```

With **OAuth Bearer syntax**, tokens have a character set constrained by RFC 6750; Unicode edge cases usually represent **malformed credentials** rather than valid token content. Use Spring's parser to extract the token before HMAC; do not write custom parsers in the cache layer.

**Note on memory:** Java `String` and temporary byte[] arrays can remain in the heap before GC. `Arrays.fill(bytes,(byte)0)` can reduce retention of arrays you allocate yourself, but cannot erase the original String held by the Servlet/framework. Therefore, protecting **heap dumps and runtime access** is still required.

## 12. Per-request random salt is unsuitable for a lookup cache

Password hashing typically uses a **unique random salt per password** because of the risk of password guessing. A token cache, however, requires **same input → same key**:

```text
Request 1:
  salt=random_A
  key=SHA256(salt_A || T1)

Request 2:
  salt=random_B
  key=SHA256(salt_B || T1)

key1 != key2
=> cache miss liên tục nếu không lưu thêm một mapping.
```

For high-entropy tokens, there is no need to use **bcrypt/scrypt/Argon2** to build cache keys as with password handling. These intentionally slow algorithms can create **CPU DoS** if an attacker sends many random Bearer tokens.

**HMAC-SHA-256 with a versioned stable secret key** is a sensible choice for high-speed lookup. The key is rotated according to a controlled lifecycle; do not generate a new random salt per request and expect cache hits.

## 13. The HMAC key must be managed like a separate secret

If HMAC is chosen, **K_cache** is a secret of the RS workload:

| Control | Rule |
| --- | --- |
| Key generation | Use a CSPRNG from a secret manager, with sufficient entropy (e.g., 256 bits) |
| Key storage | Secret manager/Kubernetes Secret with proper RBAC/encryption |
| Distribution | Provision only to the RS workloads/regions that need it |
| Separation | Do not reuse JWT signing keys, AS token lookup keys, or telemetry keys |
| Access | Restrict app/admin/pod access; audit reads/rotations |
| Logging | Never print raw keys, Base64 keys, or HMAC intermediates |
| Versioning | Attach a non-sensitive version identifier |
| Rotation | Synchronize key rotation and invalidate/rekey the cache |
| Revocation | Assess blast radius if the key is compromised |
| Environments | Dev/staging/prod must use distinct keys |

Illustrative Spring Boot config:

```yaml
app:
  oauth2:
    introspection-cache:
      hmac-key-version: "v3"
      hmac-key-base64: ${RS_CACHE_HMAC_KEY_B64}
      positive-max-ttl: 2s
      maximum-size: 100000
```

The `app.oauth2.introspection-cache.*` group is **application-defined configuration**, not automatically applied by Spring Boot to `OpaqueTokenIntrospector` caching. You must write binding, validation, and pass the values into the bean handling requests.

**Do not write literal secrets into YAML, Dockerfiles, command lines, or logs.** Environment variables are a channel for passing secrets into a process, **not an unreadable secret vault**; consider file mounts/secret managers depending on the platform.

## 14. Java: HMAC-SHA-256 function with unambiguous encoding

Example for **Java 17**, using standard `javax.crypto` APIs. This class only generates **cache fingerprints** and does not verify OAuth tokens:

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class OpaqueTokenCacheFingerprint {
  private static final String DOMAIN =
      "oauth2:opaque:introspection-cache:v1";

  private final SecretKeySpec secretKey;

  public OpaqueTokenCacheFingerprint(byte[] secretKeyBytes) {
    if (secretKeyBytes == null || secretKeyBytes.length < 32) {
      throw new IllegalArgumentException(
          "HMAC key must contain at least 32 random bytes");
    }
    this.secretKey = new SecretKeySpec(
        secretKeyBytes.clone(), "HmacSHA256");
  }

  public String fingerprint(
      String trustedIssuerRef,
      String resourceServerRef,
      String policyVersion,
      String rawAccessToken) {
    if (rawAccessToken == null || rawAccessToken.isEmpty()) {
      throw new IllegalArgumentException("Missing opaque token");
    }
    if (trustedIssuerRef == null || resourceServerRef == null
        || policyVersion == null) {
      throw new IllegalArgumentException("Missing trusted key context");
    }

    byte[] encoded = encodeWithLengths(
        DOMAIN, trustedIssuerRef, resourceServerRef,
        policyVersion, rawAccessToken);
    try {
      // Mac KHÔNG thread-safe: tạo instance riêng cho mỗi phép tính.
      Mac mac = Mac.getInstance("HmacSHA256");
      mac.init(secretKey);
      byte[] digest = mac.doFinal(encoded);
      return Base64.getUrlEncoder()
          .withoutPadding().encodeToString(digest);
    } catch (GeneralSecurityException failure) {
      // Không fallback sang hash yếu hoặc raw token key.
      throw new IllegalStateException("Cannot derive cache key", failure);
    } finally {
      java.util.Arrays.fill(encoded, (byte) 0);
    }
  }

  private static byte[] encodeWithLengths(String... parts) {
    try (ByteArrayOutputStream output = new ByteArrayOutputStream();
         DataOutputStream data = new DataOutputStream(output)) {
      for (String part : parts) {
        byte[] utf8 = part.getBytes(StandardCharsets.UTF_8);
        data.writeInt(utf8.length);
        data.write(utf8);
        java.util.Arrays.fill(utf8, (byte) 0);
      }
      data.flush();
      return output.toByteArray();
    } catch (IOException impossibleForMemoryStream) {
      throw new IllegalStateException(
          "Cannot encode cache-key context", impossibleForMemoryStream);
    }
  }
}
```

Usage example:

```java
byte[] keyFromSecretManager = loadBase64DecodedCacheKey();
OpaqueTokenCacheFingerprint fingerprint =
    new OpaqueTokenCacheFingerprint(keyFromSecretManager);

String key = fingerprint.fingerprint(
    "trusted-as-primary",
    "orders-api",
    "orders-token-policy-v3",
    rawAccessToken);

// Truyền 'key' vào cache; KHÔNG ghi rawAccessToken.
```

`loadBase64DecodedCacheKey()` is a **hypothetical application bootstrap function**, not a built-in Spring or Java API. Key/secret manager handling must be implemented separately. `Base64` here is merely the encoding for **passing the secret key via configuration**, not security encryption.

### Why use length-prefixing?

`DataOutputStream.writeInt(length)` before each UTF-8 string cleanly separates the components. The same raw token with different `issuer/RS/policy` values produces a different HMAC message. Ambiguity cannot occur when a string contains `:` or `|`.

### Important limitations of the example

- **HMAC does not verify the token** and does not produce `active:true`.
- Uses the **full 256-bit digest**, URL-safe encoded solely for use as a cache key.
- `Mac` is instantiated **per computation**, because `Mac` is not thread-safe.
- A flood of very long token requests still incurs cost; **limit HTTP header/token length at the edge/server**, rather than relying only on cache hashing.
- Zeroing temporary arrays does not erase the raw token `String` or copies in framework memory.
- The example does not encrypt cache values, nor does it handle cache authorization/expiry/revocation.
- Passing a raw String as the HMAC input assumes the token was received via a **valid Bearer parser**; do not parse HTTP headers directly inside this function.

## 15. Which fields should a cache key contain?

A logical cache key might take the shape:

```text
CacheKey {
  algorithm_version: v1
  key_version:       v3
  trusted_as:        primary
  resource_server:   orders-api
  trust_partition:   region-or-tenant-policy
  policy_epoch:      orders-policy-12
  token_fingerprint: HMAC(...)
}
```

| Field | Why might it be needed? | Warning |
| --- | --- | --- |
| Algorithm/key version | Rotate algorithms/secrets without mixing keys | Do not embed raw secrets |
| Trusted AS | Avoid using metadata from another issuer | Determine from config/trust routing, not from unverified queries |
| RS/caller identity | AS may return different metadata for different callers | Bind to introspection registration |
| Audience/resource | Prevent cross-resource caching | May coincide with RS identity, but needs an explicit contract |
| Tenant/trust partition | Prevent cross-tenant metadata leakage | Unverified input tenant **does not establish trust** |
| Policy epoch | When validator/scope rules change, new keys miss | Version provided by deploy/control plane |
| HMAC fingerprint | Distinguish tokens within a partition | Do not use raw token |

**Do not use `sub` as the token-cache key**: two tokens for the same user can differ in **scope, expiration, audience, grant, Client, sender binding, or revocation state**.

**Do not use `client_id` or `scope` supplied by the Client in the request to determine the cache namespace**. They are only trustworthy when coming from AS/token validation or a verified configuration.

## 16. What should the cache value keep, and what should it omit?

Example of an appropriate cache value:

```json
{
  "issuer": "https://auth.example.test",
  "audience": ["https://orders-api.example.test"],
  "subject_ref": "orders-sub-7c2",
  "granted_scopes": ["orders.read"],
  "token_exp": 1893456000,
  "validated_policy_version": "orders-v3"
}
```

Depending on the application, an **`OAuth2AuthenticatedPrincipal`** verified by the introspector and checked by the decorator may be stored. However, do not store by default:

- Raw access tokens or refresh tokens.
- The RS's `client_secret_basic` credentials.
- Full user profile/email/phone if unnecessary.
- Original HTTP request headers, DPoP proofs, or private keys.
- Any AS response metadata that the RS is not authorized to use.
- Stack traces/HTTP client requests/responses containing tokens.

A value verified at time `t0` is only a **snapshot**; it does not prove every subsequent request still has permissions on every object. **Per-request business authorization** must be preserved, and when using sender-constrained tokens, **the proof/certificate in the current request must be checked**.

If the cache stores a principal that contains a token object or credentials inside it, the actual class/serialization must be inspected. Do not assume `OAuth2AuthenticatedPrincipal` automatically strips all credentials or sensitive metadata when serialized.

## 17. Positive TTL: bounded by exp, policy, and revocation budget

**TTL** determines **how long the cache is allowed to use an `active:true` snapshot** before needing to introspect again. Mental formula:

```text
remaining_lifetime = max(0, exp - now)

positive_ttl = min(
  configured_max_positive_ttl,
  remaining_lifetime,
  revocation_staleness_budget,
  trust_policy_limit
)
```

Example (hypothetical numbers):

| Scenario | Max TTL | Remaining token lifetime | Revoke budget | Maximum valid TTL |
| --- | ---: | ---: | ---: | ---: |
| Token has 10 minutes left | 5 s | 600 s | 5 s | **5 s** |
| Token has 3 seconds left | 5 s | 3 s | 5 s | **≤3 s** |
| Sensitive endpoint | 5 s | 600 s | 1 s | **1 s** |
| Expired token | 5 s | 0 s | 5 s | **0 s / reject** |
| Missing `exp` when required by contract | 5 s | Unknown | 5 s | **Reject token per contract** |

**`exp` is optional under RFC 7662**, so if a system wants to bound caching by expiration, there are two architecturally valid options:

1. **Require `exp` in the AS–RS contract** and reject metadata missing the field.
2. Choose a policy of **very conservative TTL or no caching** when the AS does not return `exp`, if the application still has enough other evidence to accept the token.

Do not take `expires_in` from a Client request or infer expiration by decoding the opaque string. **An expired token must not be accepted** merely because a cache entry still exists.

## 18. Read timeout and TTL: no indefinite stale-if-error

Path with cache:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Cache HMAC fingerprint
    participant A as Authorization Server
    C->>R: Bearer T1
    R->>K: key=HMAC(context,T1)
    alt Positive entry còn TTL
        K-->>R: Metadata đã xác minh
        R-->>C: Tiếp tục authorization
    else Cache miss hoặc expired
        R->>A: POST /introspect T1
        alt AS trả active=true hợp lệ
            A-->>R: Metadata
            R->>K: Cache dương bounded TTL
            R-->>C: Tiếp tục authorization
        else active=false
            A-->>R: active=false
            R-->>C: Invalid token
        else Timeout/5xx
            A--xR: Không có trạng thái mới đáng tin
            R-->>C: Verification unavailable, fail closed
        end
    end
```

**A read timeout is neither `active:false`**, nor `active:true`. If the cache has expired, **do not extend the previous `active:true` value** merely because of an AS outage.

If “stale-while-revalidate” or “stale-if-error” is requested for security results, it must undergo **separate threat-model, revocation SLO, and hard-limit evaluation**; do not copy HTTP cache semantics for public documents over to authentication.

## 19. Revocation: a hashed key does not automatically remove cached metadata

The AS revokes access token T1 at time `t_revoke`. The RS is holding:

```text
CacheKey = HMAC(K, context || T1)
Value    = active:true, scope:orders.read
TTL      = còn 2 giây
```

The HMAC **does not change at all** when a token is revoked. If a new request arrives before the cache TTL expires, the RS **may use the old snapshot** within the approved budget, unless invalidation exists.

```mermaid
sequenceDiagram
    autonumber
    participant A as AS state
    participant K as RS introspection cache
    participant R as RS request
    A->>A: Revoke T1
    R->>K: Lookup fingerprint T1
    alt Entry còn TTL
        K-->>R: Snapshot active=true cũ
        Note over R: Revocation staleness trong TTL policy
    else Entry expired / invalidated
        R->>A: Introspect T1
        A-->>R: active=false
        R->>R: Reject
    end
```

**Do not claim “hashing-based caching enables instant revocation”.** If near-instantaneous revocation is needed, consider:

- Very short positive TTL or **no caching** for sensitive endpoints.
- Authenticated AS→RS **invalidation events** with recovery.
- Adding a **grant/session security epoch** to validation/policy when an authoritative state source exists.
- Stronger online checks for high-privilege/financial actions.
- Measuring **AS commit revoke → RS finally stops accepting the token** across multiple instances/regions.

The hash key only helps **look up metadata in the cache**; it does not notify the RS that the AS token state has changed.

## 20. Negative caching: should `active:false` be cached?

**Positive cache** stores results for tokens that are still active. **Negative cache** stores results where the AS determined the token is inactive, typically to limit token-guessing traffic.

| Response/incident | Can it be cached? | Notes |
| --- | --- | --- |
| `active:true` and metadata meets RS policy | **Yes**, bounded TTL | Measure revocation staleness |
| `active:false` from a trusted AS | **Consider very short negative TTL** | Guard against issuance/replication lag; do not mix with outages |
| Token has wrong issuer/audience per RS policy | Can reject without caching | If cached, scope accurately to partition/policy version |
| AS timeout, TLS/DNS failure | **Do not cache as active/inactive** | That is a dependency error |
| AS HTTP 401/403 due to RS caller auth failure | **Do not cache token as negative** | Fix RS secret/IAM |
| Malformed HTTP introspection response | **Do not treat as active:false** | Contract violation |

**Negative cache does not itself have to store `OAuth2AuthenticatedPrincipal`**. A categorized marker “AS confirmed inactive” with a separate TTL can be used without dumping the token.

A false negative can affect user experience/Client refresh. A false positive **is more dangerous for security**, as it allows a revoked or invalid token. Therefore, positive caching requires strict control over **data source, TTL, and invalidation**.

## 21. At what point should cache expiration be anchored?

An often-overlooked detail: the AS takes 900 ms to return the introspection result. Should the RS compute the `5s` TTL **from the start of the call** or **after receiving the response**?

If the AS evaluated `active:true` at time `t_as`, metadata may already be stale before the RS receives it. A conservative option:

```text
validated_at_rs = time_after_completed_introspection
allowed_ttl = min(
  max_ttl,
  exp - now,
  revocation_budget_adjusted_for_network_and_AS_lag
)
```

**It is impossible to know the exact time the AS evaluated state without an appropriate contract/timestamp.** Therefore, an overly long TTL can **compound** AS queue/replica lag with RS cache staleness.

For strict requirements:

- The AS provides clear semantics regarding replica consistency/snapshots.
- The RS measures time spent in introspection and applies conservative policy.
- Reduce TTL when AS latency increases or switch to non-cached validation for sensitive endpoints.
- Define the revocation SLO on **observed requests**, not just cache-insert timestamps.

**Not every token should be cached with the same TTL.** Policies can vary by resource/action risk level, provided **cache keys/trust contexts and authorization remain accurate**.

## 22. Cache stampede: identical token hashes do not automatically limit concurrency

Suppose 100 requests using the same token T1 arrive during a cache miss:

```text
100 requests
  -> đều tính ra một HMAC key
  -> đều thấy cache miss
  -> 100 lần gọi AS cùng token
```

Deterministic hashing only makes them **share a key**, not automatically synchronize. To avoid a stampede, consider **single-flight/per-key loading**:

```mermaid
flowchart TD
    R[100 requests cùng token T1] --> H[Same HMAC cache key]
    H --> S{Single-flight load}
    S -->|Một loader| A[1 AS introspection call]
    S -->|Các caller còn lại| W[Wait for shared result with deadlines]
    A --> V{Result valid?}
    V -- Yes --> C[Cache metadata theo TTL]
    V -- No / error --> E[Reject/fail-closed, không tạo active giả]
    C --> W
```

**Caffeine `Cache.get(key, mappingFunction)`** can perform an atomic computation for the same key within a local cache; this is useful if the mapping function calls the AS and builds the value. However, keep in mind:

- A blocking loader can hold threads and lock per key; configure **HTTP timeouts and max in-flight requests**.
- Different instances **do not share single-flight** if the cache is local.
- Exceptions on AS timeout must **propagate**, not be converted into a positive cache entry.
- If the implementation uses separate `getIfPresent` then `put`, concurrent requests may **all hit the AS**.
- An attacker can send **many distinct tokens** to bypass per-key single-flight: a **global bulkhead/rate limit** is still required.

**Security note:** If an entry is invalidated due to revocation while an older loader is still running, the loader might **write back a stale snapshot**. A **generation/tombstone check or sufficiently conservative TTL** is needed when designing strict invalidation.

## 23. Java pattern: Caffeine cache decorator for OpaqueTokenIntrospector

With **Spring Boot 3.x / Spring Security 6.x, Java 17, Caffeine 3.x**, a standard `OpaqueTokenIntrospector` can be wrapped. The example below:

- Uses the **HMAC fingerprint** from `OpaqueTokenCacheFingerprint` in section 14.
- Separates **trusted issuer, RS, policy version, and HMAC key version** in the key.
- Calls the delegate on a miss using **Caffeine `Cache.get(key, mappingFunction)`**.
- Caches the principal only when `iss`, `aud`, and `exp` meet the **illustrative contract**.
- Sets a **per-entry TTL** not exceeding `exp` or the max TTL.
- Does not cache exceptions caused by invalid tokens, timeouts, or AS outages.

Maven/Gradle dependencies must be managed via a compatible BOM/version:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("com.github.ben-manes.caffeine:caffeine")
}
```

### Caching introspector class (abridged pattern with clear contract)

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class HashedKeyCachingIntrospector implements OpaqueTokenIntrospector {

  private record CacheKey(
      String hmacKeyVersion,
      String trustedIssuerRef,
      String resourceRef,
      String policyVersion,
      String fingerprint) {}

  private record Cached(
      OAuth2AuthenticatedPrincipal principal,
      Instant expiresAt,
      long ttlNanos) {}

  private final OpaqueTokenIntrospector delegate;
  private final OpaqueTokenCacheFingerprint fingerprints;
  private final Clock clock;
  private final Cache<CacheKey, Cached> cache;
  private final Duration maxPositiveTtl;
  private final String trustedIssuerRef;
  private final String expectedIssuer;
  private final String resourceRef;
  private final String expectedAudience;
  private final String policyVersion;
  private final String hmacKeyVersion;

  public HashedKeyCachingIntrospector(
      OpaqueTokenIntrospector delegate,
      OpaqueTokenCacheFingerprint fingerprints,
      Clock clock,
      Duration maxPositiveTtl,
      String trustedIssuerRef,
      String expectedIssuer,
      String resourceRef,
      String expectedAudience,
      String policyVersion,
      String hmacKeyVersion) {

    if (maxPositiveTtl.isZero() || maxPositiveTtl.isNegative()
        || maxPositiveTtl.compareTo(Duration.ofMinutes(1)) > 0) {
      throw new IllegalArgumentException("Unsupported cache TTL policy");
    }
    this.delegate = delegate;
    this.fingerprints = fingerprints;
    this.clock = clock;
    this.maxPositiveTtl = maxPositiveTtl;
    this.trustedIssuerRef = trustedIssuerRef;
    this.expectedIssuer = expectedIssuer;
    this.resourceRef = resourceRef;
    this.expectedAudience = expectedAudience;
    this.policyVersion = policyVersion;
    this.hmacKeyVersion = hmacKeyVersion;

    this.cache = Caffeine.newBuilder()
        .maximumSize(100_000)
        .expireAfter(new Expiry<CacheKey, Cached>() {
          @Override
          public long expireAfterCreate(
              CacheKey key, Cached value, long currentTime) {
            return value.ttlNanos();
          }

          @Override
          public long expireAfterUpdate(
              CacheKey key, Cached value, long currentTime,
              long currentDuration) {
            // Bảo thủ: không kéo dài entry cũ do update.
            return Math.min(value.ttlNanos(), currentDuration);
          }

          @Override
          public long expireAfterRead(
              CacheKey key, Cached value, long currentTime,
              long currentDuration) {
            // KHÔNG reset TTL theo mỗi lần đọc.
            return currentDuration;
          }
        })
        .build();
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
    String digest = fingerprints.fingerprint(
        trustedIssuerRef, resourceRef, policyVersion, rawToken);
    CacheKey key = new CacheKey(
        hmacKeyVersion, trustedIssuerRef,
        resourceRef, policyVersion, digest);

    // Cache.get thực hiện compute cho cùng key trong một local cache.
    Cached found = cache.get(key, unused -> loadAndValidate(rawToken));

    // Wall-clock guard bổ sung: không nhận principal sau exp
    // dù cache backend/Ticker có sai khác.
    if (!found.expiresAt().isAfter(clock.instant())) {
      cache.invalidate(key);
      throw new BadOpaqueTokenException("Token expiration policy failed");
    }
    return found.principal();
  }

  private Cached loadAndValidate(String rawToken) {
    // Delegate phải kiểm trạng thái RFC 7662 'active', và fail nếu inactive.
    OAuth2AuthenticatedPrincipal principal = delegate.introspect(rawToken);

    Object issuer = principal.getAttribute("iss");
    Object audience = principal.getAttribute("aud");
    Object rawExp = principal.getAttribute("exp");

    if (!expectedIssuer.equals(issuer) ||
        !audienceMatches(audience, expectedAudience)) {
      throw new BadOpaqueTokenException("Issuer or audience policy failed");
    }

    Instant exp = expiration(rawExp);
    Instant now = clock.instant();
    if (exp == null || !exp.isAfter(now)) {
      throw new BadOpaqueTokenException("Token expired or exp missing");
    }

    // Cap bởi exp và max policy, không đặt TTL kiểu expireAfterAccess.
    Duration remaining = Duration.between(now, exp);
    Duration ttl = remaining.compareTo(maxPositiveTtl) < 0
        ? remaining : maxPositiveTtl;
    if (ttl.isZero() || ttl.isNegative()) {
      throw new BadOpaqueTokenException("Token TTL policy failed");
    }
    return new Cached(principal, exp, ttl.toNanos());
  }

  private static boolean audienceMatches(Object value, String expected) {
    return (value instanceof String s && expected.equals(s))
        || (value instanceof Collection<?> c && c.contains(expected));
  }

  private static Instant expiration(Object value) {
    if (value instanceof Instant instant) {
      return instant;
    }
    if (value instanceof Number seconds) {
      return Instant.ofEpochSecond(seconds.longValue());
    }
    return null;
  }
}
```

**The one-minute value in the constructor is only an example guardrail**, not an OAuth standard. Production needs to choose max TTL based on **risk, `exp`, and revocation SLO**, usually much smaller.

### Do not treat this code as fully production-ready

- The pattern **requires `exp` as mandatory** even though RFC 7662 allows omitting it. This is the illustrative RS contract.
- In `expiration(Number)`, `longValue()` only applies to an **integer-second NumericDate** profile; if the AS returns fractional seconds, an exact parser/validation and range limits are needed.
- The example omits **`nbf`, token type, client binding, and user/service principal** logic, which must be added per contract.
- `principal` may contain mutable/nested attributes or sensitive metadata; production should **minimize and immutable-copy** before caching.
- **Caffeine is local-only**: single-flight and invalidation do not automatically apply to other pods.
- There is no **revocation event tombstone/generation**; a short TTL only bounds the normal staleness window.
- If the AS has **replication lag**, TTL calculation must account for **AS consistency**.
- Cancellation on HTTP call timeout and **bulkhead/global rate limiting** must be implemented at the HTTP client/operation layer.
- **PolicyVersion** must be rolled out consistently during deployment; never obtain it from an untrusted request.
- Do not reuse this class for DPoP/mTLS to **skip per-request sender proof**.

The illustrative pattern caches **verified metadata**; it does not confirm permission to read `order 42`. Route/method/object authorization must still execute.

## 24. Wiring the cache decorator into Spring Security properly

A Spring configuration can create the **standard delegate** first, then wrap it:

```java
import java.time.Clock;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OpaqueCacheConfiguration {

  @Bean
  OpaqueTokenIntrospector cachingIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String uri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String clientSecret,
      OpaqueTokenCacheFingerprint fingerprints) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);

    return new HashedKeyCachingIntrospector(
        delegate, fingerprints, Clock.systemUTC(), Duration.ofSeconds(2),
        "as-primary", "https://auth.example.test",
        "orders-api", "https://orders-api.example.test",
        "orders-token-policy-v3", "cache-key-v3");
  }
}
```

**`OpaqueTokenCacheFingerprint` must be created as a separate bean from a secret manager** with a key that does not appear in source code. The example code here assumes that bean has already been provided. If the HMAC key/metadata cache layer has not been tested, **do not deploy just because the bean compiles**.

To avoid confusing multiple security chains, it can be registered explicitly:

```java
@Bean
SecurityFilterChain apiChain(
    HttpSecurity http,
    OpaqueTokenIntrospector cachingIntrospector) throws Exception {
  return http
      .securityMatcher("/api/**")
      .authorizeHttpRequests(auth -> auth
          .requestMatchers("/api/orders/**")
              .hasAuthority("SCOPE_orders.read")
          .anyRequest().denyAll())
      .oauth2ResourceServer(oauth2 -> oauth2
          .opaqueToken(opaque -> opaque
              .introspector(cachingIntrospector)))
      .build();
}
```

This is **wiring-only code**; it requires `HttpSecurity`, `SecurityFilterChain` imports and appropriate Spring dependencies; production must also configure **route matching, CSRF per application type, stateless sessions, and chain fallback**.

**Do not create a `RestTemplate` with timeouts and assume the decorator uses it.** The delegate HTTP introspector must have **connect/read/total timeouts, TLS/Client authentication, and max in-flight** configured and verified in integration tests.

## 25. Caffeine expire-after-write, expire-after-access, or custom Expiry?

| Mechanism | Behavior | Assessment for positive introspection cache |
| --- | --- | --- |
| `expireAfterWrite(TTL)` | Entry expires a duration after write | Simple if TTL is fixed and always ≤ remaining token lifetime |
| `expireAfterAccess(TTL)` | Every cache read can extend TTL | **Dangerous** if it lets a token live past `exp`/revoke budget |
| Per-entry custom `Expiry` | TTL calculated from `exp` and policy | Suitable when tokens have varying remaining lifetimes |
| `refreshAfterWrite` | Can refresh on read per policy | Requires extreme caution regarding **stale entries on refresh failure** |
| No cache | Introspect every request | Suitable for endpoints needing near-instant revocation or disallowed by policy |

If using `expireAfterWrite(5s)` for a token with only `2s` left, the RS must have an **`exp` guard** on every hit; do not rely on the 5s cache TTL alone. **Per-entry Expiry** reduces errors, but contract and time checks are still needed.

**Do not use `expireAfterAccess` as “increasing hit ratio with no side effects”**. A continuously accessed token could stay cached forever without a hard deadline; that breaks revocation guarantees.

**Cache eviction** due to `maximumSize`, memory pressure, or node restarts only drops entries (usually causing a cache miss), and **must never produce a false cache hit**.

## 26. Key rotation: what is the impact of changing the HMAC key?

Suppose the RS uses `K_cache_v3` and wants to switch to `K_cache_v4`:

```text
Same raw token T1:
  HMAC(K_v3, context || T1) = digest_A
  HMAC(K_v4, context || T1) = digest_B

digest_A != digest_B
```

Old entries under v3 **will not be found automatically when the RS computes v4**, so they become **cache misses**, increasing AS load during rollout. A simple and conservative strategy:

1. AS/RS capacity planning accounts for increased **introspection QPS** while the cache is cold.
2. The secret manager supplies v4 to the right RS without logging the raw key.
3. Rolling rollout of RS instances computing v4 cache keys; **do not fall back to raw tokens or v3 indefinitely**.
4. Invalidate/flush the old cache or let its short TTL expire and purge per lifecycle.
5. Verify all pods use the right key/version and policy.
6. Revoke v3 from places where it is no longer needed; audit any copies remaining on nodes/dumps.

**Bounded dual-read** can be supported in some architectures, but it adds complexity, risk of accepting entries under old policies/keys, and overhead of protecting two keys. **Do not assume dual-read is necessary**; with a short TTL, a cold-cache rollout is usually simpler and lower risk.

If the HMAC key **is compromised**, rotating the key is not enough if an attacker also has permission to **read/modify cached principals** or **read raw token HTTP logs**. Investigate according to the scope of compromise and prevent cache poisoning.

## 27. Invalidation by token ID and the problem of not knowing the raw token

A revocation event might be published by the AS:

```json
{
  "event_type": "access_token_revoked",
  "issuer_ref": "as-primary",
  "token_reference": "random-publication-safe-ref-17",
  "state_version": 81
}
```

**This is an illustrative internal system schema, not a mandatory standard payload of RFC 7009/7662.**

If the cache key is `HMAC(K_RS, rawToken)`, the AS **typically does not have K_RS and cannot compute the fingerprint directly** from an event containing only a token reference. Proper implementations require a designed **mapping/index**:

- On successful introspection, the AS returns a **stable non-secret token identifier** per contract; the RS maintains a **secondary index tokenRef → list of cache keys** within the appropriate partition.
- The AS publishes invalidations by **grant/session/security epoch**; the RS checks the epoch before using an entry (requires an authoritative epoch source).
- The AS sends a **securely agreed invalidation key** between AS/RS; disclosure permissions must be evaluated and raw tokens must not be placed on the message bus.
- If there is no reliable event/index, using a **short TTL** is the practical bound on stale acceptance.

**Do not send raw bearer tokens onto Kafka/event bus/logs just so every RS can compute HMAC cache keys itself.** When invalidation is needed, design **opaque references that cannot be used to access APIs**, RBAC on event streams, and idempotent consumers.

### Critical race: invalidation before an old loader writes to cache

```text
t0: RS bắt đầu introspect T1
t1: AS trả active:true nhưng response đang trên đường về
t2: AS revoke T1 và gửi invalidation
t3: RS xóa cache entry (nếu có)
t4: Response t0 đến, loader ghi active:true vào cache
```

To achieve strict revocation SLOs, **simple deletion is not enough**. Consider **monotonic state versions/generations, tombstones until token expiry, idempotent event ordering, or state checks upon publication**, and measure end-to-end. Without such a protocol, **short TTLs/no caching** are needed within the approved budget.

## 28. Local cache vs. distributed cache: choose by threat model

| Option | Advantages | Risks / controls needed |
| --- | --- | --- |
| **Local Caffeine per pod** | Low latency, no network cache dependency | Invalidation/eviction not synchronized across pods |
| **Redis/shared cache** | Shared hit ratio, central invalidation | Network outage, cache write poisoning, ACL/TLS, raw value serialization |
| **Two-level L1/L2** | Reduces QPS to L2/AS | Two layers of TTL/invalidation, complex stale propagation |
| **No cache** | Simplest revocation semantics | AS latency/load, availability dependency |

With a distributed cache:

- Grant **read/write permissions** only to the right workloads/trust domains; isolate namespaces.
- **TLS/authentication**, network segmentation, encryption at rest/backups if needed.
- Bound **entry size, total memory, eviction, and TTL** at the backend, not relying solely on app timers.
- Protect **cache value integrity**: anyone with write permission can forge principals/authorities.
- Use **structured context keys** and policy versions to avoid mixing ASs/tenants.
- **Do not assume synchronous cross-region replication** or that invalidation events always arrive in order.
- Have a **fail-closed** strategy if the distributed cache fails and the AS cannot verify.

**The cache is a temporary security decision store.** If an attacker gains Redis write access and injects `SCOPE_admin` into a value, the HMAC cache key does not prevent forged results. The HMAC fingerprint protects against **recovering the raw token from the key**, not **MAC-signing the value**.

## 29. Multi-issuer, multi-RS, and principal collision

For example, two issuers both return `sub="user-42"`:

```text
Issuer A, token TA:
  sub=user-42, aud=orders-api, scope=orders.read

Issuer B, token TB:
  sub=user-42, aud=billing-api, scope=billing.read
```

If the cache key were just `"user-42"`, requests with token TB could mistakenly receive TA's principal/authorities. This is **cross-token/cross-resource identity mix-up**.

Better:

```text
CacheKey(TA) = (
  trusted_issuer_A, orders-api, policy_v3, HMAC(K_A, TA)
)

CacheKey(TB) = (
  trusted_issuer_B, billing-api, policy_v2, HMAC(K_B, TB)
)
```

**The token key must be based on the raw token**, and the **identity namespace** must be preserved in metadata when used for ownership checks. `getName()` may simply be `sub` for convenience in Spring, but the business database still needs **issuer + tenant + subject** per contract.

Do not let the Client pick `trusted_issuer_A` by sending an `iss` in a query when that determines the cache partition/trust. **Routing must have an authoritative source before cache lookup**; if undetermined, do not use a shared cache to “try which key hits”.

## 30. Error handling: a cache miss must not turn into `active:true`

A cache fingerprint can be computed successfully even when the token is completely invalid:

```text
Raw token = "guessed_random_input"
HMAC(raw token) = valid-looking 256-bit digest
Cache miss = true
```

**This is not proof of authentication.** Only when the AS confirms the token is active and the RS validates metadata does a positive cache value exist.

| AS/RS outcome | Cache action | HTTP/API interpretation |
| --- | --- | --- |
| `active:true`, valid iss/aud/exp | May cache short TTL | Continue authorization |
| `active:false` | Do not positive-cache; negative-cache per policy | Invalid token, typically 401 |
| Wrong audience/issuer | Do not create a valid principal | Invalid token/policy failure |
| Missing `orders.read` | May have an authenticated token, but route denied | Typically 403 |
| Wrong object owner/tenant | Not a cache-key error | Business authorization denied |
| AS timeout/read error | Do not cache as active/inactive | Verification unavailable; fail closed |
| AS HTTP 401/403 due to RS caller secret | Do not treat user token as revoked | Dependency/config incident |
| Distributed cache failure | Try AS if possible, still bounded deadline | Do not skip verification |
| HMAC key unreadable/invalid | Do not fall back to raw token key | Fail startup or fail secure |
| Cache serialization/deserialization error | Do not trust corrupted data | Invalidate and re-validate if possible |

A very dangerous bug:

```java
// SAI: chỉ cần có fingerprint là cho request qua.
// if (!cache.containsKey(fingerprint)) {
//   cache.put(fingerprint, ALLOW_ALL_PRINCIPAL);
// }
```

During an AS outage, the HTTP response may be designed to return **503** instead of `401 invalid_token` so Clients do not refresh/logout mistakenly. However, **Spring does not automatically guarantee all timeouts map to 503**; exception classification, handlers, and version-specific integration tests are required.

**Do not catch all exceptions in the mapping function and return a “guest/admin” principal**. Exceptions must fail the cache load and protected APIs must not allow entry into the Controller.

## 31. Performance: computing HMAC is fast, but cache misses still have a cost

The cost of computing HMAC-SHA-256 on a typical token is tiny compared to **network introspection**. Still, hashing is not free:

- Must encode token/context and compute MAC on **every request**.
- Overly long tokens cause CPU/memory overhead; bound input length.
- Local caches incur eviction and **hash key allocation/GC**.
- Cache misses trigger TLS/network AS calls; this is usually the bottleneck.
- Partitioning too finely by policy/region reduces hit ratio.
- Rotating the HMAC key temporarily leaves the cache cold.
- Single-flight helps for the same token; **it does not reduce load from thousands of distinct tokens**.

Hypothetical load example:

```text
Ingress = 1.000 requests / second
Cache hit ratio = 80%
Estimated introspection miss calls = 200 / second

Sau HMAC key rotation:
  hit ratio tạm giảm còn 10%
  estimated introspection calls = 900 / second
```

This is an **illustrative calculation** with a steady request rate; it excludes retries, in-flight retries, cache prefetch, or token cardinality. The AS must be able to withstand the **cold-cache spike**, or the RS needs rolling rollouts/concurrency limits.

### Little's Law and AS call concurrency

With a cache miss rate of `200/s` and an average AS response of `100 ms`:

```text
Average introspection in-flight ≈ 200/s * 0.1s = 20 calls.
```

If the AS slows down to `800 ms`, in-flight approaches `160 calls` at the same miss rate. Bounded pools/bulkheads and total deadlines are needed; **do not increase cache TTL beyond the revocation budget** just to reduce load.

**Caffeine maximumSize** is a relative hard bound per eviction policy, not a guarantee that all objects are the same size. Measure the **heap footprint of cached principals**, not only the entry count.

## 32. Testing HMAC: determinism, domain separation, key rotation

JUnit 5 example testing `OpaqueTokenCacheFingerprint` from section 14:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.security.SecureRandom;
import org.junit.jupiter.api.Test;

class OpaqueTokenCacheFingerprintTest {

  private static byte[] randomKey() {
    byte[] key = new byte[32];
    new SecureRandom().nextBytes(key);
    return key;
  }

  @Test
  void sameTokenAndContextProduceSameFingerprint() {
    var fp = new OpaqueTokenCacheFingerprint(randomKey());

    String a = fp.fingerprint("as-a", "orders-api", "p3", "opaque-T1");
    String b = fp.fingerprint("as-a", "orders-api", "p3", "opaque-T1");

    assertEquals(a, b);
    assertFalse(a.contains("opaque-T1"));
  }

  @Test
  void differentTokenOrTrustContextDoesNotReuseKey() {
    var fp = new OpaqueTokenCacheFingerprint(randomKey());

    String a = fp.fingerprint("as-a", "orders-api", "p3", "opaque-T1");
    String b = fp.fingerprint("as-a", "orders-api", "p3", "opaque-T2");
    String c = fp.fingerprint("as-b", "orders-api", "p3", "opaque-T1");
    String d = fp.fingerprint("as-a", "billing-api", "p3", "opaque-T1");
    String e = fp.fingerprint("as-a", "orders-api", "p4", "opaque-T1");

    assertNotEquals(a, b);
    assertNotEquals(a, c);
    assertNotEquals(a, d);
    assertNotEquals(a, e);
  }

  @Test
  void differentHmacKeyVersionChangesFingerprint() {
    var oldFp = new OpaqueTokenCacheFingerprint(randomKey());
    var newFp = new OpaqueTokenCacheFingerprint(randomKey());

    assertNotEquals(
        oldFp.fingerprint("as-a", "orders-api", "p3", "opaque-T1"),
        newFp.fingerprint("as-a", "orders-api", "p3", "opaque-T1"));
  }

  @Test
  void tokenValueIsCaseSensitive() {
    var fp = new OpaqueTokenCacheFingerprint(randomKey());

    assertNotEquals(
        fp.fingerprint("as-a", "orders-api", "p3", "Opaque_AbC"),
        fp.fingerprint("as-a", "orders-api", "p3", "Opaque_aBc"));
  }
}
```

**The test above does not mathematically prove collision resistance.** It checks several basic invariants of the implementation. Do not log/print keys or raw production tokens in tests. For unit tests, use **keys generated at test runtime**, do not hardcode real secrets.

### What risk does hash injection test?

An attacker can send a very long string via the Authorization header. HMAC must process the entire input before cache lookup, creating CPU/memory load. Enforce **max HTTP header/token length** per AS contract at the edge and container, and test that caps are not exceeded. **Do not mitigate by hashing only the first 12 characters** because that easily mixes tokens.

## 33. Unit testing the decorator: hit/miss, inactive, and expiry

Testing cache logic does not require a real AS in all cases. A fake delegate can return a predefined principal:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class HashedKeyCachingIntrospectorTest {
  @Test
  void cacheHitAvoidsSecondIntrospection() {
    AtomicInteger calls = new AtomicInteger();
    OpaqueTokenIntrospector delegate = token -> {
      calls.incrementAndGet();
      return new DefaultOAuth2AuthenticatedPrincipal(
          "orders-sub-7c2",
          Map.of(
              "iss", "https://auth.example.test",
              "aud", List.of("https://orders-api.example.test"),
              "exp", Instant.now().plusSeconds(60),
              "sub", "orders-sub-7c2",
              "scope", "orders.read"),
          List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
    };

    byte[] secret = new byte[32];
    new SecureRandom().nextBytes(secret);

    var cached = new HashedKeyCachingIntrospector(
        delegate,
        new OpaqueTokenCacheFingerprint(secret),
        Clock.systemUTC(),
        Duration.ofSeconds(2),
        "as-primary", "https://auth.example.test",
        "orders-api", "https://orders-api.example.test",
        "policy-v3", "cache-key-v3");

    OAuth2AuthenticatedPrincipal p1 = cached.introspect("opaque-T1");
    OAuth2AuthenticatedPrincipal p2 = cached.introspect("opaque-T1");

    assertEquals("orders-sub-7c2", p1.getName());
    assertEquals(p1.getName(), p2.getName());
    assertEquals(1, calls.get());
  }

  @Test
  void inactiveExceptionMustNotBecomePositiveCacheEntry() {
    AtomicInteger calls = new AtomicInteger();
    OpaqueTokenIntrospector inactive = token -> {
      calls.incrementAndGet();
      throw new BadOpaqueTokenException("Inactive test token");
    };

    byte[] secret = new byte[32];
    new SecureRandom().nextBytes(secret);
    var cached = new HashedKeyCachingIntrospector(
        inactive, new OpaqueTokenCacheFingerprint(secret),
        Clock.systemUTC(), Duration.ofSeconds(2),
        "as-primary", "https://auth.example.test",
        "orders-api", "https://orders-api.example.test",
        "policy-v3", "cache-key-v3");

    assertThrows(BadOpaqueTokenException.class,
        () -> cached.introspect("opaque-inactive"));
    assertThrows(BadOpaqueTokenException.class,
        () -> cached.introspect("opaque-inactive"));
    assertEquals(2, calls.get());
  }
}
```

**The example test uses a fake delegate**, so it does not prove that a real AS receives Basic credentials/HTTPS or that HTTP `active:false` is handled properly by the Spring delegate. It verifies that the decorator **does not cache exceptions as principals**, and that a token hit within TTL does not invoke the delegate a second time.

To test TTL accurately, inject a **controllable test Clock and Caffeine Ticker**; do not use `Thread.sleep(2000)` in unit tests, which makes CI slow/flaky. A test right after `exp` expires must strictly reject even if the cache entry still exists due to clock/ticker differences.

### Additional negative unit tests are required

- Wrong `iss`/`aud`, missing `exp`, expired token.
- Two different raw tokens with the same `sub` must not share a cache entry.
- Same token with a different policy version must miss.
- Different HMAC key version must miss/evict.
- Unintentionally altered metadata in a cache entry must not be misused.
- Concurrent calls for one key have a controlled number of delegate invocations.
- An AS outage does not create an `active:true` entry.

## 34. Integration testing: through the Spring filter and a real stub AS

**Spring Security Test `opaqueToken()`** can create a mock principal to test route authorization, but **does not prove HTTP introspection or HMAC cache keys**. End-to-end tests must send real HTTP Bearer requests through the filter chain to a **test AS**.

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP test client
    participant F as Spring Bearer filter
    participant H as HMAC cache decorator
    participant C as Caffeine
    participant A as Stub AS introspection
    participant Z as Orders authorization
    T->>F: GET /api/orders/42 + Bearer test-T1
    F->>H: introspect(test-T1)
    H->>C: GET HMAC(context,test-T1)
    C-->>H: Miss
    H->>A: POST /introspect + RS caller credential
    A-->>H: active=true, iss, aud, scope, sub, exp
    H->>C: Store bounded validated principal
    H-->>F: Principal and authorities
    F->>Z: Evaluate scope + object policy
    Z-->>T: Allow only if ownership permitted
    T->>F: Repeat same Bearer within TTL
    F->>H: introspect(test-T1)
    H->>C: GET same HMAC key
    C-->>H: Hit
    H-->>F: Trusted cached principal
```

Verify:

1. Real `Authorization: Bearer test-T1` HTTP request, not just the `opaqueToken()` post-processor.
2. The AS stub receives a `POST` form `token=test-T1`; RS credentials match the test profile.
3. The AS returns valid `active:true`, `iss`, `aud`, `scope`, `sub`, and `exp`.
4. Two requests with the same token within TTL produce **one AS call** (if serial and cache is local).
5. Token `test-T2` with a different raw value but the same `sub` produces another AS call.
6. After TTL, requests must introspect again; if `active:false`, it must be blocked.
7. AS timeout when cache has expired → **fail closed**, do not reuse stale values.
8. Wrong audience/issuer/expired tokens must not be positive-cached.
9. Logs/traces/Redis key inspection contain no raw bearer tokens/RS secrets.
10. Codebases with multiple `SecurityFilterChain`s must confirm that **the right caching introspector bean** is used.

When the AS returns `exp` in tests, generate a **future timestamp at test runtime**, avoiding hardcoded timestamps that expire as years pass. If tests need to simulate a revoked state, have the stub return `active:false` after cache expiration/invalidation.

**Do not run tests that intentionally flood a production AS**; use WireMock/mock HTTP servers or a managed test AS environment.

## 35. Test matrix: hash keys, TTL, permissions, and fault tolerance

| ID | Scenario | Expectation |
| --- | --- | --- |
| H01 | Same token/context/secret version | Same HMAC fingerprint |
| H02 | Different token, same subject | Two different fingerprints and two different cache entries |
| H03 | Same token, different issuer context | Do not reuse metadata across issuers |
| H04 | Same token, different RS/audience | Do not use cached metadata from another API |
| H05 | Policy epoch changes | New key misses, new policy is applied |
| H06 | HMAC key version changes | New key misses, no fallback to raw token |
| H07 | Token changes case | Do not normalize/mix token strings |
| H08 | Raw token exceeds policy length | Bounded before causing CPU/memory DoS |
| H09 | Hash key appears in cache diagnostics | No raw access token |
| H10 | AS returns `active:true` with valid issuer/aud/exp | May positive-cache with bounded TTL |
| H11 | AS returns `active:false` | Do not create a positive principal |
| H12 | AS returns HTTP 200 missing `active` | Contract violation, fail closed |
| H13 | AS HTTP 401 due to RS caller secret | Do not cache as inactive user token |
| H14 | AS timeout/HTTP 5xx | Do not cache false active; fail closed |
| H15 | Token reaches `exp` before max TTL | Reject/expire cache exactly at token expiration |
| H16 | `exp` missing when required by RS contract | Reject, do not infer from raw token |
| H17 | Positive entry TTL expires and AS outage | Do not reuse stale `active:true` |
| H18 | Positive entry evicted early from cache | Call AS again, do not auto-allow |
| H19 | Concurrent same token on one pod | Single-flight / bounded AS load |
| H20 | Concurrent many different tokens | Global rate/bulkhead is not exceeded |
| H21 | HMAC secret fails to load on startup | Do not run with raw key/weak default |
| H22 | HMAC secret is 16 bytes or truncated | Reject non-compliant secret |
| H23 | Key rotation during rolling deployment | Do not accept entries with wrong version; AS withstands cold cache |
| H24 | Token revoked, cache still within TTL | Staleness within approved budget |
| H25 | Revoke event arrives during cache load | Do not overwrite with old entry when contract requires strict invalidation |
| H26 | Revoke event lost or out of order | Reconciliation/tombstone/TTL protects SLO |
| H27 | Redis value modified without authorization | Detected/governed via ACL/integrity, do not blindly grant access |
| H28 | Redis unavailable and AS available | Revalidate online within budget |
| H29 | Redis unavailable and AS unavailable | Fail closed |
| H30 | Wrong issuer/aud even with `active:true` | Reject, do not positive-cache |
| H31 | Token has `orders.read` but different object owner | 403/404 per business policy |
| H32 | DPoP-bound token but request lacks proof | Deny despite cache hit |
| H33 | mTLS-bound token but wrong certificate | Deny despite cache hit |
| H34 | Two tenants with the same `sub` | Do not mix identities or business data |
| H35 | Actuator/APM/logging enabled | Do not leak raw tokens/HMAC keys/excess cache values |
| H36 | Spring Security `opaqueToken()` test post-processor | Does not count as evidence of real HTTP caching/introspection |

**Minimum required test suite**: H01–H06, H10–H17, H23–H25, H28–H32. The remaining tests depend on architecture but are very useful when using distributed caching, DPoP/mTLS, or multiple issuers.

**Deterministic HMAC cannot substitute for permission testing**: even if H01–H09 all PASS, the cache can still be dangerous if H24 (revocation), H30 (wrong audience), or H31 (object owner) FAIL.

## 36. Privacy and observability: do not turn fingerprints into a global tracking identifier

Hashed keys help keep raw Bearer tokens out of cache keys, but a **stable, repeatable** digest can become a **tracking identifier**:

```text
08:00 RS A sees fingerprint X
08:10 RS A sees fingerprint X
=> cùng token đã xuất hiện tại RS A trong phạm vi key/version.
```

If every RS uses **the same HMAC key and domain/context**, a party with read access to multiple logs/caches can correlate activity of the same token. Therefore:

- Separate **cache keys** from **telemetry identifiers**, using separate HMAC keys/domains.
- Maintain an **RS/resource-specific namespace**; do not export a global fingerprint to SIEM without purpose.
- Limit **logging fingerprints**; usually aggregate cache hits/misses suffice.
- Enforce **TTL/retention** and IAM on metadata containing `sub`, `client_id`, `scope`, `aud`.
- Do not use raw fingerprints as **Prometheus/Micrometer labels** (cardinality and linkability).
- Restrict **debug cache inspection/Actuator endpoints**, heap dumps, and distributed cache admin UIs.
- Assess correlation possibilities via **IP, Client, timestamps, and object IDs** even after the token is pseudonymized.

Examples of credential-free metrics:

| Application metric (illustrative) | Purpose |
| --- | --- |
| `introspection_cache_hit_total` | Cache hit count by RS/trust partition |
| `introspection_cache_miss_total` | Cache misses and QPS to AS |
| `introspection_cache_evictions_total` | Measure memory pressure |
| `introspection_positive_entries` | Positive entry count within bounds |
| `introspection_validation_failed_total` | Active/issuer/aud/exp failures by reason class |
| `introspection_as_timeout_total` | Dependency outage, do not treat token as inactive |
| `introspection_concurrent_load_total` | Single-flight/bulkhead pressure |
| `introspection_cache_key_version` | Identify rollout version (non-sensitive metadata) |
| `revocation_commit_to_enforced_ms` | Measure latency to block a token after revocation |

The names above **are not mandatory Spring/Micrometer built-ins**. Ensure metric tags have low cardinality such as **RS, trusted issuer alias, region, policy version, outcome category**, without putting raw tokens/`sub`/emails/HMAC keys into labels.

### Distinguishing cache keys from audit identity

A token-based fingerprint **is not `sub`**, **is not the principal name**, and cannot replace issuer/tenant-scoped identity mapping. If the cache fingerprint is used as an order's owner ID, a user with a new token will be treated as a different person; if the principal name is used as the token cache key, two tokens with different scopes get mixed up. **Separate security data according to its proper purpose.**

## 37. Case study: orders-api from raw token key to HMAC cache key

A hypothetical platform:

- **Spring Boot 3.x / Spring Security 6.x** running 6 pods across 2 regions.
- `orders-api` uses opaque access tokens from AS `https://auth.example.test`.
- Each request calls `/introspect` on a cache miss; the AS authenticates the RS caller separately.
- API `GET /api/orders/{id}` requires `orders.read`, valid audience/issuer, and ownership.
- Maximum token lifetime is 10 minutes; `orders-api`'s revocation staleness budget is **5 seconds**.
- Planned positive TTL is **2 seconds**, using **local Caffeine per pod**.
- HMAC key has **256 bits of entropy**, dedicated to production `orders-api`, version v3.

### Phase A — current raw cache

```java
// Legacy, cần thay:
Map<String, OAuth2AuthenticatedPrincipal> cacheByRawToken;
```

Problem: debug dumps and heap diagnostics can expose **raw bearer credentials**.

### Phase B — context-bound HMAC key

```text
CacheKey {
  trustedIssuer: as-primary,
  rs: orders-api,
  policy: orders-v3,
  hmacKeyVersion: v3,
  fingerprint: HMAC(K_orders_cache_v3, context || rawToken)
}

CacheValue {
  validatedPrincipal: minimal claims,
  exp: token expiration,
  ttl: <= 2s
}
```

The system adds an `OpaqueTokenIntrospector` decorator:

1. The cache key is derived via HMAC; raw tokens are not passed into the cache API.
2. Misses call the AS; `active:false` does not create a principal.
3. `active:true` is cached only after checking **issuer, audience, exp**.
4. Routes check the `SCOPE_orders.read` authority.
5. Services match owner/tenant against **issuer-scoped subject identity**, not relying on scope alone.
6. Cache values do not contain raw tokens, emails, or refresh tokens.
7. Timeouts after TTL → fail closed, do not retain stale positives.

### Phase C — testing revocation and outage

```text
t0: AS trả active:true cho T1.
t1: RS cache T1 với TTL <=2s.
t2: AS revoke T1.
t3: Có thể còn cache hit trước TTL hết, theo budget đã duyệt.
t4: Cache hết TTL -> AS trả active:false -> RS reject.
t5: Nếu AS timeout thay vì phản hồi -> RS vẫn reject.
```

**Do not call HMAC a “token revocation mechanism”.** The revocation mechanism is **AS state + introspection/invalidation + TTL policy**; HMAC only changes how the RS names cache entries.

### Phase D — rotating HMAC key v3→v4

The new deployment computes a different fingerprint, leading to a cold cache. The team needs to:

- Monitor `introspection_cache_miss_total` and AS p99/5xx.
- Limit concurrent introspections, avoiding retry storms.
- Confirm all pods use key v4 from the secret manager.
- Do not fall back to raw token keys, nor perform indefinite dual-reads of v3.
- Do not slow down revocation beyond 5 seconds just to preserve hit ratio.

### Lessons from the case study

The system **protects cache keys better** but must still protect **cache values, cache write permissions, the HTTP introspection path, the HMAC key, and business authorization**. Reducing raw Bearer token exposure **does not replace security architecture**.

## 38. Common mistakes

1. **“A token hash is a new token that can be sent in the Authorization header.”** No: a hash is only a cache lookup identifier.
2. **“Using SHA-256/HMAC means no metadata can ever be leaked.”** No: cache values and logs can still leak.
3. **“HMAC lets us verify tokens ourselves without the AS.”** No: the AS/introspection holds the token state.
4. **“Hashing a token is proof of `active:true`.”** No: any random raw token can be hashed.
5. **“Use `String.hashCode()` instead of SHA-256 for speed.”** Wrong: non-cryptographic, collision risk.
6. **“Truncating the first 10 characters of a token is a secure fingerprint.”** Wrong: prefix leak/collisions.
7. **“Base64 of the token is already a hash.”** No: Base64 can be decoded.
8. **“Tokens are case-insensitive.”** Wrong: Bearer token values must be preserved intact.
9. **“Adding a random salt per request will still hit the cache.”** No: the key will change.
10. **“Argon2/password hashing is needed for every token cache request.”** No if the token has high entropy; easily becomes a CPU DoS.
11. **“Unkeyed SHA-256 always prevents brute-forcing weak tokens.”** No: token entropy is a separate requirement.
12. **“The HMAC key can share the JWT signing key.”** Should not: key/domain separation.
13. **“Changing the HMAC key revokes access tokens.”** No: it only changes cache keys.
14. **“A single fingerprint shared across all issuers/resources is better because of a higher hit ratio.”** Dangerous: cross-resource/tenant confusion.
15. **“If the Client sends `iss`, use it to select the AS/cache partition.”** Do not trust input before verification.
16. **“Caching by `sub` saves more keys.”** Wrong: tokens can differ in scope/aud/expiry.
17. **“`active:false` is a network error so retry until it becomes true.”** No: that is a state response.
18. **“On AS timeout, cache `active:false` for a long time to reduce QPS.”** Wrong: creates negative state without evidence.
19. **“On AS timeout, extend `active:true` indefinitely.”** Wrong: fail-open and breaks revocation.
20. **“`expireAfterAccess` is suitable for every auth cache.”** No: resetting TTL on hit can prolong token acceptance.
21. **“A 10s cache TTL is safe for a token with 2s left.”** Not without enforcing a hard exp.
22. **“Hashed keys automatically synchronize revocation events across pods.”** No: separate invalidation/consistency is required.
23. **“Deleting the entry is enough to prevent all revocation races.”** No: an old loader can write back stale metadata.
24. **“With hashed keys, Redis write access does not matter.”** Wrong: attackers can forge cache values/authorities.
25. **“A cache hit automatically permits calling any order.”** No: route/object authorization runs per request.
26. **“A previous request's DPoP/mTLS proof can be reused on a cache hit.”** Wrong: sender proofs are request-specific.
27. **“Logging every token's HMAC digest to metrics is harmless.”** No: linkability/cardinality.
28. **“Rotating the HMAC key does not affect AS load.”** No: cold-cache spike.
29. **“Caffeine `getIfPresent` followed by `put` automatically single-flights.”** No: concurrent misses can call the AS multiple times.
30. **“Spring caches opaque introspection like this Java snippet by default.”** Do not assume so; caching is an application-designed component.
31. **“MockMvc `opaqueToken()` already thoroughly tests the HMAC cache.”** No: the helper may bypass the introspector.
32. **“Using the hash key as the principal name will stay stable across refreshes.”** No: new access tokens have different digests.

## 39. Production checklist and runbook when the cache encounters incidents

### 39.1. Pre-release checklist

| Check | Required evidence |
| --- | --- |
| Are tokens generated with sufficiently strong entropy? | AS token-generation policy and tests |
| Are raw bearer tokens excluded from cache keys? | Code review, synthetic cache dump |
| Do fingerprints use a cryptographic hash/HMAC? | Implementation/algorithm tests |
| Are `String.hashCode()` and truncated prefixes avoided? | Static review, negative tests |
| Does the HMAC key have sufficient entropy and differ from other secrets? | Secret manager policy/key inventory |
| Are keys separated per environment/RS? | IAM/secret references, domain tests |
| Is the HMAC input deterministic and length-prefixed? | Tests with identical inputs and context delimiters |
| Are raw tokens not lowercased/trimmed? | Token case-sensitivity tests |
| Do keys have issuer/resource/policy partitioning? | Cross-issuer/cross-RS tests |
| Is trust context never taken from unverified Clients? | Routing/security review |
| Have cached values passed `active:true` + contract checks? | AS/RS integration tests |
| Are required `iss`/`aud`/`exp` checked? | Wrong/missing metadata negatives |
| Can authorities never self-escalate? | Scope downgrade/elevation tests |
| Are token types and user/service distinguished? | Refresh-token confusion tests |
| Is positive TTL ≤ exp and revocation budget? | Expiry/Ticker tests and runtime measurements |
| Is indefinite stale-if-error avoided? | AS outage tests |
| Does negative caching avoid mixing in timeouts? | AS inactive vs timeout tests |
| Does Caffeine have max size, loader timeout, and single-flight? | Concurrency tests |
| Do bulkheads/rate limits prevent random-token floods? | Load/fault injection |
| Do revocation events have auth/ordering/tombstones if needed? | End-to-end revoke race tests |
| Does multi-pod invalidation/TTL have a measurable SLO? | Region-wide tests |
| Does the shared cache have RBAC/TLS/integrity? | Infrastructure penetration/config review |
| Does HMAC key rotation avoid overloading the AS? | Canary/cold-cache load test |
| Are cache values minimized and protected? | Data mapping/privacy review |
| Are raw tokens/keys kept out of logs and tokens out of metric labels? | SIEM/APM/Actuator trace inspection |
| Are DPoP/mTLS proofs still checked on every request? | Sender-binding negative tests |
| Does route/method/object authorization still run? | Cross-user/tenant tests |
| Are timeouts and fail-closed configured when AS is unavailable? | Stub AS fault injection |
| Does Spring use the right custom introspector bean? | Filter-chain HTTP integration |
| Are an owner and a rollback policy that does not open access defined? | Architecture/runbook sign-off |

**Do not mark PASS with the assertion “caching is enabled”.** Every control needs evidence of **threat model, implementation, and tests**.

### 39.2. Runbook if cache keys or metadata are leaked

**Scenario A — only fingerprints leaked, no raw tokens leaked:**

1. Confirm the scope of **cache partition, timeframe, retention, and reader permissions**.
2. Check whether attackers can correlate traffic or guess weak tokens.
3. If the HMAC key remains secret and token entropy is strong, **the digest is not directly a bearer credential**; still address privacy/linkability and metadata disclosure.
4. Close the log/dump exposure surface, reduce retention, and update IAM.
5. Consider rotating the HMAC key per threat model; **do not claim all access tokens are revoked** merely by rotating the key.

**Scenario B — HMAC key and/or cache values leaked:**

1. Revoke access to the leak source; determine whether attackers had **read or write** access to the cache.
2. If write access existed, treat **cache poisoning/forged authorities** as high risk; isolate/flush the cache safely.
3. Rotate the key via secret manager, invalidate the old namespace, and canary the cold cache.
4. Review **AS introspection QPS, TLS/RS caller credentials, and token-state integrity**.
5. Investigate leaked `sub`/scope/aud/tenant metadata and privacy obligations.
6. If **raw bearer tokens** were also leaked, handle **token/grant revocation** separately per AS policy; hash key rotation **is not enough**.

**Scenario C — cache is stale after a token has been revoked:**

1. Measure the **AS revoke commit timestamp** and the last request accepted by the RS.
2. Check **positive TTL, AS replica lag, event invalidation, and tombstone/loader races**.
3. If staleness exceeds SLO, lower TTL/disable caching on sensitive routes and fix consistency.
4. Do not increase TTL just to avoid read timeouts; distinguish **token state** from **AS availability**.
5. Run multi-pod/multi-region regression tests after fixing.

### 39.3. Operating when the cache is unexpectedly cleared

A deployment/rotation campaign can leave caches cold simultaneously. This is an availability issue, **not a reason to skip token verification**:

```text
On cache cold:
  -> admission/rate-limit incoming requests
  -> bounded AS introspection calls
  -> timeout + circuit breaker nếu AS quá tải
  -> reject protected request khi verification không có
  -> không tạo principal từ cache key duy nhất
```

Monitor cache hit ratio, AS p99, 429/5xx, pool acquire timeouts, and verification-unavailable request counts. Roll out by zone/pod when possible to avoid an excessive QPS spike.

## 40. Self-check questions, design exercises, and summary

### 40.1. Theory questions

1. Why should a **raw opaque access token** not be used as a directly debugged/logged cache key?
2. How does an **RS introspection cache fingerprint** differ from an **AS token lookup digest**?
3. Can an HMAC cache key be used in `Authorization: Bearer`?
4. What conditions make unkeyed SHA-256 sufficient against practical preimage attacks?
5. What extra layer of protection does HMAC-SHA-256 add when an attacker can only read cache keys?
6. Does HMAC prevent cache values containing PII from leaking? Why?
7. Why should you not use `Base64Encode(token)`, `String.hashCode()`, or truncate the first 12 characters of a token?
8. How does a per-request random salt break cache determinism?
9. Why is `Argon2` unnecessary on every request if the raw token already has high entropy?
10. Why is **domain separation** needed between RS cache and telemetry fingerprints?
11. When encoding HMAC input, what problem does length-prefixing solve?
12. Should the same raw token across two issuers share the same cache value?
13. Why do opaque tokens not allow the RS to reliably extract the issuer from the token string?
14. If a Client sends a self-declared tenant/issuer header, may the RS use it as the trust context?
15. Why can keying the cache by `sub` cause privilege escalation between two access tokens?
16. Which fields should a cache value keep to verify issuer, audience, scope, and expiration?
17. Which fields should be omitted from a cache value to reduce disclosure?
18. With a max TTL of 5 seconds but a token with 2 seconds remaining, what is the maximum valid TTL?
19. If RFC 7662 does not return `exp`, what caching/contract options does the RS have?
20. Why can `expireAfterAccess` be dangerous with revoked tokens?
21. May a read timeout when the cache is expired be treated as `active:false`?
22. Why does HMAC key rotation increase cache misses and AS load?
23. If the HMAC key is leaked without the raw token, can an attacker use the key itself as a Bearer token?
24. When the AS emits a revocation event containing a token reference, what does the RS need to find the HMAC cache key?
25. Why might invalidating an entry be **insufficient** if an earlier introspection loader is still running?
26. Why can Redis write access cause cache poisoning even when keys are HMAC-hashed?
27. Does Caffeine single-flight within one pod solve stampedes across multiple pods?
28. Why is a global bulkhead needed when an attacker sends many distinct tokens?
29. When a cached principal has the right scope, what else must the RS check for a specific order?
30. What must DPoP/mTLS sender-binding check on a request even on a cache hit?
31. Does `opaqueToken()` in Spring Security Test prove HTTP introspection and cache hits?
32. How do you test a token just as `exp` expires without using a long `Thread.sleep()`?
33. Why can a stable fingerprint create a tracking privacy risk even when the token cannot be inverted?
34. If using SHA-256 instead of HMAC, what threat model must the design team document?
35. If an RS migrates from opaque introspection to local JWT validation, how does the role of introspection caching change?

### 40.2. Design exercise

Given a hypothetical system:

```text
Authorization Server: https://auth.example.test
Resource Servers: orders-api và billing-api
Opaque token TTL: tối đa 10 phút
Orders revocation staleness budget: tối đa 5 giây
Orders positive cache TTL mong muốn: 2 giây
Peak traffic: 1.000 requests/second
Cache hit ratio trước rotation: 80%
Deployment: 2 vùng, 6 pods, Spring Boot 3.x
```

Deliver:

1. A diagram from **HTTP Bearer token → HMAC fingerprint → cache → AS introspection → authorization**.
2. A **cache key schema** containing issuer/resource/tenant trust partition, policy version, and key version without any raw token.
3. A selection table comparing **SHA-256 vs HMAC** by entropy/threat model and key-management capability.
4. A Java implementation of a deterministic fingerprint with **domain separation and length-prefixing**.
5. A Spring **`OpaqueTokenIntrospector` decorator** that caches only active/validated metadata and caps TTL by `exp` + revoke budget.
6. Tests for **same token hit, different token miss, cross-issuer isolation, key rotation, expired token, and wrong audience**.
7. How to prevent **stampedes** for one token and **floods** from many random tokens.
8. An invalidation protocol for revocation events and how to prevent the **revoke-vs-load race**.
9. A table of AS QPS before/after cold-cache rollout, with bounded retries/circuit breakers.
10. A plan to protect **HMAC keys, cache values, Redis ACLs, logs, APM, and privacy metadata**.
11. Integration tests using Bearer HTTP requests and a test AS, **not just mock principals**.
12. An evaluation of choosing **local Caffeine, distributed Redis, or no caching** based on revocation needs.

**Passing criteria:** No raw tokens in cache keys/logs; a token **not yet verified by the AS** cannot produce an authenticated principal solely from being hashed; each entry is bound by **trusted issuer/resource/metadata policy, `exp`, and revocation budget**; HMAC/key rotation does not cause permission mix-ups; AS/cache failures **fail closed**; and every request continues to check **scope, audience, sender-binding, and object-level permissions**.

**Key takeaway:** **Caching by token hash** means the Resource Server uses a **digest/HMAC derived from the opaque access token** as the **lookup key for verified introspection metadata**, instead of storing the **raw bearer credential** in the key. With sufficient token entropy, SHA-256 can resist practical raw token recovery; **HMAC-SHA-256 with a dedicated key and domain/trust-context separation** adds protection against unauthorized offline guessing/correlation. **Hashing does not authenticate tokens, does not automatically revoke tokens, and does not protect cache values from forgery**. Caching must be keyed **per token and issuer/resource/policy**, not by `sub`, positive TTL must **never exceed `exp` or the revocation budget**, cache misses/AS timeouts **must not fail open**, and all invalidation/multi-node races must be controlled. **Scope, tenant/object authorization, DPoP/mTLS sender proofs, and privacy** must still be enforced at the proper layers. **The purpose of a hashed cache key is to reduce the credential exposure surface while preserving OAuth 2.0's verification boundaries.**

# Token Entropy

In OAuth 2.0, an **opaque access token** is usually a secret string that does not expose claims on its own, issued by the **Authorization Server** to a client to call a **Resource Server**. The Resource Server can send the token to the **introspection endpoint** to verify whether the token is still valid and obtain metadata such as `active`, `scope`, `aud`, and `exp`. Because anyone holding a valid *bearer access token* can use it to access resources within the granted scope, **an attacker's ability to guess the token** is a fundamental security concern.

The factor that determines this guessability is **the entropy of the secret part inside the token**, not merely whether the string looks long or chaotic. A token generated from high-quality cryptographic randomness can be extraordinarily hard to guess; conversely, a long string assembled from timestamps, user IDs, and counters can still be predicted.

This lesson distinguishes entropy from representation length, explains how to choose an entropy level, calculates guessing and collision risks, shows how to generate tokens using a **CSPRNG** (Cryptographically Secure Pseudorandom Number Generator), how to store and verify opaque tokens securely, and highlights the limits of entropy when a token is stolen.

## 1. What is entropy?

**Entropy** in the context of generating secret tokens describes **the amount of uncertainty an attacker faces when guessing a token value**. For a string drawn uniformly from a set of `2^b` possibilities, we say the random part has **`b` bits of entropy**.

For example:

- One uniformly random byte has 256 possibilities, corresponding to **8 bits**.
- 16 uniformly random bytes have **128 bits**.
- 24 uniformly random bytes have **192 bits**.
- 32 uniformly random bytes have **256 bits**.

Each bit of entropy doubles the number of possibilities an attacker must examine during brute force, assuming the bits are properly generated and kept secret. In OAuth 2.0, **there is no single fixed opaque access token string length** mandated for all Authorization Servers. The entropy selection policy must reflect the credential's role, required security level, and how the system operates.

### 1.1. Entropy differs from string length

Consider two hypothetical ways of generating tokens:

```text
token_A = "user-123-2026-12-05-000001"
token_B = base64url(32 byte ngẫu nhiên tạo bằng CSPRNG)
```

`token_A` has many characters including letters, digits, and hyphens, yet its components are predictable: user ID, date, and counter. It **does not have 256 bits of entropy** just because it looks long. `token_B` consists of 32 cryptographically random bytes; when the source is trustworthy and the bytes are uniform, the secret part has **256 bits of entropy**.

A string of only 20 characters generated uniformly at random from a 64-character set has theoretical entropy `20 × log₂(64) = 120 bits`. A 43-character Base64URL string encoded from **32 random bytes** has **256 bits** of entropy, not 258 bits even if you multiply `43 × 6`.

### 1.2. Shannon entropy and min-entropy

In information theory, the **Shannon entropy** of a random variable `X` is defined as:

```text
H(X) = - Σ p(x) · log2(p(x))
```

However, for secret tokens, the more important question is **how high the probability of the most easily guessed value is**. A useful metric is **min-entropy**:

```text
H_min(X) = - log2(max_x P[X = x])
```

If tokens are chosen **uniformly** from `2^256` possibilities, both Shannon entropy and min-entropy are 256 bits. If the token generation algorithm has probability bias or certain values appear frequently, **min-entropy can be substantially lower** than expected based on character length.

When evaluating security, what matters is the entropy **still unknown to an attacker**, even when the attacker knows issuance time, client ID, token format, source code, and several other tokens. A generator that is only random in theory but has predictable state can produce tokens with low effective entropy.

## 2. Calculating entropy from byte count and alphabet

### 2.1. Tokens taken directly from random bytes

If each byte is generated independently and uniformly by a CSPRNG, the entropy of `n` bytes is:

```text
entropy_bits = n × 8
```

| Secret data | Entropy when uniformly random | Unpadded Base64URL | Hex |
|---|---:|---:|---:|
| 12 bytes | 96 bits | 16 characters | 24 characters |
| 16 bytes | 128 bits | 22 characters | 32 characters |
| 24 bytes | 192 bits | 32 characters | 48 characters |
| 32 bytes | 256 bits | 43 characters | 64 characters |
| 48 bytes | 384 bits | 64 characters | 96 characters |

The Base64URL lengths in the table use encoding without `=` padding. The encoded length changes, yet **encoding does not create new entropy**: Base64URL and hex merely represent the same input bytes using different alphabets.

**Important example:** 32 hex characters represent exactly 16 bytes, i.e., **128 bits of data**, if generated from 16 uniformly random bytes. Do not confuse "32 characters" with "256 bits".

### 2.2. Tokens choosing characters directly

If `L` characters are chosen **independently and uniformly** at random from an alphabet of `A` characters, the theoretical entropy is:

```text
entropy_bits = L × log2(A)
```

| Uniformly random alphabet | Theoretical bits per character | 32-character example |
|---|---:|---:|
| Digits `0–9` (10 values) | ≈ 3.32 | ≈ 106.3 bits |
| Hex (16 values) | 4 | 128 bits |
| Alphanumeric `A–Z, a–z, 0–9` (62 values) | ≈ 5.95 | ≈ 190.5 bits |
| Base64URL (64 values) | 6 | 192 bits |

The numbers above are **maximums under uniform sampling**. Picking characters by taking a random number and computing `mod 62` arbitrarily can introduce **modulo bias** if the input range is not divisible by 62. Use a library providing uniform sampling/rejection sampling, or more simply generate bytes with a CSPRNG and Base64URL-encode them.

### 2.3. Prefixes, timestamps, and public IDs do not count toward entropy

Many systems add prefixes to distinguish credential types:

```text
at_<43-ky-tu-base64url-tu-32-byte-ngau-nhien>
rt_<43-ky-tu-base64url-tu-32-byte-ngau-nhien>
```

The `at_` and `rt_` prefixes can help identify token types and reduce misconfiguration, yet they **do not increase entropy**. If the 32 random bytes behind them are still an independent, secret CSPRNG output, the entropy of the secret part remains 256 bits.

Conversely, if `at_<timestamp>_<counter>` is used, the prefix and counter **do not form a cryptographic randomness source**. A `token_id` may be public for looking up a record; in that case, the accompanying **secret part** must be separate, sufficiently random, and not derivable from the ID.

## 3. How many bits of entropy should be chosen for an opaque token?

In modern design, a pragmatic choice is **at least around 128 bits of unpredictable entropy for security-critical secrets**, and **256 bits is often a convenient default** for new opaque bearer tokens. This is an **engineering guideline**, not a mandatory OAuth 2.0 rule that every token must be exactly 32 bytes long.

| Uniformly random entropy level | Direct guessing space | Design notes |
|---|---|---|
| 32 bits | About 4.3 billion possibilities | Too low for bearer tokens; easy to exhaust if exposed or rate limiting is weak |
| 64 bits | About `1.84 × 10^19` possibilities | Unsuitable as a long-term default for many high-value tokens |
| 96 bits | About `7.92 × 10^28` possibilities | Much stronger, but requires assessing token count, threats, and long-term goals |
| 128 bits | About `3.40 × 10^38` possibilities | Strong practical baseline for genuinely random secrets |
| 192 bits | About `6.28 × 10^57` possibilities | Very wide safety margin |
| 256 bits | About `1.16 × 10^77` possibilities | Common, convenient level when generating 32 bytes via CSPRNG |

Do not choose a length based solely on "how many attempts per second an attacker can try" while ignoring scenarios with **many valid tokens**, an exposed data store, or an endpoint without attempt limits. At the same time, do not treat high entropy as a substitute for TTL, revocation, audience/scope restrictions, or client protection.

### Configuration choice example

An Authorization Server issues opaque access tokens for `Orders API`:

```text
Raw secret:         32 byte lấy từ CSPRNG
Encoding:           Base64URL, không padding
Token length:       43 ký tự (chưa kể prefix tùy chọn)
Secret entropy:     256 bit nếu nguồn ngẫu nhiên đúng
Access token TTL:   ví dụ 10 phút
Storage:            HMAC/fingerprint + metadata trạng thái
Resource Server:    introspection qua kết nối được xác thực
```

The 10-minute `TTL` is a design example and **adds no entropy** to the token. It limits how long a token lives and generally reduces the number of concurrently active tokens; this is a different benefit from unpredictability.

## 4. Probability of guessing a valid opaque token

Assume every token is an independent secret string chosen uniformly from a set of `2^b` possibilities. If an attacker tries `q` distinct values to guess **one specific target token**, the success probability is approximately:

```text
P(đoán trúng 1 token mục tiêu) ≈ q / 2^b, khi q nhỏ hơn nhiều so với 2^b
```

When there are `N` distinct concurrently valid tokens and the system accepts **any one of them**, a union-bound upper estimate is:

```text
P(đoán trúng ít nhất 1 trong N token)
    ≤ min(1, q × N / 2^b)
```

**Quantitative example:** suppose the AS currently has `N = 10^6` valid opaque tokens. An attacker can send `q = 10^9` guesses within the window under consideration (a huge number, purely illustrative). With `b = 128`:

```text
P ≤ 10^9 × 10^6 / 2^128
  ≈ 2,94 × 10^(-24)
```

If the secret has 256 bits of entropy, the probability is far smaller still. These formulas assume **a uniform token source, no partial leakage, sufficiently independent tokens, and no attacker knowledge that shrinks the guessing space**. They do not apply directly when the generator is weak or tokens are disclosed in logs.

### 4.1. Does rate limiting help?

Yes. **Rate limiting**, request throttling, and token-scanning detection reduce `q` in practice. Systems should combine:

- Limiting requests by client, network address, and anomalous behavioral patterns per policy.
- Not providing information that lets attackers deduce token structure or distinguish multiple internal states.
- Limiting access token lifetime, reducing the number of concurrently `active` tokens when reasonable.
- Monitoring invalid bearer token volume and `active: false` introspection counts.

However, **rate limiting cannot fix a low-entropy token**. A token derived from a timestamp or counter can be guessed without trying a significant fraction of the assumed `2^b` space.

### 4.2. Do not equate online guessing with token exposure

256 bits of entropy can make **brute force** infeasible, yet it does not protect a bearer token if it appears in:

- Proxy/application logs or distributed tracing.
- URLs, query strings, referrers, or analytics tools.
- XSS, malware, client memory, or unprotected backups.
- HTTP without TLS, misconfigured secret stores, or leaked credentials.

Once possessing the exact token, an attacker **needs to guess zero bits**. Therefore, high entropy is a layer of defense against **guessing**, not the entirety of token security.

## 5. Collision probability when the Authorization Server issues many tokens

**Collision** occurs when two issuance runs accidentally generate **the same token**. This is a different problem from a guessing attack.

With `N` independent and uniform issuances over a `2^b` space, the probability of at least one collision when the risk is still very small can be approximated by the birthday bound formula:

```text
P(collision) ≈ N × (N - 1) / 2^(b + 1)
```

**Example:** a system issues a total of one billion tokens (`N = 10^9`) with 128-bit entropy:

```text
P(collision) ≈ 10^9 × (10^9 - 1) / 2^129
             ≈ 1,47 × 10^(-21)
```

This probability is extremely small if inputs are **truly random and independent**. Yet even when the mathematical risk is low, the implementation must still protect uniqueness via a **unique constraint** on the fingerprint/token key in the store and **regenerate if a duplicate is detected**. Existing sessions/tokens must never be overwritten due to a collision.

The fact that a system "has never seen a collision" **does not prove** entropy is strong enough. In particular, a few thousand test tokens cannot provide reliable empirical proof of a 128- or 256-bit space.

## 6. CSPRNG: a trustworthy entropy source

A **CSPRNG** is a pseudorandom number generator designed so that an observer cannot deduce the next output from previously seen outputs within the algorithm's security bounds, when seed/state is properly managed.

Suitable sources typically come from **cryptographic APIs of the operating system or standard library**:

- Java: `java.security.SecureRandom`.
- Node.js: `crypto.randomBytes` or Web Crypto suitable for the runtime environment.
- Python: `secrets.token_bytes` or `secrets.token_urlsafe`.
- Go: `crypto/rand`.
- .NET: `System.Security.Cryptography.RandomNumberGenerator`.

These APIs must be used according to their documentation and actual runtime environment. In Java, **do not manually seed with a timestamp** to "stabilize" results. In Node.js, do not use `Math.random()` for credentials; in Java, do not use `java.util.Random` to generate security tokens.

### 6.1. Java example creating a 256-bit opaque token

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class OpaqueTokenFactory {
    private static final SecureRandom RNG = new SecureRandom();

    public static String newToken() {
        byte[] secret = new byte[32]; // 32 × 8 = 256 bit
        RNG.nextBytes(secret);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(secret);
    }
}
```

This example focuses on **generating the secret string**; it does not include storing metadata, checking grants, TTL, auditing, or replay protection. With 32 input bytes, the unpadded Base64URL result is typically **43 characters** long. Each call generates 32 fresh random bytes; do not append a counter to replace the random part.

### 6.2. Python standard library example

```python
import secrets

opaque_access_token = secrets.token_urlsafe(32)
# 32 byte ngẫu nhiên từ nguồn phù hợp, biểu diễn Base64URL.
```

Do not calculate the security of `opaque_access_token` by taking the character count and multiplying by `log2(64)` when the character count results from byte encoding. Actual entropy is still determined by the **32 input bytes**.

### 6.3. Token generation practices to avoid

| Practice | Issue |
|---|---|
| `Math.random()`, `java.util.Random`, or non-cryptographic PRNGs | State/output can be predicted given enough information |
| Concatenating `userId + timestamp + counter` then Base64-encoding | Encoding hides appearance rather than adding uncertainty |
| Hashing `email + timestamp` to "create a secret token" | Hash functions do not manufacture entropy from predictable data |
| Using sequential IDs or identification-only UUIDs as bearer secrets | Identifiers do not automatically carry the required entropy/secrecy |
| Generating each character via `randomByte % alphabetLength` without accounting for bias | May not distribute uniformly across the alphabet |
| Fixing seeds or copying PRNG state across environments | Can produce identical strings / make tokens predictable |
| Shortening tokens just to shrink database or URL size | Can reduce the secret space and resistance to guessing |

**Hash functions and encryption are data transformation tools, not entropy generators.** For instance, SHA-256 of a counter `1, 2, 3...` produces 256-bit strings that look chaotic, yet only has as many possibilities as the predictable counter.

## 7. Designing the opaque token format: secret and metadata

In one common implementation pattern, the opaque token acts as a **lookup key**. The client only sees the secret string; the Authorization Server keeps metadata for introspection:

```text
Client                        Authorization Server
  |                                   |
  |-- Bearer: opaqueToken ----------> Resource Server
                                      |
                         POST /introspect (opaqueToken)
                                      |
                              HMAC / lookup trong store
                                      |
                 {active, client_id, sub, aud, scope, exp}
```

In the diagram, the Resource Server does not need to decode the token to find scopes; it queries the configured introspection endpoint with authentication and TLS.

### 7.1. What metadata should be associated with a token?

| Attribute on the Authorization Server side | Role |
|---|---|
| `token_fingerprint` or HMAC of the token | Safer lookup key than storing raw tokens directly |
| `client_id` | Identifies the client issued the token |
| `subject` / `sub` (if applicable) | Subject of the grant; may be a user or client depending on grant |
| `audience` / `resources` | Resource Server(s) the token is intended for |
| `scope` | Bounds of granted permissions |
| `issued_at`, `expires_at` | Validity window |
| `status` / `revoked_at` | Revocation or invalidation status |
| `grant_id` / `session_id` (if needed) | Links token to session/grant for centralized revocation |
| `sender_binding` (if applicable) | Binds token to a possession key or certificate |

This is a **storage model suggestion**, not a mandatory OAuth 2.0 schema. The token remains **opaque** even though the Authorization Server maintains full server-side metadata.

### 7.2. Why store a fingerprint instead of the raw token?

When raw tokens are stored, anyone able to read the database can immediately use still-valid bearer credentials. For tokens generated by a CSPRNG with high entropy, the Authorization Server can store an **HMAC-SHA-256** or suitable fingerprint/hash as the lookup key:

```text
raw_token = CSPRNG(32 byte)
token_sent_to_client = base64url(raw_token)

lookup_key = HMAC_SHA256(server_secret_key,
                         "access-token:" || token_sent_to_client)
store(lookup_key, client_id, audience, scope, expires_at, status, ...)
```

When introspection receives a token, the AS recomputes the lookup key using the trusted server key and looks up the corresponding record. The **server HMAC key** must be managed as a backend secret, never exposed through client apps, logs, or source code. The string `"access-token:"` is *domain separation* to avoid confusing credential groups; it does not increase token entropy.

With high-entropy tokens, an unkeyed cryptographic hash can also avoid storing raw tokens in many designs. Using HMAC with a server key further restricts certain observation/correlation scenarios and requires a key rotation policy. **Do not apply this conclusion to user passwords**: passwords usually have low entropy and require dedicated password hashing such as Argon2id/scrypt/bcrypt depending on requirements.

**Note:** the lookup key is only one component. Token state must be checked for `active`, TTL, audience, grant, and policy; finding a record is not synonymous with permitting token use.

### 7.3. Avoiding token leakage via logs and caches

- Do not write raw access tokens into request logs, HTTP traces, exceptions, analytics, or URLs.
- Use TLS and protect the Authorization header at the gateway, proxy, client, and Resource Server.
- Set strict access permissions on the token store; apply encryption at rest when required, understanding that **record encryption does not replace read access controls or HMAC lookup**.
- If event correlation is needed, use a fingerprint/HMAC or non-sensitive identifier, with appropriate retention and read permissions.
- Consider caching introspection by fingerprint instead of raw token; limit TTL and avoid spreading sensitive claims to shared caches.
- Do not include the full token in error messages or `WWW-Authenticate` response details.

## 8. Entropy does not replace scope, audience, expiration, and revocation

A 256-bit secret token may be virtually impossible to guess, yet it **must still not be accepted** if it is expired, revoked, intended for another API, or lacks the required scope.

For example, the Authorization Server issues an opaque access token:

```text
Secret:     32 byte ngẫu nhiên (256 bit entropy)
Client:     orders-portal
Audience:   https://api.example.test/orders
Scope:      orders:read
Expires in: 600 giây
```

The Resource Server calls introspection and may receive:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "user-123",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1796400600
}
```

Fields beyond `active` depend on configuration and the introspecting Resource Server's permissions. The API must verify:

1. The introspection response comes from the trusted Authorization Server over TLS and an authorized endpoint.
2. `active` is the boolean `true`, and mandatory lifetime conditions are met.
3. `aud` matches the exact API receiving the request.
4. `scope` includes the permission required by the endpoint, e.g. `orders:read`.
5. Whether the user/client is authorized to access the **specific order** and the right tenant.

The payment API must reject a token carrying the Orders API's audience, even if the token has 256 bits of entropy and is still `active=true`.

### 8.1. Revocation and introspection caching

Suppose a token has a 10-minute TTL, yet an administrator revokes the grant after 2 minutes. When the Resource Server introspects again, the AS may return:

```json
{"active": false}
```

If the API previously cached `active:true` for 30 seconds, it **may continue accepting the token for the remaining cache TTL**. High entropy cannot make a cache aware of the new state on its own; an appropriate TTL, invalidation mechanism, or fresh state check on high-risk actions is required.

Positive cache TTL should be bounded by policy and the token's remaining validity time:

```text
cache_ttl = min(policy_ttl, max(0, token_exp - now))
```

If the AS does not provide `exp`, the Resource Server must enforce an independent TTL limit. Connection errors to introspection are not `active:false`; the system must distinguish **an invalid token** from **unable to verify**, and **fail closed** when there is no valid proof per policy.

### 8.2. Entropy and sender-constrained tokens

An opaque bearer token, even if hard to guess, can still be **replayed** if an attacker copies the exact string. Sender-constrained tokens such as mTLS-bound tokens or DPoP-bound tokens add proof of key possession to reduce the risk that merely having the token string is enough to use it.

This binding mechanism must be **issued/recorded by the Authorization Server** and **verified by the Resource Server**. It does not replace the CSPRNG requirement: a predictable secret remains a design weakness.

## 9. How is refresh token entropy different?

A **refresh token** has a different function from an access token: the client sends it to the token endpoint to request a new access token. In many systems, refresh tokens live longer than access tokens and can be exchanged for multiple access tokens within a session/grant. Therefore, refresh tokens must be protected strictly in proportion to the impact of exposure.

Rules that apply:

- Generate refresh tokens with a **high-entropy CSPRNG**, independent of the access token and not derived from the same predictable ID/counter.
- Bind the RT to the exact client, grant, scope/resource, and lifetime; verify at the token endpoint.
- For **public clients**, use refresh token rotation or sender-constrained refresh tokens per OAuth 2.0 Security BCP (RFC 9700) to reduce/detect replay risk.
- During rotation, the old RT transitions to `CONSUMED` and the new RT is stored atomically; reuse of an old RT is a replay signal requiring handling.
- Revoking an RT **prevents issuing new access tokens**, though already-issued access tokens are not necessarily revoked immediately without a linking policy.

**Rotation/sender constraints cannot be replaced by increasing entropy from 128 to 256 bits.** Entropy protects against *guessing* the token; rotation and sender constraints address *the token being copied and reused*.

## 10. Opaque token entropy compared to JWT

Opaque tokens and JWT access tokens are protected by different mechanisms:

| Aspect | Random opaque access token | Self-contained, signed JWT access token |
|---|---|---|
| String secrecy | Usually a sufficiently strong random bearer secret string | JWT payload is typically readable; integrity comes from the signature |
| Primary anti-forgery guarantee | Inability to guess issued tokens, combined with state lookup at AS | Inability to forge a valid signature without the signing key or verification bugs |
| Scope/audience metadata | Usually on the AS side, returned via introspection | Usually claims inside the JWT payload |
| Revocation | AS can change token state; APIs are affected by caching | Usually requires short TTLs or additional state-checking mechanisms |
| Risk when string is copied | Bearer token can be reused unless sender-constrained | Valid bearer JWT can also be reused until expiration |

**Do not measure a JWT's security by the number of bits of entropy in the JWT character string** the way you measure a random secret token: a JWT consists of a header, structured payload, and signature; anti-forgery security depends on the algorithm, key strength, verifying issuer/audience/expiry, and key management. A JWT hundreds of characters long does not inherently carry many unpredictable secret bits; its payload does not have to be secret.

With a **signed but unencrypted JWT**, anyone holding the token can Base64URL-decode it to read claims. With an **opaque token**, the Resource Server usually needs introspection to learn claims. This helps limit information disclosure from the token string, yet does not make a bearer token safe if leaked.

## 11. Mistakes that cause effective entropy to drop

### 11.1. Using an inappropriate randomness source

An application might generate "random" tokens using a PRNG meant for simulation/games or using a developer-specified seed. When an attacker guesses the seed or deduces the state, subsequent tokens can be predicted. **The generator must be the OS/cryptographic library CSPRNG, never a home-grown algorithm.**

### 11.2. Adding multiple encoding steps and assuming entropy increases

For example:

```text
secret = "user-42-20261205"
token  = base64url(sha256(secret))
```

The output string may be 43 characters long, yet **effective entropy cannot exceed the entropy of `secret`**. If the user and date are largely known, an attacker can try a small number of `secret` values, compute SHA-256, and compare.

### 11.3. Choosing characters with bias

If generating a token from a 62-character alphabet by taking individual bytes and doing `byte % 62`, some values appear more often than others because 256 is not divisible by 62. For new tokens, pick a library with uniform sampling or generate random bytes and encode them.

### 11.4. Truncating the random part while still advertising original entropy

```text
random_32_bytes -> base64url -> 43 ký tự
only_first_16_characters -> token cuối cùng
```

If only the first 16 Base64URL characters are kept, the maximum unpredictability of the retained portion is no longer 256 bits; 16 characters carry at most **96 bits** when each character holds 6 bits of information. Truncating tokens for display or database storage can lose a substantial portion of the intended security level.

### 11.5. Copying tokens across environments

Cloning a database of `ACTIVE` tokens from production to staging or reusing seeds/token generation state across multiple systems can cause unintended credential reuse. Do not copy production raw tokens into test environments; use dummy tokens and separate keys, randomness sources, and configured clients.

### 11.6. Generating good tokens yet accepting the wrong token type

A Resource Server that ignores audience or fails to distinguish access/refresh tokens properly can still accept credentials outside their intended purpose. An opaque format does not automatically prevent **token confusion**. Token type, trusted issuer, audience, and permission scope must be verified per the API contract.

## 12. Designing entropy testing and monitoring

You cannot prove the cryptographic security of a CSPRNG merely with a few thousand samples and a test checking "no repeated characters seen". Meaningful testing must examine **the token generation mechanism**, **security invariants**, and **actual behavior**.

### 12.1. Meaningful tests

| Item to test | Example passing condition |
|---|---|
| Token generation API | Calls only approved CSPRNGs, generating enough random bytes |
| Raw/encoded length | 32 bytes → 43 unpadded Base64URL characters if 256-bit config is chosen |
| No predictable data included | Does not embed user ID, timestamp, or sensitive data in place of random bytes |
| No reuse | Each issuance creates a new secret; token ID/fingerprint has a unique constraint |
| Storage | Token store is not required to keep raw bearer tokens; lookup uses suitable hash/HMAC |
| Multi-instance issuance | Does not share a predetermined seed; does not reissue tokens after restart |
| Right token type | RT is not accepted as AT and vice versa |
| Introspection | Nonexistent/expired/revoked tokens → `active:false` per contract |
| Audience/scope | API rejects tokens with wrong audience or missing scope, even if `active` |
| Revocation/cache | Cache TTL is bounded; does not extend token validity when AS cannot verify |

Distribution statistics, duplicate checks, or RNG evaluation tools can be used as **operational signals**, yet **passing statistical tests is not enough to prove tokens are unpredictable**. Source code, cryptographic APIs, seed management, runtime environment, and secret management are the decisive evidence.

### 12.2. Metrics to monitor

- Number of tokens issued and number of active tokens by client/resource type.
- Token generation/write errors, unique constraint errors, and collision events (if any).
- Number of `active:false` introspections, rejected request rate, and signs of token scanning.
- Revocation errors, state propagation latency, and cache hit/miss rates.
- Reuse of already-consumed refresh tokens, number of token families invalidated.
- Credential exposure incidents via logs, proxies, clients, or stores; timely revocation procedures must exist.

**Do not log raw tokens for metrics.** Use a fingerprint that does not disclose the token and limit details that could help an attacker search for credentials.

## 13. Practical scenario: comparing two token generation approaches

A system has 1 million `ACTIVE` opaque access tokens. Team A proposes using tokens formatted as `<user_id>-<timestamp>-<counter>` for easy debugging. Team B uses **32 CSPRNG bytes**, Base64URL representation, AS-side metadata storage, and lookup via introspection.

| Criterion | Team A: derivable data | Team B: 32 CSPRNG bytes |
|---|---|---|
| External string appearance | Can be long with many parts | Opaque, carries no business data |
| Secret entropy | Can be very low if most fields are predictable | 256 bits when CSPRNG is used properly |
| Ability to guess next token | High if the pattern is known | Infeasible via brute force |
| Collisions | Depends on counter/id logic and synchronization | Very low probability; still checked for uniqueness |
| Revocation capability | Must manage state manually | Managed at AS/token store, `active` via introspection |
| Authorization capability | Requires server-side metadata/rules | Server-side scope/audience/exp metadata |
| Risk when raw token is logged | Dangerous, can also expose metadata | Still dangerous because bearer token can be reused |

With Team B, the AS issues token `AT1` for `Orders API` with `scope=orders:read` and a 10-minute lifetime. The client sends `AT1` over HTTPS. The Orders API calls introspection, verifies `active`, `aud`, `scope`, `exp`, and the user's permission on the order.

After 2 minutes, an administrator revokes the grant. The AS transitions the token to inactive; the API needs to introspect again or receive invalidation to learn the state. If the API caches `active:true` for 20 seconds, revocation can be delayed up to the remaining cache TTL. **CSPRNG makes tokens hard to guess; introspection, cache TTL, and revocation control already-issued tokens.**

## 14. Checklist for designing opaque tokens with sufficiently strong entropy

1. **Generation source:** use the platform's CSPRNG, not ordinary PRNGs or predictable seeds.
2. **Secret level:** specify actual random byte count; for new systems, 32 bytes/256 bits can be chosen as a practical default.
3. **Format:** encode as unpadded Base64URL or hex per contract; do not confuse character length with entropy.
4. **Distribution:** if sampling characters directly from an alphabet, use uniform sampling; avoid modulo bias.
5. **Independence:** each token gets a new secret; never derive from user ID, client ID, timestamp, previous token, or counter.
6. **Public identifiers:** prefixes/IDs serve only classification/lookup; do not count them toward secret entropy.
7. **Uniqueness:** store fingerprints with a unique constraint; regenerate on duplicate and record anomalous events.
8. **Storage:** restrict raw bearer tokens in the database; consider HMAC/hashing and protect server keys, metadata, and backups.
9. **Client and transport:** use TLS, do not put tokens in URLs or logs; protect tokens according to client type.
10. **Lifetime:** issue appropriate TTLs; do not treat high entropy as a reason to grant indefinite tokens.
11. **Scope/audience:** metadata at the AS must match grant permissions; Resource Servers check audience and scope on every request.
12. **Introspection:** endpoint authenticates and authorizes callers, returning needed state/metadata; API fails closed without valid proof.
13. **Cache/revocation:** bound cache TTL and have a cache-clearing policy for scenarios requiring rapid revocation.
14. **Refresh tokens:** use strong secrets, rotation, or sender constraints when needed; handle replay and token families.
15. **Monitoring:** detect guessing/replay/leakage without putting raw tokens into telemetry or audit data.

## 15. Misconceptions to avoid

**"A 64-character token means 512 bits of entropy."** False. If the token is 64 hex characters from 32 random bytes, its entropy is 256 bits; representation length alone does not determine random bit count.

**"Base64URL or SHA-256 makes a predictable token unpredictable."** False. Encoding adds no entropy, and hashing creates no new randomness from predictable input data.

**"Any UUID is already secure enough to use as a bearer token."** Cannot be concluded. UUIDs are primarily meant for identification; unpredictability depends on version, generation source, and actual random bit count. Use a CSPRNG with an intentionally chosen secret byte count.

**"Seeing no duplicates in testing means tokens cannot be guessed."** False. No collisions in a few thousand samples does not prove a generator has sufficiently strong min-entropy.

**"256-bit entropy prevents a leaked bearer token from being used."** False. Anyone holding a valid complete token can use it like the owner without sender constraints; entropy only stops guessing the secret.

**"Opaque tokens don't need audience, scope, and expiration checks."** False. Resource Servers must still rely on introspection/trusted sources to enforce authorization conditions.

**"As long as tokens look random, `Math.random()` can be used because it generates many strings."** False. Non-cryptographic PRNGs can be predicted even if the output representation space is large.

**"When the Authorization Server is down, the API should accept any 43-character token."** False. Appearance does not prove a token is valid. Use only unexpired verification results per policy; without proof, fail closed.

## 16. Conclusion

**Token entropy** is a key measure of the **guessing resistance** of the secret portion of an opaque access token. What matters is not how long a token looks, but that it is created by a **trusted CSPRNG**, has enough **unpredictable** random bits against an attacker, is kept secret, and is neither truncated nor distribution-biased during representation.

In OAuth 2.0, a strong opaque token is only the **first step**. The Authorization Server must also issue tokens according to grant, scope, audience, and lifetime; store state securely; and support revocation. The Resource Server needs to verify tokens via introspection, check permissions on every request, cache within bounds, and handle failures by failing closed. Only combining **sufficiently strong entropy + token lifecycle management + proper authorization + credential protection** delivers a secure authentication and authorization system.

**Reference standards for further lookup:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (OAuth 2.0 Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7662 (Token Introspection), RFC 8707 (Resource Indicators), RFC 9449 (DPoP), RFC 9700 (OAuth 2.0 Security Best Current Practice), NIST SP 800-90A (Deterministic Random Bit Generators), NIST SP 800-90B (Entropy Sources), and OWASP Session Management Cheat Sheet.

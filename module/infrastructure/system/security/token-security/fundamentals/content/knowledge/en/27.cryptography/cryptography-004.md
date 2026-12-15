# Randomness and entropy

A login system builds a refresh token by concatenating `userId` with a timestamp and Base64-encoding it. The result looks long and "random":

```text
refresh_token = Base64URL("user-42:1795000000")
```

Yet anyone who knows or guesses the user ID and issuance time can recompute that string. **Base64URL is a representational encoding, not a source of entropy.** If the authorization server (AS) uses that string as a bearer secret, an attacker can guess the credential despite its dozens of characters.

By contrast, a **32-byte value generated from a cryptographically secure random number generator (CSPRNG)** can contain approximately **256 bits of entropy** if every byte is independent and uniformly distributed. When Base64URL-encoded without padding, 32 bytes become 43 characters: the representation length changes, yet **unpredictability does not increase**.

The lesson **"Randomness and entropy"** belongs to the **Cryptography** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The module studies trust models and secure token lifecycles: JWT, opaque tokens, access tokens, refresh tokens, OAuth 2.0/OIDC, claims, scope, audience, storage, revocation, and preventing token theft/replay. Here we dive into **unpredictability of secret values**, how entropy sources and CSPRNGs work, risk calculations, and practical applications in token security. No additional scope notes apply.

**Learning objectives**

- Accurately explain why **randomness, unpredictability, entropy, min-entropy, uniqueness**, and **cryptographic strength** are not the same concept.
- Compute ideal bits of entropy from the space of possible outcomes; estimate guessing and collision probabilities.
- Distinguish **CSPRNG, standard PRNG, DRBG, and entropy sources**, understanding seed/reseed, virtual machines/containers, and cloning.
- Generate opaque access tokens, refresh tokens, OAuth `state`, OIDC `nonce`, and PKCE `code_verifier` properly with Java `SecureRandom`.
- Avoid pitfalls such as timestamps, `Math.random()`, `Random`, unexamined UUIDs as universal substitutes, modulo bias, and Base64 encoding to "create randomness."
- Understand why short device `user_code`s and OTPs need stronger rate limiting, expiry, and anti-brute-force controls than 256-bit secrets.
- Distinguish JWT `jti`, digital signatures, AES-GCM nonces, OAuth/OIDC nonces, and password-hashing salts.
- Design storage, rotation, auditing, replay protection, negative tests, and monitoring without exposing tokens in logs.

## 1. Where randomness fits in the token lifecycle

A token can become a credential authorizing API calls or requesting new tokens. When a token is a **bearer secret** (e.g., an opaque access token or refresh token), ensuring its value is **unpredictable** is an essential protection layer. Anyone holding a bearer token string can use it until it expires, is revoked, or is bound via an additional proof-of-possession mechanism.

```mermaid
flowchart LR
    E[OS entropy source] --> D[CSPRNG / DRBG]
    D --> R[Random bytes]
    R --> ENC[Base64URL encode]
    ENC --> ISSUE[AS issues opaque token or random secret]
    ISSUE --> CLIENT[OAuth client protects credential]
    CLIENT --> RS[Resource server validates token]
    RS --> POLICY[Audience / scope / data permissions]
    ISSUE --> STORE[Token store: hash/HMAC, TTL, revoke]
    STORE --> RS
```

**A CSPRNG is one part**, not the whole of token security. A 256-bit random token can still be stolen through logs, XSS, malware, or unprotected networks; an access token issued with the wrong `aud` or scope can still grant excessive privilege; an unrotated/unrevoked refresh token can prolong an incident.

### 1.1. Relationship between randomness and other properties

| Property | Question to answer | Typical mechanism |
| --- | --- | --- |
| **Unpredictability** | Can an attacker guess an unknown value? | CSPRNG + sufficient entropy |
| **Uniqueness** | Can two issuances collide? | Large space, uniqueness check, appropriate counters/IDs |
| **Integrity/authenticity** | Can the credential be altered/forged? | MAC/digital signature, AS state |
| **Confidentiality** | Can information embedded in the token be read? | TLS, encryption where appropriate, PII minimization |
| **Freshness/replay control** | Can an old value be illegally reused? | TTL, single-use, nonce/`jti` tracking, DPoP/mTLS |
| **Authorization** | Does the credential permit calling this API/resource? | Issuer, audience, scope, policy, and object authorization |
| **Revocability** | Can usage be blocked before `exp`? | AS state, introspection/denylist, cache invalidation |

**Never use "random" as the answer instead of "authorized" or "replay-protected."**

## 2. Randomness, entropy, unpredictability, and uniqueness

### 2.1. Randomness is a property of the generation process

An ideal random source produces outcomes without significant bias and hard to predict. For a uniformly random 256-bit token, each of the `2^256` possible values has equal probability. Yet a messy-looking string does not prove it came from a trustworthy source.

For example:

```text
random-looking: Base64URL(userId + ":" + timestamp)
random-looking: SHA256("fixed-seed")
random-looking: UUID generated from counter/clock

unpredictable secret:
  32 bytes from a properly seeded CSPRNG,
  then Base64URL-encoded without padding
```

Hashing a **predictable** input does not turn it into a strong secret; an attacker can hash the candidates themselves.

### 2.2. Entropy measures uncertainty

Entropy quantifies the uncertainty of a random variable. What matters is the **source probability distribution**, not merely how many characters appear. A 64-character hexadecimal string generated from a 32-bit seed **cannot possess 256 bits of secrecy**, even though the output is 256 bits or longer.

### 2.3. Unpredictability is the requirement for secrets

For an opaque bearer token, the main requirement is that an attacker cannot **guess a live credential** within a realistic attack budget. A strong CSPRNG must resist predicting future outputs from observed outputs under its security assumptions and seed.

### 2.4. Uniqueness does not imply secrecy

An auto-incrementing database ID can be **unique** yet trivial to predict. A JWT `jti` may need to be unique for tracking/replay detection, yet a unique `jti` **is not by itself a secret access token**. Conversely, strong random secrets have negligible collision odds, yet systems should still enforce unique constraints if a collision would cause severe impact.

## 3. Shannon entropy and min-entropy: two perspectives

For a random variable `X` with outcomes `x` having probability `p(x)`:

\[
H(X) = -\sum_{x} p(x)\log_2 p(x)
\]

This is **Shannon entropy**, measuring average uncertainty.

**Min-entropy**:

\[
H_{\infty}(X) = -\log_2\left(\max_x p(x)\right)
\]

Min-entropy matters when assessing the **probability of guessing right on the most advantageous trial**, because an attacker guesses the highest-probability value first.

### 3.1. Uniform source

If there are `N` **equiprobable** values:

\[
H(X) = H_{\infty}(X) = \log_2 N
\]

For example, 1 uniformly random byte has 256 outcomes:

\[
\log_2 256 = 8 \text{ bits}
\]

32 independent bytes, each uniformly 8 bits:

\[
32 \times 8 = 256\text{ bits}
\]

**The condition "independent and uniformly distributed" is crucial.** Do not naively add entropies of correlated sources; concatenating two **identical** 128-bit values does not yield 256 bits of entropy.

### 3.2. Biased source

Suppose a bit generator returns `0` with probability 0.9 and `1` with probability 0.1. For one draw:

\[
H_{\infty}(X)=-\log_2(0.9)\approx 0.152\text{ bits}
\]

There are two possible outcomes, yet **it does not achieve 1 bit of min-entropy**. Repeating this source 256 times yields only 256 × 0.152 ≈ 38.9 bits of min-entropy **if truly independent**. In practice, conditioning, correlation, and entropy source health must be evaluated rigorously.

**Never equate entropy to the output length of a hash/DRBG**; actual entropy may be bounded by the seed or entropy source.

### 3.3. Where is entropy assessed?

- **Cryptographic design estimate:** based on the entropy source, DRBG/CSPRNG implementation, and trusted security assumptions.
- **Threat-model estimate:** what does the attacker know about the seed, clock, process state, outputs, and environment?
- **Statistical tests:** can detect certain flaws, **yet cannot prove a generator is unpredictable**.

A sequence passing chi-square or monobit tests can still be completely predictable if generated from a PRNG with a public seed.

## 4. Bits of entropy do not equal character count

If a value is chosen **uniformly and independently** from an alphabet of `A` characters across `L` positions, ideal entropy is:

\[
H = L\log_2 A
\]

| Generation method | Possibility space | **Ideal** entropy | Notes |
| --- | --- | --- | --- |
| 6 decimal digits | `10^6` | ≈19.93 bits | Very small under high-rate online guessing |
| 8 decimal digits | `10^8` | ≈26.58 bits | Needs rate limits and TTL |
| 8 chars from 32-char alphabet | `32^8` | 40 bits | Only if sampled uniformly |
| 8 chars `A-Z,a-z,0-9` | `62^8` | ≈47.63 bits | Requires unbiased sampling |
| 16 CSPRNG bytes | `2^128` | 128 bits | Unpadded Base64URL is **22 chars** |
| 24 CSPRNG bytes | `2^192` | 192 bits | Unpadded Base64URL is **32 chars** |
| 32 CSPRNG bytes | `2^256` | 256 bits | Unpadded Base64URL is **43 chars** |

For instance, a 6-character string `"000000"` is just **one value**; if a program **always issues** that string, actual entropy is **0 bits**, regardless of being a "6-digit code."

### 4.1. Base64URL, hex, and encoding add no randomness

```text
32 random bytes -> Base64URL(no padding) -> 43 characters
32 random bytes -> hexadecimal           -> 64 characters
32 random bytes -> standard Base64        -> 44 characters (with "=" padding)
```

All three represent the same **256 bits** of data. Base64URL suits tokens in queries/bodies better than standard Base64 because it avoids `+` and `/`; however, **putting bearer tokens in URLs** still risks leakage via history, Referer headers, logs, and telemetry.

**More characters do not mean more entropy.**

### 4.2. Concatenating components does not automatically add entropy

```text
token = random128 || userId || timestamp
```

If user ID and timestamp are public or guessable, they do not strengthen the bearer secret beyond the 128-bit random portion. Worse:

```text
token = SHA256(userId || timestamp)
```

Here an attacker can brute-force user ID/timestamp combinations without breaking SHA-256.

## 5. Guessing tokens: probabilities and attack budgets

If a secret is chosen **uniformly from `2^k` values**, an attacker makes `q` distinct guesses, and **only one valid token is targeted**, the probability of success is approximately:

\[
P(\text{guess success}) \approx \frac{q}{2^k}, \quad q \ll 2^k
\]

If **many valid tokens** exist, the chance of hitting *any* live token in the space scales with the active token population; therefore assess **population size, attempt rate, and both online/offline threats**.

### 5.1. 6-digit code example

A code has 1,000,000 possibilities. Without limits, 100,000 distinct attempts yield roughly **10%** odds against a single valid code. With at most 3 distinct attempts during its active window, the upper bound is only:

\[
3/1{,}000{,}000 = 0.000003 = 0.0003\%
\]

That is why **short OTPs/user codes must have rate limiting, TTLs, per-transaction/account lockouts, and anti-distributed-guessing defenses**. You cannot substitute for rate limiting by saying "the code came from a CSPRNG."

### 5.2. 128-bit bearer secret example

A uniformly random 128-bit token has `2^128` possibilities. With one million distinct guesses against **one specific secret**:

\[
P \approx 10^6/2^{128} \approx 2.94\times10^{-33}
\]

This is the ideal probability assuming a sound generator/seed, no secret leakage, and no other vulnerability. In production systems, **token theft, key leaks, endpoint bugs, and overly broad permissions are far more realistic than brute-forcing 128/256 bits**.

### 5.3. Online vs. offline attacks

| Attack type | What the attacker has | Controls needed |
| --- | --- | --- |
| **Online guessing** | Tries tokens/codes against a live endpoint | Secret entropy, throttling, TTL, lockout/risk signals, rate limits |
| **Offline candidate testing** | Holds a verifier/hash/ciphertext or weak seed and tests locally | Strong entropy, token hashing/HMAC, key protection, no low-entropy seeds |
| **Theft/replay** | Possesses the exact token value | Storage protection, TLS, log redaction, sender constraints, revocation, short TTL |
| **Prediction from RNG flaw** | Observes outputs or knows seed/snapshot state | Proper CSPRNG, OS entropy, avoid deterministic/reused state |

**Increasing token length does not fix a token written in plaintext to logs.**

## 6. Collision probability: generating duplicates vs. guessing

When a system issues **n independent random tokens** from a space of `2^k`, when `n` is small relative to `2^(k/2)`, the probability of **at least one duplicate pair** is roughly:

\[
P_{\text{collision}} \approx \frac{n(n-1)}{2^{k+1}}
\]

This is the **birthday bound**. It differs from an attacker guessing **one specific secret**.

### 6.1. Practical examples

- `n = 10^9` 128-bit values: collision probability ≈ `1.47 × 10^-21`, negligible under uniform/independent assumptions.
- `n = 10^9` 96-bit values: collision probability ≈ `6.31 × 10^-12`; increasing to `n = 10^12` gives ≈ `6.31 × 10^-6` under the same assumptions.
- `n = 10^9` 64-bit values: collision probability ≈ `0.027` (about 2.7%); already concerning for identifiers requiring uniqueness.
- `n = 10^6` 64-bit values: collision probability ≈ `2.7 × 10^-8` under similar assumptions.

For 128–256-bit random bearer tokens, collision risk is tiny. Even so, place a **unique constraint** on record IDs/fingerprints and **retry with a fresh random sample** on collision, especially when uniqueness is a strict business invariant.

### 6.2. AEAD nonce uniqueness is more dangerous than ID collisions

In **AES-GCM**, reusing a nonce/IV under the same key can fatally compromise confidentiality and authenticity. With random 96-bit IVs, the birthday effect must be managed by **capping the number of encryptions under one key**; many designs prefer counter/nonce constructions guaranteeing uniqueness instead of relying solely on low collision odds.

**A "96-bit random value" may suit one role, yet cannot be used unboundedly for arbitrary cryptographic purposes.**

## 7. Standard PRNG, CSPRNG, and DRBG

### 7.1. Standard PRNG

`java.util.Random`, `ThreadLocalRandom`, and `SplittableRandom` are useful for simulations, sampling, randomized algorithms, or test data. They **are not designed as sources of cryptographic secrets**; seeds and internal states can be algorithmically predicted or recovered.

Example **wrong in production**:

```java
// WRONG: java.util.Random is unsuitable for generating bearer secrets.
Random random = new Random(System.currentTimeMillis());
long refreshToken = random.nextLong();
```

Timestamps further narrow the seed search space. Mixing in more complicated non-cryptographic seeds **does not turn `Random` into a CSPRNG**.

### 7.2. CSPRNG

A **cryptographically secure pseudorandom number generator** is designed to resist prediction under cryptographic assumptions, including preventing an attacker from practically predicting future outputs from observed outputs while secret state is protected.

In Java, use `java.security.SecureRandom` from a **trusted provider** instead of `Random` when generating secrets. **`SecureRandom` does not prove the host environment is uncompromised**: if an attacker reads process memory/seed, swaps providers, or injects outputs, randomness can still be broken.

### 7.3. DRBG and entropy sources

A **DRBG (Deterministic Random Bit Generator)** is a type of CSPRNG seeded with sufficient entropy that generates arbitrary bytes algorithmically and manages state/reseeding. "Deterministic" does not mean "insecure": **outputs must remain unpredictable while the seed/state is secret and sufficiently entropic**.

```mermaid
flowchart LR
    HW[Hardware/OS entropy events] --> COLLECT[Entropy collection + conditioning]
    COLLECT --> SEED[Seed material with evaluated entropy]
    SEED --> DRBG[CSPRNG/DRBG state]
    DRBG --> OUT[Unpredictable bytes]
    OUT --> TOK[Token / nonce / key]
    RESEED[Reseed per provider/security policy] --> DRBG
```

Sources and DRBGs are specified in **NIST SP 800-90A** (DRBG mechanisms), **SP 800-90B** (entropy sources), and OS/provider guidance. This model is explanatory and does not imply every `SecureRandom` on every platform uses the exact same algorithm.

### 7.4. Forward/backtracking resistance should not be assumed

A DRBG may offer properties that prevent recovering prior outputs if current state leaks (*backtracking resistance*) or recover unpredictability after reseeding once an attacker loses control (*prediction resistance* under specific conditions). Actual guarantees depend on implementation and reseed design. Never assume every CSPRNG guarantees all such properties in all scenarios.

## 8. OS entropy, startup, and virtualized environments

Application software should normally **not collect its own "noise" or timestamps** for entropy. Rely on the OS cryptographic RNG and a vetted provider, initialized/seeded per platform guidelines.

### 8.1. Linux/Unix and Windows

- Modern Linux provides a kernel cryptographic RNG and APIs such as `getrandom()`; initialized state must be ensured by the OS/boot process.
- Windows provides platform-appropriate OS cryptographic RNG APIs.
- JVM `SecureRandom` uses security providers whose implementations/seeding strategies vary by OS, JDK, and configuration.

Never replace the source with `System.nanoTime()`, PID, MAC address, thread ID, CPU usage, or request sequence numbers. Those values typically have low entropy and allow attackers to narrow the search space.

### 8.2. Containers, images, and VM cloning

A new container **is not an independent entropy source** simply because it has a different container ID. When launching multiple containers/VMs from a snapshot, ensure OS RNG/DRBG state is properly reseeded/initialized, especially in embedded environments, VM restores, and cloned images.

Risks to evaluate:

1. Snapshots duplicate process memory including DRBG state.
2. Two instances continue emitting the same output sequence without reseeding/isolation.
3. Secret/token collisions or predictability occur outside design assumptions.

Keep OS/JDK updated, verify security providers, review VM snapshot restoration procedures, and **never serialize/back up a `SecureRandom` state object to seed other instances**.

### 8.3. Is `SecureRandom.getInstanceStrong()` mandatory?

**Not mandatory** for generating every token. That API selects an algorithm/provider from `securerandom.strongAlgorithms` and may have different blocking/latency behavior. A `new SecureRandom()` with a standard CSPRNG provider, properly initialized OS, and sound configuration is usually appropriate for application needs.

Never fix a slow system by calling `getInstanceStrong()` on **every request**, nor pick an obscure algorithm merely because its name sounds "strong."

## 9. Java: generating opaque tokens with `SecureRandom`

This example **can serve as an implementation baseline** for opaque secrets; policy, storage, and HTTP handling still require dedicated design.

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class OpaqueTokenGenerator {
    // A SecureRandom instance from the chosen provider may be reused.
    // Do not call setSeed with a timestamp to "add entropy."
    private final SecureRandom random = new SecureRandom();

    public String newOpaqueToken() {
        byte[] bytes = new byte[32]; // 256 bits of random material
        random.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
```

### 9.1. What the example guarantees—and does not guarantee

If `SecureRandom`/provider/OS operate properly, this code provides 32 random bytes suitable for an **opaque bearer secret**. Yet it **does not** include:

- Client/subject/tenant binding, `aud`, `scope`, and token type.
- TTL, unique constraints, persistence, or hashed/HMAC token storage.
- Refresh-token rotation, revocation, or incident response.
- Log redaction, TLS, security headers, or sender constraints.
- Rate limits, failure handling, and monitoring.

**A random secret is not by itself a valid OAuth access token**; the AS must persist/describe metadata and the RS must verify authorization rules.

### 9.2. Do not log newly generated tokens

```java
String token = generator.newOpaqueToken();

// WRONG: credential can be copied from logs.
// logger.info("Issued refresh token {}", token);

// SOUND IN PRINCIPLE:
audit.recordIssuedToken(
        safeTokenRecordReference,
        clientId,
        expiresAt,
        "REFRESH_TOKEN");
```

`audit` here is a **hypothetical** interface. It must record safe metadata without taking the raw secret string as an argument or field.

## 10. Generating numeric and character codes without modulo bias

Even with a CSPRNG, the step of **mapping bytes into an alphabet** can introduce bias if coded carelessly.

### 10.1. Modulo error

```java
// WRONG if alphabet size does not divide 256 evenly.
int index = (byteValue & 0xff) % alphabetLength;
```

For example, picking 1 of 10 digits from a uniform byte 0..255 using `% 10`: because 256 is not divisible by 10, digits 0–5 appear **26 times**, while 6–9 appear only **25 times** out of 256 possible inputs. The output is **non-uniform**; bias accumulates over longer strings or smaller secret spaces.

### 10.2. Use bounded `SecureRandom.nextInt`

```java
import java.security.SecureRandom;
import java.util.Locale;

public final class HumanCodeGenerator {
    private static final SecureRandom RNG = new SecureRandom();

    public static String sixDigitCode() {
        int value = RNG.nextInt(1_000_000);
        return String.format(Locale.ROOT, "%06d", value);
    }
}
```

`SecureRandom.nextInt(bound)` uses rejection sampling internally to avoid modulo bias across the requested integer range. **Still, it holds only ~19.93 bits of entropy.** Such a code must be bound to a transaction, TTL, attempt limit, and brute-force detection, and **never** used as a long-lived opaque access/refresh token.

### 10.3. Picking characters from an alphabet using bounded RNG

```java
import java.security.SecureRandom;

public final class AlphabetCodeGenerator {
    private static final String ALPHABET =
            "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
    private static final SecureRandom RNG = new SecureRandom();

    public static String generate(int length) {
        if (length < 1 || length > 128) {
            throw new IllegalArgumentException("Invalid length");
        }

        StringBuilder out = new StringBuilder(length);
        for (int i = 0; i < length; i++) {
            int index = RNG.nextInt(ALPHABET.length());
            out.append(ALPHABET.charAt(index));
        }
        return out.toString();
    }
}
```

Omitting visually ambiguous characters helps users type the code. In exchange, the **possibility space** depends on the exact alphabet size and length; never claim "40 bits" without computing `L × log2(A)` with the **actual A**.

### 10.4. Truncation and normalization can destroy entropy

If 43 Base64URL characters are generated yet a database column keeps only 20 characters, the system **has truncated the token space**, even risking collisions. If a backend silently lowercases or strips punctuation, entropy and uniqueness change. Secret tokens should be handled **byte-exact**—never lowercased, arbitrarily canonicalized, trimmed, or silently truncated.

## 11. OAuth `state`, OIDC `nonce`, and PKCE `code_verifier`

All three are typically random strings, yet **protect different boundaries**:

| Value | Generator/holder and usage | Security role | Common mistake |
| --- | --- | --- | --- |
| OAuth `state` | Client generates before auth request, compares on callback | Binds callback to browser/client transaction; helps prevent CSRF/mix-up by design | Using a constant or not checking on callback |
| OIDC `nonce` | OIDC client generates, sends in auth request when applicable, verifies in ID token | Binds ID token to authentication request, mitigating substitution/replay | Checking mere existence instead of matching the sent nonce |
| PKCE `code_verifier` | OAuth client creates and keeps secret until token request | Proves token exchanger belongs to transaction that generated `code_challenge` | Using a guessable secret or reusing across all requests |
| OAuth `code_challenge` | Client derives from verifier, sends in auth request | Public commitment to `code_verifier`, **not a secret** | Generating an independent challenge and failing the exchange |

### 11.1. PKCE: 32 bytes → 43 Base64URL characters

RFC 7636 defines `code_verifier` as a high-entropy string of **43–128 characters** from the allowed unreserved set. The recommended method is **32 random octets** Base64URL-encoded without padding into **43 characters**, yielding **256 bits** from the random bytes when the RNG is sound.

```java
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class PkceValues {
    private static final SecureRandom RNG = new SecureRandom();
    private static final Base64.Encoder B64URL =
            Base64.getUrlEncoder().withoutPadding();

    public static String newCodeVerifier() {
        byte[] bytes = new byte[32];
        RNG.nextBytes(bytes);
        return B64URL.encodeToString(bytes);
    }

    public static String s256Challenge(String verifier)
            throws java.security.NoSuchAlgorithmException {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(verifier.getBytes(StandardCharsets.US_ASCII));
        return B64URL.encodeToString(digest);
    }
}
```

**Note:** `SHA-256` in `S256` does not "add another 256 bits of entropy." It produces a derived commitment from a high-entropy `code_verifier`. The authorization request carries `code_challenge`; the token request carries `code_verifier`. For public clients, **prefer `S256`**; avoid `plain` unless the environment/profile truly permits it for an evaluated reason.

### 11.2. PKCE verifier lifecycle

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization server
    participant U as User browser
    C->>C: SecureRandom -> code_verifier
    C->>C: SHA-256 + Base64URL -> code_challenge
    C->>U: Authorization request + challenge + state
    U->>AS: Login/consent
    AS-->>C: Authorization code via callback
    C->>C: Validate state and issuer/transaction binding
    C->>AS: POST /token + code + code_verifier
    AS->>AS: Verify code, redirect/client binding, S256 challenge
    AS-->>C: Access token (+ ID token if OIDC, RT if issued)
```

The verifier must be stored **per authorization transaction**; never reuse one static verifier across all users or write it into URLs/tracing. The token endpoint must verify verifier/challenge per RFC rather than letting the client assert it verified itself.

### 11.3. `state`: sufficient entropy + session binding

A random `state` stops others from guessing it, yet **randomness alone does not ensure the callback binds to the right browser session**. The client must:

- Generate a fresh `state` for every transaction.
- Store `state` tied to the exact browser/session context with a TTL.
- Match `state` exactly on callback (or verify integrity if structured).
- Accept callbacks only for the right **issuer/client/redirect transaction** per profile.
- Clear state after processing; prevent arbitrary reuse of old states.

An implementation can use an opaque random `state` with server-side mapping; if using a self-contained `state`, enforce integrity binding, expiration, and replay controls. Never embed access/refresh tokens inside `state` simply because it traverses the browser.

### 11.4. OIDC `nonce`: not a Bearer token

An OIDC `nonce` is sent in the authentication request in applicable flows/profiles and returned in the ID token for RP verification. In Authorization Code flow, requiring a `nonce` depends on profile; if sent, **its exact match must be verified**. Never assume every OIDC ID token always carries a `nonce`.

An OIDC `nonce` grants no API permissions and does not replace `state`, PKCE, or access tokens. A 256-bit `nonce` does not compensate if the RP skips checking `aud`, `iss`, or the ID token signature.

## 12. Opaque access tokens and refresh tokens: how much entropy?

For opaque tokens usable as **bearer secrets**, unpredictability must resist realistic attacks. In new designs, **32 CSPRNG bytes (~256 bits ideal)** is a practical, widely adopted, straightforward choice for opaque access/refresh tokens; 16 bytes (~128 bits) also offers a vast space, though the exact choice depends on lifetime, population, risk model, organizational standards, and issuance architecture.

### 12.1. A random access token does not self-carry scope/audience

```text
raw opaque token: qC_s8v... (random secret)

AS protected token record:
    token_ref   = internal-identifier
    client_id   = orders-web
    subject     = user-42
    audience    = https://api.example.com/orders
    scope       = orders.read
    expires_at  = T
    status      = ACTIVE
```

The raw token string need not embed claims; AS/RS look up metadata via token store/introspection. **Randomness protects against secret guessing**, while `aud`/scope/lifetime/owner protect against unauthorized scope/purpose.

### 12.2. Refresh tokens require stronger lifecycle protection

Refresh tokens can outlive access tokens and mint new access tokens. Even with 256 bits of entropy, a refresh token:

- Can be copied from browser storage, mobile backups, server logs, or process memory.
- Requires rotation or sender constraining per client type and OAuth Security BCP.
- Requires refresh-token family/grant tracking, reuse detection, expiry, and revocation.
- Must never be sent to resource APIs in place of an access token.

**High entropy never substitutes for refresh-token rotation and storage controls.**

### 12.3. Tokens in URLs can still be stolen

A 256-bit token placed in a URL query string can easily be recorded in:

- Browser history and copied URLs.
- Reverse-proxy/access logs.
- Analytics, error reporting, and tracing.
- Referrer headers on cross-origin navigation under certain conditions.

OAuth Bearer access tokens should be transmitted per the appropriate profile, typically via `Authorization: Bearer` over HTTPS. Avoid placing bearer tokens in URLs whenever a safer transport option exists.

## 13. Device Authorization Grant: `device_code` and `user_code` need different entropy

RFC 8628 uses two codes with distinct roles:

- **`device_code`:** a high-entropy secret held by the client to poll the token endpoint.
- **`user_code`:** a short, human-typable code entered on a phone/browser to link and approve the transaction.

### 13.1. Two distinct threat profiles

| Code | Who sees it? | Primary threat | Controls |
| --- | --- | --- | --- |
| `device_code` | Device client and AS; kept non-public by design | Theft/redemption by attacker | High-entropy CSPRNG, keep secret, TTL, client binding, one-time consume |
| `user_code` | Displayed publicly on TV and typed into AS | Online guessing, phishing, wrong-device approval | Sufficient code space, TTL, rate limits, user confirmation, anti-abuse |

Do not make `user_code` 43 characters long just to reach 256 bits, because users cannot practically type it. Instead, **design UX and anti-brute-force controls** suited to lower entropy. **Never allow `user_code` to directly redeem tokens.**

### 13.2. Online guessing probability for `user_code`

With 8 characters from a 32-character alphabet, the ideal space is `32^8 = 2^40`. With 6 decimal digits, only `10^6` possibilities exist. In both cases, the AS must also consider:

- How many pending transactions are open concurrently?
- Are rate limits enforced per IP, account, client, device, and globally?
- How long does the user code live?
- Does the user clearly see the client name and scopes before clicking approve?
- Could an attacker socially engineer the user into entering an attacker-obtained code?

**Rate limits and anti-phishing cannot be deduced from entropy alone.** An attacker can request a legitimate device code and trick a victim into approving it on the real AS page regardless of how much entropy the code has.

### 13.3. Approval codes are not refresh-token keys

Some systems "reuse" `user_code` as a refresh token because it already sits in the DB. This is a severe flaw: `user_code` was displayed to the user and has limited entropy, not a long-lived secret. The token endpoint must issue **fresh access/refresh tokens per AS policy**, never echoing the user code.

## 14. OTPs, verification codes, and password reset tokens

Goals and security expectations differ:

| Value | Typical design entropy | Context | Other mandatory controls |
| --- | --- | --- | --- |
| 6-digit OTP | ≈19.93 bits if uniform | User-typed, short-lived | Rate limit, TTL, attempt counter, transaction binding |
| 8-digit OTP | ≈26.58 bits if uniform | User-typed, short-lived | Same controls as above |
| Email verification bearer link | Should be high entropy, e.g., 128–256 bits | Link/secret may leak via email/logs | Single-use, TTL, audience/action binding |
| Password reset bearer link | Should be high entropy, e.g., 128–256 bits | Highly sensitive action | Atomic one-time consume, TTL, session/CSRF rules, anti-enumeration |
| TOTP seed secret | Must be generated/protected like a cryptographic key | Derives time-based codes | Protected key storage, drift window, lockout |

A **6-digit TOTP** displays ~20 bits per code, yet it is not "an RNG picking a fresh OTP every 30 seconds" in the same way as a random email link: TOTP uses a **high-entropy secret seed** combined with time/counter and HMAC per standard. Never use a TOTP seed as a refresh token.

### 14.1. A password reset link is still a capability token

A link like `https://example.com/reset?token=...` may require a query parameter for UX. You must enforce:

- Strong random token, action/subject binding, and short TTL.
- No logging of full URLs, an appropriate `Referrer-Policy`, and minimal third-party resources on the reset page.
- Atomic one-time consumption, no reuse.
- Screens/responses preventing account-existence enumeration.
- Invalidating old tokens or rotating per policy when issuing a new reset token.

**Do not confuse a password-reset bearer secret with an OAuth access token**, even though both use randomness.

### 14.2. CSPRNG for numeric codes does not replace input-rate controls

If `SecureRandom.nextInt(1_000_000)` produces an unbiased 6-digit code, there are still only one million possibilities. A page with unlimited attempts or no expiration **is insecure**. Every low-entropy UX secret must be compensated by **online attack controls**.

## 15. JWT: is a random `jti` needed, and what does the signature protect?

A JWT may be a **signed JWS** with claims `iss`, `aud`, `sub`, `exp`, `scope`, and optional `jti`. For JWT access tokens, anti-forgery rests primarily on **signatures/MACs and validation policy**, **not** solely on `jti` randomness.

### 15.1. `jti` is an identifier, not implicitly a secret

`jti` (JWT ID) distinguishes token instances for auditing, denylisting, or certain replay controls. It can be generated using a CSPRNG:

```java
import java.security.SecureRandom;
import java.util.Base64;

final class JwtId {
    private static final SecureRandom RNG = new SecureRandom();

    static String newJti() {
        byte[] bytes = new byte[16]; // 128-bit random identifier
        RNG.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
```

This is simply a way to generate a **unique-ish identifier** over a large space, not a requirement that every JWT `jti` be exactly 128 bits. `jti` **does not prevent replay on its own** if the RS accepts the same JWT repeatedly without state/proof controls.

### 15.2. A signed JWT can carry predictable claims and remain unforgeable

A JWT containing `sub=user-42, scope=orders.read, exp=T` has a predictable payload, yet an attacker **cannot craft a validly signed JWS** if keys, algorithms, and validators are properly protected. Therefore:

- Never judge JWT security by "how random the payload looks."
- Verify **issuer, expected audience, token type/profile, signature, claims/time, scope, and data permissions** at the RS.
- Signing does not encrypt content: JWT payloads are normally **readable** without JWE.
- A stolen Bearer JWT can still be reused without sender constraints/revocation.

### 15.3. A random `jti` does not rescue broken signature verification

If an API accepts `alg=none` outside policy, skips audience, or fetches public keys arbitrarily from attacker-supplied headers, a 128/256-bit `jti` fixes nothing. Randomness is **one layer** in the design, not a substitute for validation.

### 15.4. A JWT might carry no client-supplied secret entropy

Never send an ID token to a resource API in place of an OAuth access token simply because it is a valid JWT. **Token type, audience, and intended recipient** are separate conditions; an ID token with a strong `nonce` must still be rejected by an API under its access-token profile.

## 16. Different nonces in cryptography: AEAD IV, OIDC nonce, and DPoP `jti`

"Nonce" means **number used once**, yet technical requirements depend on the protocol:

| Value | Main objective | Must it be secret? | Key requirement |
| --- | --- | --- | --- |
| AES-GCM IV/nonce | Never repeat under the same encryption key | Usually **no** | **Uniqueness under one key**; 96-bit IV commonly used |
| OIDC `nonce` | Bind ID token to authentication request | Not a bearer credential | Unpredictable enough / matches transaction per profile |
| OAuth `state` | Bind authorization callback | Usually needs unpredictability/integrity | Exact match + session binding + expiry |
| PKCE verifier | Secret binding authorization code | **Yes** during transaction | High-entropy CSPRNG + S256 |
| DPoP `jti` | Replay detection for proof | Need not be secret | Uniqueness within replay window, RS replay cache |
| JWT `jti` | Token identifier | Need not be secret | Uniqueness/namespace per purpose |

### 16.1. AES-GCM: uniqueness matters more than "looking random"

AES-GCM requires **never reusing an IV/nonce across two distinct encryptions under the same key** under standard assumptions. If using random 96-bit nonces, manage invocation limits and collision risk; if using counter-based nonces, guarantee **atomic allocation**, crash recovery, multi-instance coordination, and no counter wraparound.

```text
AES-GCM:
    key = secret cryptographic key
    nonce = per-message unique IV under that key

INVALID:
    same key + same nonce for two different plaintexts

VALID DESIGN GOAL:
    unique nonce per key, with enforced invocation limits
```

**Never reuse a random string generated for `access_token` as an AES-GCM IV across multiple encryptions.** Each artifact has its own purpose, length, lifecycle, and uniqueness requirement.

### 16.2. ECDSA signing nonce can leak the private key

Signature schemes like ECDSA use an ephemeral secret `k` per signature. If `k` is reused, lacks entropy, or leaks, the private key can be recovered under specific conditions. **Use a standard signature library / reputable provider**, and avoid generating signing nonces manually. Deterministic ECDSA per RFC 6979 is an intentional standardized design, **not permission** to use a weak PRNG.

This illustrates that **randomness requirements are algorithm-dependent**: a JWT `jti` is not an ECDSA signing nonce, and an AES-GCM IV is not an OAuth `state`.

### 16.3. Domain separation

When deriving multiple secrets from one master secret via a KDF, use **purpose-specific labels/contexts** so outputs never collide across purposes and avoid cross-protocol confusion. Never take one random token and "split it in half" for a refresh token, HMAC key, and CSRF state without explicit entropy/KDF design.

In most token applications, it is simpler to **invoke a fresh CSPRNG call per secret**, using dedicated keys managed through a key-management system.

## 17. Salt, IV, key, and token secret are not interchangeable

### 17.1. Password salt

A salt in password hashing prevents precomputed/rainbow-table attacks and ensures distinct hashes even when users pick the same password. Salts generally **do not need to be secret**, yet must be **unique with very high probability** and sized/generated per the KDF rules. A 16-byte random salt is a common choice where supported by the framework/KDF.

Passwords are typically **low-entropy** inputs, requiring **brute-force-resistant password hashing/KDFs** such as Argon2id per policy, not `SHA-256(password + salt)`.

### 17.2. Random token hashing

Opaque access/refresh tokens **generated from a high-entropy CSPRNG** can often be stored at the AS as a **cryptographic hash or keyed HMAC** to limit the impact of database breaches. When length and entropy are strong, SHA-256 of a random token is preimage-resistant under standard threat models; HMAC further supports domain separation and reduces correlation exposure, though the key must be protected.

Do not blindly apply one rule—"hash every token like a password with Argon2"—without considering **entropy and lookup performance**; low-entropy passwords need slow KDFs, whereas high-entropy tokens usually suit fast digests/HMACs for indexed lookups. Even when storing digests, **RS/introspection must still check TTL, client, subject, audience, scope, and revocation state**.

### 17.3. Cryptographic key

An AES-256 key requires **256 bits of proper key material**, not a password padded to 32 bytes. Random keys can be generated via CSPRNG/KMS; deriving from a password requires an appropriate KDF with salt and work factor. JWT signing keys (HS256 HMAC secrets, private signing keys) require key management, rotation, and algorithm constraints.

### 17.4. Nonce/IV

A nonce/IV may be **public**, yet reusing it can be catastrophic depending on the algorithm. Password salts can also be public. **Secrecy** of an access token and **uniqueness** of a GCM IV are distinct requirements; never apply the same "random enough" logic to both while ignoring uniqueness and usage bounds.

## 18. Secure token generation and issuance: pipeline and constraints

Conceptual flow for AS issuance of a new opaque token:

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization server
    participant RNG as OS-backed CSPRNG
    participant DB as Protected token store
    participant RS as Resource server
    C->>AS: Validated authorization grant
    AS->>AS: Verify client, user/actor, scope, resource, and policy
    AS->>RNG: Generate 32 random bytes
    RNG-->>AS: Unpredictable secret bytes
    AS->>AS: Base64URL encode and compute token fingerprint
    AS->>DB: Commit token hash/ref + metadata + exp
    DB-->>AS: Persisted
    AS-->>C: access_token + type + expires_in + granted scope
    C->>RS: Authorization Bearer access_token
    RS->>AS: Introspect or verify token per profile
    AS-->>RS: Trusted state/metadata
    RS->>RS: Enforce aud/scope/tenant/object policy
```

**The sequence never permits issuing a token simply because random bytes were generated.** The AS must authenticate the client/grant, decide scopes/resources, manage the token record, and emit the response only when issuance satisfies all consistency rules.

### 18.1. Unique constraints and retries

If a token digest/identifier collides with an existing record (exceedingly rare under a strong CSPRNG), **never overwrite the old token**. Enforce a unique index, handle collisions by **generating a fresh independent random sample** with bounded retries. If collisions repeat or the RNG errors, raise an incident rather than looping indefinitely.

### 18.2. Atomic redeem/revoke

Entropy does not prevent concurrent requests from reusing the same old refresh token. **Refresh rotation/reuse detection** requires CAS/transactional locking or consistent semantics to handle concurrent refreshes; password-reset/device codes likewise require **one-time consume**. Never rely solely on a random `jti` to stop double redemption.

### 18.3. Lifetime and clock management

- `expires_in` is a relative duration returned by the AS for access tokens.
- JWT `exp` is normally a NumericDate (seconds).
- Storage/caches must never retain a secret as valid past its lifecycle policy.
- Randomness never replaces issuer/audience/scope/time validation.

### 18.4. Idempotency must not arbitrarily re-emit raw secrets

When an HTTP token issuance response is lost, a retry must not cause the AS to **reissue tokens outside policy** or loop indefinitely. Flows such as authorization code, refresh rotation, and device code must enforce proper one-time-use, idempotency, and recovery contracts. Simply minting a new random token on every retry **does not fix replay vulnerabilities**.

## 19. Token storage: high entropy still needs protection

| Location | Threat | Control |
| --- | --- | --- |
| Browser JavaScript storage | XSS, extensions, shared devices | Threat model, BFF/secure session when appropriate, TTL |
| Mobile app | Backups/rooting, malware, logcat | Keychain/Keystore, avoid logs, device binding if available |
| CLI | Shell history, file permissions, process list | OS credential store, secret file ACLs, no CLI-arg tokens |
| Server runtime | Debug dumps, APM, exception strings | Secret redaction, least privilege, memory lifecycle |
| AS database | Breaches/backups | Hash/HMAC opaque tokens, encrypted backups, ACLs |
| Shared cache | Accidental key/value dumps | Token fingerprint keys, resource context, short TTL |
| Tracing/logs | Long retention and broad viewer base | Never write raw tokens or Authorization headers |

### 19.1. Prioritize redaction at the source

An access token logged once can propagate into many downstream systems (APM, SIEM, backups, chat, issue trackers). Hiding it only in a dashboard is insufficient. Filter at HTTP middleware, exception handlers, tracing, metrics, request dumps, and test harnesses.

### 19.2. Hashing tokens in DB does not replace API authorization

Hashing/HMAC limits database-leak impact; it does not narrow `orders.read` down to `orders.read:own`. An RS must still verify token status and tenant/object permissions. Never confuse **preimage resistance** with OAuth authorization.

## 20. Threat modeling for entropy and RNG

A security review should ask:

1. **Which artifacts are secrets?** Access/refresh tokens, PKCE verifiers, TOTP seeds, signing keys, or reset links?
2. **Which artifacts only need uniqueness?** JWT `jti`, AES-GCM nonces (per key), database IDs?
3. **What is the randomness source?** OS-backed CSPRNG, JDK provider/version, embedded entropy source?
4. **What are the entropy assumptions?** How many bits, uniform/independent, can the seed be guessed?
5. **Can outputs get distorted?** Truncation, lowercasing, modulo bias, restricted alphabets, URL encoding?
6. **What are token population and lifetime?** How many active values, issuance rate, attacker guess budget?
7. **Where can they leak?** Logs, browser, backups, APM, caches, URLs, network?
8. **Are replay defenses present?** TTL, one-time consume, sender constraints, refresh rotation?
9. **Are clones/restarts handled?** VM snapshots, RNG reseeding, unique constraints?
10. **Is there measurement/monitoring?** Collision alarms, issuance failures, duplicate token references, security audits?

### 20.1. CSPRNG statistical tests are not an entropy certificate

**Monobit/frequency/run tests** can catch certain output biases in a test harness. Yet a deterministic generator with a public seed can pass many statistical tests while remaining **insecure**. Therefore:

- Rely on **standard implementations and provider reviews**, never custom PRNGs.
- Apply OS and JVM security advisories/updates.
- Monitor operational failures such as **duplicate tokens, rejected RNG providers, provider downgrades, and clone anomalies**.
- Never log thousands of real tokens to "analyze entropy."

### 20.2. Can deterministic RNGs be used in tests?

Deterministic fake RNGs can be used in **isolated unit tests**, provided they cannot become a production provider and test tokens hold no real privileges. Never ship fixed-seed/test implementations into production runtimes behind loosely controlled feature flags.

### 20.3. RNG failures must fail closed

If an environment cannot supply trustworthy entropy or the provider throws errors:

- **Never fall back** to timestamps, `Random`, or constant strings to preserve uptime.
- Refuse to issue low-entropy bearer tokens.
- Emit operational errors/alerts containing zero raw secrets.
- Fix the OS/provider/environment before resuming secret issuance.

## 21. Case study 1 — Hashing a timestamp into a refresh token

**Context:** A service uses the following approach:

```java
// WRONG: SHA-256 creates no entropy from predictable inputs.
String input = userId + ":" + System.currentTimeMillis();
byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(input.getBytes(StandardCharsets.UTF_8));
String refreshToken = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(digest);
```

The output has **43 Base64URL characters**, matching a 32-byte CSPRNG token. Developers assumed the two were equivalent because both produce 256 bits via SHA-256.

**Analysis:** An attacker knowing the user ID can estimate login time from logs/browser/UI and test a small range of timestamps. **Actual entropy is bounded by input unpredictability**, not the SHA-256 digest length. A strong hash is not a source of new secrecy.

**Right design:**

1. Generate refresh tokens from **32 bytes of `SecureRandom`**.
2. Store user/client/issued-at metadata in a trusted **token store**, not as seed material for the bearer secret.
3. Store a digest/HMAC of the token for lookup; protect refresh-token families, TTL, rotation/revocation.
4. Test that no fallback path leads to predictable generators.
5. Never log raw refresh tokens.

**Lesson:** **Hashing predictable data does not replace a CSPRNG.**

## 22. Case study 2 — Using UUID v4 for every secret and confusing 128 with 256 bits

**Context:** An API uses `UUID.randomUUID().toString()` for password reset tokens. The team claims "UUIDs are 128 bits" and reports each token has **128 bits of entropy**, or even **256 bits** after hashing it with SHA-256.

**Analysis:** UUID version 4 reserves fixed bits for version/variant, leaving **122 random bits** in its structure. Java's `UUID.randomUUID()` uses a cryptographically strong pseudo-random generator per Java's contract, so UUID v4 is **not automatically insecure**, and 122 bits may suffice for certain uses under a specific threat model. However:

- It **does not contain a full 128 random bits**.
- Hashing a UUID with SHA-256 **adds zero entropy**—it does not upgrade it to 256 bits.
- UUID is a versioned identifier format, not a universal choice for every bearer secret or cryptographic key.
- If the design requires a 256-bit secret, use **32 bytes of `SecureRandom`** rather than relying on UUID formatting.

**Right design:** Distinguish **UUID v4 for identification** from **256-bit opaque secrets**. If reset tokens use UUID v4, evaluate lifetime, rate limits, active population, token exposure, and policy explicitly; never misstate its strength. For new designs, 32 CSPRNG bytes are simpler with a cleaner contract.

**Lesson:** **Data-type bit length differs from true bits of entropy.**

## 23. Case study 3 — Static PKCE verifier across all authorization requests

**Context:** An SPA generates one `code_verifier` once at frontend build time and stores it as a constant. It computes `code_challenge=S256(code_verifier)` and sends it on every authorization request. The verifier length is still 43 characters.

**Problem:** The verifier is public inside the JS bundle; an attacker can compute it directly. `S256` cannot save an **already known** verifier. PKCE loses its per-transaction security binding.

**Right design:**

1. Generate a **fresh `code_verifier` per authorization transaction** via CSPRNG.
2. Use sufficient entropy (e.g., 32 bytes) and unpadded Base64URL.
3. Compute the challenge using SHA-256 of the verifier.
4. Keep the verifier secret in secure transaction state until the token request.
5. AS must verify verifier/challenge; client validates callback/`state` per policy.
6. Clean up transaction state upon completion or expiration.

**Lesson:** **Valid length with the wrong source or reuse remains insecure.**

## 24. Case study 4 — VM snapshot clones RNG state

**Context:** A legacy system implements its own DRBG, seeded during image build. Dozens of VM clones are restored from the same snapshot of a running process with identical DRBG state.

**Problem:** Clones can emit the exact same sequence of random bytes in the same order, causing duplicate tokens or predictable secrets once an attacker learns state from one clone. Increasing tokens from 16 to 32 bytes **fixes neither the entropy source nor state duplication**.

**Right design:**

- Use an updated OS-backed CSPRNG/provider instead of holding static seeds yourself.
- Verify VM restore/clone procedures and platform-appropriate reseeding.
- Never serialize RNG state from template images into new instances.
- Maintain unique constraints and duplicate-issuance alarms to spot anomalies.
- During an incident, assess and revoke/rotate potentially affected tokens or keys.

**Lesson:** **Very long outputs cannot compensate for duplicated seed state.**

## 25. Case study 5 — Short device `user_code` lacking anti-brute-force protection

**Context:** A smart TV displays a 6-digit numeric code. The AS allows entering codes from any IP without rate limits, and codes stay valid for 2 hours.

**Problem:** The space is only one million possibilities **per code**; many pending codes raise the odds of guessing any active session. Attackers can automate guessing to hijack devices, or use social engineering to trick victims into typing an attacker-created code.

**Right design:**

- CSPRNG generates user codes with an unbiased distribution.
- Short lifetimes suited to UX and pending transaction volume.
- Combined IP/account/client/device/global rate limits and abuse detection.
- Verification UI clearly displays **client/device/scopes**, and the user confirms on a device they own.
- `device_code` is a **separate high-entropy secret**, never displayed on screen, and `user_code` never redeems tokens.
- Audit logging and protecting the token endpoint against retries/replay.

**Lesson:** **Low entropy for human-typable codes is a controlled trade-off, not a permission bypass.**

## 26. Case study 6 — Modulo bias and flawed alphabet mapping

**Context:** API keys are generated by taking each byte from `SecureRandom` and computing `byte % 62` to pick characters. The team reports 32-character keys have `32 × log2(62)` bits of entropy.

**Problem:** Because 256 is not divisible by 62, modulo causes some characters to appear more often; **the output distribution is non-uniform**, so the uniform formula `L log2(A)` no longer holds exactly. Often the bias is modest, yet **claiming full ideal entropy is inaccurate**; worse variants can introduce severe bias, negative-index bugs, or length truncation.

**Right design:**

```java
// Uniform selection via bounded SecureRandom:
int index = secureRandom.nextInt(ALPHABET.length());
char next = ALPHABET.charAt(index);
```

Or generate **raw 32 bytes and Base64URL-encode** to avoid custom mapping logic. Add unit tests for alphabet/length, while never treating statistical tests as certification of cryptographic security.

**Lesson:** **A strong CSPRNG can still have its distribution skewed at the encoding/mapping step.**

## 27. Case study 7 — AES-GCM using a fixed IV because "the key is secret"

**Context:** A backend encrypts refresh-token storage with AES-GCM, hardcoding a constant 12-byte IV `00...00` for every record under the same AES key.

**Problem:** **Nonce reuse under the same key** severely breaks AES-GCM security; a strong 256-bit key and 256-bit random tokens **do not compensate**. A GCM IV need not be secret, yet **must be unique per key per the algorithm**.

**Right design:**

- Use a standard AEAD library, 96-bit nonces per profile where applicable.
- Use a unique nonce per encryption under the same key, with generation/usage limits and key rotation.
- For counter-based nonces, ensure distributed coordination, crash recovery, and no wraparound.
- Store the nonce alongside ciphertext/tag in a safe format; never repeat under the same key.
- If nonce reuse is detected in production, treat it as an incident requiring exposure assessment and key rotation/re-encryption.

**Lesson:** **Some nonces require uniqueness stronger than merely "looking random."**

## 28. Case study 8 — High-entropy tokens leaked via telemetry

**Context:** An AS properly generates opaque refresh tokens from 32 bytes of `SecureRandom`, yet HTTP middleware logs entire response bodies, including `refresh_token`, to APM and log aggregation.

**Problem:** An attacker needs zero brute-force against `2^256` values: read access to logs suffices. Long RT lifetimes without rotation let the attacker mint fresh access tokens.

**Right design:**

1. Disable/redact token-bearing HTTP bodies, headers, cookies, and URLs at the source.
2. Log only safe token record references/correlation IDs, never raw bearer tokens.
3. Protect APM/logs with RBAC, retention limits, and audit-of-audit.
4. On exposure, revoke/rotate affected RT families and inspect access-token revocation windows at RSs.
5. Add sender constraining/refresh rotation per client type and risk policy.

**Lesson:** **Entropy stops guessing, not copying of an already exposed secret.**

## 29. Anti-patterns and fixes

| Anti-pattern | What is wrong? | Right design |
| --- | --- | --- |
| Token = `Base64(userId + timestamp)` | Encoding adds zero entropy | Independent CSPRNG bytes |
| Token = `SHA256(timestamp)` | Hash of predictable seed remains guessable | Cryptographic RNG; never seed from clock |
| Using `new Random()` for refresh tokens | PRNG not built for secrets | `SecureRandom` |
| Using `Math.random()` for session keys | No cryptographic guarantees | OS-backed CSPRNG / Web Crypto API |
| Claiming 43 Base64URL chars = 258 bits | Character count is not entropy | Compute from 32 bytes = 256 bits |
| Treating UUID v4 as a 256-bit secret after SHA256 | UUID v4 has 122 random bits | Assess accurately or use 32 RNG bytes |
| Using hardcoded seeds | Predictable/cloned | OS entropy and proper provider |
| Reusing DRBG state across VM snapshots | Outputs can collide/be predicted | Reseed/isolation and clone review |
| Judging entropy by eyeballing a string | One sample proves nothing about distribution | Review source/algorithm/threat model |
| Passing statistical tests ⇒ crypto-secure | Public-seed PRNGs can still pass | Vetted CSPRNG and provider trust |
| Each byte `% alphabetLength` | Modulo bias | Bounded RNG / rejection sampling |
| Truncating 43-char token to 16 chars for DB | Shrinks space, raises collisions | Sufficient schema width, byte-exact |
| Lowercasing Base64URL secrets | Collapses values / loses entropy | Preserve case and exact bytes |
| Reusing `code_verifier` across all users | Predictable PKCE commitment | Fresh verifier per transaction, S256 |
| Random `state` unchecked on callback | Fails to bind session/transaction | Exact match, one-time/TTL |
| Random OIDC `nonce` while skipping `aud`/signature | Token substitution | Validate full ID-token profile |
| Using `user_code` as a refresh token | Low entropy, public display | User code belongs only in verification UI |
| Unthrottled 6-digit OTP | Online guessing | Attempt limits/TTL/rate controls |
| Random JWT `jti` ⇒ skip signature | Token authenticity unproven | Verify signature/type/`aud`/claims |
| JWT has `jti` ⇒ auto anti-replay | No replay state | Sender proof/nonce tracking when needed |
| AES-GCM IV always zero under same key | Catastrophic nonce reuse | Unique IV per key |
| Calling `SecureRandom.getInstanceStrong()` per request to "boost entropy" | Slow/blocking, misses architecture | Initialize proper provider, reuse CSPRNG |
| Logging raw tokens to test entropy | Creates token theft vector | Synthetic test data, redaction |
| Storing plaintext refresh tokens in DB/logs | DB leak becomes credential leak | Protected digest/HMAC, ACLs, TTL |
| Falling back to timestamp on RNG error | Fail-open token issuance | Refuse secret issuance, alert |
| Increasing key length to fix token theft | Ignores secret leakage | Storage/rotation/revocation/DPoP/mTLS |
| 256-bit opaque token ⇒ any scope allowed | Entropy is not authorization | RS enforces audience/scope/object policy |
| Static DPoP proof `jti` | Replay detection fails | Fresh proof `jti`, replay cache |
| Password hashed only with SHA-256 + random salt | Offline dictionary attack remains viable | Memory-hard password KDF / Argon2id |
| Not checking duplicate token issuance | RNG/collision incidents go unseen | Unique constraints + anomaly alerts |

## 30. Matrix of 60 test scenarios

Testing splits into **format/entropy assumptions**, **RNG implementation**, **OAuth/OIDC**, **token issuance/storage**, **replay/AEAD**, and **incidents/failures**. Some tests inject **fake RNGs in test environments** to verify code reacts properly when the generator fails or collides; never deploy fake RNGs to production.

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | Generate opaque token from 32 `SecureRandom` bytes | Unpadded Base64URL has **43 chars**, valid alphabet only |
| 2 | Generate 16 bytes then unpadded Base64URL | Output is **22 chars**; ideal source entropy 128 bits |
| 3 | Generate 24 bytes then unpadded Base64URL | Output is **32 chars**; ideal source entropy 192 bits |
| 4 | Encode same 32 bytes in hex and Base64URL | Representation lengths differ; **source entropy unchanged** |
| 5 | Timestamp hashed with SHA-256 then Base64URL | Security review test rejects treating it as a 256-bit secret |
| 6 | Token generator uses `java.util.Random` | Static/security test flags and blocks from production |
| 7 | Token generator uses `Math.random()` | Security review rejects for bearer secrets |
| 8 | Token generator uses hardcoded seed | Blocked, not deployed |
| 9 | CSPRNG provider misconfigured/unavailable | Issuance fails closed; no fallback to weak RNG |
| 10 | RNG test double always returns identical bytes | Unique constraint does not overwrite old token; error reported |
| 11 | 1,000 opaque tokens generated by CSPRNG in test | Zero collisions observed; **not treated as cryptographic proof** |
| 12 | Secret logged in issuance response | Secret-redaction test fails and blocks release |
| 13 | VM snapshot restores two instances with same fake RNG state | Test detects duplicate/predictability and verifies runbook |
| 14 | Start multiple containers concurrently | No fixed image seed; OS/provider initialization verified |
| 15 | `getInstanceStrong()` blocks in environment tests | Timeout/architecture review exists; not called carelessly per request |
| 16 | Lowercase Base64URL token before lookup | Test rejects because byte-exact secret was altered |
| 17 | Database truncates token field to 20 chars | Schema/test detects truncation; rejects silent truncation |
| 18 | Token string contains `+`, `/` from standard Base64 | Encoding/transport matches profile; prefer URL-safe when appropriate |
| 19 | 10-char alphabet using `byte % 10` | Test/analysis detects modulo bias |
| 20 | 10-char alphabet using `SecureRandom.nextInt(10)` | Uniform bounded selection per RNG contract |
| 21 | 6-digit code with value `7` | Formatted as `000007`, preserving leading zeros |
| 22 | 6-digit code used as long-lived refresh token | Design/security test rejects |
| 23 | 3 wrong OTP entries under max-3 policy | Rate limit/lockout triggered per policy; audit hides OTP |
| 24 | Valid OTP past TTL | Rejected |
| 25 | Valid OTP belonging to another transaction | Rejected |
| 26 | Verification code guessed from distributed IPs | Rate limits apply per account/device/global, not IP alone |
| 27 | Password reset token used successfully first time | Token is **atomically consumed** |
| 28 | Password reset token reused a second time | Replay rejected |
| 29 | Password reset token logged in URL access logs | Logging/redaction test detects |
| 30 | Valid OAuth `state` on wrong session callback | Client rejects |
| 31 | Constant OAuth `state` across authorization requests | Security test/review rejects |
| 32 | OIDC client sends nonce, ID token nonce mismatches | RP rejects ID token |
| 33 | Matching OIDC nonce but wrong ID token `aud` | RP still rejects |
| 34 | PKCE verifier 32 random bytes Base64URL | Exactly 43 chars; S256 challenge matches computation |
| 35 | Static/hardcoded PKCE verifier in bundle | Security test rejects |
| 36 | Token request sends wrong `code_verifier` | AS rejects authorization code exchange |
| 37 | Sent PKCE challenge differs from verifier hash | AS rejects |
| 38 | Device `user_code` sent directly to token endpoint | AS rejects |
| 39 | Device `device_code` leaked via telemetry | Redaction alert and incident handling |
| 40 | User-code verification lacks rate limits | Security test catches; flow fails review |
| 41 | JWT `jti` has 128 random bits but invalid signature | RS rejects |
| 42 | Duplicate JWT `jti` across two tokens under same issuer/purpose | System handles uniqueness/denylist ambiguity per policy |
| 43 | Validly signed JWT access token with wrong `aud` | Resource server rejects |
| 44 | OIDC ID token presented as access token | Resource server rejects wrong token type |
| 45 | High-entropy opaque AT missing required `scope` | Resource server returns insufficient scope where applicable |
| 46 | Random opaque token that was revoked | RS rejects per introspection/state/TTL policy |
| 47 | Rotated refresh token reused | Reuse detection and family policy trigger |
| 48 | Concurrent refresh requests with same RT | Transaction logic never double-issues outside policy |
| 49 | Access token passed in URL query string | Review/logging tests flag token exposure |
| 50 | Token stored as hash/HMAC in DB, raw token leaked in response log | Test still flags; hashing cannot save logging |
| 51 | AES-GCM same key, repeated IV across two encryptions | Cryptographic test blocks/flags incident |
| 52 | AES-GCM counter nonce repeats after restart | Crash-recovery test detects |
| 53 | AES-GCM key padded from short password | Security review rejects; requires proper KDF/KMS |
| 54 | Custom ECDSA signing repeats `k` | Review blocks implementation; require standard provider/RFC |
| 55 | DPoP proof `jti` reused within replay window | RS rejects per DPoP replay policy |
| 56 | DPoP proof `ath` mismatches access token | RS rejects |
| 57 | DPoP-bound AT lacks proof despite 256-bit credential entropy | RS still rejects |
| 58 | CSPRNG passes statistical output tests with public fixed seed | Security review rejects as predictable |
| 59 | Abnormal duplicate token issuance in production | Unique constraint/alert fires; investigate RNG/clones |
| 60 | Incident finds raw refresh tokens in logs | Scope-appropriate revoke/rotate, scrub exposure, secure audit |

### 30.1. Java/JUnit smoke test example

These assertions catch **format/truncation bugs**; they **do not prove 256 bits of entropy**:

```java
// PSEUDOCODE based on JUnit 5, assuming OpaqueTokenGenerator exists.
@Test
void opaqueTokenHasExpectedUrlSafeFormat() {
    OpaqueTokenGenerator generator = new OpaqueTokenGenerator();
    String token = generator.newOpaqueToken();

    assertEquals(43, token.length());
    assertTrue(token.matches("[A-Za-z0-9_-]{43}"));
    assertEquals(32,
        Base64.getUrlDecoder().decode(token).length);
}

@Test
void doesNotRepeatInThisSmallSmokeTest() {
    OpaqueTokenGenerator generator = new OpaqueTokenGenerator();
    Set<String> issued = new HashSet<>();

    for (int i = 0; i < 1000; i++) {
        assertTrue(issued.add(generator.newOpaqueToken()));
    }
    // PASS does not prove cryptographic security or entropy.
}
```

This example is illustrative and requires imports/dependencies to compile. In separate tests, inject fake generators **only in test profiles** to simulate collisions or provider exceptions; never generate production tokens with fake generators.

### 30.2. Testing at the proper layers

- **Unit tests:** length/encoding, bounded alphabet sampling, strict token parsing, TTL/scope format, duplicate handling.
- **Integration tests:** OAuth PKCE, `state`/`nonce` binding, AS token issuance, refresh rotation, device codes.
- **Security tests:** weak RNG/static seed checks, public token exposure, SSRF/logging, wrong audience, replay.
- **Fault injection:** OS RNG/provider failure, VM snapshot restore, DB collision, lost token response, cache/AS outage.
- **Cryptographic review:** AES-GCM nonce management, signature algorithms/providers, key lifecycle, entropy source policy.

Never attempt brute-force or exploit tests against third-party or unauthorized production token endpoints.

## 31. Production checklist: randomness and entropy in token security

1. **Which artifacts are secrets?** Classify bearer tokens, verifiers, keys, salts, IVs, and identifiers separately.
2. **Is the CSPRNG source verified?** Using maintained OS-backed `SecureRandom`/crypto APIs, never `Random`/timestamps?
3. **Are provider/OS initialized cleanly?** Boot entropy, embedded devices, and VM clones/restores evaluated?
4. **Is real entropy sufficient?** Computed from the raw random source and alphabet distribution, not assumed from output character count?
5. **Do opaque AT/RTs have a clear policy?** E.g., 32 RNG bytes when choosing 256 bits, with TTL and active population modeled?
6. **Does encoding preserve bits?** Proper Base64URL/hex without truncation, lowercasing, or secret normalization?
7. **Is modulo bias avoided?** Bounded CSPRNG or rejection sampling for alphabet codes?
8. **Do human-entered codes have rate limits?** TTL, attempt counts, and abuse detection on OTPs and device user codes?
9. **Are `state` and `nonce` bound properly?** Per-transaction OAuth `state`, OIDC `nonce`, and PKCE verifier?
10. **Does PKCE use `S256` and valid verifier format?** 43–128 chars; 32 Base64URL bytes as a recommended approach?
11. **Are device codes separated?** `user_code` cannot redeem tokens; `device_code` is high-entropy and secret?
12. **Are JWTs judged beyond `jti` entropy?** Signature, `typ`, `iss`, `aud`, scope/`exp`/claims still mandatory?
13. **Is AEAD nonce uniqueness managed?** AES-GCM IV never repeats under the same key; counters/volumes/budgets tracked?
14. **Are cryptographic keys generated/managed properly?** KMS/HSM/crypto provider, rotation, signing-key protection?
15. **Are salts/password hashing proper?** Unique salts and slow password KDFs; salts not treated as secrets?
16. **Are AT/RT protected in storage and transit?** TLS, secure storage, token hashes/HMACs, no raw tokens in logs?
17. **Are anti-replay/rotation enforced?** Refresh-token families, single-use device/password-reset codes, DPoP/mTLS proof where applicable?
18. **Are limits/collisions handled?** Unique constraints on token refs, bounded retries, alerts on abnormal collisions?
19. **Does RNG failure fail closed?** No weak fallbacks; clear alerts/incident response?
20. **Does the RS enforce authorization?** Audience/scope, token type, lifetime, tenant/owner/object policy separate from entropy?
21. **Are telemetry leaks tested?** Access logs, tracing, APM, CI, URLs/referrers, crash dumps?
22. **Are production builds free of fixed seeds/test providers?** Build pipelines and runtime profiles audited?
23. **Are token population and guess budgets assessed?** Both online/offline threats and active token counts?
24. **Do cryptographic constructions get security review?** Never custom-build DRBGs, AEAD, ECDSA nonces, or KDFs?
25. **Is there a runbook if RNG/provider is compromised?** Scope affected tokens/keys, revoke/rotate, and measure RS enforcement?

## 32. Frequently asked questions

**Q1. Does a 43-character Base64URL string guarantee 256 bits of entropy?**  
No. **Only if it encodes 32 independent, uniformly random bytes from a proper CSPRNG** can you estimate 256 ideal bits. A 43-character string derived from a timestamp or 32-bit seed does not have 256 bits of entropy.

**Q2. Why is `SHA256(userId + timestamp)` unsafe for refresh tokens?**  
Because an attacker can guess the input and recompute the digest. Hashing creates no new entropy from low-entropy inputs.

**Q3. Does `SecureRandom` make a token completely secure?**  
No. It supports unpredictability when provider/OS/state are healthy, yet tokens can still be stolen, misused across scopes/audiences, over-issued, or left unrevoked.

**Q4. Is `SecureRandom.getInstanceStrong()` mandatory?**  
No. Select a **maintained, appropriate CSPRNG provider** ensuring OS entropy and performance. `getInstanceStrong()` may have different blocking/latency behavior and is not a universal solution.

**Q5. Is UUID v4 safe to use as a token?**  
UUID v4 contains **122 random bits** and Java's `UUID.randomUUID()` uses a strong generator per contract; it is **not automatically a security bug** in every threat model. However, never report it as a 256-bit bearer secret, and UUID formatting never replaces token policies. When aiming for 256-bit secrets, use **32 bytes of `SecureRandom`**.

**Q6. Is a 128-bit secret enough, and why does this lesson prefer 256 bits?**  
128 uniform bits already yield a vast space against standard brute-force models. 256 bits is a conservative, easy-to-implement choice offering margin as lifetimes or populations grow. Weigh organizational standards and threat models without treating any bit count as a cure for token theft.

**Q7. Why are 6-digit OTPs used despite having only ~20 bits?**  
Because OTPs are **short human-typed codes**, systems must restrict online guessing via TTLs, attempt limits, transaction/account binding, and abuse detection. Never treat a short OTP as an unthrottled long-lived bearer token.

**Q8. Must PKCE `code_verifier` always be 256 bits?**  
RFC 7636 requires a high-entropy verifier **43–128 characters** long per syntax; 32 random Base64URL bytes (43 characters) is the recommended generation method, yielding 256 source bits when the RNG is sound. Never use a static verifier even if it has the right length.

**Q9. Does OAuth `state` replace OIDC `nonce`?**  
No. `state` binds the browser authorization callback/transaction; `nonce` binds the ID token to the authentication request when used; PKCE verifier binds the authorization code exchange. They complement each other per flow/profile.

**Q10. Must an AES-GCM IV be 256 random bits like an access token?**  
No. For AES-GCM, **nonce uniqueness under the same key** is the essential property, with a 96-bit IV being standard per profile; a 256-bit random token serves bearer-secret unpredictability. Never mix requirements across the two.

**Q11. If a JWT has a valid signature, does it need a random `jti`?**  
Not every JWT requires a `jti`; it serves uniqueness/denylisting/auditing. JWT anti-forgery depends on signing keys and validation policy; replay defense requires state/sender constraints where applicable.

**Q12. Why do passwords need slow KDFs while random tokens can store SHA-256 digests?**  
Passwords typically have low entropy and face offline dictionary attacks; slow/memory-hard KDFs raise guessing cost. CSPRNG 128–256-bit tokens resist brute force under standard assumptions, making protected hash/HMAC lookups suitable in many architectures.

**Q13. Can statistical randomness tests prove `SecureRandom` is strong enough?**  
No. Tests on outputs only catch certain anomalies; they cannot prove unpredictability or seed quality. Rely on standards, trusted implementations, and threat reviews.

**Q14. Can you build a token from a timestamp plus one random byte to "add enough entropy"?**  
No. If the timestamp is guessable, one random byte adds at most **8 bits** of ideal uncertainty. Use **enough independent random bytes from a CSPRNG** rather than dressing up a predictable string.

**Q15. If a 256-bit token leaks, can increasing length to 512 bits save it?**  
No. When an attacker possesses the **exact token value**, entropy cannot help; you need revocation/rotation, fixing the leak path, sender constraints, and API policies.

**Q16. Is using a nonce twice always a critical flaw?**  
It depends on the protocol. For AES-GCM, **reuse under the same key can be catastrophic**; for JWT `jti` and DPoP proof `jti`, impact depends on replay policy; for OIDC `nonce`, reuse across transactions weakens binding. Always read **each nonce's security contract**.

## 33. Summary: generate entropy properly, keep secrets properly, use tokens properly

```mermaid
flowchart TD
    NEED[Define security material] --> ROLE{Role of value?}
    ROLE -->|Bearer secret / PKCE verifier| RNG[OS-backed CSPRNG + enough random bytes]
    ROLE -->|Human-entered code| HUMAN[CSPRNG + suitable alphabet + rate limit/TTL]
    ROLE -->|Nonce / identifier| UNIQUE[Ensure uniqueness per algorithm]
    RNG --> ENC[Entropy-preserving encoding]
    HUMAN --> ENC
    UNIQUE --> PURPOSE[Protocol-specific binding/replay policy]
    ENC --> PURPOSE
    PURPOSE --> STORAGE[Protected storage + no raw token logs]
    STORAGE --> VALIDATE[Issuer/type/audience/scope/time + business policy]
    VALIDATE --> REVOKE[Rotation, TTL, revocation, incident response]
```

**Randomness is not another word for security.** Bearer secrets need a **CSPRNG with a sound entropy source and sufficient length**; short user codes/OTPs need **rate limits, TTLs, and transaction binding**; AES-GCM nonces prioritize **uniqueness under one key** over secrecy; JWTs rely on **signatures and validation** rather than whether the payload "looks random."

In OAuth 2.0/OIDC, protecting the full chain means: request-bound `state` and `nonce`, an unpredictable single-transaction PKCE `code_verifier`, device `user_code` never accepted as a bearer credential, and access/refresh tokens with sound entropy/lifecycles kept out of logs. **Entropy protects against guessing values; issuer, audience, scope, token storage, sender constraints, revocation, and business policies protect the remaining boundaries.** A secure design requires all of these layers.

## References

- [RFC 4086 — Randomness Requirements for Security](https://www.rfc-editor.org/rfc/rfc4086): entropy sources, randomness, and common pitfalls in secret generation.
- [NIST SP 800-90A Rev. 1 — Recommendation for Random Number Generation Using Deterministic Random Bit Generators](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final): DRBGs, seed/reseed, and cryptographic pseudorandom generation.
- [NIST SP 800-90B — Recommendation for the Entropy Sources Used for Random Bit Generation](https://csrc.nist.gov/pubs/sp/800/90/b/final): entropy sources and assessment methodology.
- [NIST SP 800-38D — Recommendation for Block Cipher Modes of Operation: GCM and GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final): AES-GCM IV/nonce construction and uniqueness requirements.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, tokens, `state`, token confidentiality, and credential guessing.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier`, `code_challenge`, `S256`, and random generation.
- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628): `device_code`/`user_code`, rate limits, phishing, and token requests.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth token security, refresh-token protection, PKCE, and audience restriction.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC `nonce`/`state`, ID token validation, and authentication requests.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `jti`, `iss`, `aud`, `exp`, `iat`, `nbf`, and NumericDate.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT validation, cross-JWT confusion, signature/`alg`/issuer/audience.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens, token type/profile, issuer/audience/scope.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof `jti`, `ath`, `htu`/`htm`, and replay prevention.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens/grants after credential leakage or logout.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token status, `active`, and RS validation.
- [RFC 6979 — Deterministic Usage of DSA and ECDSA](https://www.rfc-editor.org/rfc/rfc6979): deterministic signing nonce `k` instead of weak nonces.
- [RFC 4226 — HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226): OTP secret seed and counter-based derivation.
- [RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): TOTP seed and time-step derivation.
- [Java SE API — java.security.SecureRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html): provider-based cryptographic RNG and standard methods.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): key/IV management, use of CSPRNG, and avoiding custom cryptography.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session IDs, entropy, token handling, and session protection.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): password reset tokens, expiry, one-time use, and rate limits.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth token/client protection, secure flows, and common misconfigurations.

# Recovery token entropy — Unpredictability of account recovery tokens

A recovery token is typically a secret that allows continuing a password reset flow, MFA recovery, or re-enrollment of authentication methods. If someone else can guess an active token, they can bypass a step that only the account owner or an authorized person should be able to complete.

**Recovery token entropy** relates to the level of uncertainty an attacker faces when guessing that secret. A string that merely looks long and scrambled is not enough: the generation source, value distribution, encoding, and the portion actually checked by the server all affect unpredictability.

## 1. Identify which secret protects the operation

Before counting bits, distinguish the components in a recovery request:

| Component | Role | Counted as an unpredictable secret? |
| --- | --- | --- |
| Account ID | Identifies the associated account | Not by default; often known or inferable |
| `attemptId` | Identifies the recovery case | Only if the design actually treats it as a secret and protects it accordingly |
| Random token | Proves the sender possesses the issued secret | Yes, if properly generated and verified |
| Expiration time | Limits usage window | Adds no entropy if the value is knowable |
| Token type prefix | Distinguishes purpose or version | No, if it is a fixed or public string |
| Typo checksum | Reduces typing errors | Not independent random bits |

For example, in `recovery_v1_<accountId>_<secret>`, only the `secret` portion contributes to unpredictability if the other parts are known. Do not add the length of the entire URL, domain name, or public identifier to the secret's entropy.

A high-entropy token still needs to be bound to the right account, case, and purpose. A token allowing password reset must not automatically become permission to remove MFA or add a passkey if policy has not permitted that action.

## 2. From value space to entropy bits

If a token is chosen **uniformly** from a set of `N` values, the ideal entropy is:

```text
H = log2(N) bits
```

If each position is chosen independently and uniformly from an alphabet of `A` characters and the token is `L` characters long:

```text
N = A^L
H = L × log2(A)
```

Uniformity and independence are critical conditions. This formula cannot be applied merely because a form allows entering multiple character types.

| Ideal generation method | Space | Approximate entropy |
| --- | --- | --- |
| 6-digit code, keeping leading zeros | `10^6` | 19.93 bits |
| 8-digit code, keeping leading zeros | `10^8` | 26.58 bits |
| 16 random bytes | `2^128` | 128 bits |
| 24 random bytes | `2^192` | 192 bits |
| 32 random bytes | `2^256` | 256 bits |

The byte rows describe ideal output spaces. Actual unpredictability also depends on generator quality, seeding source, and keeping the generator's state secret.

### 2.1. When the distribution is non-uniform

If certain tokens appear more frequently, an attacker can prioritize them. A useful expression is min-entropy:

```text
H_min = -log2(p_max)

p_max = probability of the most likely value
```

For example, a token allowing one million values where software returns the same default value on many error paths will not have unpredictability corresponding to one million uniform choices.

Evaluations must consider information an attacker may know, such as issuance time, account identifier, or previous outputs of a weak generator. Apparent entropy from the external design does not equal remaining uncertainty after such information is exposed.

## 3. Quantifying guessing risk

Suppose a secret is chosen uniformly from `N = 2^b` values, has not been leaked, the server accepts only one exact value, and an attacker tries `q` distinct values. The probability of guessing right is:

```text
P_success = min(q / 2^b, 1)
```

This model evaluates secret-guessing attacks. It does not cover phishing, log leaks, email compromise, or authorization flaws.

Under the same assumed budget of `q = 10^9` attempts:

| Ideal random bits | Probability of guessing one token |
| --- | --- |
| 64 bits | Approximately `5.42 × 10^-11` |
| 96 bits | Approximately `1.26 × 10^-20` |
| 128 bits | Approximately `2.94 × 10^-30` |
| 256 bits | Approximately `8.64 × 10^-69` |

One billion attempts here is only a mathematical budget for comparison, not a rate limit a recovery API should allow.

With a uniform six-digit code, if only one code is valid and 10 distinct guesses are allowed across the entire scope under consideration:

```text
P_success = 10 / 1,000,000 = 0.00001
```

If the sender can recreate cases without limit and get 10 chances each time, the total number of attempts is no longer 10. Therefore, evaluating short codes must account for code reissuance, new case creation, multiple traffic sources, and multiple active tokens.

### 3.1. Choosing bit count from a risk model

For a target maximum probability `epsilon` in a single-token model, the mathematical condition is:

```text
b >= ceil(log2(q / epsilon))
```

This is an analytical tool, not a universal minimum standard for every recovery method. Standard requirements, secret lifetime, offline attacks, and other abuse paths must still be considered.

For link tokens that users do not need to memorize or type, using a long random secret usually has low UX cost. The Java example in this lesson selects 32 bytes as an illustrative design parameter; it does not claim every standard mandates this exact length.

### 3.2. Multiple active tokens

If an endpoint accepts any token among `m` active tokens, the target space is larger. With independent, uniform tokens and `q × m` much smaller than `2^b`, one can approximate:

```text
P_success ≈ q × m / 2^b
```

A simple upper bound is `min(q × m / 2^b, 1)`. When the server scopes checks to a specific account or case, only eligible tokens within that scope count toward `m`; do not mechanically sum all tokens across the entire service.

Limiting the number of active tokens reduces surface area, yet reissuance policy must also avoid letting outsiders repeatedly cancel the account owner's tokens. The multi-token problem should not be solved with a mechanism that creates denial of service for legitimate users.

## 4. Encoding changes representation, not added secrecy

A byte sequence can be represented in hex or Base64url without changing the underlying value space, provided the encoding is lossless.

| Original random data | Ideal bits | Hex characters | Unpadded Base64url characters |
| --- | --- | --- | --- |
| 16 bytes | 128 | 32 | 22 |
| 24 bytes | 192 | 48 | 32 |
| 32 bytes | 256 | 64 | 43 |

With 32 bytes, unpadded Base64url produces 43 characters. Do not calculate `43 × 6 = 258` bits: the underlying data only has 256 bits, so the final character does not have 64 independent possibilities.

The following transformations do not increase entropy:

- Converting a short code to Base64 or a QR code.
- Hashing a six-digit code into a long hex string.
- Adding a fixed prefix, hyphens, or issuance timestamp.
- Repeating a random segment multiple times.
- Turning a secret into a URL with many public parameters.

If the server compares only part of a token, unpredictability depends on that part. For instance, checking only the first 6 hex characters of a random token is equivalent to checking at most 24 bits, even if the full token was generated from 32 bytes.

Base64url is case-sensitive. Automatically lowercasing tokens, stripping arbitrary internal whitespace, or fuzzy matching can alter the accepted value set. Input rules must be explicit and must not reduce secrecy unintentionally.

## 5. Generating tokens from a cryptographic random source

Recovery tokens require a random generator designed for cryptographic purposes — a CSPRNG. A generator whose output merely looks unpredictable by eye or rarely collides in a single run is insufficient.

Do not generate recovery secrets solely from:

- Current time.
- Account ID, record sequence number, or email address.
- A hash function over such public data.
- Simulation-oriented generators such as `java.util.Random` or `Math.random()`.
- A fixed seed reused across processes.

A hash of `email + timestamp` can still be recomputed if the attacker knows the email and time window. Hashing disguises the input's appearance; it does not create a new source of secrecy.

### 5.1. Java example

`SecureRandom` is the Java API for a cryptographically strong random number generator. When not manually seeded, the implementation can obtain seeding entropy on demand; do not replace that mechanism with a predictable seed. [Java SE 17 — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html)

```java
import java.security.SecureRandom;
import java.util.Base64;
import java.util.Locale;

public final class RecoveryTokenGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder URL_ENCODER =
            Base64.getUrlEncoder().withoutPadding();

    private RecoveryTokenGenerator() {
    }

    public static String newOpaqueToken() {
        byte[] secret = new byte[32];
        RANDOM.nextBytes(secret);
        return URL_ENCODER.encodeToString(secret);
    }

    public static String newSixDigitCode() {
        int value = RANDOM.nextInt(1_000_000);
        return String.format(Locale.ROOT, "%06d", value);
    }
}
```

The two methods serve two different designs:

- `newOpaqueToken()` generates 32 bytes and encodes them as a 43-character Base64url string.
- `newSixDigitCode()` generates a code from `000000` to `999999`; leading zeros are preserved via string formatting.

The six-digit code in the example has about 19.93 bits, not the same unpredictability as a 32-byte token merely because both use `SecureRandom`. A short-code generation method is only one component; it does not yet provide rate limits, expiration, case binding, storage, or single-use consumption.

Actual output unpredictability depends on the provider, seeding source, and environment state. Calling this API does not by itself certify that the entire application meets a specific cryptographic standard.

### 5.2. Avoiding modulo bias

Suppose characters are generated one by one from a 62-character alphabet by taking a random byte and computing `byteValue % 62`.

```text
256 = 62 × 4 + 8
```

The first eight values have 5 ways to occur from a byte, while the others have only 4. The character distribution is skewed, so there is no longer a basis to count each character as `log2(62)` bits under a uniform model.

Bounded integer APIs such as `SecureRandom.nextInt(62)` or proper rejection sampling can be used. For byte tokens, using `nextBytes` followed by Base64url avoids designing custom alphabets and mappings unnecessarily.

### 5.3. Generator initialization and state

A CSPRNG expands initialized state into a computationally unpredictable output sequence. It does not create infinite physical uncertainty from a public seed.

If a custom generator has only one seed out of `2^16` possibilities, outputting a 256-bit token does not eliminate the ability to enumerate all those seeds. That is why you must not manually seed with a clock or fixed configuration.

In operations, also avoid cloning custom generator state across workers or restoring old state in a way that repeats token sequences. If the required random source is unavailable, do not fall back to timestamps or counters to keep issuing secrets.

## 6. Distinguishing link tokens and manual-entry codes

The same length selection method should not be applied to every kind of recovery secret.

| Secret type | Usage | Design consequence |
| --- | --- | --- |
| Opaque token in a link | User opens link, rarely types manually | Can use many random bytes while remaining convenient |
| Manual code sent via an established channel | User copies code from one channel into UI | Must trade off length against entry usability and very strict attempt limits |
| Pre-stored recovery code | User keeps secret for use if methods are lost | Lifetime can be long; requires proper randomness and storage |
| Signed token | Server verifies cryptographic message validity | Forgery resistance depends on algorithm and key, not payload length |

NIST SP 800-63B-4 requires a saved recovery code to have at least 64 bits from an approved generator; an issued recovery code requires at least six decimal digits or equivalent from a suitable random source, along with specific protocol conditions. Do not use the channel-issued code minimum to replace requirements for all bearer tokens. [NIST SP 800-63B-4, Account Recovery Methods](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery-methods)

A short code is only resistant to online guessing when total attempts are truly bounded within the relevant scope. Per-IP limits alone fail against distributed sources; resetting counters per `attemptId` also fails if a sender can continuously create new cases.

Expiration shrinks the guessing window, not the bit count of the code. A system cannot justify dropping rate limits or using a predictable generator on the grounds that codes are short-lived.

## 7. Online attacks differ from offline attacks

### 7.1. Guessing through an endpoint

When every attempt must go through the server, the service can limit frequency, failed attempts, cases, and active tokens. Consider the total budget an attacker actually has, not just the rate of a single connection.

Error messages must not turn the endpoint into an account or partial-token oracle. Knowing a code is wrong must not reveal "the first three characters matched" or show noticeable differences by matching prefix length.

Do not use a token as the sole authorization mechanism for all sensitive operations if recovery policy requires additional evidence. Entropy addresses part of guessing resistance; it does not fully define the permissions a token may carry.

### 7.2. When verification data is stolen

If an attacker obtains hashes of six-digit codes and can test them offline, they only need to check one million inputs. A long SHA-256 output does not turn a space of one million values into `2^256` values.

A public salt prevents sharing precomputed tables across records but does not increase the possibilities of an individual code. An expensive key-derivation function can make each guess costlier; it still does not turn a short code into a long random secret.

For opaque tokens with sufficient randomness, storing a digest or HMAC instead of the plaintext token can be designed. An HMAC key needs to be kept separate according to the threat model; if both the key and the database are stolen, prior protection assumptions must not be assumed intact.

Storage choices must match the secret type and applicable requirements. Do not assume a storage scheme for random tokens is automatically suitable for user-chosen passwords or all standard-governed recovery codes.

## 8. Do not confuse unpredictability, uniqueness, and signatures

### 8.1. Collisions are not successful guesses

An incrementing counter may never collide yet is highly predictable. Conversely, a strong random generator still has a mathematical collision probability.

With `n` independent, uniform tokens from a `2^b` space, when probability is small, the probability of a collision is approximately:

```text
P_collision ≈ n × (n - 1) / (2 × 2^b)
```

This is the birthday collision problem, distinct from guessing a specific secret in `q` attempts. Do not take the birthday bound and claim a 128-bit token has only 64 bits of resistance against direct guessing.

The server still needs to ensure token records are linked properly. When a uniqueness constraint detects a duplicate, a new token can be generated; do not replace the secret with a public counter.

### 8.2. UUIDs do not automatically have 128 random bits

Under RFC 9562, UUIDv4 has 122 bits allocated for random data, with the remaining bits representing version and variant. Other UUID versions have different layouts. [RFC 9562, UUID Version 4](https://www.rfc-editor.org/rfc/rfc9562.html#section-5.4)

Therefore, do not infer "UUID is 128 bits long" means "every UUID is a 128-bit secret." When a design requires 128 random bits, UUIDv4 does not meet that figure on its own. Using a byte-generation API for recovery secrets expresses the required parameter directly.

### 8.3. Long payloads and signatures

A JWT with readable header and payload does not gain entropy equal to the total character count of the token. Forgery resistance depends on the signing or MAC mechanism, key, allowed algorithms, and verification rules.

A valid signature also does not guarantee a token is single-use or immediately revocable. If a valid bearer token is copied, whoever holds the copy may not need to guess or forge a signature. Those controls require separate state or protocol enforcement.

## 9. Mistakes that negate the benefit of high entropy

| Design mistake | Why many bits cannot save it |
| --- | --- |
| Logging plaintext tokens or sending to analytics | Attacker reads the value directly without guessing |
| Sending tokens over a compromised channel | Secret is exposed at the destination |
| Comparing only a short prefix | The rest does not participate in verification |
| Allowing account A's token to modify account B | Incorrect authorization binding |
| Accepting expired or already-used tokens | Enables replay regardless of generation difficulty |
| Two concurrent requests both consuming the token | Missing single-use concurrency control |
| Random-source failure falling back to a default value | Output distribution becomes predictable |
| New tokens repeat old tokens in cloned environments | State or seed is duplicated |

OWASP places cryptographic generation, brute-force-resistant length, secure storage, expiration, and single-use together in its requirements for reset tokens. Increasing length alone does not substitute for the remaining requirements. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

In a password reset flow, verifying and consuming the token must coordinate consistently with the password change. Reading `used=false`, updating the password, and only later marking it used in a separate step leaves a window for concurrent execution.

Removing MFA, enrolling passkeys, and handling sessions after recovery must be explicitly decided. A hard-to-guess token does not by itself authorize keeping all old sessions alive or issuing a full session before policy completes.

## 10. How to document entropy in a specification

A specification can follow the structure below. Parameters belong to an example, not a universal standard for every system:

| Property | Example for opaque recovery token |
| --- | --- |
| Generation source | Platform CSPRNG via `SecureRandom` |
| Secret data | 32 bytes of random output |
| Ideal space | `2^256` values, assuming proper generation |
| Representation | Unpadded Base64url, 43 characters |
| Components excluded from entropy | Version prefix, case ID, issuance timestamp |
| Verification | Exact full secret plus account and purpose bindings |
| Guessing scope | Endpoint, eligible tokens, and total attempts |
| State | Expiration, revocation, and protocol-enforced single-use |
| On secret-generation failure | Do not issue token using timestamp or fallback value |
| Observability | Log reference ID and outcome, never the secret |

Cryptographic strength cannot be proven merely by generating many tokens once and seeing no duplicates. A predictable generator can still produce many distinct values and pass simple statistical checks.

What must be ensured is a suitable secret source, a space large enough for the threat model, and verification that does not weaken the unpredictable portion. High entropy makes guessing tokens hard; a secure recovery protocol must also protect tokens from exposure and accurately restrict the permissions they represent.

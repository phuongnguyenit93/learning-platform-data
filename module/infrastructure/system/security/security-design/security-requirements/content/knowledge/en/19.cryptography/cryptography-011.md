# Secure Randomness

## 1. When a Random Value Becomes a Security Boundary

A password reset link can allow whoever holds it to change an account's credentials. A session token can represent a user's access permissions. If those values are predictable, the system can lose control even if authentication, authorization, and transport encryption elsewhere work properly.

Secure randomness does not mean strings look complicated, show no obvious patterns, or rarely repeat in one trial. What is required is that generation source, state, and usage satisfy the security properties of each case: unpredictability, sufficient choice space, no unintended bias, or non-repetition within a defined scope.

In security requirements design, "generate a random string" must translate into concrete obligations: generated for what purpose, which properties are needed, which source is used, how long, how guessing is countered, and what happens when the source fails requirements.

After this lesson, learners can:

- Distinguish unpredictability, distribution, entropy, and uniqueness.
- Choose CSPRNGs and appropriate APIs instead of simulation generators.
- Define differing requirements for bearer tokens, OTPs, salts, keys, IVs, and nonces.
- Identify predictable seeds, modulo bias, faulty truncation, and generator-state lifecycle bugs.
- Write acceptance and operational criteria without mistaking statistical checks for cryptographic evidence.

## 2. Properties to Distinguish

### 2.1. Unpredictability Does Not Mean Uniqueness

A counter can be unique yet highly predictable. A randomly generated value can be unpredictable yet still have collision probability. The two properties serve two distinct goals.

If a record ID serves solely to locate an object and always has authorization checks, the main requirement may be uniqueness and stability. If a value acts as a bearer token, knowing the value may suffice to perform an action per contract; in that case unpredictability is the critical property.

Never use hard-to-guess IDs to skip authorization checks on objects. Nor use a time-unique ID as a secret token merely because no duplicate has been seen yet.

### 2.2. Uniform Distribution Alone Is Not Cryptographically Secure

A generator may produce nice-looking statistical patterns while its internal state can be inferred from observed outputs. For security values, an attacker may know the algorithm, issuance time, and some of their own values.

Therefore, "no pattern seen" or "each digit appears roughly equally" is not evidence that the next value cannot be predicted.

### 2.3. Entropy Is Not Displayed String Length

If a value has only N uniform possibilities, selection information is `log2(N)` bits. A 64-character string produced by hashing a timestamp does not automatically have the unpredictability of 64 independent random characters.

For non-uniform sources, unpredictability also depends on the most likely value and information known to the adversary. NIST SP 800-90B focuses on entropy sources and evaluating them; that differs from merely counting output bytes. [NIST SP 800-90B on entropy sources](https://csrc.nist.gov/pubs/sp/800/90/b/final).

Typical applications should rely on platform-managed sources and mechanisms rather than estimating entropy themselves from timing, process IDs, or mouse movements and claiming security levels.

### 2.4. Value Space and Generator Security Strength

Generating 32 bytes creates a representation holding 256 bits of data. That does not automatically prove 256 bits of independent entropy or 256-bit security strength. Protection levels remain bounded by entropy sources, state, algorithms, and generator configuration.

Increasing output length does not automatically fix a predictable seed. Hashing multiple times or prepending a long prefix also does not create secrets the system lacks.

## 3. CSPRNGs and Entropy Sources

### 3.1. Secure Generators May Be Internally Deterministic

A Cryptographically Secure Pseudorandom Number Generator, abbreviated CSPRNG, is designed for uses needing outputs unpredictable under its security model. A DRBG can expand properly initialized state into many output bits via a deterministic algorithm.

NIST SP 800-90A describes DRBG mechanisms based on hash functions or block ciphers. Having a deterministic internal algorithm does not contradict unpredictability goals when sources, state, and usage meet the mechanism's conditions. [NIST SP 800-90A Rev. 1 on DRBGs](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final).

### 3.2. Chain of Assurance

```mermaid
flowchart LR
    A[Platform-managed entropy source] --> B[Generator initialization and state updates]
    B --> C[Profile-selected CSPRNG]
    C --> D[Bounded bytes or values]
    D --> E[Token or parameter representation]
    E --> F[Usage contract and lifecycle]
```

Failures can occur at any link. A sound CSPRNG cannot compensate for truncating tokens too short. Long tokens cannot compensate for logging them publicly. Nonces drawn from a good source do not prove non-repetition across a key's full lifecycle.

### 3.3. Generators for Simulations Do Not Share the Same Contract

In Java, `java.util.Random` is not a cryptographically secure generator. It suits tasks requiring no secrecy, yet should not serve as a source for session tokens, reset tokens, or keys. [Java Random API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Random.html).

Never pick an API merely based on "random" in its name, high speed, or reproducibility. `Math.random()` and generators optimized for general processing must not replace security mechanisms out of habit.

### 3.4. Do Not Craft Seeds from Easily Known Data

Sources like timestamps, user IDs, IPs, process IDs, counters, or hostnames can help construct identifiers, yet do not become secret entropy automatically. Adversaries can often narrow down or observe many of those values.

Never replace platform seeding with a fixed string for "stability," or with current time so it is "different every time." If a protocol needs deterministic derivation, that must be a distinct mechanism with clear key design and usage domains, not masquerading as a fresh random generator.

## 4. Choosing Properties by Purpose

| Value | Priority properties | Additional controls |
| --- | --- | --- |
| Session or bearer token | Unpredictable, sufficiently large space, clear scope | Expiration, revocation, storage and transit protection |
| Reset token | Unpredictable, bound to exact account and purpose | Single-use, expiration, attempt and issuance limits |
| Short OTP | Properly distributed within chosen space | Strict attempt limits, expiration, and challenge binding |
| Salt | Differentiates operations per mechanism requirements | Store with metadata where appropriate; do not treat as secret key |
| Nonce or IV | Meets exact mode conditions | Key-scoped, concurrency, restarts, and usage limits |
| Cryptographic key | Exact algorithm, size, and generation source | Key management, permissions, rotation, and secret protection |
| Public ID | Unique and business-stable | Does not replace authorization; unpredictability if model requires |

Never apply a blanket "everything is 16 random bytes" rule across all rows. Names like salt, IV, and nonce also do not suffice to infer policy; check the contract of the cryptographic mechanism in use.

### 4.1. Bearer Tokens

If holding a token grants permission to exercise a privilege, treat the token as a credential. Approved CSPRNG sources, profile-based length, scope, expiration, and secure verification are required.

An illustrative profile may pick 32 CSPRNG bytes for recovery tokens. This is the example's design choice, not a claim that every system or authentication mechanism needs the exact same format.

### 4.2. OTPs Do Not Have the Same Space as Long Tokens

A 6-digit OTP, if leading zeros are allowed and distribution is uniform, has one million possibilities, roughly equivalent to 19.93 bits of choice. It does not match a 32-byte token's unpredictability merely because a CSPRNG generated it too.

Allowing 5 independent guesses against a uniform challenge gives success probability near `5 / 1,000,000` in a simple model. These numbers illustrate the math; choosing attempt counts and durations must rely on actual risk models.

Reissuing challenges, multiple accounts, multiple verification workers, and unsynchronized limits can push total attempts higher than intended. Requirements must not limit only a single request or single instance.

### 4.3. Salts Need Not Be Kept Like Secret Tokens

Salts typically ensure different operations do not share identical effective inputs under the usage mechanism. With proper password storage mechanisms, salts can be stored alongside outputs and parameters.

Salt does not turn weak passwords into high-entropy passwords. Never replace a password KDF with a fast hash merely because a random string was added.

### 4.4. Nonces Do Not Always Need Only Unpredictability

Some mechanisms, like AEAD using non-repeating nonces per key, require controlling uniqueness within that scope. Random sources do not eliminate collision probability or shared-state bugs on their own. [RFC 5116 on AEAD nonce requirements](https://www.rfc-editor.org/rfc/rfc5116.html#section-3.1).

Never carry one mode's rules over to another mode. Some IVs require unpredictability; some nonces allow controlled deterministic counters if all uniqueness, state persistence, and mechanism limits are guaranteed.

### 4.5. Keys Should Go Through Appropriate Key-Generation APIs

For symmetric keys in Java, `KeyGenerator` generates keys for corresponding algorithms and parameters and can accept a randomness source upon initialization. [Java KeyGenerator API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KeyGenerator.html).

Never convert a memorable string into bytes and call it a random key. If input is a password, a key derivation design suited to password type and requirements is needed rather than pretending it resembles a cryptographically generated key.

## 5. Example Generating Security Values in Java

### 5.1. Use SecureRandom and Let the Platform Manage Appropriate Sources

`SecureRandom` is Java's API for cryptographically strong generators. Docs also note the impact of caller-supplied seeds and the possibility of some operations blocking for entropy sources, depending on implementation. Never seed with predictable data. [Java SecureRandom API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/SecureRandom.html).

Illustrative example:

```java
import java.security.SecureRandom;
import java.util.Base64;
import java.util.Locale;

public final class SecurityRandoms {
    private static final SecureRandom SOURCE = new SecureRandom();
    private static final Base64.Encoder TOKEN_ENCODER =
        Base64.getUrlEncoder().withoutPadding();

    private SecurityRandoms() {
    }

    public static String newOpaqueToken() {
        byte[] bytes = new byte[32];
        SOURCE.nextBytes(bytes);
        return TOKEN_ENCODER.encodeToString(bytes);
    }

    public static String newSixDigitCode() {
        int value = SOURCE.nextInt(1_000_000);
        return String.format(Locale.ROOT, "%06d", value);
    }
}
```

`newOpaqueToken()` generates 32 bytes and represents them in unpadded Base64url. The result has 43 characters in this format. This represents the same data rather than creating additional entropy. Java provides URL-safe encoders and padding-omission options. [Java Base64](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Base64.html), [Java Base64.Encoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Base64.Encoder.html).

`newSixDigitCode()` preserves leading zeros and uses a bounded generation API instead of taking remainders manually. Both functions serve different contracts; never substitute a 6-digit code for a long token merely because they live in the same class.

The example performs only generation. It does not yet include provider profiles, storage, expiration, anti-guessing, verification, single-use, or incident handling. A 32-byte length also does not prove every runtime provides 256-bit intrinsic security strength.

### 5.2. Reusing the Generator Does Not Mean Reusing Tokens

`SecureRandom` instances support multi-threaded use per the API contract. Generators can be managed by application lifecycle instead of re-instantiating and reseeding with timestamps on every request. [Java SecureRandom, thread safety](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/SecureRandom.html).

Every time a new secret is needed, draw fresh output per protocol. Never cache one token and serve it to multiple people to save initialization costs.

Performance, blocking behavior, and provider choice must be evaluated in the deployment environment. Never swap in an insecure generator under load or when secure sources initialize slowly.

### 5.3. Providers and Profile Requirements

Java has a provider architecture; actual sources and algorithms depend on configuration and environment. When profiles require a specific mechanism, mappings and evidence for that runtime are required. [JDK docs on providers and SecureRandom](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html).

Do not hard-code a provider name just because it exists on developer machines and assume all operating systems match. Nor treat an API name as automatic proof of certification or suitability across all compliance profiles.

If a required mechanism is unavailable, proper behavior is a configuration error or managed allocation failure, not silently picking a weaker out-of-policy source.

## 6. Output Conversion and Modulo Bias

### 6.1. A Good Source Can Still Be Misused

Suppose taking a uniformly distributed byte across 256 values and taking the remainder modulo 10:

```text
digit = unsignedByte % 10
```

256 is not divisible by 10. Remainders 0 through 5 have 26 corresponding inputs, whereas 6 through 9 have 25 inputs. Results are no longer uniform.

The skew may look small on one digit, yet is an avoidable bug. Do not infer "used CSPRNG" means all subsequent conversions are valid.

### 6.2. Use Bounded APIs or Defined Mechanisms

For numeric codes in Java, use bounded APIs like the example above. For alphabets or other formats, use libraries or sampling methods with clear contracts instead of taking modulo over an arbitrary value.

If rejection sampling is needed, acceptance thresholds and loops must be designed accurately with proper sources and operational bounds. Never put an unvetted algorithm into credential-issuance paths merely for pretty formatting.

`abs(randomInt) % bound` is also not a universal solution. Beyond distribution issues, certain integer transformations have edge cases needing handling. APIs with proper contracts help prevent unnecessary bugs.

### 6.3. Truncation and Normalization Can Shrink the Space

Operations requiring review include:

- Keeping only part of a token because a database column or URL is too short.
- Stripping disliked characters without regenerating replacements per rules.
- Folding case or replacing lookalike characters with the same character.
- Prepending a long prefix and counting total length as random portion.
- Converting numbers to strings and dropping leading zeros or signs needed by the profile.

A human-friendly format can be valid if space and sampling are calculated on the final format. Never compute unpredictability from input bytes while ignoring that multiple inputs mapped onto identical outputs.

### 6.4. Encoding Is Not Encryption or Hiding

Base64url represents bytes in a convenient alphabet, yet anyone holding the token can still use it under the bearer contract. Do not expose tokens thinking they were "Base64 encrypted."

Accepted verification formats must also be clear, length-bounded, and handle invalid inputs. Do not let an oversized string consume resources just because the system expects a random token.

## 7. Guessing and Collision Are Two Different Models

### 7.1. Guessing a Specific Secret

In a simple model with targets uniformly distributed over a `2^b` space and an adversary having `g` distinct guesses, success probability is near `g / 2^b` when this ratio is small.

If multiple active tokens can all yield success for the same guess, the attack surface can be wider. With `v` independent targets and simple assumptions, both `g` and `v` matter, not just one token's length.

These calculations prove no security if the generator is predictable, state is exposed, or tokens leak through logs. They describe only blind-guessing risk within the stated model.

### 7.2. Collisions Among Issued Values

With `q` independent uniform values over space `2^b`, collision probability approximates to:

```text
P_collision ≈ q × (q − 1) / (2 × 2^b)
```

This approximation applies when probability remains small. It shows risk grows with pairs of values, not only value counts.

Do not use single-token guessing probability in place of collision math for a large token set, or vice versa. Specifications must state which property is bounded.

### 7.3. Storage Constraints Remain Necessary When Duplicates Are Disallowed

If tokens look up a unique record, designs must prevent ambiguous state when duplicates occur in that scope. Appropriate unique constraints and policy-bounded regeneration can be used.

Never overwrite an old record on token collision. Never patch tokens by appending user ID or timestamp and treating that as proven cryptographic recovery.

For OTPs explicitly bound to one challenge and account, identical digit strings across two accounts are not necessarily a bug. Do not force global uniqueness if the protocol needs none, yet never look up bare OTPs system-wide while omitting user binding.

## 8. Nonces, Concurrency, and Key Lifecycles

### 8.1. Uniqueness Scope Usually Follows the Key

For mechanisms requiring non-repeating nonces per key, count every operation using that same key: all instances, workers, deployment regions, and restores. Per-instance counters can collide if they start from identical values.

If using random nonces, apply the exact mechanism's usage limits and lengths, evaluating collision probability and key lifecycle. Never treat a short random nonce as an absolute uniqueness guarantee.

### 8.2. Restarts and Restores Can Repeat State

A counter can roll back after a restore. Cloned generator state can yield correlated or duplicate sequences if environments lack suitable handling mechanisms. A key restored alongside data without nonce state can also break initial assumptions.

Requirements must describe namespace partitioning, state persistence, key rotation, or solutions fitting libraries and protocols. Never add current time yourself and claim all restart cases are solved.

### 8.3. Do Not Apply One Pattern to Every Mode

A mode requiring unpredictable IVs must not be replaced by a counter merely because counters are unique. Conversely, a mode allowing controlled deterministic nonces need not use randomness if uniqueness is guaranteed by design.

The right question is "which conditions must this parameter satisfy under the mechanism?", not "which random function can generate it quickly?"

## 9. Token and OTP Lifecycles

### 9.1. A Good Generator Is Only Part of the Protocol

Recovery tokens must bind to account and purpose, carry expirations, be single-use, and be protected from leakage. OWASP notes these properties alongside secure generation source requirements. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

An unpredictable token that never expires or can be used for another purpose can still fail security design.

### 9.2. Single-Use Requires Atomicity

Two requests can verify the same unused token concurrently. If checking and marking as used do not coordinate properly, both can trigger side effects.

Requirements should state that token consumption and protected actions combine via transactions or suitable consistency mechanisms. Randomness does not solve verification-step races automatically.

### 9.3. Store Verification Values Suited to Secret Strength

For high-entropy tokens, designs may store derived comparison values instead of literal tokens, per chosen threat model and lifecycle. Data read permissions and logs still need restriction.

For short OTPs, an unkeyed hash does not eliminate the small space guessable offline if the data store leaks. If models must protect against that scenario, mechanisms like verification with managed server secrets or suitable designs are needed rather than merely adding a fast hash.

This is a storage and verification protocol requirement, not a reason to invent new hashes or MACs. Use approved libraries and primitives per profile.

### 9.4. Bound Issuance and Verification Attempts

Rate limiting only verification steps may be insufficient if callers continually request fresh codes and reset counters. Consider total attempts, active challenges, expirations, and identity or tenant scope.

Resend behavior and replacing old challenges must be specified. Never leave users unsure which code remains valid, or let multiple verification paths maintain unintended independent counters.

## 10. System State and Error Behavior

### 10.1. Initialization and Readiness

Secure generators may need initialization or entropy gathering per platform. Systems need timeouts, observability, and error behavior matching operational profiles.

If values meeting requirements cannot be supplied, credential-issuance operations must fail safely or defer per contract. Never fall back to timestamps, `Random`, fixed values, or a shared token.

Generator errors must also never leave business actions half-finished, such as altering account state without a way to complete the designed recovery flow.

### 10.2. Snapshots, Clones, and Restores

If environments can clone initialized DRBG state, assess whether post-recovery instances continue with identical state and how platform mechanisms handle that scenario.

Do not assume every container copies identical generator state; nor assume every snapshot mechanism automatically recovers safely. Requirements must reflect actual deployment, including checkpoints, restores, forks if any, and runtime entropy sources.

Reseeding or re-initialization mechanisms must use appropriate sources and APIs per profile. PIDs, time, or random strings made with weak generators are not substitutes.

### 10.3. Test Environments Must Never Drive Production with Fixed Seeds

Deterministic stubs can help test business flows or create intentional collisions. They must be isolated and never become configurations toggleable accidentally in environments issuing real secrets.

Do not serialize generator state into images so every instance boots quickly from the same spot solely for performance. If infrastructure uses any form of state restoration, designs must prove corresponding security conditions.

### 10.4. Protect Outputs and State

A good generator cannot compensate for leaking tokens or state. Restrict logs, dumps, telemetry, debug permissions, and sensitive data copy channels per system model.

Never promise that setting a variable to null wipes all copies from memory. For keys or secrets with special requirements, use appropriate management and protection mechanisms instead of inferring from routine object operations.

## 11. Translating into Verifiable Security Requirements

### 11.1. From Generic Statements to Value Contracts

Weak requirement:

> Tokens must be random and sufficiently long.

This requirement reveals neither token role, generation source, length in bytes versus characters, required unpredictability, nor handling when generators fail.

Clearer requirement:

> Recovery tokens are generated from a CSPRNG meeting the chosen profile, using 32 fresh bytes per protocol issuance, represented in unpadded Base64url without truncation. Tokens bind to account, tenant if applicable, and purpose; carry an expiration; are single-use; and are never logged verbatim. Generator errors must not result in issuing values from weaker sources.

This statement still needs concrete product provider profiles, expirations, and issuance or verification limits. Those parameters must be selected rather than left as blank configuration names.

### 11.2. Illustrative Requirements Set

| Code | Requirement | Expected evidence |
| --- | --- | --- |
| RNG-01 | Every security-relevant value must have a defined purpose and unpredictability, uniqueness, or distribution property | Value catalog and usage contract |
| RNG-02 | Secrets must use CSPRNGs or accepted key-generation mechanisms; never ordinary generators | API mapping, providers, and runtime configuration |
| RNG-03 | Never use fixed seeds or predictable data instead of managed entropy sources | Initialization path review and environment configuration |
| RNG-04 | Output length and target security level must be clearly distinguished; final format does not reduce out of policy | Profiles, space math, and formatting cases |
| RNG-05 | Conversions to numbers or alphabets must avoid out-of-contract bias | Sampling mechanisms and appropriate boundary tests |
| RNG-06 | Tokens must bind to scope, expiration, and single-use policy | Wrong-account, wrong-purpose, expired, and reuse cases |
| RNG-07 | Short OTPs must have consistent attempt limits and issuance across instances | Retry, resend, and concurrency cases |
| RNG-08 | Nonces or IVs must satisfy mechanism conditions across full key scope and lifecycle | Multi-instance design, restarts, and restores |
| RNG-09 | Generator failures must never issue predictable secrets or relax profiles | Initialization failure and issuance failure cases |
| RNG-10 | Forbidden collisions must be handled without overwriting or creating ambiguous lookups | Forced-collision cases using test sources |
| RNG-11 | Secret outputs and generator state must never leak via logs or test configs | Observability data checks and access controls |
| RNG-12 | Runtime, provider, or snapshot mechanism changes must re-evaluate relevant evidence | Change records and environment testing |

Codes are examples of requirement organization. Do not treat a nonce requirement for one mode as permission to apply identical rules across all other modes.

### 11.3. Tracing from Assets to Evidence

```text
Asset: account recovery authority
    ↓
Threat: adversary predicts or guesses reset tokens
    ↓
Requirement: CSPRNG source, profile length, and lifecycle limits
    ↓
Design: managed source, fresh tokens, non-truncated representation,
storing verification values and consuming tokens via consistent mechanisms
    ↓
Evidence: source configuration, format checks, and negative cases
for invalid tokens, wrong purposes, expiration, reuse, and source failures
```

Key-scoped nonce collision risks need a separate trace to encrypted data and key lifecycles. Do not use token-unpredictability evidence to cover that risk by default.

## 12. Acceptance Criteria

This section describes evidence needed upon implementation; it does not claim any system was tested merely because the lesson lists test cases.

### 12.1. Source and Integration Evidence

Confirm secret-creation paths genuinely call the chosen mechanism, with no other branches using weak generators or test seeds. Record affecting runtimes, providers, configurations, and environments.

If the organization requires module validation or certification evidence, check the exact module, mode, and applicable scope. The name `SecureRandom` in source code does not automatically prove all compliance requirements.

### 12.2. Case Matrix

| Case | Setup | Outcome to demonstrate |
| --- | --- | --- |
| Valid token | Real token issuance path per profile | Exact byte count, final format, and usage scope |
| Truncated string | Shorter column constraint or transmission path | Does not silently chop off random portion |
| OTP with leading zeros | Use test source to generate boundary values | Formatting and verification preserve all digits |
| Numeric conversion | Boundary values of sampling mechanism | No modulo bias or integer bugs from custom conversion |
| Generator failure | Inject error at source boundary in test environment | No fallback to weak sources or fixed tokens |
| Duplicate token | Test source intentionally returns identical value | Does not overwrite records; handled per chosen limits |
| Wrong scope | Token from another account or purpose | Cannot be used outside contract |
| Expired or already used | Previously valid token | Rejected per current state |
| Concurrent verification | Two requests consume same token | Only contract-allowed side effect occurs |
| Multiple OTP guesses | Multiple requests or instances | Aggregate limits enforced consistently |
| Restart or restore | Stateful deployment aspects | Does not break source or nonce conditions of profile |
| Logs and telemetry | Success and error flows | No verbatim secrets outside policy |
| Test configuration | Swap profiles or dependency injection | Test deterministic sources never issue real secrets |

Format cases for the token example can verify valid unpadded Base64url decoding to 32 bytes. Do not compare against a fixed real token and demand secure sources regenerate that exact string.

### 12.3. Statistical Checks Play a Limited Role

Appropriate checks can catch obvious bugs like all-zeros, wrong lengths, constant outputs, or conversion skew. They are technical signals, not proof that a generator holds cryptographic properties against all adversaries.

A million unique outputs do not prove a source is unpredictable. Output sets with nice character ratios do not prove seeds hold sufficient entropy. Source, design, and implementation evaluations remain separate evidence.

Do not substitute an arbitrary application-level sample check for profile-defined source health testing. If environments require specialized entropy assessment, follow corresponding procedures and expertise.

### 12.4. Deterministic Testing Without Weakening Production

Test-only stubs can drive 0-value OTPs, source failures, or collisions. Stubs test business handling; they do not prove real CSPRNG sources are secure.

Separate two types of evidence: integration logic tests with controllable sources, and configuration or behavioral evidence of real sources in target environments. Never blend them by fixed-seeding production sources.

### 12.5. Insufficient Evidence

- Long strings do not prove high entropy or matching security strength.
- Hashing does not prove inputs are unpredictable.
- No duplicates in one run does not prove uniqueness across a key's lifecycle.
- Having class `SecureRandom` does not prove all secret-issuance paths use it properly.
- One instance working does not prove snapshots and multi-instance preserve source conditions.
- Generating OTPs with CSPRNG does not prove guessing limits suffice.
- Single-use tokens in sequential tests do not prove safety under concurrent consumption.

## 13. Operations and Incident Response When Sources Are Affected

### 13.1. Manage Changes Against Real Environments

Changing JDKs, providers, OSs, images, or restore mechanisms can impact generation sources and state lifecycles. Owners must evaluate and update relevant evidence before expanding rollouts.

Do not cling to an old algorithm or provider just because you want tokens to look identical to before; token format and generation source are two layers that can hold separate contracts.

### 13.2. Observe Without Collecting Secrets

Record metrics for initialization errors, generation duration, source errors, and collisions detected per policy. Never log tokens, OTPs, seeds, or DRBG states to debug issues.

An unusual collision signal requires investigating source, conversion logic, storage constraints, and intentional test repetition. Never dismiss it immediately as mere probability and ignore it.

### 13.3. Determine Scope of Impact

If sources were predictable or states leaked, identify which values were issued, during which periods, and which privileges remain active. Depending on value type, revoking tokens, reissuing keys, or handling data protected with improper parameters may be needed.

Fixing the generation function alone does not make already-issued tokens less predictable. For misused keys and nonces, also assess consequences for data and integrity per specific mechanism.

### 13.4. Recovery Never Reuses Weak Sources

Recovery procedures must return the system to approved sources and profiles, address cloned state if any, and test secret-issuance paths before resuming.

Never patch by appending a timestamp to old tokens or rehashing already-predicted values. Those steps do not replace generating new secrets from proper sources and revoking privileges tied to old secrets.

## 14. Recovery Token Specification Template

```text
ID: SEC-CRYPTO-ACCOUNT-RECOVERY-RANDOMNESS

Asset:
Account recovery privilege via system-issued bearer tokens.

Generation source:
CSPRNG meeting chosen profile on target runtime and deployment environment.
Never use Random, fixed seeds, timestamps, or account data
in place of managed entropy sources.

Format:
Generate 32 fresh bytes per protocol issuance, represented as unpadded
Base64url. Never truncate or normalize to reduce out of policy.
Target security strength must be established by the source profile, not solely
inferred from output byte counts.

Scope and lifecycle:
Bind to account, tenant if applicable, purpose, and published expiration.
Consume token and execute related action consistently to meet
single-use requirements, even under concurrent requests.

Storage and transmission:
Store verification value per chosen model; restrict permissions and retention.
Never log tokens or seeds. Transmit over protected channels and recovery flows.

Error behavior:
Never issue secrets from weaker sources when CSPRNG or configuration fails.
Forbidden collisions must never overwrite records or create ambiguous lookups.

Evidence:
Source and profile mapping; byte, format, scope-binding, expiration,
reuse, concurrency, source-failure, log, and restore-environment checks.
Statistical checks are supplementary signals only, not replacing cryptographic evidence.

Owners:
Platform team manages sources and environments; identity team manages token
protocols; data team manages consumption state; operations manages
observability, changes, and incident revocation.
```

Secure randomness is a chain of assurance from source, state, and sampling through to usage protocols. Security requirements become verifiable when every value carries defined required properties and clear lifecycles rather than merely being described as a "random" string that looks long enough.

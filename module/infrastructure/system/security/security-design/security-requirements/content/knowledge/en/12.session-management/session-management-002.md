# Session identifier entropy

## 1. Why must session identifiers be unpredictable?

A system may authenticate users rigorously and still lose sessions if session identifiers are predictable. In a session using a bearer token, anyone presenting a valid token can be recognized by the system as the owner of that session. An attacker does not necessarily need to know the password if they can guess an active token.

For example, a system issues session IDs using a counter:

```text
session-100001
session-100002
session-100003
```

The values may be unique, but an observer seeing one value can deduce adjacent values. Adding a username, creation timestamp, or fixed prefix does not automatically turn them into unpredictable secrets.

The security objective that must be translated into concrete requirements is:

> Even when knowing the algorithm, format, issuance time, and their own session IDs, an unauthorized party still cannot practically predict the identifier of another session or the next session created.

This article focuses on opaque-token session identifiers: the client holds a value carrying no business meaning, while the server associates that value with session state. For self-contained signed tokens such as JWTs, authenticity depends on signature verification and token constraints; security cannot be evaluated by the randomness of the entire JWT string or the `jti` field alone.

## 2. Entropy, length, and uniqueness are distinct properties

### 2.1. Entropy expresses unpredictability

If a value is chosen independently and uniformly from `2^b` possibilities, it has `b` bits of entropy under that ideal model. Adding one bit doubles the selection space.

```text
32 bits  → 2^32 possibilities
64 bits  → 2^64 possibilities
128 bits → 2^128 possibilities
```

For a single guess, uniform distribution is critical. If one value has an unusually high probability of occurring, an attacker can prioritize that value instead of searching uniformly across the entire space.

A metric expressing the most predictable case is min-entropy:

```text
H_min(X) = -log2(max_x P[X = x])
```

For example, a generator with millions of possible outputs that returns one fixed value with probability 1/2 has only 1 bit of min-entropy. A large number of possible outputs is not sufficient proof that they are all hard to guess.

In security analysis, information already known to the attacker must be considered. If the attacker knows the generator’s seed or state and can compute the next value from it, an output sequence that looks random still lacks the required unpredictability to that attacker.

### 2.2. Three properties to verify separately

| Property | Question to answer | What is not yet guaranteed |
|---|---|---|
| Length | How many characters or bytes does the token contain? | Are those characters actually hard to predict? |
| Uniqueness | Can two sessions be assigned the same identifier? | Can another session’s identifier be guessed? |
| Unpredictability | Does knowing public information help guess the token? | Is the token protected from theft or leakage? |

A counter can be unique yet predictable. A sufficiently long cryptographic token can be very hard to guess yet still be leaked in logs. Each property requires separate requirements and evidence.

### 2.3. Cryptographic randomness does not mean each byte is fresh physical entropy

A CSPRNG is a cryptographically secure pseudorandom number generator. It can expand a securely initialized state into many output bytes that are computationally unpredictable.

Therefore, distinguish among:

- Number of output bits and representation space size.
- Entropy of the seeding or reseeding source.
- Cryptographic strength of the generator and ability to keep its state secret.

Generating 32 bytes produces a 256-bit output. This does not prove that 256 bits of fresh independent entropy were collected or that the entire mechanism has 256-bit cryptographic strength. The specification must state the generation source and strength requirements rather than inferring everything from output length.

## 3. String length is not entropy bit count

With a character set of `A` elements and a string of length `L`, the maximum number of bits representable is:

```text
b_max = L × log2(A)
```

This is an upper bound. It corresponds to entropy only when selection has appropriate distribution and independence. Fixed characters, public prefixes, creation timestamps, or relationships between characters reduce the unknown portion.

### 3.1. Encoding only changes representation

| Input data | Hexadecimal | Unpadded Base64url |
|---|---|---|
| 16 bytes | 32 characters | 22 characters |
| 24 bytes | 48 characters | 32 characters |
| 32 bytes | 64 characters | 43 characters |

If the input is 16 random bytes under an ideal model, converting from hex to Base64url still represents the same 128 bits. A shorter string does not mean lost entropy if the encoding preserves the full data.

Conversely, do not multiply every 22-character Base64url string by 6 and conclude it has 132 bits of entropy. When encoding 16 bytes, the last character carries only two data bits; the remaining four bits in that encoded group are zero padding bits. There are four possibilities for that final character, not 64.

Padding `=` also adds no entropy. Omitting padding in a well-defined format simply removes redundant representation metadata.

### 3.2. Public parts do not count toward the secret budget

Suppose a token has 32 hex characters, but the first 16 characters are a known prefix. Only the remaining 16 hex characters are independently random:

```text
Ideal entropy of the secret part = 16 × 4 = 64 bits
```

If a token has the structure:

```text
version.shard.randomSecret
```

then `version` and `shard` may assist processing or routing. Those public fields contribute nothing to the entropy of `randomSecret`. Knowing the shard may even help an attacker target a specific subset of sessions; the attack model must use the session count and token space of that exact scope.

Do not count a user ID or email toward the secret portion just because other users have not seen them yet. These are often data that can be known or inferred from other sources.

### 3.3. Hashing does not turn predictable inputs into strong secrets

The following example remains weak if an attacker can enumerate the inputs:

```text
sessionId = SHA-256(userId || timestamp || counter)
```

The hash string is 256 bits long, but an attacker can compute hashes for plausible input combinations. Output length does not expand the amount of secrecy in the input.

A design based on a keyed cryptographic function can achieve unpredictability through the key, in which case the key and corresponding protocol must be evaluated. Conclusions about unkeyed hashes cannot substitute for analyzing a keyed design, nor should one add an ad-hoc hash layer and treat it as proof that the session generator is secure.

## 4. Quantifying session-guessing risk

### 4.1. Targeting a specific session

Suppose the target identifier is chosen uniformly from a space `N = 2^b`, and each guess is independent with replacement. After `q` guesses:

```text
P_hit_one_session = 1 - (1 - 1/N)^q
```

When `q/N` is very small:

```text
P_hit_one_session ≈ q / 2^b
```

If the attacker tries distinct values without repetition, the probability for one target is `q/N` when `q <= N`. In the uniform model, the two are nearly identical in the small-probability regime.

### 4.2. Hitting any active session

For many public applications, an attacker does not need to target a specific person in advance. Any valid session can cause damage.

Suppose there are `m` distinct valid session IDs in the same space, this set stays constant over the period considered, and each guess is independent:

```text
P_hit_any = 1 - (1 - m/N)^q
```

When `q × m / N` is very small:

```text
P_hit_any ≈ q × m / 2^b
```

This is why the number of active valid sessions must not be ignored. With the same bit count, a system with more valid sessions provides more targets per guess.

If the number of sessions varies over time, one can analyze intervals with corresponding session counts or use an appropriate upper bound. Do not apply a fixed-set formula while ignoring this assumption altogether.

### 4.3. Calculation example

Suppose an attack model has:

- `m = 10^6` concurrent valid sessions in the same space.
- `q = 10^12` token checks during the analyzed period.
- Ideal, uniformly distributed tokens and independent guesses.

With a 64-bit space:

```text
q × m / 2^64 ≈ 0.05421
Exact P under model ≈ 0.05277 ≈ 5.28%
```

In this example, the approximation gives about 5.42%; the exact formula gives about 5.28%. The discrepancy appears because the approximated quantity is no longer very small.

With a 128-bit space:

```text
q × m / 2^128 ≈ 2.94 × 10^-21
```

These numbers are calculations from an illustrative model, not a prediction that a real system will allow `10^12` attempts. Rate limits, session lifetimes, and token verification structure determine the actual attack budget.

### 4.4. From risk threshold to bit count

With an illustrative risk threshold `epsilon = 10^-12`, one can use the union bound:

```text
P_hit_any <= q × m / 2^b

To require q × m / 2^b <= epsilon:

b >= ceil(log2(q × m / epsilon))
```

With `q = 10^12` and `m = 10^6`, the result is at least 100 bits in the uniform model. This is not a reason to choose exactly 100 bits for deployment. Designs also need safety margin, an appropriate cryptographic source, scale growth, and organizational security policy.

OWASP distinguishes entropy from representation length; its guidance states a minimum of 64 bits of entropy and recommends using a CSPRNG with at least 128 bits if generating session IDs yourself. That minimum threshold should not be misread as an assertion that 64 bits suffices for every scale and attack budget. See [OWASP Session Management Cheat Sheet — Session ID Properties](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#session-id-properties).

## 5. Guessing and collisions are two different problems

Token-guessing attacks examine the chance an unauthorized party finds an active valid token. Collisions examine the chance the generator produces two identical tokens for different issuances.

With `n` independent, uniform tokens in a `2^b` space, the probability of at least one collision is approximated by:

```text
P_collision ≈ 1 - exp(-n(n - 1) / (2 × 2^b))
```

When the probability is very small:

```text
P_collision ≈ n(n - 1) / (2 × 2^b)
```

For example, issuing `10^9` ideal 128-bit tokens has a collision probability of approximately `1.47 × 10^-21`. This is a collision calculation, not the probability an attacker hijacks a session after `10^9` guesses.

The parameter `n` must match the requirement. If considering collisions only within the active session store, count tokens coexisting in that store. If claiming uniqueness across the entire issuance history, use the total number of tokens over that corresponding history.

The session store must still enforce non-overwriting creation when a key already exists. In the rare event of a collision, the system can regenerate within a bounded retry limit and emit an appropriate alert if errors repeat. It must never overwrite an existing session with another user’s session.

A unique constraint in the database prevents storage collisions. It does not fix a predictable generator: a counter can pass uniqueness checks while completely failing anti-guessing requirements.

## 6. Randomness source is part of the security requirement

A requirement stating “tokens have 128 bits of entropy” is insufficient to hand off to a development team. Mandatory properties of the generation mechanism must be specified:

1. Use a platform-supported random mechanism intended for cryptographic purposes.
2. Have a seeding and state-reseeding source suitable for the deployment environment.
3. Do not seed from timestamps, user IDs, counters, or constants.
4. Do not expose or clone generator state via snapshots, configurations, or uncontrolled diagnostic data.
5. Do not fall back to a weak generator when the cryptographic component errors or is slow.
6. Do not lose randomness when encoding, transmitting, storing, and comparing tokens.

### 6.1. Error-prone generation practices

| Practice | Problem |
|---|---|
| Counters or timestamps | Can be deduced from sequence and time |
| Concatenating user ID with public data | Public parts contribute no secrecy |
| Generators meant for simulation, games, or load balancing | No default basis for use as session secrets |
| CSPRNG manually seeded with a constant or timestamp | May weaken initialization depending on generator and usage |
| Generating many bytes then truncating string to fit a column | Shrinks the accepted token space |
| Taking random bytes and modulo-mapping onto a character set not dividing 256 | Creates biased distribution without proper rejection sampling |
| Reusing a token after an identity change | Breaks binding between token, session, and principal |

Modulo example: with a 62-character alphabet, `byteValue % 62` over uniform bytes from 0 to 255 gives some characters five preimages and others four. A simple way to avoid custom character-distribution handling is to generate cryptographic bytes and apply a standard data-preserving encoding.

### 6.2. Multiple nodes and restarts

A generator may work properly in a single process yet run into issues in another deployment topology. When reviewing the design, check:

- Do nodes share a fixed seed from configuration?
- Could VM or container images inadvertently contain an already-initialized generator state?
- Do VM snapshots or clones require a platform-specific state-refresh mechanism?
- Does restarting cause an old token sequence to repeat?
- Does the error-fallback issuance path silently switch to short or patterned tokens?

Do not assert that every snapshot causes duplicate tokens. The right requirement is to understand the runtime and platform mechanism in use, then obtain evidence that those deployment conditions do not produce predictable or uncontrolled repeating sequences.

## 7. Java example: generate secret data then encode

The example below illustrates generating 32 bytes and preserving them in Base64url. It is only the value-generation component, not a complete session management system.

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class SessionIdentifierGenerator {
    private static final int TOKEN_BYTES = 32;

    private final SecureRandom random = new SecureRandom();
    private final Base64.Encoder encoder =
            Base64.getUrlEncoder().withoutPadding();

    public String generate() {
        byte[] value = new byte[TOKEN_BYTES];
        random.nextBytes(value);
        return encoder.encodeToString(value);
    }
}
```

According to Java documentation, `SecureRandom` provides a cryptographically strong random number generator; initialization depends on the implementation. The example uses `nextBytes` and does not set a manual seed. Meeting a specific cryptographic strength still requires verifying the algorithm, provider, and actual environment. See [Java SecureRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html).

`withoutPadding()` returns an encoder that omits trailing padding characters; it does not truncate input bytes. See [Java Base64.Encoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Base64.Encoder.html#withoutPadding()).

In this example:

- Each call allocates a new array and fills all 32 bytes.
- The unpadded Base64url result is 43 characters long.
- No user ID, role, or timestamp is embedded in the identifier.
- The token is not printed to stdout or logs.
- The string still represents the full 256 bits of output data; do not infer from this that actual strength is always 256 bits.

If the platform or framework already manages session IDs, verify the configuration and execution path of that mechanism instead of bolting on a separate generator that goes unused. A sound generator function not on the actual session-issuance path does not satisfy the requirement.

## 8. Preserving randomness across the entire processing path

Defects can appear after the token has been properly generated. Verification must cover:

```text
Random source
    → secret bytes
    → encoding
    → cookie or token transport channel
    → input parser
    → session lookup key
    → session validity check
```

### 8.1. Do not truncate or partially compare tokens

For example, the generator produces a 43-character token, but the storage layer keeps only the first 16 characters. Or a query compares only a prefix for speed. In that case, the effective space identifying sessions has been reduced, even though the client-side cookie still looks long.

Requirements must specify what data is used to authenticate a session and ensure comparisons retain all required information. In designs separating a public lookup ID and a secret verifier, knowing the lookup ID alone must not suffice to obtain a session; the secret budget must reside in the independent verifier.

### 8.2. Encoding and comparison rules must be consistent

Base64url is case-sensitive. If the store uses case-insensitive comparison rules for tokens of this format, different strings may be treated as equivalent and the effective space is altered.

The specification should pick a canonical representation, requiring exact comparison of that representation or strict decoding followed by full byte comparison per design. For unpadded Base64url, specify how invalid lengths, out-of-alphabet characters, and non-canonical encodings are handled.

If multiple strings are accepted for the same byte sequence due to non-strict handling of trailing bits, bugs can arise when revocation lists, caches, and lookup layers normalize differently. This is not automatically a loss of secret entropy, but it remains an area to eliminate or control consistently.

### 8.3. Do not accept client-chosen tokens as authenticated sessions

A string with the right length and character set is not yet a valid session ID. The system must verify whether it corresponds to an authoritatively issued and still active session.

If a client can supply an arbitrary token and the system attaches a logged-in session to that token, an attacker can pre-select a token and wait for the victim to use it. Increasing the generator’s output length does not solve this client-controlled token acceptance path.

## 9. Verifiable requirements specification

Suppose an application selects an opaque token policy generated from 32 CSPRNG bytes, with the requirement that the generation mechanism be evaluated to achieve at least 128-bit cryptographic strength. The 32-byte size and the 128-bit threshold are two separate properties; they do not substitute for each other.

The following table is an example specification, to be adapted to the real system’s risk model:

| ID | Requirement | Evidence or acceptance criteria |
|---|---|---|
| SIE-01 | Every identifier for authenticated sessions in scope must be issued via an evaluated CSPRNG mechanism | Produce an inventory of session-issuance paths, algorithms/providers, and configs used per environment |
| SIE-02 | The secret component of the token must draw a full 32 bytes of CSPRNG output; public prefixes do not count toward this size | Inspect code and configuration; decoding sample outputs yields a full 32 bytes |
| SIE-03 | The generation mechanism must be evaluated to achieve at least 128-bit cryptographic strength in the deployment environment | Technical rationale covering algorithm, provider, seeding source, and usage; do not use sample uniqueness tests in place of this evidence |
| SIE-04 | Do not use fixed seeds, timestamps, user information, or unsuitable generators as the source of secrecy | Inspect initialization paths, deployment configs, and error-fallback mechanisms |
| SIE-05 | Encoding, transmission, storage, and verification must preserve all secret bytes intact | Verify round-trip and session-store schema; no truncation, prefix comparison, or case folding |
| SIE-06 | When creating a session encounters an existing key, the system must not overwrite the old session | Force a test generator to return a duplicate value; original session remains intact and retry or error behavior follows policy |
| SIE-07 | When the generation mechanism fails, the system must not issue a session with a weak fallback token | Inject faults at the generator boundary in a test environment; no new authenticated session is created and an operational signal is emitted |
| SIE-08 | A well-formed token that has not been issued must not grant access to an authenticated session | Send a test value absent from the store; result must not resolve to another user |
| SIE-09 | Supported nodes, restarts, and recovery methods must not reuse generator state in a way that repeats sequences uncontrollably | Analyze platform initialization mechanisms and run regression tests for relevant deployment conditions |
| SIE-10 | Design documentation must state token-guessing budget, active session count, and analysis window when choosing size | Calculations documented with explicit assumptions and approved safety margin |
| SIE-11 | Raw tokens must not appear in application logs, gateways, tracing, and error messages in scope | Test with a canary token in a test environment and inspect defined logging channels |
| SIE-12 | Session verification must check the full secret or verifier per design, not only a public lookup identifier | Test case knowing the lookup identifier without the secret still cannot access the session |

SIE-11 controls leakage rather than directly increasing entropy. It is included in the specification to prevent an implementation with a strong generator from defeating its security objective by exposing the token itself.

## 10. Gathering evidence without overclaiming

### 10.1. Structure and encoding checks

Useful checks include:

- Does the output match the specified character set and length?
- Does decoding recover the full original byte count?
- Does the token pass through proxies, cookie parsers, and storage unmodified?
- Do issuance paths for web, mobile, admin, or background jobs use the required policy?
- Are reasonable input bounds enforced to reject oversized strings without abnormal processing cost?

Length and round-trip checks prove representation properties only. They do not prove the generator is unpredictable.

### 10.2. Output statistics are supplementary indicators only

Collecting sample tokens in a test environment can help catch obvious flaws such as constants, unexpected prefixes, counter ranges, or sequence repetition after restart. However, interpret results accurately:

- Zero duplicates in one million samples does not prove 128 bits of entropy.
- Balanced bit frequencies do not prove resistance to prediction.
- A generator with a predictable seed can still produce outputs that pass many simple statistical tests.
- A minor random deviation in a sample does not by itself prove a cryptographic generator is broken.

Primary evidence comes from design, randomness source, implementation, configuration, and state protection. Statistical results serve as regression or anomaly detection, not a security certificate.

### 10.3. Fault and integrity testing

Certain test cases are more valuable than attempting random token guessing:

| Scenario | What to observe |
|---|---|
| Generator returns an error | No weak token issued and no identifier-less session created |
| Two issuances receive the same token in test | No overwrite or misbinding of principal |
| Two nodes create a forced-duplicate key simultaneously | Creation guarantees consistency rather than relying on check-before-write |
| Storage column shorter than format | Misconfiguration detected or operation fails explicitly rather than silently truncating |
| Case change in Base64url token | Not accidentally accepted as original token due to unsuitable collation |
| Well-formed non-existent token | Grants no privileges and identifies no arbitrary session |
| Error creating token after credential verification | Does not return a half-finished session or leak secrets in errors |

Sample tokens, memory dumps, or diagnostic data containing tokens must be treated as secret data. Do not harvest bulk production tokens merely to run an unscoped statistical test without clear protection mechanisms.

## 11. Boundaries of increasing entropy

High entropy reduces the likelihood of guessing or predicting a secret value. It does not by itself address other session-hijacking vectors:

| Attack path or defect | Does adding random bytes solve it? | Additional requirement groups needed |
|---|---|---|
| Guessing an active session token | Directly effective under an appropriate model | CSPRNG, attack budget, attempt rate limits |
| Token leaked in logs or URLs | No | Leakage reduction and diagnostic data access controls |
| Token read from client or transit | No | Channel protection and token storage protection |
| Token fixed before login | No | Session identifier acceptance and replacement rules |
| Expired session still accepted | No | Validity-time and session-state checks |
| Session bound to wrong identity or tenant | No | Session data binding and authorization |
| Compromised generator state | Cannot be fixed merely by increasing output length | State protection, incident response, and re-evaluation of affected sessions |

A good specification pairs the right threat with the right control. “64-character session ID” describes only form. Verifiable requirements must state how the secret is generated, what strength it has, how it is preserved, what attack budget it is measured against, and what types of evidence prove it.

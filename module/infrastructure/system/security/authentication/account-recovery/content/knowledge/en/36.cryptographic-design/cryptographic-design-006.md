# Constant time comparison — Limiting timing leakage in comparisons

When validating a recovery token, the server typically needs to compare a value derived from the user-submitted secret against stored verification data. If the comparison stops immediately at the first differing byte, the amount of work performed can depend on how much of the data matched.

A sender making many requests may try to exploit such timing differences to infer information about the secret. Network jitter makes observation harder, yet it is not a guarantee that exploitable differences disappear.

**Constant time comparison** aims to prevent comparison execution time from revealing secret contents or mismatch positions, under defined assumptions about inputs and the environment. In account recovery, this is one defense layer for the secret-verification step; it must accompany sufficiently strong tokens, expiration, single-use enforcement, proper context, and anti-abuse controls.

The examples below are design illustrations. They do not claim the entire request runs in fixed time, nor are they a complete recovery implementation.

## 1. How does leakage occur in a comparison?

Consider a naive byte comparison:

```java
// Example not to use for comparing secret verification data.
static boolean earlyExitEquals(byte[] expected, byte[] supplied) {
    if (expected.length != supplied.length) {
        return false;
    }

    for (int i = 0; i < expected.length; i++) {
        if (expected[i] != supplied[i]) {
            return false;
        }
    }

    return true;
}
```

For two arrays of equal length:

| Case | Loop work |
| --- | --- |
| Differs at the first byte | Checks one position and exits |
| Differs in the middle | Checks up to the middle position and exits |
| Differs at the last byte | Traverses nearly the whole or entire array |
| Exact match | Traverses the entire array |

If this difference remains present after compilation and is clear enough in the observation environment, it can leak information about the degree of match.

A single slower measurement does not prove more bytes matched. Yet a security design must not rely on the assumption that outsiders can only measure once.

### Outcomes that must be public vs. information that must stay hidden

The server must ultimately decide whether to accept or reject a proof. Those two outcomes may lead to different behaviors.

What must be avoided at the comparison step is leaking extra details such as "first three bytes correct", "close match", or "differs at the last position". A token is an exact-match proof, with no partial credit for clients to exploit.

## 2. "Constant time" does not mean every call takes the exact same nanoseconds

A function can process all N bytes rather than stopping at the position of difference. Work may still scale with N when N is a public length defined by the format.

For a fixed 32-byte tag, the goal is that comparison does not depend on the contents of those 32 bytes. That differs from a promise that two calls always complete in the exact same cycle count or wall-clock duration.

Factors such as CPU scheduling, JIT compilation, CPU caches, garbage collection, and machine load can still cause variance.

| Concept | Meaning |
| --- | --- |
| O(N) complexity | Cost scales with input size |
| No early return on first mismatching byte | Eliminates one source of content-dependent variation |
| Primitive with documented timing properties | Provides a sound basis for choosing and using the comparison function |
| Endpoint reducing timing leakage | Considers lookup, computation, error branches, and responses together |
| Every request taking identical wall-clock time | Not an automatic guarantee from the comparison primitive alone |

A loop with exactly N iterations does not by itself prove an entire program resists all side channels. The properties of a single operation must be distinguished from the properties of the whole system.

## 3. Selecting the right data to compare

In an opaque recovery token model, the client may receive:

```text
selector.secret
```

Here:

- `selector` locates the record by design; it is not treated as a secret sufficient to grant access.
- `secret` is the secret portion proving possession.
- The server record holds verification data and recovery privilege constraints.

An illustrative design might use a 32-byte random secret and a 32-byte HMAC verifier. This format and size are example choices, not mandatory requirements for every recovery method.

```text
storedVerifier =
    HMAC(serverKey, canonicalBoundMessage(originalSecret, trustedContext))

candidateVerifier =
    HMAC(serverKey, canonicalBoundMessage(submittedSecret, trustedContext))

secretMatches =
    safeCompare(storedVerifier, candidateVerifier)
```

`trustedContext` may include format version, tenant, profile, token record reference, and purpose. Bound values must be determined from authoritative context, never arbitrarily overridden by the request body.

Message encoding must be unambiguous: use a structured format or explicit length framing. Directly joining multiple strings via concatenation can allow distinct field combinations to produce the same representation.

### Why prefer fixed-length byte comparison?

- Avoids depending on hex or Base64 representations during verification comparison.
- Gives the primitive a well-defined size.
- Cleanly separates parsing errors from secret-matching results.
- Avoids comparing raw secret strings against stored repository data.

HMAC is one option for storing verifiers in the example. It is not a prerequisite for every byte comparison to be performed safely.

## 4. Using a function with an appropriate contract in Java

In Java, `MessageDigest.isEqual(byte[], byte[])` is the dedicated API for comparing digests. Java SE 25 documentation notes that when the second array is non-null and non-empty, computation time depends on the length of the first array rather than the contents of the two arrays; null or empty cases have specific exceptions. Accordingly, this example uses two non-empty arrays of a defined equal length. [Java SE 25, MessageDigest.isEqual](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/MessageDigest.html#isEqual(byte%5B%5D,byte%5B%5D))

This is an API reference for the example, not an assertion that the project runs Java 25. When implementing, cross-check the actual runtime against its corresponding documentation and properties.

A component implementing only the HMAC and comparison step:

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class RecoveryVerifier {
    private static final int TAG_BYTES = 32;
    private static final int MAX_MESSAGE_BYTES = 2048;

    private RecoveryVerifier() {
    }

    public static boolean matches(
            SecretKey verifierKey,
            byte[] canonicalBoundMessage,
            byte[] storedVerifier
    ) throws GeneralSecurityException {

        if (verifierKey == null) {
            throw new IllegalStateException("Verifier key unavailable");
        }

        if (canonicalBoundMessage == null
                || canonicalBoundMessage.length > MAX_MESSAGE_BYTES) {
            throw new IllegalArgumentException("Invalid verifier input");
        }

        if (storedVerifier == null
                || storedVerifier.length != TAG_BYTES) {
            throw new IllegalStateException("Invalid stored verifier");
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(verifierKey);

        byte[] candidateVerifier = mac.doFinal(canonicalBoundMessage);

        if (candidateVerifier.length != TAG_BYTES) {
            throw new IllegalStateException("Unexpected verifier length");
        }

        return MessageDigest.isEqual(storedVerifier, candidateVerifier);
    }
}
```

`Mac` provides MAC operations, including initializing with a key and computing the output via `doFinal`; `HmacSHA256` is an algorithm name documented by Java. [Java SE 25, Mac](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/Mac.html)

The example's limitations must be clearly understood:

1. The message has already been parsed, format-checked, and encoded per contract before calling.
2. The 2048-byte limit is only an illustrative budget for structured messages; the endpoint still needs request size limits before allocation and decoding.
3. The key comes from key management infrastructure, not hardcoded in source.
4. The verifier must be stored and read as raw bytes in the chosen format.
5. The example instantiates `Mac` locally; do not assume a stateful instance can be shared across concurrent requests.
6. Returning `true` only indicates verification data matched; it does not yet authorize modifying the account.

If the key or stored verifier is invalid, that is a verification availability or system data issue. The API layer must handle it safely; never turn exceptions into `true`, and do not attribute all such errors to the user entering the wrong secret.

## 5. Does length checking defeat constant time?

Public format lengths can be validated up front. For example, if the endpoint specifies a decoded secret is 32 bytes, a string decoding to only 5 bytes violates the contract.

Rejecting an oversized or malformed input does not by itself leak bytes of the secret verifier. It protects resources and clarifies the input domain accepted by the verification function.

However, if the length of the secret itself needs to remain hidden and the program returns early based on that length, a different design is needed. Do not apply a slogan like "length checks are always safe" across every protocol.

In the example:

| Data | Handling |
| --- | --- |
| Request exceeds public limit | Block before performing resource-intensive work |
| Secret has invalid encoding | Reject under parsing contract |
| Secret is well-formed but wrong content | Compute candidate verifier and compare with an appropriate primitive |
| Stored verifier is not 32 bytes | Handle data error in a controlled way; do not truncate or pad to proceed |
| Tag has a different length due to config or anomalous provider | Deny authorization; handle technical error |

### Do not alter tokens to make comparison "easier"

Do not truncate secrets, append padding bytes, compare a prefix, or change letter casing when the format forbids it.

For Base64url or user-entered codes, representation and normalization rules must be specified from the outset. Issuance, delivery, and verification components must use the same contract.

Even a good primitive is misused if only the first 8 bytes of a 32-byte verifier are checked and treated as full verification.

## 6. Alternatives that easily create a false sense of security

### 6.1. Using ordinary equals

```java
boolean ok = expectedText.equals(submittedText);
```

Do not rely on `String.equals`, `Arrays.equals`, or an ordinary equality operator as a timing guarantee for secret verification data. Specific optimization behavior can vary by runtime and does not substitute for the required security contract.

A convenient comparison returning the right boolean is not enough to qualify as an appropriate primitive for this purpose.

### 6.2. Writing a custom XOR loop and claiming it is proven

A common pattern loops through the entire array and ORs XOR results together. The idea helps illustrate why not to exit on the first differing byte.

However, source code without early return does not prove every property of JIT-compiled machine code, memory access patterns, or the entire processing path. Cryptographic execution on a managed runtime must rely on appropriate components and clearly defined environmental assumptions.

Accordingly, the Java example uses a documented API rather than supplying a homegrown primitive.

### 6.3. Switching to comparing hash strings

Hashing the secret and converting the digest to a hex string does not give string `equals` new guarantees.

Hashing also does not fix other issues: short codes still have a small guessing space; weakly generated tokens remain predictable; exposed verifiers still must be evaluated under actual storage mechanisms.

When using digests or MACs, keep fixed-length binary data for the comparison step.

### 6.4. Adding sleep or random delays

Inserting a wait interval can alter observed signals, yet it does not eliminate the content-dependent root cause. Adding the same delay to every request still preserves the original difference.

Random delays are also no proof against statistical analysis, while increasing resource costs and degrading experience for legitimate users.

Do not use sleep in place of fixing the primitive, reducing differences in the processing flow, and enforcing anti-abuse controls.

## 7. Constant time comparison is only one segment of the endpoint

A recovery request typically flows through:

```text
Request rate limiting
    -> parsing and format validation
    -> record lookup
    -> key version retrieval
    -> candidate verifier computation
    -> verifier comparison
    -> authorization and current-state checks
    -> consistent state mutation
    -> response generation
```

Even when the comparison step is sound, other steps can create large differences.

| Source of difference | Example |
| --- | --- |
| Data lookup | Missing selector returns immediately; existing selector triggers much more work |
| Caching | One branch hits cache, another hits remote storage |
| Key version | Only existing records call a slow key service |
| State | Expired errors and wrong-secret errors take very different code paths |
| Side work | Only one branch logs synchronously or sends notifications |
| Response | Status code, redirect, cookie, or body size differs |

OWASP notes that generic messages can still be accompanied by timing differences from processing logic, such as returning early when an account does not exist. Therefore, inspect the entire verification and response flow, not merely error wording. [OWASP Authentication Cheat Sheet, Authentication and Error Messages](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages)

It is unnecessary to make successful flows and every kind of junk request execute identical work. Identify which secrets must not be inferred and which response classes must avoid creating useful distinctions.

### Lookup by selector instead of letting the database compare secrets

In the `selector.secret` model, the application can fetch the record by selector and verify the secret portion itself.

Do not assume a SQL query using `WHERE verifier = :candidate` provides the desired secret-comparison properties. Index lookups and datastore comparisons do not inherently carry the same contract as the chosen cryptographic primitive.

A selector can also reveal whether a recovery request exists if responses are poorly designed. "Used for lookup" does not mean freely exposing all associated metadata.

## 8. Handling path when no record is found

One option for reducing differences in some architectures is using dummy data of the same shape for the computation step when a selector does not exist.

Illustrative logic model:

```text
record = lookupBySelector(selector)
recordFound = record exists

if recordFound:
    verificationInput = buildInput(record, submittedSecret)
    expectedVerifier = record.verifier
    verificationKey = keyForRecord(record)
else:
    verificationInput = buildBoundedDummyInput(submittedSecret)
    expectedVerifier = fixedLengthDummyVerifier
    verificationKey = configuredDummyVerificationKey

secretMatches = verifyWithSamePrimitive(
    verificationKey,
    verificationInput,
    expectedVerifier
)

if not recordFound:
    rejectWithoutGrantingRights()

if not secretMatches:
    rejectWithoutGrantingRights()

continueWithCurrentStateAndPolicyChecks(record)
```

Crucially, **a dummy outcome must never grant privileges**, even in the event the comparison happens to return `true`.

This is a design technique to evaluate in a specific context, not proof that the entire endpoint runs in uniform time. Lookups, key selection, and caching can still differ.

Do not let clients supply arbitrary key IDs causing the server to try unlimited keys. Do not build an unboundedly expensive dummy path to serve junk requests.

If a dependency is unavailable, maintain the semantics of "unverified" and deny access; do not use dummy data to pretend the system checked authoritative state.

## 9. Coordinating with expiration, single-use, and scope control

A comparator returning `true` is only one condition:

```text
Action may proceed =
    secret proof matches
    and matching tenant, account, profile, purpose
    and required bindings are valid
    and token is unexpired
    and token is unused and unrevoked
    and other recovery proofs satisfy policy
```

Conditions may require specific evaluation ordering depending on architecture and leakage-reduction goals. Not every check can or should be turned into the same comparator.

OWASP recommends password reset tokens be securely generated, sufficiently unpredictable, stored securely, single-use, and appropriately time-limited; recovery request features also need consistent responses and protection against excessive automated requests. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

If a valid token receives two concurrent completion requests, the comparator does not stop both from getting `true`. Grant consumption must be tied to the business mutation via a transaction or equivalent consistency mechanism.

Similarly, a password reset token does not automatically carry permission to remove MFA or register a new passkey. Performing comparison safely does not expand `purpose`.

### Applying properly to other proof types

- For passwords, use the verify function of the appropriate password-storage mechanism; do not swap in a fast hash just to obtain a convenient 32-byte array.
- For OTPs or short recovery codes, strength and attempt limits remain separate concerns.
- For signatures, JWTs, or passkey assertions, use the proper protocol verification component; plain byte comparison does not replace verifying signatures and required constraints.
- For expired or invalidated tokens or grants, a matching verifier never revives the privilege.

## 10. Timing evaluation requires an explicit observation model

When deploying a real system, the evaluation question is not merely "do two requests take the same time", but:

- Which inputs does the observer know and control?
- Are they measuring remotely, on the same network, or near the process?
- How many samples can they collect before being rate-limited?
- Does the difference depend on secret contents, public length, or business state?
- Do error paths and dependencies create a stronger signal than the comparator?

Manual measurement with `System.nanoTime()` in a tight loop is insufficient to prove security. JIT warm-up, dead-code elimination optimizations, how results are consumed, and machine load can all skew measurements.

Even controlled evaluation must separate two goals:

| Goal | What can be concluded |
| --- | --- |
| Evaluating the primitive on the chosen runtime | Whether a difference was observed across the examined input classes |
| Evaluating the endpoint in the deployment environment | Whether a signal emerged across the full request path under those conditions |

"No difference detected" is narrower in scope than "proven free of all timing side channels". Do not invent a universal nanosecond threshold and apply it to every machine and network.

This material describes how to reason during implementation; examples in this article include no benchmark numbers or test-result claims.

## 11. End-to-end example for a recovery endpoint

Suppose an endpoint accepts a selector and a secret. Someone sends four types of requests:

| Request | Desired processing state |
| --- | --- |
| Wrong secret with valid format | Grant no access; comparison step does not exit on the mismatching byte position |
| Non-existent selector | Grant no access; avoid a processing difference easily used to probe information per design |
| Correct secret but revoked token | Take no action |
| Correct secret and all current conditions valid | Execute only the scoped action and consume the grant consistently |

For a request with the wrong secret, the server does not return "wrong character 12" or part of the expected token. For a valid request, the server still checks purpose, profile, and current state before committing.

If a key-retrieval error occurs, the request is denied. The system logs a safe operational reason for remediation, never writing keys, tokens, candidate verifiers, or stored verifier values to debug logs.

References such as a request reference or token record reference aid investigation when an authorized mapping exists. They must never become substitute secrets or profile-read privileges.

## 12. Principles to uphold

| Claim | Accurate understanding |
| --- | --- |
| "Since we use HMAC, comparing with equals is fine" | Computing a MAC and comparing a MAC are two steps that both need proper design |
| "No return inside the loop guarantees constant time" | Source code alone does not prove behavior across every runtime |
| "isEqual makes the whole API constant time" | Comparator properties do not cover lookups and business logic |
| "Every input must take equally long to process" | Public bounds and anti-abuse controls still must be enforced |
| "Token match means recovery succeeds" | Expiration, state, scope, proofs, and commit still apply |
| "Random sleep solves timing" | Noise does not replace removing the root cause of leakage |
| "Measuring no difference means zero risk" | Conclusions depend on the observation model and evaluation scope |

An appropriate comparison step helps avoid revealing secret contents by probing differing byte positions. To protect an account recovery flow, place that step inside a design with clear formatting, protected verification data, controlled error paths, and recovery privileges enforced accurately at execution time.

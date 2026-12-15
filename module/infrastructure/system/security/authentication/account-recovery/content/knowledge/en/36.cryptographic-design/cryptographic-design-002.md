# Hash algorithm selection — Choosing a hash algorithm for recovery secrets

## 1. Starting from the secret to protect

There is no single algorithm choice suited to every value called a "recovery token". A link containing 32 random bytes, a six-digit code, and a user-chosen passphrase have very different characteristics.

**Hash algorithm selection** in account recovery is the decision of which mechanism to use to store and verify a secret, based on:

- How the secret is generated and its practical guessing space.
- The likelihood that an attacker can read stored data.
- The ability to separate and protect keys if a keyed mechanism is used.
- The verification cost the service can tolerate.
- How versioning, expiration, revocation, and single-use are managed.

The goal is usually to store a **verifier**—a value that lets the server validate a secret—rather than storing the raw token in the verification record.

OWASP requires password reset tokens to be generated using a cryptographic randomness source, strong enough against guessing, stored securely, time-limited, and single-use. Choosing a hash algorithm addresses only part of that design. [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

A sound choice must come with explicit assumptions. Saying "use SHA-256" is insufficient without knowing whether the input is a strong random secret or a short easily enumerable code.

## 2. Distinguishing three mechanisms

| Mechanism | Primary input | Recovery-related goal |
| --- | --- | --- |
| Unkeyed cryptographic hash | Secret and rule-encoded data | Produce a one-way verifier for an appropriate secret |
| Keyed MAC, such as HMAC | Secret key together with message | Verification relying on a key that a read-only database attacker lacks |
| Password hash or password KDF | Secret, salt, and cost parameters | Make offline guessing more resource-intensive |

SHA-256 and HMAC-SHA-256 are not two names for the same operation. SHA-256 has no key; HMAC-SHA-256 requires a key to compute and verify.

Argon2id is also not simply "SHA-256 with a longer output". It is designed with memory and computational costs suited to secrets at risk of guessing.

Further distinctions are needed from:

- **Encryption:** can recover plaintext if the key is available; appropriate when data must be retrieved, not a drop-in replacement for a verifier.
- **Encoding:** Base64URL or hex only represents bytes as characters; it adds no secrecy.
- **Digital signatures:** belong to a different verification mechanism; a digest is not a signature.
- **Language hash functions:** `String.hashCode()` is not a mechanism for storing recovery secrets.

If the service must retain a token to retry delivery, the decryptable storage needed for delivery must be designed separately. Do not choose encryption for all verifiers merely because an email worker needs brief access to the token.

## 3. Entropy matters more than hash string length

Suppose a code is chosen uniformly from N values. The corresponding bits of information are:

~~~text
H = log2(N)
~~~

For example:

| Secret generated under stated assumptions | Space | Approximate bits |
| --- | --- | --- |
| Six-digit code, including leading zeros | 1,000,000 | 19.93 |
| Eight-digit code, including leading zeros | 100,000,000 | 26.58 |
| 32 independent random bytes | 2^256 | 256 |

SHA-256 turns all three inputs into a 256-bit digest. That does not turn a six-digit code into a secret with 256 bits of entropy.

If an attacker obtains an unkeyed verifier of a six-digit code, they can compute verifiers for candidates across the space of one million codes. They do not need to "invert SHA-256" in the sense of solving a problem across the entire 256-bit space.

Likewise, Base64URL of a timestamp, account ID, or counter may look long and unreadable yet remain predictable. Hashing predictable data does not by itself make the secret-generation source secure.

For a strong random token, the random part must truly come from a cryptographic randomness source. The length of a UUID, hex string, or hash output does not prove that by itself.

## 4. When fast hashing fits strong random tokens

Assuming a secret portion S consists of 32 cryptographically random bytes, a verifier design might be:

~~~text
stored_verifier = SHA-256(S)
~~~

When the user submits C:

~~~text
candidate_verifier = SHA-256(C)
matches = secure_compare(stored_verifier, candidate_verifier)
~~~

The reason fast hashing can be appropriate here is that the underlying secret has a vast guessing space. The goal is not to make an easily guessable password expensive to try, but to avoid storing an already strong bearer secret directly.

This illustrative design carries these assumptions:

- S is properly generated with a CSPRNG and not shortened into a small space.
- The API accepts only the original secret, not the stored digest as a substitute token.
- An attacker with read-only database access does not simultaneously obtain the token from logs, email, or delivery queues.
- Database write privileges and authorization states are protected separately.
- The verifier is bound to the right account, purpose, and flow in server-side data.

A non-secret selector may be used to locate the record before computing and comparing the verifier. The selector must not be counted toward secret bits if it already appears publicly alongside the token.

There is no need to run a memory-hard password hash by default for every strong random token. That cost must serve a specific purpose; otherwise it can place heavy load on the recovery endpoint without addressing the system's real weakness.

This is not a reason to use SHA-256 directly for user-chosen passwords. The two input classes have different guessing models.

## 5. When to consider HMAC and key protection

Another approach is:

~~~text
stored_verifier =
    HMAC-SHA-256(K, encode(context, S))
~~~

K is a server-side key. Context may include the protocol name, version, tenant, account, purpose, flow, and selector by design.

HMAC is a message authentication mechanism based on a hash and a secret key, described in [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104.html). Choosing HMAC-SHA-256 here is a specific choice for the example, not a reuse of historical algorithms mentioned in the RFC.

One benefit to evaluate: if only the database is read while K remains safe, an attacker cannot compute the same verifier for each candidate without the key or a path to call a MAC-computing service.

This is particularly notable for small-space codes. However:

- HMAC does not give a six-digit code more possible values.
- Callers to the verification endpoint can still guess codes online if rate limits are missing.
- If a MAC-computing service becomes an unrestricted oracle, the protection boundary weakens.
- If both the key and the data are taken, the attacker can once again test offline under the corresponding mechanism.
- An overly broad shared key can widen the blast radius of an incident.

K must be managed outside the token record with usage permissions scoped to its role. Storing K in a column right next to the verifier does not isolate it against reading the whole table.

Do not replace HMAC with string concatenation formulas like `SHA-256(key || message)`. A keyed construct must be used via a properly designed and implemented mechanism rather than building a custom MAC out of a hash.

## 6. When a costly password hash is required

If a user-chosen secret has password-like characteristics, a mechanism built for that situation is needed: a unique salt, cost parameters, and a suitable verification library.

OWASP prefers modern password hashing functions such as Argon2id for password storage and explains why fast hashes are unsuitable for guessable data. [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)

Argon2 is a memory-hard function described in [RFC 9106 — Argon2](https://www.rfc-editor.org/rfc/rfc9106.html). When choosing Argon2id, the variant, version, salt, and resource parameters must all be managed; merely writing "Argon2" in a note is insufficient to specify a verifier.

Some practical distinctions:

| Secret type | How to reason when choosing a verifier |
| --- | --- |
| Strong random URL token | Can consider fast hash or HMAC depending on the threat model |
| Random code long enough for manual entry | Evaluate real entropy; do not classify merely because the user types it |
| Short numeric code | Small space; requires appropriate storage strategy, attempt limits, and expiration |
| User-set recovery passphrase | Subject to password-like guessing; consider password hashing |
| Easily searchable personal answers | Cannot fix the problem merely by choosing a longer hash output |

A slow function can raise the cost of guessing a short code, but it does not eliminate that finite space. Do not crank up costs to the point where the endpoint easily exhausts CPU or memory and treat that as the entire defense.

When using a password KDF, parameters must derive from security requirements, deployment resources, and relevant guidance at deployment time. In design documentation, record the chosen parameter set and the rationale behind it.

Do not write a custom multi-round hash loop to replace a password KDF designed for that purpose.

## 7. Salts, keys, and token secrets do not share the same function

### Salt

A salt is typically public random data stored alongside a verifier. It prevents records from sharing the same output and reduces the benefit of precomputation or sharing work across multiple records.

A salt is not a key. Someone who obtains the database usually obtains the salt as well. They can still test the entire space of a short code for each individual record.

For strong random tokens, each secret is already independent and unpredictable. A salt can be added according to the chosen format, but one should not assume that lacking a separate salt turns the SHA-256 example on a 256-bit token into weak password storage.

### Key or pepper

A key must remain secret and be managed outside the verifier data in a model intended to resist standalone database exposure. It adds a different trust boundary from a salt.

Losing the key can render verifiers using that key unverifiable. Key compromise can affect every associated record. Therefore, choosing HMAC must be paired with key lifecycle management.

### Raw token

The raw token is the proof submitted by the user. It must never be replaced with a salt, key ID, or verifier.

~~~text
public salt ≠ secret key
key_id ≠ key
verifier ≠ raw token
256-bit output ≠ input with 256-bit entropy
~~~

These distinctions prevent choosing an algorithm with the right name for the wrong function.

## 8. Collision resistance is not the whole token-guessing problem

Two concepts must be distinguished:

- **Preimage:** given a known hash value, finding an input that matches it.
- **Collision:** finding two different inputs that produce the same hash.

When a verifier for an already issued random token exists, the attacker's goal typically relates to finding a matching secret or an accepted input for that record. That is different from freely choosing any two messages with the same hash.

Therefore, do not explain every decision with a statement like "collisions allow reading back any token." Nor should one use this distinction to keep choosing legacy algorithms outside the approved security list.

An algorithm choice must satisfy the design's security goals and have trustworthy implementations. Popularity or continued runtime support for an algorithm name does not make it suitable for a new recovery design.

In particular, do not truncate a digest or MAC to a few characters to save a database column without re-evaluating false-acceptance probability and attempt counts. Verifier length is a security parameter, not merely a display format.

## 9. Byte, context, and representation rules must be consistent

Even a right algorithm can be used wrongly if the two sides process data differently.

For example, if S is 32 random bytes and is sent as unpadded Base64URL:

~~~text
Issuance:
    generate S as 32 bytes
    send Base64URL(S)
    store SHA-256(S)

Verification:
    validate string format
    decode into exact 32 bytes C
    compute SHA-256(C)
    compare against stored verifier
~~~

Neither side should hash the Base64URL string while the other hashes the decoded bytes. If a design chooses to hash the text representation, that rule must be defined and kept consistent; never switch back and forth between two contracts.

Do not change case, strip prefixes, or drop characters from a machine-generated secret. For manually entered codes that allow grouping separators, normalization rules must be part of the protocol from the start.

When HMAC includes context, avoid ambiguous string concatenation:

~~~text
encode("ab", "c") must be distinct from encode("a", "bc")
~~~

A deterministic format or length-prefixed fields can be used. Protocol names and versions help separate usage purposes. The expected context must be built from trusted server-side data, not merely copied from client-supplied claims.

If a MAC binds a field, changing that field must follow the corresponding update protocol. It does not protect fields omitted from the MAC and does not by itself prevent replay of an old valid record.

## 10. Java example for two verifier branches

The following example only illustrates computing verifiers for a 32-byte random secret. It does not generate a complete endpoint, does not handle short codes, and does not yet implement attempt limits, state checks, or token consumption.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class RecoveryVerifier {
    private static final int SECRET_BYTES = 32;
    private static final int SHA256_BYTES = 32;

    private RecoveryVerifier() {
    }

    public static byte[] hashRandomSecret(byte[] secret)
            throws GeneralSecurityException {
        requireRandomSecretLength(secret);
        return MessageDigest.getInstance("SHA-256").digest(secret);
    }

    public static boolean matchesRandomSecret(
            byte[] candidateSecret,
            byte[] storedVerifier
    ) throws GeneralSecurityException {
        if (storedVerifier == null
                || storedVerifier.length != SHA256_BYTES) {
            throw new IllegalArgumentException("Invalid verifier record");
        }
        if (candidateSecret == null
                || candidateSecret.length != SECRET_BYTES) {
            return false;
        }

        byte[] candidateVerifier = hashRandomSecret(candidateSecret);
        return MessageDigest.isEqual(storedVerifier, candidateVerifier);
    }

    public static byte[] macEncodedContextAndSecret(
            SecretKey key,
            byte[] encodedContextAndSecret
    ) throws GeneralSecurityException {
        if (key == null || encodedContextAndSecret == null) {
            throw new IllegalArgumentException("Missing MAC input");
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        return mac.doFinal(encodedContextAndSecret);
    }

    private static void requireRandomSecretLength(byte[] secret) {
        if (secret == null || secret.length != SECRET_BYTES) {
            throw new IllegalArgumentException("Invalid secret length");
        }
    }
}
~~~

`MessageDigest` provides digest computation, while `MessageDigest.isEqual` is for comparing digests. In this example, both verifiers have fixed length. [Java SE 21 — MessageDigest](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html)

`Mac` is the API for MACs; the standard algorithm name used here is `HmacSHA256`. [Java SE 21 — Mac](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Mac.html)

The limitations of the example must stay clear:

- `hashRandomSecret` does not prove the input was randomly generated; that is the responsibility of the issuance path.
- `storedVerifier` must come from a trusted record, not an expected value provided by the client.
- The MAC function assumes the caller constructed `encodedContextAndSecret` under an unambiguous contract; it does not verify that structure itself.
- Keys must not be hardcoded in source code or stored alongside the verifier in a way that breaks isolation assumptions.
- Algorithm or key initialization failures must cause verification to fail, not trigger a bypass path.

Do not pass a password or a six-digit code into `hashRandomSecret` and assume reaching 32 bytes after preprocessing satisfies the entropy assumption. Padding or pre-hashing does not turn a guessable secret into a strong random token.

## 11. Storing algorithm versions and managing changes

The record needs enough data to determine how to verify:

~~~yaml
verifier_scheme: HMAC_SHA256_CONTEXT_V1
key_version: recovery-key-7
verifier: "<32-byte-MAC-stored-in-specified-format>"
context_version: 1
token_generation: 4
state: ACTIVE
~~~

With a password KDF, the format also needs the salt and appropriate cost parameters. Some libraries encode these parameters inside the verifier string; use a verify function matching that format.

The server selects the scheme based on controlled data and policy. Do not let the client arbitrarily send `alg=...` and trigger any algorithm the runtime supports.

Key rules:

- An unrecognized scheme means unverified.
- If no matching key is found, do not fall back to an unkeyed hash.
- A MAC failure must not fall through to trying multiple legacy formulas until one matches.
- Support only versions still permitted by policy.
- Do not let an input key ID trigger loading a key from an arbitrary destination.

If only `SHA-256(S)` exists, you cannot compute `HMAC(K, S)` by re-hashing the old digest and calling it an equivalent migration. The new formula takes a different input.

For short-lived tokens, one transition approach is to issue under the new scheme and let old records expire or be revoked per migration policy. If reissuing, handle old token validity and reissuance conditions explicitly.

When a user has just submitted a valid S, that may offer a format-conversion opportunity in some designs. However, a single-use token can be consumed immediately; there is not necessarily any need to store an upgraded verifier for a token whose privilege has ended.

## 12. Cost, operability, and service failures

The algorithm must sit behind an endpoint callable by unauthenticated users.

With fast hashes or HMAC, per-computation cost is low, yet rate limiting must not be omitted. Millions of requests can still load the database, key service, or notification system.

With memory-hard password KDFs, concurrent computations must also be managed. Parameters reasonable for a single verification can still exhaust resources if the endpoint allows unlimited concurrency.

Control layers must be designed ahead of costly steps:

- Input size and format limits.
- Request limits by source, target, and appropriate flow.
- Server-side limits on accepted attempts.
- Concurrency limits on computational tasks or key-store calls.
- Keeping public responses free of secret or account details.

Do not rely solely on short expiration to protect a weak verifier. Once data is taken, an adversary can compute offline without asking the server. Expiration limits the window to use the token if the server enforces it properly; it does not slow down offline guessing by itself.

When the key store is unavailable, the service must handle the error along the designed path. Do not drop HMAC, do not use a public default key, and do not grant access to avoid downtime.

Similarly, do not log raw tokens, verifiers, or keys in traces to "debug the algorithm". Useful operational data typically includes non-secret token IDs, scheme, key version, categorized outcomes, and correlation IDs.

## 13. A matching hash result is not enough to authorize recovery

Whether using SHA-256, HMAC, or a password KDF, a match only proves the secret condition under the chosen mechanism.

Proceeding still requires:

~~~text
secret matches
and matching tenant, account, flow, and purpose
and token is still current
and not expired
and not revoked or consumed
and additional constraints are satisfied
and atomic consumption operation succeeds
~~~

Hashing does not make a token expire automatically. HMAC does not make a token single-use automatically. A password KDF does not prevent two concurrent nodes from granting access from the same unused state.

In MFA or passkey recovery flows, an email-verified token still carries only the level of proof that channel is allowed to provide. Choosing a stronger algorithm does not authorize skipping remaining authentication factors or upgrading a restricted session into a full login session.

State and scope conditions must be re-checked at the authorization commit point, coordinated with replacement and revocation. Do not treat a matched hash result from a stale snapshot as permanent permission to proceed.

## 14. Decisions that must be justifiable

| Scenario | Well-founded decision |
| --- | --- |
| URL token with 32 cryptographically random bytes | May consider SHA-256 as verifier under the stated assumptions |
| Wanting extra protection when only the database is read | Consider HMAC with an isolated key and clear key lifecycle |
| Six-digit code hashed with SHA-256 | Do not treat a 256-bit output as proof against offline enumeration |
| User-chosen secret | Consider password hashing such as Argon2id with salt and proper parameters |
| Wanting to reuse password verifiers for all tokens | Reclassify inputs and cost objectives first |
| Adding a salt to a short code | Helps per record, but adds no entropy to the code |
| Only having an old digest and wanting to switch to HMAC of the secret | Cannot compute an equivalent new formula without the secret |
| Key version no longer available | Unverifiable; do not fall back to a weaker mechanism |
| Two verifiers match but token is already used | Do not grant access again |
| Signed or encrypted token | Use the protocol's proper verification mechanism; a plain digest is no substitute |
| Both key and database compromised | Re-evaluate assumptions, revoke and rotate keys according to incident scope |
| Scheme right in name, but logs retain raw tokens | Secrets can still be used via another leakage path |

Good algorithm selection starts with the type of secret and the adversary's capabilities, and only then arrives at the hash function name. For account recovery, maintain that link end-to-end: input entropy, stored verifier, key if any, verification cost, and the state permitting token use.

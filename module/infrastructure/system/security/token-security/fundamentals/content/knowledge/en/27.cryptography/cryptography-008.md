# Constant-time comparison

An API receives a message authentication code (MAC) alongside a request. The server recomputes the expected MAC from the request data and a secret key, then checks whether the client-supplied code matches. A developer writes a loop comparing two byte arrays and **returns immediately upon encountering the first differing byte**. The logical result is completely right: invalid MACs are rejected, valid MACs are accepted. However, execution time may inadvertently reveal **how many leading bytes of the MAC matched**.

This is a form of **timing side channel**: secondary information about a secret reflected through execution timing. If an attacker can submit many chosen inputs and distinguish timing differences accurately enough, a seemingly harmless comparison can become an **oracle** for gradually recovering protected data.

**Constant-time comparison** is a technique for designing a check so that, for inputs of a known public length, the execution path **does not depend on the position of the first mismatching byte or the secret values being compared**. In Java applications, prefer a maintained, vetted cryptographic primitive or library, such as **`MessageDigest.isEqual`** for appropriate byte-array digests/MACs, instead of writing an early-exit loop by hand.

> **Important distinction:** "constant-time" does not mean every HTTP request takes the exact same number of nanoseconds. Scheduling, GC, JIT, I/O, CPU caches, input length, and application code paths still cause variance. The goal is **not to let secret content drive comparison control flow in a way that leaks partial matches**.

This lesson belongs to the **Cryptography** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The material connects directly to protecting JWTs, opaque tokens, access tokens, refresh tokens, client authentication, OAuth 2.0/OIDC, claims, scopes, audiences, issuance, verification, storage, revocation, and preventing token theft or replay.

After this lesson, you will accurately distinguish normal comparison from timing-leak-mitigated comparison, choose appropriate Java APIs, handle length mismatches, place this technique correctly within token verification flows, and build tests covering both **correctness** and **side-channel risk**.

## 1. Why can execution time become security-sensitive information?

Take a four-byte secret to make it easy to see:

~~~text
expected = [0xA7, 0x10, 0x5C, 0xE2]

request A = [0x00, 0x00, 0x00, 0x00]  -> fails at byte 0
request B = [0xA7, 0x00, 0x00, 0x00]  -> fails at byte 1
request C = [0xA7, 0x10, 0x00, 0x00]  -> fails at byte 2
request D = [0xA7, 0x10, 0x5C, 0x00]  -> fails at byte 3
~~~

If a comparator iterates sequentially and stops on mismatch, the number of inspected bytes corresponds roughly to **1, 2, 3, 4**. In a real environment, a single call may be too fast and noisy to observe directly; however, sending many requests, taking repeated measurements, or exploiting a check positioned close to the attacker can improve distinguishability.

~~~mermaid
flowchart LR
    A["Attacker sends guessed value"] --> B["Server compares secret"]
    B --> C{"Which byte fails?"}
    C --> D["Returns error with varying timing"]
    D --> E["Repeated measurement / statistics"]
    E --> F["Infer secret prefix"]
    F --> A
~~~

This diagram illustrates the **risk of an early-exit comparison** when an observable oracle exists. It does not prove every system is remotely exploitable; exploitability depends on measurement precision, noise, rate limits, data format, and how the server processes requests.

### Distinguishing public input attributes from secrets

If a server rejects a syntactically invalid token or a multi-megabyte string during parsing, processing time may differ from well-formed tokens. That is not automatically a timing vulnerability: **the length/syntax of attacker-supplied input is public**. What is dangerous is **timing varying with undisclosed secret content**, such as how many leading bytes of the expected MAC matched.

**Constant-time comparison does not eliminate all side channels** across an application, but it is a practical defense layer at the point where secrets/MACs/digests are compared.

## 2. Threat model: what does the attacker know and control?

Not every comparison requires the same defense. Before choosing an API, determine:

| Question | Example | Design impact |
|---|---|---|
| What value is secret? | Expected MAC, token verifier, reset token, secret key | Keep that content from influencing comparison control flow |
| Does the adversary choose the input? | Guessed MAC in a request | May compare multiple values to detect timing correlations |
| Where can the adversary measure? | Same machine, same network, over HTTP | Noise levels and measurement fidelity differ |
| Is the secret size fixed? | HMAC-SHA-256 is 32 bytes | Can normalize and compare at fixed length |
| How many attempts are allowed? | Unthrottled vs. 1 attempt/sec | Rate limiting reduces sample collection opportunity |
| Do other signals leak information? | Distinct HTTP statuses, account enumeration, logs containing tokens | CT compare alone is insufficient |
| Does the secret have high entropy? | 256-bit random token vs. 6-digit PIN | CT compare does not turn a short PIN into an unguessable secret |

For instance, a **request-signing MAC** is a classic case where a timing oracle must be avoided. For a **CSPRNG-generated opaque bearer token** with high entropy, random guessing remains infeasible; even so, token verification points should still avoid early-exit secret comparisons, as defensive coding mitigates risk if formats or entropy change later.

**Do not infer "non-constant-time comparison = token is definitely stealable."** It is a weakness to evaluate under a threat model. Conversely, do not claim "requests traverse the Internet so nobody can measure them": trial counts and signal quality vary by environment.

## 3. Where does early-exit comparison go wrong?

An easy-to-write Java snippet:

~~~java
static boolean insecureEquals(byte[] expected, byte[] supplied) {
    if (expected.length != supplied.length) {
        return false;
    }
    for (int i = 0; i < expected.length; i++) {
        if (expected[i] != supplied[i]) {
            return false; // Stops immediately at the first differing byte
        }
    }
    return true;
}
~~~

**The boolean result is right**, yet loop duration depends on the first differing byte index. Similar pitfalls:

~~~java
// None of these should be assumed constant-time with respect to secret content.
boolean a = java.util.Arrays.equals(expectedMac, suppliedMac);
boolean b = expectedMacHex.equals(suppliedMacHex);
boolean c = expectedTokenString.contentEquals(suppliedTokenString);
~~~

**`Arrays.equals` and `String.equals` are value-equality APIs**, carrying no cryptographic guarantee regarding timing. Never treat an ad-hoc benchmark that "looks equally fast" as proof that they are constant-time.

### Beyond explicit loops

Other flawed patterns:

~~~text
if (supplied.startsWith(expectedSecretPrefix)) ...
if (supplied.substring(0, 8).equals(expected.substring(0, 8))) ...
if (firstHalfMatches) then compareSecondHalf ...
lookup(secretFromDatabase) then return error depending on matching prefix
~~~

These patterns can leak **portions of secret content** or create branched execution per stage. In security-critical systems, never split a MAC/tag into pieces for piecewise verification with custom logic.

## 4. What does constant-time comparison actually guarantee?

In an idealized model, for a **shared public length**, step count does not depend on the secret bytes.

~~~text
Inputs A and B have fixed length N.

Naive comparison:
  time ~ index of first differing byte

Constant-time style:
  time does not depend on index of first differing byte
  and does not return early per secret byte
~~~

This property does not mean **wall-clock time is strictly identical**: CPU caches, JIT compilation, interpreter execution, GC, and OS scheduling still introduce variance. Library primitives may offer guarantees over **digest contents** within the scope of their API/implementation, not a guarantee that the *entire endpoint* leaks zero signals.

### Things not to confuse

1. **Constant-time comparison**: reduces secret content leakage at the comparison point.
2. **Constant-time cryptography**: signing/verification or secret-key handling may need deeper side-channel resistance (branching, table lookups, memory access, microarchitecture).
3. **Uniform API errors**: prevents leaking information through error codes, messages, and response shapes.
4. **Rate limiting**: caps observable attempts.
5. **Cryptographic strength**: HMAC, AEAD, digital signatures, and token entropy govern the core security properties; a CT comparator never substitutes for strong algorithms.

For example, an endpoint returning the same **HTTP 401** for every wrong MAC can still leak timing via an early-exit comparator. Conversely, using a solid comparator while returning **`first 6 bytes match`** in the error body still leaks the secret outright in content.

## 5. Java: prefer MessageDigest.isEqual for appropriate byte arrays

In Java, **`java.security.MessageDigest.isEqual(byte[] digesta, byte[] digestb)`** is provided to compare two digests. Modern JDK documentation states the implementation targets execution time **independent of the contents** of the compared arrays; execution time may still depend on **the length of the first argument (`digesta`)**. Therefore, pass the **normalized, fixed-length expected digest as the first argument**.

~~~java
import java.security.MessageDigest;

public final class DigestChecks {
    private DigestChecks() {}

    public static boolean equalsMac(byte[] expectedMac, byte[] suppliedMac) {
        // expectedMac should have the fixed length of the algorithm,
        // e.g., 32 bytes for HMAC-SHA-256.
        if (expectedMac == null || expectedMac.length != 32
                || suppliedMac == null || suppliedMac.length != 32) {
            return false;
        }
        return MessageDigest.isEqual(expectedMac, suppliedMac);
    }
}
~~~

### Proper usage example with HMAC-SHA-256

~~~java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

public final class HmacRequestVerifier {
    private HmacRequestVerifier() {}

    public static boolean verify(
            byte[] key,
            byte[] canonicalRequestBytes,
            byte[] suppliedTag
    ) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        byte[] expectedTag = mac.doFinal(canonicalRequestBytes);

        // For HmacSHA256, expectedTag is 32 bytes.
        // Do not use Arrays.equals or String.equals on a secret tag.
        return suppliedTag != null && suppliedTag.length == 32
                && MessageDigest.isEqual(expectedTag, suppliedTag);
    }
}
~~~

**Crucial precondition:** `canonicalRequestBytes` must be constructed in the **exact same unambiguous way** by both sides (method, path, query, body hash, timestamp/nonce if any). If canonicalization is flawed, a timing-safe comparator cannot rescue a broken request-authentication protocol.

Never build `SecretKeySpec` from hard-coded literals in production code. HMAC keys need sufficient entropy, a key management store, rotation, and proper usage scoping. Avoid logging **keys**, raw PII-bearing requests, `expectedTag`, or `suppliedTag`.

### Method limitations

- `MessageDigest.isEqual` does not verify **key origin**, **request expiration**, **nonce replay**, scope, or audience.
- If a caller sends a `suppliedTag` of the wrong length, the application may **reject it for invalid length**; the tag length of an algorithm is typically a **public protocol parameter**.
- When a spec requires a fixed-length tag, **never truncate the tag** yourself to match input length; only allow truncation when the **protocol explicitly defines** the tag length and remaining security margin.
- Use a **maintained implementation/JDK**; concrete timing properties depend on the JDK and runtime's stated contract, not a formal proof that the entire program is constant-time.

## 6. Mismatched lengths: does rejecting immediately violate constant-time?

For a MAC/AEAD tag whose size is fixed by protocol, **length is public information**. Sending a 7-byte input where a 32-byte HMAC-SHA-256 tag is expected can be rejected at the **validation** layer; doing so reveals no secret bytes of the expected tag.

However, distinguish carefully:

| Length | Nature | Handling |
|---|---|---|
| Protocol MAC length (32 bytes for HMAC-SHA-256) | Public | Validate explicitly; never accept short tags |
| Server-designed token format length | May be public if fixed format | Bound input to prevent DoS and parser bugs |
| User password length | **Sensitive in many contexts** | Avoid creating endpoints that leak password length |
| Private key, plaintext, or inner crypto-op data length | May be sensitive per protocol | Rely on side-channel-hardened libraries/protocols |
| Expected digest length in JDK | Should stay constant per algorithm | Place fixed-length expected digest as first argument |

### Do not hand-roll length-hiding secret comparisons

A homemade "constant-time" loop:

~~~java
// NOT recommended as a cryptographic primitive:
int diff = a.length ^ b.length;
for (int i = 0; i < Math.min(a.length, b.length); i++) {
    diff |= a[i] ^ b[i];
}
return diff == 0;
~~~

This snippet avoids early exit on byte mismatch, yet **runtime depends on `min(length)`**, which may depend on secret inputs, and neither the JIT compiler nor hardware provides general constant-time guarantees for hand-written Java code. Prefer maintained, vetted primitives.

**Never zero-pad arrays of different lengths to force them equal** and accept the outcome. If a tag must be 32 bytes, enforce **exactly 32 bytes** before verification; ad-hoc padding can allow multiple encodings to validate for a single credential.

## 7. Comparing bytes, hex, Base64URL: canonicalize before or after?

HMACs/JWTs/tokens are commonly transported as **hex** or **Base64URL**. Two text strings may differ in encoding representation while decoding to identical bytes—or vice versa depending on rules.

~~~text
Wire format:
  "RANDOM_BASE64URL_STRING"
          |
          v
strict decode according to protocol
          |
          v
byte[] suppliedTag
          |
          v
MessageDigest.isEqual(expectedFixedLengthTag, suppliedTag)
~~~

### Rules

1. **Validate input format and max length** to prevent DoS and parser ambiguity.
2. Decode under **a single protocol-defined encoding** (for example, unpadded Base64URL if chosen by the format).
3. Do not silently trim whitespace, change casing, URL-decode multiple rounds, or accept alternate encodings outside the contract.
4. Compare the **decoded bytes** for MAC/digest verification; do not call `String.equals` on text encodings and treat it as cryptographically safe.
5. When **canonical encoding** is required, enforce the canonical representation and reject non-canonical alternatives.
6. Never leak differing responses per matching MAC byte; format errors may be categorized separately, though uniform public failures are worth considering at sensitive boundaries.

**Hex case sensitivity and Base64URL padding** need explicit policy. A protocol accepting equivalent variants may be valid if designed intentionally; however, when tokens serve as cache keys, audit references, or signature inputs, non-canonical forms can cause state divergence and unexpected replay.

## 8. MACs, digital signatures, and AEAD tags require distinct verification methods

Never substitute an `equals` function for every cryptographic algorithm.

| Target | Verification primitive to use | Role of constant-time comparison |
|---|---|---|
| **HMAC-SHA-256/HMAC-SHA-512** | Recompute MAC with right key, compare tag bytes | Appropriate when comparing expected vs. received tag |
| **JWT `HS256` HMAC signature** | JOSE/JWT library with configured key and alg | Library handles algorithm, canonical signing input, and comparison |
| **RSA/ECDSA/EdDSA JWT signature** | Appropriate **`Signature.verify`** / JOSE verifier | Never compare signature bytes against a self-computed digest |
| **AES-GCM/ChaCha20-Poly1305 tag** | AEAD decrypt+verify via crypto library | Never extract and manually compare tag instead of `Cipher.doFinal` |
| **Opaque token handle** | AS lookup/verify, token binding/expiry | If comparing a secret verifier/digest, avoid early exit |
| **Password** | Argon2id/scrypt/bcrypt/PBKDF2 per policy + library verifier | CT compare at one step never replaces slow password hashing |
| **One-time code (OTP)** | TOTP/HOTP/step-up protocol with attempt limits | Good comparator, though rate limits, TTL, and single-use matter more |

Specifically, when verifying **JWT RS256**, never do:

~~~text
hash(payload) == jwt.signature
~~~

RSA/ECDSA/EdDSA are digital signature verification algorithms with their own encodings, keys, hashes, and constraints. A JWT verifier must check **accepted algorithm, key from trusted issuer, signature, `iss`, `aud`, `exp`, token type, and scope**. Never reduce verification to comparing a signature field with `MessageDigest.isEqual`.

**Constant-time comparison sits at the end of a specific byte-secret check, not as a rewrite of full cryptographic verification.**

## 9. JWT and OAuth: when is it relevant and when is it not?

For a JWT access token, a Resource Server typically performs:

~~~mermaid
flowchart TD
    A["Bearer JWT"] --> B["Parse structure, bound size"]
    B --> C["Select issuer and key from trust config"]
    C --> D["JOSE library verifies signature"]
    D --> E{"Signature and algorithm valid?"}
    E -->|No| X["Reject"]
    E -->|Yes| F["Check iss, aud, exp, nbf, and token profile"]
    F --> G{"Scope and resource policy allow?"}
    G -->|No| X
    G -->|Yes| H["Allow resource access"]
~~~

**`iss`, `aud`, scopes, HTTP methods, and resource IDs** are protocol/authorization metadata, not secrets requiring per-character constant-time comparison. Comparing them with proper normalization and configuration matters far more than forcing every `String.equals` to be constant-time.

**Useful places for constant-time comparison** around JWTs include:

- Inside the JOSE library when checking an **HMAC signature**.
- When comparing a **secret, fixed-length nonce/state** in a custom protocol.
- When comparing a digest derived from a token/credential after proper parsing.

**Never write a manual JWT verifier solely to plug in a constant-time comparator.** Use a trusted JOSE library; enforce an **alg allowlist**, issuer-to-key binding, `kid` purely as a lookup hint, never fetching keys from untrusted URLs, and separating ID tokens from access tokens.

## 10. Opaque access tokens and refresh tokens: do not compare secrets with String.equals

An opaque token is a **bearer credential**: anyone holding it can attempt to use it within its permissions and lifetime. When an AS issues high-entropy random tokens and stores a **hash/HMAC fingerprint**, it verifies the credential using the derived value.

~~~text
Client holds:
  raw opaque token T

Authorization Server stores:
  token_ref / grant_ref / client_id
  protected token digest/fingerprint
  expires_at / revoked_at / token_type

When client sends T:
  validate format/length -> derive digest -> locate record
  -> verify client/grant/purpose/exp/revocation
  -> use constant-time compare only if matching a secret digest
~~~

### Hash indexes and constant-time comparison are separate concerns

A database query:

~~~sql
SELECT token_id, client_id, token_type, expires_at, revoked_at
FROM oauth_tokens
WHERE token_digest = :computed_digest;
~~~

**SQL queries, B-tree/hash indexes, and I/O are not constant-time by default.** Query time may depend on whether a token is found. However, with a **sufficiently high-entropy random token**, an attacker cannot guess prefixes byte by byte through a cryptographically strong digest lookup; the query does not reveal "how many bytes matched".

When a system pairs a **public selector + secret verifier** or compares an **expected digest against a supplied digest** inside a fetched record, use **constant-time byte comparison** at that step.

Never promise that "calling `MessageDigest.isEqual` makes the entire database-backed token check constant-time". Overall safety still depends on token entropy, index behavior, lookup semantics, error responses, rate limiting, and token state.

### Distinguishing access tokens from refresh tokens

- **Access tokens** are used at Resource Servers designated by audience/scope.
- **Refresh tokens** are used at the Authorization Server token endpoint to obtain new tokens under grant/client binding.
- **OIDC ID tokens** are used at the RP to verify authentication results, never as an access token substitute.

A sound comparison does not allow a **refresh token** to be accepted as a Bearer token at an API. Check **token type/purpose**, `iss`, `aud`, scope, client/subject, time claims, or introspection state as appropriate.

## 11. Java: verifying a token verifier separated from a public selector

A design for random tokens may split them as:

~~~text
Token issued to client:
    tk1.<public-selector>.<secret-verifier>

Server stores:
    selector (index to locate record)
    expected_verifier_mac = HMAC(serverPepper, secret-verifier)
    client_id, token_type, grant_ref, expires_at, revoked_at
~~~

The **selector is not a secret**: it merely locates the record. The **secret verifier** must be generated by a **CSPRNG with high entropy** and only shown to the client at issuance. This two-part format is a **hypothetical internal design**, not a mandatory OAuth 2.0 format. Standard systems often use single-string opaque tokens looked up directly by digest.

### Java-style pseudocode: one dedicated place for byte comparison

~~~java
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

// PSEUDOCODE: TokenRecord, TokenRepository,
// ParsedOpaqueToken, and PolicyEngine are application components.
public final class OpaqueVerifierService {
    private final TokenRepository repository;
    private final byte[] serverPepper;

    public OpaqueVerifierService(
            TokenRepository repository, byte[] serverPepper
    ) {
        this.repository = repository;
        this.serverPepper = serverPepper.clone();
    }

    public TokenDecision verify(
            ParsedOpaqueToken presented,
            TrustedRequestContext context
    ) throws Exception {
        // Parser already checked public version, size, and encoding.
        TokenRecord record = repository.findByPublicSelector(
                presented.selector()
        );

        byte[] computed = hmacSha256(
                serverPepper, presented.verifierBytes()
        );

        // Dummy digest is fixed-length so comparison is not skipped
        // just because the selector was missing.
        // Does not claim this makes DB lookup constant-time.
        byte[] expected = record == null
                ? repository.fixedDummyDigest32()
                : record.expectedVerifierDigest32();

        boolean matched = MessageDigest.isEqual(expected, computed);

        if (record == null || !matched) {
            return TokenDecision.reject();
        }

        // Everything below is OUTSIDE constant-time comparison guarantees.
        if (!record.isActive()
                || record.isExpired(context.clock())
                || !record.isForClientAndPurpose(context)
                || !record.hasExpectedIssuerAndAudience(context)
                || !context.policy().mayUse(record)) {
            return TokenDecision.reject();
        }
        return TokenDecision.allow(record);
    }

    private static byte[] hmacSha256(byte[] key, byte[] value)
            throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(value);
    }
}
~~~

**This example is not copy-paste production code.** It assumes the repository returns a controlled record and **expectedVerifierDigest32** is always **32 bytes**, never storing the raw verifier. In practice:

- **Generate the verifier with sufficient CSPRNG entropy** at issuance; never use user-chosen passwords for such token handles.
- **Validate version/format/length** before HMAC computation to prevent memory/CPU DoS.
- **Never take `serverPepper` from the client** or mix another tenant's secret into the check.
- **Never treat `record == null` dummy digest fallback as proof all timing paths are equalized**: DB queries, cache misses, client lookups, logging, and policy branches remain observable.
- **Keep checked attributes in the trusted store**: token type, expiry, client binding, issuer, audience, grant, and revocation. The selector only locates the record; it grants no authority.
- **Never reuse the same HMAC key across unrelated purposes**; enforce purpose/namespace separation or derive separate keys cleanly.
- When policy requires immediate revocation, database/current-state or introspection/cache must have suitable freshness; an HMAC match does not prove the token is still active.

### Why not use an object record's `equals`?

A Java `record` generates an `equals` method that checks fields sequentially without secret-independent timing guarantees. Never call `storedToken.equals(presentedToken)` on secret-containing objects and claim cryptographic verification. Instead, build a **dedicated verification API** that never leaks raw tokens in `toString()`, logs, or exceptions.

## 12. HMAC fingerprints and protecting token stores

Many OAuth deployments store an **HMAC-SHA-256 of the token** as the lookup key instead of the raw bearer token. This limits exposure if the database/token index is read without authorization, provided that:

1. The actual token has **high, independent entropy**.
2. The HMAC key/pepper lives in a **secret manager/KMS or restricted boundary**, not readable by every DB replica user.
3. **Purpose separation** is enforced for token fingerprints (access, refresh, recovery, or cache keys) by design.
4. Raw tokens, secret keys, and full Authorization headers are never logged.
5. **Key rotation** and validating still-active tokens across key transitions are planned.

### Example fingerprinting function

~~~java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

public final class TokenFingerprint {
    private TokenFingerprint() {}

    public static String hmacHex(byte[] key, String opaqueToken)
            throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        byte[] digest = mac.doFinal(
                opaqueToken.getBytes(StandardCharsets.UTF_8)
        );
        return HexFormat.of().formatHex(digest);
    }
}
~~~

This creates a **fingerprint**, **not a comparator**. Another layer can use it as a lookup key for token records. For low-entropy passwords, plain HMAC **never replaces slow password hashing** and does not make credential storage safe.

### Cache keys differ from verifiers

~~~text
introspection cache key:
    trusted issuer + resource server + caller identity
    + HMAC(cacheKeySecret, rawAccessToken)

database verifier:
    token lookup / protected digest, client/grant binding,
    expiry + revocation checks
~~~

The two purposes should use **separate key material**. An RS's cache entries must also be scoped by **issuer, audience, and introspection caller context** so state from one RS is never reused by another. An HMACed cache key **does not ensure `active=true` stays fresh** after revocation.

**Never turn an unkeyed, brute-forceable SHA-256 fingerprint into a public identifier for short OTP codes.** Low-entropy spaces are trivially searchable if an attacker gets the digest and knows the algorithm; use dedicated OTP protections with rate limits, TTL, one-time semantics, and safe storage.

## 13. Client authentication: secrets, `private_key_jwt`, and mTLS

In OAuth 2.0, a **confidential client** can authenticate using:

- **client_secret_basic/client_secret_post** per AS profile and policy.
- **private_key_jwt**: the client signs a JWT assertion with its private key; the AS verifies the signature using the public key registered for that specific client.
- **mTLS**: client authentication via certificates/mutual TLS per the contract.

### Do not compare client secrets with plain String equality

A custom check:

~~~java
// Do not assume this offers constant-time protection over the secret.
if (configuredClientSecret.equals(suppliedClientSecret)) {
    authenticateClient();
}
~~~

A better approach is relying on the **Authorization Server framework's client authentication components**, which handle stored/hashed secrets, policies, throttling, and auditing cleanly. If a byte-array digest/MAC comparison is genuinely needed, use an appropriate primitive instead of early-exit `String.equals`.

### Do not misapply byte comparators to `private_key_jwt`

An AS does not authenticate `private_key_jwt` by comparing the JWT string with a stored secret:

~~~text
Wrong:
  suppliedJwt.equals(registeredPublicKey)

Conceptually right:
  parse JWT assertion
  -> validate allowed alg, JOSE header, iss=sub=client_id
  -> validate aud matches token endpoint/AS per policy
  -> validate exp, iat, jti/replay protections
  -> verify digital signature with client's public key
  -> check client registration and grant policy
~~~

**Digital signatures use dedicated verification primitives.** Use a **JOSE library/JCA `Signature.verify`** with profile-compliant alg/key binding; never replace signature verification with byte comparison.

### mTLS is not comparing certificate strings

mTLS depends on the TLS stack, certificates, trust anchors, proof of key possession, and client binding. Comparing **subject DN** strings or certificate bytes via `MessageDigest.isEqual` does not replace path validation and possession checks. A constant-time comparator is just one tool inside a cryptographic system, not a complete client authentication mechanism.

## 14. OAuth state, nonce, and PKCE: compare safely while binding the flow

In **Authorization Code + PKCE** and OIDC:

| Value | Primary role | What must be checked |
|---|---|---|
| **state** | Client correlates authorization response with its initiated request, mitigating mix-up/CSRF per flow | Preserved verbatim, tied to right browser/transaction, TTL, and issuer binding |
| **nonce (OIDC)** | Binds the ID token to the authentication request where applicable | Verified ID token, nonce matches request, replay prevention |
| **code_verifier** | Secret proving the client owns the verifier during code exchange | AS checks match against stored **code_challenge**, code/client/redirect binding |
| **code_challenge** | Derived from verifier under supported PKCE method | Must enforce **S256** per policy; reject downgrades |
| **authorization code** | Short-lived credential exchanged for tokens | Matches client, redirect URI, TTL, single-use, PKCE |

PKCE S256 example:

\[
\text{code\_challenge} =
\operatorname{BASE64URL\_NO\_PAD}\left(\operatorname{SHA256}(
\operatorname{ASCII}(\text{code\_verifier}))\right)
\]

The AS must recompute the challenge from the presented `code_verifier`, compare it against the **challenge bound to that specific authorization code**, and verify all remaining conditions. When comparing digest/challenge bytes directly, avoid early-exit comparators; better yet, use a trusted OAuth PKCE library with strict RFC format validation.

### Constant-time does not replace state binding

Suppose `state` is compared with `MessageDigest.isEqual` and matches byte for byte, yet the client accepts it in a transaction belonging to a **different issuer**, or shares one `state` across all browsers. The system still suffers from **login CSRF, mix-up, or replay**.

**Byte equality is necessary in some steps, never proof that the entire OAuth flow is valid.** You must check that the transaction is unused, belongs to the current session/browser, matches the issuer, redirect URI, and PKCE constraints per profile.

### What if `state` has an invalid format?

Rejecting malformed public lengths and formats right in the parser is fine. Never keep `state` unbounded or pack raw sensitive data into it; ideally use an **opaque random value** with server-side transaction binding. Never turn format errors in `state` into an oracle revealing secret session structure.

## 15. Passwords, PINs, and OTPs: constant-time cannot cure low entropy

A login flow may check passwords, PINs, or TOTP codes. These credentials differ fundamentally from 256-bit random HMAC tags:

| Credential | Core risk | Primary defense |
|---|---|---|
| **User password** | Potentially low entropy, brute-force / credential stuffing | Salted, memory/cost-hardened password hashing (Argon2id/bcrypt/scrypt/PBKDF2 per policy), rate limits, MFA |
| **Short PIN** | Small search space | Attempt limits, lockouts/challenges/risk signals, short TTL where appropriate |
| **TOTP/HOTP code** | Short numeric code with time/counter window | Rate limits, anti-replay, time-window validation, secure secret storage |
| **Random recovery token** | High-entropy bearer credential | Short TTL, single-use, HMAC/digest storage, and timing-safe comparison |
| **MAC/tag** | Secret-dependent expected bytes | HMAC/AEAD cryptographic verification, CT compare where appropriate |

### Never compare plaintext passwords with `equals`

~~~java
// Wrong: never store plaintext passwords.
if (storedPassword.equals(inputPassword)) {
    login();
}
~~~

Sound architecture in principle:

~~~text
User enters password
    -> password hashing verifier from trusted library
    -> verify salted/cost-configured hash per profile
    -> combine with account status, rate limits, MFA, and session policy
~~~

**Do not simply SHA-256 hash a password and compare in constant time**: fast hashes remain vulnerable to offline brute force if the database leaks. Use **costed, salted password hashing** with maintained parameters. When a username does not exist and the server skips hashing entirely, the timing gap can contribute to **account enumeration**; policy may run a dummy verification with equivalent cost to narrow the gap alongside generic errors and throttling. Even then, this **does not guarantee** identical DB/network timings across all paths.

### OTPs require single-use enforcement

Suppose a user submits a valid TOTP and a constant-time comparator returns true. If the server lets the same code be reused 20 times inside the 30-second window without replay controls, an attacker can replay it. Thus **time window, attempt budget, one-time/replay tracking, and atomicity** matter alongside checking the code.

Never use constant-time comparison as an excuse to skip **rate limiting** on 6-digit codes—an attacker can still brute-force a tiny space over permitted attempts.

## 16. Whole-endpoint timing can still leak information

An architectural flaw:

~~~text
1. Parse token.
2. Database lookup.
3. If token not found: return 401 in 1 ms.
4. If found: compute HMAC, check expiry, call policy service.
5. Return 401 in 20 ms if secret fails.
~~~

Even if the HMAC check in step 4 is constant-time, an attacker can observe **two distinct timing clusters**. That can expose **whether a selector/token ID exists**, or distinguish active accounts from locked accounts.

### Leak classes to evaluate

- **Token/account existence** via query miss vs. hit.
- **Credential prefix match** via early-exit comparator.
- **Token state** (unknown/expired/revoked) via overly specific HTTP codes or messages.
- **Tenant/client membership** via policy service I/O.
- **Cache state** (fast valid-token cache hit vs. slow invalid-token miss).
- **Signing key status** via differing crypto code paths.
- **Server errors/timeouts** via abnormal dependency behavior or fallbacks.

Not every discrepancy can be eliminated or constitutes an exploitable vulnerability. What matters is **assessing which secrets could leak, how measurable the signal is, and the impact**, then deploying matching defenses.

### Do not turn every invalid request into a fixed `sleep`

A common yet weak workaround:

~~~text
if invalid:
    sleep(100 milliseconds)
    return 401
~~~

Fixed sleeps **do not erase earlier branching variance**; attackers can still extract differences statistically, while the system pays higher latency and DoS amplification costs. **Random sleep** likewise never replaces a proper cryptographic comparator or response policy. Fix the underlying leak, use safe libraries, enforce rate limits, and cap retry budgets.

## 17. Timing attacks on MAC comparison: why can a single byte matter?

Consider a server comparing 32-byte MACs manually:

~~~text
expected HMAC tag:
  [b0, b1, b2, ... b31]  (unknown to attacker)

Attacker guesses:
  [g0, g1, g2, ... g31]

Naive comparator:
  stops on the first gi != bi
~~~

If execution time correlates noticeably with **how many leading bytes match**, conceptually an attacker can:

1. Fix the prefix bytes already inferred.
2. Sweep candidate values for the next byte.
3. Repeat measurements across many samples to distinguish the longest-running candidate.
4. Continue across the tag if the oracle and attempt budget permit.

This is a **weakness analysis model**, not a promise that remote exploitation always succeeds; a difference of a few instructions is often buried in noise, certain comparisons are already guarded/optimized, and rate limits cut off sampling.

**Defensive priority:** use a cryptographic verifier without an early-exit branch on the first mismatching byte and do not let attackers probe without limits. You do not need to write a live production exploit to conclude that `return false` inside a secret-byte loop is bad design.

## 18. What constant-time comparison does not protect against

| Risk | Solved by a good comparator? | Layers still required |
|---|---|---|
| Token leaked via **logs/analytics** | **No** | Redact at source; never store raw credentials |
| Stolen token **replayed** | **No** | TTL, scope/audience, sender constraints, revocation |
| JWT uses **wrong `alg`/key** | **No** | JOSE verifier, issuer/key binding, alg allowlist |
| Opaque token **expired/revoked** | **No** | AS/RS state validation, introspection, cache freshness |
| Access token sent to **wrong audience** | **No** | Audience and resource policy enforcement |
| Refresh token presented as **access token** | **No** | Token purpose validation and endpoint isolation |
| Low OTP entropy | **No** | Rate limits, TTL, single-use, MFA policy |
| Weak password / offline brute force | **No** | Slow salted password KDF, MFA, password policy |
| Open redirect after OAuth logout | **No** | Exact registered redirect URI and state binding |
| CSRF/OIDC state mix-up | **No** | Session/transaction/issuer binding |
| DB lookup leaking token existence | **Not automatically** | Query/error policy and threat modeling |
| Spectre / cache-timing / microarchitectural attacks | **Not guaranteed by default** | Side-channel-hardened crypto implementations and platform controls |

**Never mistake a comparison primitive's property for full protocol security.** OAuth/OIDC security still depends on token issuance, validation, storage, transport, consent, revocation, and API authorization.

## 19. Java: verifying a fixed-format Base64URL HMAC tag

Here is a concise **Java 17+** example checking **HMAC-SHA-256** over a canonicalized message. It separates **wire-format validation** (public length/syntax) from **tag content comparison**.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class FixedLengthHmacVerifier {
    private static final String ALGORITHM = "HmacSHA256";
    private static final int TAG_BYTES = 32;
    private static final int TAG_BASE64URL_CHARS = 43;

    private FixedLengthHmacVerifier() {}

    public static boolean verify(
            byte[] hmacKey,
            byte[] canonicalMessage,
            String suppliedTagBase64Url
    ) throws GeneralSecurityException {
        if (hmacKey == null || hmacKey.length == 0
                || canonicalMessage == null
                || suppliedTagBase64Url == null
                || suppliedTagBase64Url.length() != TAG_BASE64URL_CHARS) {
            return false;
        }

        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(suppliedTagBase64Url);
        } catch (IllegalArgumentException invalidEncoding) {
            return false;
        }

        if (supplied.length != TAG_BYTES) {
            return false;
        }

        // Enforce a single canonical unpadded Base64URL representation.
        // This compares the public client-supplied encoding,
        // NOT the expected secret MAC.
        String canonicalTag =
                Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied);
        if (!canonicalTag.equals(suppliedTagBase64Url)) {
            return false;
        }

        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(hmacKey, ALGORITHM));
        byte[] expected = mac.doFinal(canonicalMessage);
        if (expected.length != TAG_BYTES) {
            throw new GeneralSecurityException("Unexpected HMAC output");
        }

        // expected is the fixed-length digest from the algorithm.
        return MessageDigest.isEqual(expected, supplied);
    }
}
~~~

### Limitations to understand before using

1. **`canonicalMessage`** must come from a **well-defined protocol specification**. If an attacker can alter JSON whitespace, HTTP headers, or paths so both sides parse differently, constant-time comparison will not help.
2. **`hmacKey`** must come from trusted key management bound to the exact client/issuer/purpose. Never trust a key sent in the request.
3. The format above is **full 32-byte HMAC-SHA-256**, unpadded Base64URL encoded to 43 chars. Never truncate tags without an explicit profile specifying truncation.
4. Rejecting invalid length/format leaks no expected tag; those are **public protocol rules**. Still, bound total request size before allocating or parsing.
5. `Mac` instances are stateful and not thread-safe; instantiate or obtain per verification call.
6. Never return **expected HMAC**, and never log **`hmacKey`, `suppliedTag`**, or sensitive raw inputs in exceptions.
7. This verifies only the MAC, **not token authorization**. Check timestamp, nonce, replay protection, client binding, scope/audience, and resource policy whenever required by the protocol.

**A valid yet replayed MAC can still be accepted** if the request lacks a timestamp/nonce or the server fails to reject reuse. Constant-time protects comparison, not anti-replay state.

## 20. Java/JUnit: test functional correctness, do not use a stopwatch to prove constant-time

A basic unit test suite should verify:

- Matching MACs are accepted.
- MACs corrupted in the first, middle, or last byte are rejected.
- Wrong length, malformed Base64URL, or non-canonical tags are rejected.
- Same message under a different key is rejected.
- Modified request content is rejected.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

final class FixedLengthHmacVerifierTest {
    private static final byte[] KEY = new byte[32];
    private static final byte[] MESSAGE =
            "POST:/orders:body-sha256".getBytes(StandardCharsets.UTF_8);

    private static String tag(byte[] message) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(KEY, "HmacSHA256"));
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(mac.doFinal(message));
    }

    @Test
    void acceptsCorrectTagAndRejectsChangedMessage() throws Exception {
        String correct = tag(MESSAGE);
        assertTrue(FixedLengthHmacVerifier.verify(KEY, MESSAGE, correct));
        assertFalse(FixedLengthHmacVerifier.verify(
                KEY, "modified".getBytes(StandardCharsets.UTF_8), correct));
    }

    @Test
    void rejectsMismatchesAtDifferentPositions() throws Exception {
        byte[] bytes = Base64.getUrlDecoder().decode(tag(MESSAGE));
        for (int i : new int[]{0, 15, 31}) {
            byte[] tampered = Arrays.copyOf(bytes, bytes.length);
            tampered[i] ^= 1;
            String candidate = Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(tampered);
            assertFalse(FixedLengthHmacVerifier.verify(
                    KEY, MESSAGE, candidate));
        }
    }

    @Test
    void rejectsWrongLengthAndMalformedEncoding() throws Exception {
        assertFalse(FixedLengthHmacVerifier.verify(KEY, MESSAGE, "abc"));
        assertFalse(FixedLengthHmacVerifier.verify(KEY, MESSAGE, null));
        assertFalse(FixedLengthHmacVerifier.verify(
                KEY, MESSAGE, "!".repeat(43)));
    }
}
~~~

These tests **check logical outputs only**. They **cannot prove constant-time behavior** and do not verify AS/Resource Server integration. Real test suites should also confirm no test-only keys or all-zero byte keys appear in production, and verify parse error handling matches the contract.

### Why not assert timing via `System.nanoTime()` in JUnit?

~~~java
// Do not use as a security proof:
long start = System.nanoTime();
boolean ok = MessageDigest.isEqual(expected, supplied);
assertTrue(System.nanoTime() - start < 1000);
~~~

CI measurements suffer from **JIT, GC, OS scheduling, CPU frequency scaling, and runner noise**. A nanosecond threshold either flakes randomly or masks genuine risks. Performance/timing measurements need **dedicated experimental setups**; unit tests prove functional behavior, not secret-independence of machine instructions.

## 21. Side-channel analysis: measuring performance differs from proving safety

Benchmarking tools like **JMH** help measure JVM throughput, yet a quick microbenchmark **does not prove** constant-time execution. Serious side-channel assessment demands threat modeling and proper statistical methodology.

### What should be compared?

| Test group | Input setup | Goal |
|---|---|---|
| **Equal** | Identical MAC bytes | Check success path |
| **First-byte mismatch** | Same length, differs at byte 0 | Detect early exit at start |
| **Middle-byte mismatch** | Same length, differs in middle | Compare against initial mismatch |
| **Last-byte mismatch** | Same length, differs at end | Detect timing growth with prefix length |
| **Different length** | Wrong public input length | Inspect parsing/format behavior |
| **Different key/config** | Client with different key version | Check key-selection path, not just comparator |
| **Unknown token/account** | Missing lookup record | Analyze endpoint enumeration risks |
| **Valid but expired/revoked** | Valid MAC, blocked status | Separate crypto verification from lifecycle checks |

### Measurement cautions

1. Run **sufficient warmup** to separate interpreter execution from JIT-compiled code.
2. Keep **public input size** constant when evaluating dependence on secret content.
3. Avoid cache bias where one test group hits warm memory and another misses.
4. Measure in a controlled environment; **remote timing** differs from local timing in noise profile.
5. Apply statistical leakage tests designed for side-channel analysis when risk warrants it, rather than comparing raw averages of a few requests.
6. Audit **source code and dependency versions** to see which primitives provide cryptographic contracts; for high assurance, use documented and vetted libraries/providers.
7. Treat results as **supporting evidence**, never concluding "no difference observed in 100 runs" means absolute security.

**The primary defense remains eliminating early-exit comparators and adopting vetted cryptographic libraries**, backed by protocol bounds, rate limits, safe logging, and policy controls.

## 22. Constant-time comparison with multiple key versions

An Authorization Server might rotate HMAC keys or keep several versions active. This pattern introduces risk:

~~~text
for key in allActiveKeys:
    if HMAC(key, message) == suppliedTag:
        return true
return false
~~~

Returning on the first matching key can reveal the **key version** or attempt index. That might not always be secret under every protocol, yet should be avoided when key version or status is sensitive. Worse, **trying every key** can accidentally accept an older key that should be restricted or retired.

### Drawing clean boundaries

- Use a **public key ID / `kid`** where permitted by profile to select a key **from a trusted registry**; never load key material from attacker-supplied URLs.
- Select only keys whose **purpose/issuer/algorithm/client binding** matches and are still authorized for verification.
- During rotation, **explicitly bound the overlap window** and which token classes may still verify under old keys.
- Use the right primitive per algorithm; never mix HS256 and RS256 or trust a header's **alg** to pick the verifier arbitrarily.
- Consider **balanced path work** across key candidates in stricter threat models, without claiming an arbitrary Java loop is globally constant-time.

**Constant-time comparison is no substitute for key rotation, HSM/KMS, or key-compromise response.** If an issuer signing key is compromised, trust for that key/token lineage must be addressed; a sound comparator cannot stop an attacker holding the real key from generating valid MACs or signatures.

## 23. From code review to threat model: questions to ask

When auditing a secret comparison point:

1. **What is being verified?** MAC bytes, password hash, JWT signature, opaque token verifier, OTP, or a public claim?
2. **Which inputs does the attacker control?** Value, length, encoding, algorithm, key ID, issuer URL, HTTP method?
3. **Where does the expected value originate?** Trusted key store, client registration, AS introspection, DB record, or unverified header?
4. **Is there a secret-dependent early return/break?** `String.equals`, `Arrays.equals`, `startsWith`, or a custom loop?
5. **Does the library/primitive support timing-safe comparison?** Java `MessageDigest.isEqual`, JOSE/JCA verifier, or password/AEAD library?
6. **Is the key bound to the right client/issuer/purpose?** A valid tag under the wrong context grants no rights.
7. **Are size and encoding governed by a strict contract?** Reject truncated tags, ambiguous formats, and double decoding.
8. **Do success and failure paths leak metadata?** Status codes, error bodies, cache hits, user existence?
9. **Are rate limiting and replay protection enforced?** Especially for OTPs, nonces, and refresh tokens.
10. **Are expiry, revocation, and scope/audience checked?** A valid byte match still accepts a revoked token if state checks are skipped.
11. **Where do raw secrets go?** Logs, exceptions, traces, cache keys, analytics, crash dumps?
12. **Do tests verify both correctness and integration?** Never assert only booleans while forgetting token lifecycles and API authorization.

For example, a PR changing:

~~~diff
- if (expectedMac.equals(suppliedMac)) {
+ if (MessageDigest.isEqual(expectedBytes, suppliedBytes)) {
~~~

may be a **real improvement** if comparing MAC bytes, yet reviewers must still check that **`expectedBytes` uses the right key**, **`suppliedBytes` is strictly decoded/sized**, **the MAC binds request/nonce**, and **no fallback path accepts invalid requests**. Security is not done merely by swapping a method name.

## 24. Incident response when an early-exit comparator is found

Suppose a security audit finds a webhook endpoint using:

~~~java
String supplied = request.getHeader("X-Webhook-Signature");
if (!expectedHexSignature.equals(supplied)) {
    return unauthorized();
}
~~~

You cannot immediately conclude "the HMAC key was stolen." Still, treat it seriously:

1. **Scope it:** which endpoint, MAC algorithm, key storage, and how many clients or tenants are affected.
2. **Assess exploitability:** can an attacker choose tags, how many attempts are allowed, is measurement local or remote, do logs/statuses leak more details?
3. **Migrate to a proper verifier/library**, checking raw/canonical requests and fixed-length tags; roll out the fixed version.
4. **Throttle attempts** and monitor for abuse during rollout without needlessly breaking legitimate traffic.
5. **Audit safely:** look for anomalous MAC failure rates, high attempt counts, unexpected API side effects, or unauthorized token issuance—without pulling raw tags/keys into dashboards.
6. **Evaluate credential exposure:** if evidence points to key theft or successful MAC forgery, execute **key rotation/revocation** matched to scope and impact.
7. **Verify replay defenses:** even a valid MAC must be blocked from replay if the protocol specifies nonces/timestamps.
8. **Add regression tests:** first/middle/last byte mismatches, malformed inputs, wrong key/client, replay, expiry, and shared cache/issuer isolation.

**Do not panic-rotate all issuer signing keys solely over a standard comparator** absent evidence or policy requirements; equally, never delay fixing the comparator just because remote Internet exploitation has not been demonstrated.

### Do not use logs to "reconstruct MACs"

Never log full expected or supplied tags to investigate: those logs themselves become credential leaks. Rely on request IDs, standardized error reason codes, trusted client references, counters, and timing histograms.

## 25. Three end-to-end scenarios in OAuth and API systems

### Scenario A — BFF signing a webhook with HMAC

A **BFF** calls the Billing API via webhook. Billing API requires HMAC-SHA-256 over a **canonical request**, including timestamp and nonce.

~~~text
Trusted configuration:
  key_for_client = KMS secret for billing-webhook-client
  algorithm      = HMAC-SHA-256
  tag_length     = 32 bytes

Request:
  method         = POST
  target         = /billing/events
  timestamp      = protocol timestamp
  nonce          = random unique value
  signature      = Base64URL(HMAC(canonicalMessage))

Verification:
  1. Identify client from trusted registration.
  2. Check TLS, format, body size, timestamp window.
  3. Build canonicalMessage per exact protocol.
  4. Compute expected HMAC with that client's key.
  5. MessageDigest.isEqual(expectedBytes, suppliedBytes).
  6. If MAC passes, check and consume nonce atomically.
  7. Enforce business policy before side effects.
~~~

**Using `String.equals` for the MAC** can expose a timing signal tied to the first differing byte. **Fixing only the comparator while omitting timestamp/nonce** still lets an intercepted valid request be replayed. **Using tenant-A's key to verify tenant-B** means constant-time execution still authenticates the wrong trust domain.

### Scenario B — Revoked opaque refresh token

The Authorization Server issues high-entropy **RT-42** and stores its protected fingerprint/verifier. The user disconnects, so the AS marks RT-42 **REVOKED**.

~~~text
Token endpoint receives refresh(RT-42):
  parse/lookup/verify token secret
  -> token record found
  -> check status: REVOKED
  -> reject refresh (no new AT)

Revocation endpoint receives revoke(RT-42) again:
  client authentication/ownership
  -> valid request against already invalid token
  -> idempotent no-op per RFC 7009
~~~

**A constant-time verifier protects secret prefixes during matching**, whereas **revocation state** decides whether the token remains usable. If RT-42 had previously been **rotated**, sending it to the **token endpoint** may indicate refresh-token reuse requiring family action; sending it to the **revocation endpoint** is idempotent—do not conflate those two semantics.

### Scenario C — JWT access token with valid signature but wrong audience

A JWT access token is validly signed by the AS with claims:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "client_id": "reports-client",
  "scope": "orders:read",
  "exp": 1795400900
}
~~~

**This is an illustrative payload, not a signed JWT.** Payments API receives this token. Even if the JOSE library verifies the signature with side-channel-resistant math and a sound MAC comparator, **Payments API must reject it** because **its audience is not `payments-api`**.

Similarly, Orders API must still reject reading an order outside the user/tenant's authority. **A valid signature and proper comparison never equal valid authorization.**

## 26. Constant-time comparison test matrix

The matrix below intentionally separates **functional unit tests**, **side-channel reviews**, and **system integration tests**. No single boolean assertion proves an entire program is constant-time.

| ID | Category | Case | Expected outcome |
|---|---|---|---|
| **S01** | Unit | Two identical 32-byte HMAC-SHA-256 digests | `MessageDigest.isEqual` returns true |
| **S02** | Unit | First byte of tag differs | Returns false |
| **S03** | Unit | Middle byte of tag differs | Returns false |
| **S04** | Unit | Last byte of tag differs | Returns false |
| **S05** | Unit | Valid HMAC for payload and key | Request verifies if remaining policies pass |
| **S06** | Integration | Valid opaque token with matching type/issuer/audience/scope | AS/RS may accept per grant/policy |
| **S07** | Integration | Client authenticates via `private_key_jwt` per profile | AS verifies signature with client's registered public key |
| **F01** | Unit | First byte wrong, code uses `Arrays.equals` | Code review flags lack of CT guarantee; replace with proper primitive |
| **F02** | Unit | Last byte wrong, loop returns false early | Code review flags timing-dependent prefix |
| **F03** | Unit | Digests have different lengths | Reject; never accept truncated tag |
| **F04** | Unit | Malformed Base64URL tag | Reject without throwing stack traces/secrets |
| **F05** | Unit | Non-canonical Base64URL tag | Reject per strict encoding policy |
| **F06** | Unit | Valid HMAC bytes under another client's key | Reject |
| **F07** | Unit | Right key, modified request body | Reject |
| **F08** | Unit | Right key, modified HTTP path/method | Reject if included in canonical request |
| **F09** | Security | Valid MAC replayed with already-used nonce | Reject per anti-replay policy |
| **F10** | Security | Valid MAC with out-of-window timestamp | Reject |
| **F11** | Security | Attacker sends multi-MB oversized tag | Parser enforces bounds; no OOM/CPU DoS |
| **F12** | Security | Attacker floods invalid tags | Rate limiting/throttling and infrastructure protections trigger |
| **F13** | Security | Server error varies with matched prefix bytes | No matched-byte leak in error response |
| **F14** | Review | Missing user account skips password KDF | Assess account-enumeration timing; do not treat CT digest as sufficient |
| **F15** | Review | Password hashed once with fast SHA-256 | Flagged as inadequate password hardening |
| **F16** | Security | Valid OTP submitted repeatedly | One-time/replay protection blocks reuse per policy |
| **F17** | Security | Wrong OTPs guessed continuously | Rate limits/lockout enforce caps rather than relying only on CT |
| **F18** | OAuth | OIDC nonce matches bytes of another auth transaction | Rejected by transaction binding |
| **F19** | OAuth | Matching state with wrong transaction issuer | Rejected for mix-up |
| **F20** | OAuth | Wrong PKCE verifier sent for authorization code | Token endpoint rejects |
| **F21** | OAuth | Authorization code reused after successful exchange | Token endpoint rejects replay |
| **F22** | OAuth | Refresh token used as Bearer at Resource Server | RS rejects wrong token purpose |
| **F23** | OAuth | ID token used as access token | RS rejects wrong token purpose/audience |
| **F24** | OAuth | Valid JWT signature with wrong API `aud` | RS rejects |
| **F25** | OAuth | Valid JWT signature past `exp` | RS rejects |
| **F26** | OAuth | Opaque token verifier matches, token revoked | AS/RS rejects per state |
| **F27** | OAuth | Access token right scope, wrong tenant/resource | RS rejects via object-level authorization |
| **F28** | Crypto | JWT header `alg` requests non-allowlisted algorithm | JOSE verifier rejects without downgrade |
| **F29** | Crypto | JWT `kid` points to untrusted key source | Does not fetch/accept untrusted key |
| **F30** | Crypto | Revoked HMAC key version still tried | Disallowed key rejected |
| **F31** | Token store | DB lookup by public selector shows timing variance | Analyze enumeration threat; CT byte comparison not assumed sufficient |
| **F32** | Token store | Raw token written to Redis key/log/metric label | Test flags credential leak |
| **F33** | Cache | Access token revoked while positive introspection cache stays stale | Access shutoff latency respects policy |
| **F34** | Cache | Same token string tested under two issuer/RS contexts | Cache never mixes trusted contexts |
| **F35** | Review | Dev writes `diff |= a[i] ^ b[i]` loop | Does not claim JVM/hardware CT guarantee |
| **F36** | Review | Unit test measures `nanoTime` and asserts threshold | Not accepted as proof of CT |
| **F37** | Review | Code compares raw JWT signature against custom digest instead of JCA | Replace with proper cryptographic signature verifier |
| **F38** | Review | AES-GCM tag extracted and compared with equals | Use AEAD implementation rather than manual tag compare |
| **F39** | Review | Secret compared via dynamic substring/prefix search | Remove secret-dependent early-exit path |
| **F40** | Operations | Logs/exceptions print `expectedTag` or HMAC key | Keep secret credentials inside trust boundary |

### Integration test A — Valid MAC with already-used nonce

~~~text
Given:
  Client C1 and AS/API share an HMAC key per policy.
  Client builds request R with timestamp T, nonce N, and MAC M.
  The first request verifies cleanly and consumes nonce N atomically.
When:
  Client/attacker replays the identical R, T, N, M.
Then:
  MAC comparison may still return true.
  Server rejects the second request because the nonce was already used.
  No second business side effect occurs.
~~~

**Test objective:** demonstrate that **constant-time MAC verification is distinct from replay prevention**, rather than testing timing oracles by running the same request twice and subtracting nanoseconds.

### Integration test B — Matching token verifier on a revoked token

~~~text
Given:
  AS validly issues opaque access token AT1.
  AS stores verifier digest and ACTIVE status.
When:
  AT1 is revoked at the AS.
  Client resends AT1 to RS / introspection path.
Then:
  Digest/secret comparison may match.
  AS returns inactive per policy for AT1.
  RS rejects token per introspection/current-state policy.
  Raw AT1 is absent from debug and audit logs.
~~~

**Test objective:** test **token lifecycle** separately from cryptographic equality. If the RS caches `active=true`, test revocation freshness SLO and cache invalidation too rather than misattributing the issue to the comparator.

### Integration test C — MAC comparison independent of first mismatching byte

~~~text
Given:
  Server verifies a fixed 32-byte HMAC-SHA-256 tag.
  Tester prepares tags corrupted at byte 0, 15, and 31.
When:
  Submitting those tags in a controlled environment.
Then:
  All three are rejected consistently in logic and public error.
  Source/code review confirms a primitive with a suitable contract.
  If assurance level warrants it, run dedicated side-channel testing
  in a measurement harness with proper statistical design.
  Never rely solely on JUnit nanoTime or a handful of HTTP samples.
~~~

**Important:** Never expect "all three requests must have identical wall-clock timings." Absolute network uniformity is unrealistic; verification focuses on primitives, secret-independent design, and specialized measurement commensurate with risk.

## 27. Constant-time comparison implementation checklist

1. **Right target:** Have you distinguished MAC, secret verifier, password/OTP, JWT signature, and public claim?
2. **Threat model:** Do you know what the attacker controls, where they measure, attempt budget, and secret entropy?
3. **No early exit on secrets:** Avoid `String.equals`, `Arrays.equals`, `startsWith`, and manual early-return loops for MACs/digests.
4. **Standard libraries:** For fixed-length digests/MACs, use `MessageDigest.isEqual` appropriately; use specialized verifiers for signatures/AEAD/passwords.
5. **Argument order:** With Java `MessageDigest.isEqual`, put the fixed-length expected digest first.
6. **Format:** Are max size, strict encoding, expected byte length, and canonicalization enforced?
7. **Reject truncated tags:** Unless the protocol explicitly defines an approved truncation profile.
8. **Key material:** Does the secret/HMAC key come from a key manager bound to issuer/client/purpose, never hard-coded or logged?
9. **Request binding:** Does the MAC cover method/path/body/timestamp/nonce when required by the protocol?
10. **Replay:** Are OTPs, nonces, PKCE codes, and refresh-token reuse checked independently of MAC equality?
11. **JWT:** Are you using a JOSE library, alg allowlist, right key, `iss`, `aud`, `exp`/`nbf`, and token profile?
12. **OAuth:** Are access/refresh/ID tokens separated, with RS audience, scope, and grant/client binding enforced?
13. **Status:** Are expired/revoked tokens rejected even when their digest/verifier matches?
14. **Storage:** Are raw tokens excluded from logs, cache keys, analytics, error responses, and ORM `toString`?
15. **High-entropy secrets:** Are random bearer tokens generated via CSPRNG rather than built from usernames/timestamps/counters?
16. **Passwords:** Use slow password hashing, salt, MFA, and account-enumeration defenses—never just HMAC/CT compare.
17. **OTPs:** Enforce rate limits, time windows, and single-use semantics—never rely only on CT compare.
18. **Error policy:** Do public failures withhold matched-byte counts and unnecessary sensitive metadata?
19. **Dependency paths:** Have DB lookup, cache, and token-existence timings been assessed separately rather than assumed constant-time?
20. **Concurrency:** Are single-use state and revocation atomic across multiple AS/RS instances?
21. **Tests:** Do tests cover valid/invalid, first/middle/last mismatch, wrong key/client, malformed/length, replay, and revoked cases?
22. **Measurement:** Avoid stopwatch unit tests as proofs; use controlled side-channel methodology when warranted.
23. **Dependency versions:** Are JDK, JOSE, and crypto providers maintained and patched for vulnerabilities?
24. **Operations:** Are rate limits, log redaction, incident response, and key rotation procedures in place?

## 28. Self-assessment questions

**1. What signal is constant-time comparison designed to remove?** Control-flow differences driven by **secret content**, especially the index of the first differing byte when comparing MACs/digests.

**2. Should `String.equals` and `Arrays.equals` be treated as constant-time cryptographic comparators?** No. They are value-equality APIs without guarantees against secret-dependent timing leaks.

**3. What Java API is suitable for comparing byte-array digests/MACs?** **`MessageDigest.isEqual`** within the JDK's contract; place the **fixed-length expected digest as the first argument** and enforce all protocol checks around it.

**4. If a MAC is 32 bytes, is rejecting a 7-byte input before comparison inherently wrong?** Not by default, because algorithm tag size is a **public parameter**. Just ensure length checks do not reveal secret content or accept short tags.

**5. Can `MessageDigest.isEqual` verify a JWT RS256 signature?** No. Use a **JCA/JOSE digital signature verifier**, the right key, an algorithm allowlist, and claim/profile validation.

**6. If the HMAC tag matches yet the request is a replay, should the server accept it?** No, when the protocol requires single-use/nonce/timestamp checks. MAC equality never replaces anti-replay protection.

**7. What if a bearer access token matches its verifier but has been revoked?** It must be rejected per AS/RS state policy. Verifying the secret does not prove the token remains active.

**8. Why canonicalize a request before computing an HMAC?** So both sides sign/verify the **exact same meaningful bytes**, preventing parser ambiguity and partial coverage gaps.

**9. Can HMAC-SHA-256 replace dedicated password hashing?** No. Passwords require a slow/adaptive salted KDF; HMAC comparison does not protect weak passwords from offline brute force.

**10. Why does a 6-digit OTP still need rate limiting even with constant-time comparison?** Because the OTP space is tiny. An attacker can simply try many guesses if the server leaves attempts unbounded.

**11. Can you claim an entire endpoint is constant-time solely because it calls `MessageDigest.isEqual`?** No. DB lookups, parsing, caching, policy checks, HTTP errors, and infrastructure also produce signals.

**12. Does a `nanoTime` unit test prove constant-time behavior?** No. JIT, GC, and noise render short timing assertions meaningless as security proofs.

**13. Should JWT `kid` be used to download a public key from an arbitrary URL?** No. Select keys exclusively from the **issuer/trusted key registry** and validate allowed algorithms/profiles.

**14. Does verifying a signature or MAC automatically authorize an API call?** No. The Resource Server must still check **issuer, audience, lifetime, token type, scope, and resource-specific authorization**.

**15. What should you do upon spotting an early-exit loop in MAC verification code?** Switch to an appropriate primitive, review format/key/purpose binding, assess oracle risk and rate limits, check tests, logging, and impact; rotate keys only as warranted by evidence or policy.

## 29. References and conclusion

When implementing real systems, consult the documentation for your APIs and standards:

- **Java SE `java.security.MessageDigest.isEqual`**: byte-array digest comparison and the JDK's stated timing contract.
- **Java Cryptography Architecture (JCA/JCE)**: **`Mac`**, **`Signature.verify`**, and **`Cipher`** for distinct primitives.
- **RFC 2104 / HMAC**: MAC verification principles and HMAC construction.
- **RFC 7515 / JSON Web Signature (JWS)** and **RFC 7518 / JSON Web Algorithms (JWA)**: signatures/MACs in JOSE.
- **RFC 8725 / JSON Web Token Best Current Practices**: algorithm validation, preventing algorithm confusion, and cross-context checks.
- **RFC 7636 / PKCE**: `code_verifier`, `code_challenge`, and S256 verification.
- **RFC 6749 / OAuth 2.0**, **RFC 7009 / Token Revocation**, **RFC 7662 / Introspection**: token issuance, revocation, and Resource Server roles.
- **OWASP Authentication Cheat Sheet / Password Storage Cheat Sheet**: related protections for account enumeration, rate limiting, and password hashing.

**No single "constant-time comparison" makes a cryptographic system secure on its own.** For fixed-length, fixed-format secrets/MACs/digests, **eliminate early exits on secret bytes, use maintained primitives/libraries**, and never treat `String.equals` or hand-rolled loops as proof against side channels. Beyond comparison, every other layer must still do its job: **JWT signature verification, OAuth client binding, token purpose, issuer, audience, scope, expiration, revocation, replay protection, key lifecycle, and Resource Server authorization**. **Constant-time comparison protects one matching step; the trust model and token lifecycle determine whether a request is allowed or denied.**

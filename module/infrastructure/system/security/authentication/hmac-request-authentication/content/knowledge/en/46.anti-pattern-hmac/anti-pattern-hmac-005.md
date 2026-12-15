# HMAC Anti-Pattern: Comparing Signatures with `equals`

## 1. Problem: Correct Logical Outcome, Potential Timing Side-Channel Leak

In the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module, the client and server share a secret to sign the **canonical request** of an HTTP request with HMAC. The signed data may include the HTTP method, URI/query, agreed headers, body digest, timestamp, and nonce. The server reconstructs the exact byte sequence per contract, computes the expected MAC, and compares it against the received signature. Only after the signature is valid and replay checks pass does the server establish the authenticated principal; tenant/resource **authorization** is the next, independent step.

A common Java pattern is encoding the HMAC as a Base64 or hex string and comparing with `String.equals()`:

```java
String expectedSignature = base64Url(hmacSha256(secret, canonicalRequest));
String suppliedSignature = request.getHeader("X-HMAC-Signature");

if (expectedSignature.equals(suppliedSignature)) {
    // Design flaw: treating this comparison as safe for cryptographic secrets.
    return authenticatedClient;
}
return unauthorized();
```

This code can return the right boolean result per request yet suffers from the **anti-pattern of comparing cryptographic data using ordinary string comparison**. `String.equals()`, `Arrays.equals()`, and similar comparisons **are neither designed nor guaranteed** to execute in time independent of secret contents. An implementation may stop at the first differing byte/character or optimize based on data. Processing time risks revealing how far two values match before differing—known as a *timing side channel*.

The fundamental fix in Java is: **decode the signature into the exact MAC byte array, check public format/length, and then use `MessageDigest.isEqual(expectedMac, suppliedMac)`**. This must be accompanied by full request validation, version/key policy, timestamp/nonce checks, and authorization; a safe comparison function alone does not make an entire HMAC verifier secure.

## 2. Why Can `equals()` Create a Timing Side Channel?

Suppose the server computes a 32-byte MAC and compares sequentially from start to end. Different invalid requests may consume different comparison times:

```text
Expected MAC : A7 93 28 4F 11 5C ... (32 bytes)
Candidate A  : 00 00 00 00 00 00 ... -> differs at byte 1
Candidate B  : A7 93 00 00 00 00 ... -> differs at byte 3
Candidate C  : A7 93 28 4F 00 00 ... -> differs at byte 5
```

If the comparison stops at the very first mismatched byte, B may take slightly longer to process than A, and C longer than B. An actor sending many requests and analyzing statistical timing differences under sufficiently low-noise measurement conditions gains a side-channel signal about the expected MAC.

This is a **risk explanation model**; it does not mean every JDK build or every Internet request linearly leaks exact byte counts. JIT, CPU microarchitecture, string lengths, varying payloads, TLS, network jitter, rate limits, and server load all affect measured times. Network attacks typically face heavy noise, yet that does not justify relying on `equals()` implementation optimizations to protect cryptographic data.

### 2.1. Difference Between Logical Comparison and Safe Comparison

| Comparison method | Returns right true/false? | Safe for comparing secret MACs? | Reason |
| --- | --- | --- | --- |
| `String.equals()` | Yes | **No** | No guarantee of content-independent timing; also drags MAC data into text form. |
| `String.equalsIgnoreCase()` | Suitable for ordinary text | **No** | Signatures must have a deterministic wire encoding; permits multiple signature forms and does not solve timing. |
| `Arrays.equals(byte[], byte[])` | Yes | **No** | Ordinary byte-value comparison; no constant-time guarantee. |
| Loop returning `false` immediately on first differing byte | Yes | **No** | Explicitly leaks first differing position via control flow. |
| `MessageDigest.isEqual(byte[], byte[])` | Yes | **Yes**, on length-checked MAC bytes | Designed in the JDK to avoid timing dependent on compared byte contents; surrounding branches must still be controlled. |
| Constant-time comparison from a vetted cryptography library | Yes | Yes, per library API contract | Verify length requirements and semantics of the specific library. |

`String.equals()` **remains completely appropriate** when comparing public data such as fixed profile names, routes, or checking canonical Base64url encoding of **a client-supplied string**. What must be avoided is using it as the direct comparison decision between the **secret-derived expected MAC** and the candidate MAC.

### 2.2. Within What Scope Should Constant-Time Be Understood?

For **fixed-length** byte arrays, `MessageDigest.isEqual()` avoids comparison timing depending on where contents differ. This does not guarantee constant execution time for the entire HTTP endpoint. For instance, branches rejecting unknown versions, missing key IDs, invalid Base64 syntax, oversized bodies, or key provider timeouts will naturally run faster or slower.

Therefore, the practical goal is to **eliminate timing signals dependent on secret MAC bytes**, while designing error messages, key lookups, quotas, and resource bounds so no unnecessary oracle is created. Never hand-roll a "constant-time" loop and assume formal guarantees across every compiler/JIT/CPU.

## 3. Two Data Layers to Separate: Signature Encoding and MAC Bytes

Signatures carried over HTTP are usually **strings**, while `Mac.doFinal(...)` outputs a **byte array**. Lock down the wire format contract before writing the verifier:

| Property | Illustrative profile `hmac-v1` |
| --- | --- |
| MAC algorithm | `HmacSHA256` (`javax.crypto.Mac`) |
| Full MAC length | 32 bytes = 256 bits |
| HTTP signature format | **Unpadded** Base64url of 32 bytes, exactly 43 ASCII characters |
| Key ID | `X-HMAC-Key-Id`, maps to a shared secret and principal in a trusted registry |
| Version | `X-HMAC-Version: hmac-v1`, version included in signed canonical bytes |
| Protected data | Method, URI/query, signed headers, body digest, timestamp/nonce per byte contract |
| Replay protection | Verify timestamp, atomically record nonce after valid MAC, with TTL covering window |

This is an **illustrative profile defined by the lesson**, not an automatic standard for all systems. If a profile uses HMAC-SHA-512, the full MAC is 64 bytes and unpadded Base64url is 86 characters; if truncated tags are used, they must be explicitly designed, approved, and specified—never silently accept a shorter prefix.

### Common Bugs in the Encoding Layer

- Comparing `String` signatures before verifying **valid Base64url**: can produce multiple off-contract encodings or inconsistent handling of odd characters.
- Using `Base64.getDecoder()` instead of a URL-safe decoder, or permitting `=` padding when the profile specifies unpadded.
- Accepting 8/16-byte signatures, or comparing prefixes instead of the full 32-byte HMAC-SHA-256 per contract.
- Accidentally using UTF-8 bytes of a **Base64 secret string** as the key when the issuer specified Base64-decoding it into raw bytes.
- Using `equalsIgnoreCase` with hex signatures: hex may support an agreed canonical form, but arbitrary case relaxation weakens wire consistency and does not solve side channels.
- Sharing a `Mac` instance across threads even though the API is stateful and not designed for arbitrary sharing; create separate instances or use a verified thread-safe mechanism.

When a signature's length differs from 43 characters, that is **public information about the sender's input**, so early rejection is reasonable. There is no need to compute HMAC for syntactically invalid requests just to maintain artificial timing. What matters is that when entering actual MAC comparison, both arrays have controlled lengths and the comparison never stops early based on whether leading or trailing MAC bytes differ.

## 4. Fixing the Anti-Pattern in Java

### 4.1. Flawed Version: Compute Base64 String Then Call `equals`

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(sharedSecretBytes, "HmacSHA256"));
byte[] expectedMac = mac.doFinal(canonicalRequestBytes);
String expectedSignature = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(expectedMac);

// Anti-pattern: String.equals has no constant-time guarantee for MACs.
boolean accepted = expectedSignature.equals(receivedSignatureHeader);
```

If this code is live in production, the fix should target **the final comparison point**, preserving the canonicalization rules already agreed upon by both parties. There is no need to change `HmacSHA256`, secrets, or key IDs solely because the comparison function changed; changing those is a separate protocol change requiring dedicated contract/version testing.

### 4.2. Fixed Version: Validate Public Format, Compare MAC Bytes

Java 17+ example (using APIs available in Java 17, suitable for a specific profile's verifier):

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256SignatureVerifier {
    private static final int TAG_BYTES = 32;
    private static final Pattern SIGNATURE_FORMAT =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    private static final Base64.Decoder DECODER = Base64.getUrlDecoder();
    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();

    private HmacSha256SignatureVerifier() {}

    /**
     * Preconditions: key has been resolved from a valid key ID, is active,
     * profile hmac-v1 is allowed by principal/key policy,
     * canonicalBytes were constructed strictly per the signed contract.
     */
    public static boolean matches(
            byte[] secretKeyBytes,
            byte[] canonicalBytes,
            String signatureHeader) throws GeneralSecurityException {

        // Filter public syntax before performing MAC computation.
        if (signatureHeader == null
                || !SIGNATURE_FORMAT.matcher(signatureHeader).matches()) {
            return false;
        }

        final byte[] receivedMac;
        try {
            receivedMac = DECODER.decode(signatureHeader);
        } catch (IllegalArgumentException malformedBase64) {
            return false;
        }

        if (receivedMac.length != TAG_BYTES) {
            return false;
        }

        // Only checks client-supplied public representation against canonical encoding.
        // This equals call does NOT compare the secret expected MAC.
        if (!ENCODER.encodeToString(receivedMac).equals(signatureHeader)) {
            return false;
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secretKeyBytes, "HmacSHA256"));
        byte[] expectedMac = mac.doFinal(canonicalBytes);

        // Both arrays are 32 bytes; compares contents without stopping on mismatch.
        return MessageDigest.isEqual(expectedMac, receivedMac);
    }
}
```

In this example, the regex restricts to **43 characters** for full HMAC-SHA-256; the Base64url `decode -> encode` round-trip rejects non-canonical encodings (such as differing unused padding bits). The `equals` check validates **the sender-supplied representation string**, which does not contain the server's expected MAC; the secret MAC decision branch uses only `MessageDigest.isEqual`.

This API illustrates **one step** of the verifier. In production, the caller must enforce header/body limits, version, key state, secret format, timestamp, nonce, and principal binding before/after comparison per contract. Never pass `secretKeyBytes` from the HTTP request into this parameter; those bytes must come from an authorized credential store. Crypto/key-store exceptions must fail closed, never turning into successful authentication.

### 4.3. Do Not Equate `MessageDigest.isEqual()` with the HMAC Algorithm

`MessageDigest.isEqual(a, b)` only **compares two byte arrays**. It does not hash the body, compute HMAC, look up keys, check nonces, or determine what data was signed. Using the `MessageDigest` class for comparison does not turn HMAC into plain SHA-256: **HMAC must still be computed via `Mac` with the shared secret**.

```text
Client                               Server
------                               ------
canonical request bytes             canonical request bytes (rebuilt)
        |                                      |
HMAC(secret, bytes)                   HMAC(secret, bytes)
        |                                      |
32-byte MAC -> Base64url             32-byte expected MAC
        |                                      |
HTTP signature header ---> decode -> 32-byte received MAC
                                               |
                       MessageDigest.isEqual(expected, received)
                                               |
                                     Authenticated / rejected
```

If client and server canonicalize requests differently due to proxy URI rewrites, query ordering, body encoding, or unsynchronized headers, `MessageDigest.isEqual()` still returns `false`: in that case, **fix the signing contract and test through the gateway**—never change the verifier to `equalsIgnoreCase()`, drop body digests, or try multiple canonicalization styles to let requests through.

## 5. Placing Comparison Properly in the Full Authentication Pipeline

```mermaid
flowchart TD
    A[HTTP request] --> B[Size limits, strict header parsing]
    B --> C[Select profile from allowlist]
    C --> D[Bounded credential/key ID lookup]
    D --> E[Check client/key state and version policy]
    E --> F[Check timestamp; hash exact body bytes]
    F --> G[Canonicalize method, URI, headers, body digest]
    G --> H[Compute expected HMAC per profile]
    H --> I[Decode signature and constant-time MAC compare]
    I --> J{MAC valid?}
    J -- No --> X[Reject authentication]
    J -- Yes --> K[Atomically record nonce per principal]
    K --> L{Nonce fresh and store available?}
    L -- No --> X
    L -- Yes --> M[Establish authenticated principal]
    M --> N[Authorization by tenant/resource/scope]
```

In practice, signature format and body size limits can be checked earlier to save CPU. However, a request with an invalid MAC **must never mark a nonce as used**: doing so lets attackers consume nonces belonging to legitimate requests. Conversely, when two requests with **valid MACs** and the same nonce arrive concurrently, the replay store must use an atomic operation so at most one request is accepted across the cluster.

### Constraints That Must Not Be Dropped When Fixing `equals`

1. **Key ID and principal:** key ID from headers is untrusted data; use it as a bounded, scoped lookup selector and take the real principal from the registry/key store. Never create a principal from self-asserted `X-Client-Id` without verification.
2. **Version/algorithm:** verify against only one signature profile permitted by policy. Never try HMAC-SHA-256 if `hmac-v2`'s MAC fails; never pick the algorithm name directly from a header.
3. **Canonical request:** method/path/query/headers/body must be signed per contract. Duplicate headers, ambiguous percent-encoding, and inconsistent query parsing must be rejected or handled per agreed rules.
4. **Body:** compute the digest over the exact body bytes at the signing point and check both declared digest and actual payload. Avoid signing JSON after parsing and re-serializing differently.
5. **Timestamp/nonce:** timestamp within defined window; nonce unpredictable/unique per scope, atomically registered with a TTL covering the acceptance window. Never disable replay guards on store errors.
6. **Authorization:** a valid signature proves possession of the shared secret and integrity of signed fields; the principal may still lack permissions for the tenant/resource.
7. **Proxy/gateway:** boundaries for extracting request-target, forwarded headers, body bytes, and signed authority must be explicit. Proxies dropping or rewriting signed bytes must be caught by contract tests.

## 6. Related Anti-Patterns Often Masked by Fixing `equals`

| Anti-pattern | Symptom | Remediation |
| --- | --- | --- |
| `expectedSignature.equals(received)` | Secret MAC comparison may short-circuit on content. | Decode to fixed-length MAC bytes; `MessageDigest.isEqual`. |
| `Arrays.equals(expectedMac, receivedMac)` | Same ordinary comparison risk. | Use supported cryptographic comparison API. |
| `received.startsWith(expectedPrefix)` | Accepts truncated, easier-to-guess tags. | Require exact full MAC length of the profile. |
| Comparing hex `String` via `equalsIgnoreCase` | Arbitrarily accepts multiple representations, lacks timing protection. | Lock down format, decode, and compare bytes. |
| Custom XOR loop returning early, or looping only on input length | Timing still depends on attacker-controlled bytes/length. | Use crypto library; validate length before calling. |
| Using `hash(secret + message)` instead of HMAC | Not the standardized HMAC construction; may have design weaknesses. | Use `Mac` with `HmacSHA256`/approved profile. |
| Trying multiple secrets/keys for one request | Amplifies compute, risks principal confusion and cross-key timing leaks. | Look up exact record by key ID, binding principal and policy. |
| MAC excludes timestamp/nonce | Replay of signed request still accepted. | Sign timestamp/nonce and use atomic replay store. |
| Omitting tenant/route selector or body digest from signature | Request semantics change while signature stays valid. | Update signed fields in versioned contract and test via gateway. |
| Creating principal immediately upon finding key ID | Anyone guessing a key ID becomes authenticated. | Create principal only after MAC, policy, and replay all pass. |
| Overly specific errors: `key_exists`, `correct_prefix` | Can form an information oracle. | Keep public errors generic; classify details in internal telemetry. |

### Signature Comparison Alone Cannot Prevent Replay

Even when HMAC is valid and compared in constant time, an attacker can still **replay an observed valid request verbatim**. A valid MAC proves signed fields were not altered, not that the request has never been processed. Timestamps bound validity windows; nonces and replay stores maintain state so requests are accepted only once per contract. Key rotation must also never unintentionally "reset" replay scopes for the same principal.

## 7. Essential Unit and Integration Tests

### 7.1. JUnit 5 Example Testing Format and Comparison

The test below directly exercises the verifier from Section 4.2. The secret is **unit-test-only** data; real canonicalization/client-server test vectors should be published independently to avoid shared-bug blindness between signer and verifier.

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class HmacSha256SignatureVerifierTest {
    private static final byte[] TEST_KEY =
            "test-only-32-byte-key-for-fixtures".getBytes(StandardCharsets.UTF_8);
    private static final byte[] REQUEST =
            "HMAC-REQUEST\nhmac-v1\nGET\n/v1/orders".getBytes(StandardCharsets.UTF_8);

    private static String sign(byte[] request) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(TEST_KEY, "HmacSHA256"));
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(mac.doFinal(request));
    }

    @Test
    void acceptsOnlyFullCorrectTag() throws Exception {
        assertTrue(HmacSha256SignatureVerifier.matches(TEST_KEY, REQUEST, sign(REQUEST)));
        assertFalse(HmacSha256SignatureVerifier.matches(
                TEST_KEY, "changed-body".getBytes(StandardCharsets.UTF_8), sign(REQUEST)));
    }

    @Test
    void rejectsChangedFirstAndLastMacByte() throws Exception {
        byte[] correctTag = Base64.getUrlDecoder().decode(sign(REQUEST));
        byte[] changedFirst = correctTag.clone();
        byte[] changedLast = correctTag.clone();
        changedFirst[0] ^= 0x01;
        changedLast[changedLast.length - 1] ^= 0x01;

        String wrongFirst = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(changedFirst);
        String wrongLast = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(changedLast);

        assertFalse(HmacSha256SignatureVerifier.matches(TEST_KEY, REQUEST, wrongFirst));
        assertFalse(HmacSha256SignatureVerifier.matches(TEST_KEY, REQUEST, wrongLast));
    }

    @Test
    void rejectsMalformedAndTruncatedTags() throws Exception {
        String valid = sign(REQUEST);
        assertFalse(HmacSha256SignatureVerifier.matches(TEST_KEY, REQUEST, null));
        assertFalse(HmacSha256SignatureVerifier.matches(TEST_KEY, REQUEST, ""));
        assertFalse(HmacSha256SignatureVerifier.matches(TEST_KEY, REQUEST, valid + "="));
        assertFalse(HmacSha256SignatureVerifier.matches(
                TEST_KEY, REQUEST, valid.substring(0, valid.length() - 1)));
        assertFalse(HmacSha256SignatureVerifier.matches(
                TEST_KEY, REQUEST, "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"));
    }
}
```

These tests verify functional correctness, **not constant-time execution**. Seeing two cases take similar time in CI is not proof of zero timing leakage; conversely, network benchmark differences may stem from key lookups, caches, GC, or proxies rather than the comparison function. Prefer APIs designed for the purpose and review the execution path, then conduct specialized timing evaluations if required by the threat model.

### 7.2. HTTP Boundary Test Matrix

| ID | Scenario | Expected |
| --- | --- | --- |
| E01 | Valid 32-byte MAC, active profile/key, fresh nonce, valid timestamp | Authentication succeeds, principal matches key record. |
| E02 | Same-length MAC with first byte flipped | Rejected, no principal created and no nonce recorded. |
| E03 | Same-length MAC with last byte flipped | Rejected as E02; error does not distinguish failure byte position. |
| E04 | Base64url signature with invalid chars, padding, wrong length, or non-canonical encoding | Rejected per contract; truncated tags never accepted. |
| E05 | Duplicate `X-HMAC-Signature` header or containing CR/LF | Rejected by strict parsing rules. |
| E06 | Unsupported version header or v2-only client sending **valid** v1 MAC | Rejected per policy, no automatic version fallback. |
| E07 | Valid MAC but HTTP method, URI/query, signed header, or body bytes modified | Rejected because canonical request/body digest differs. |
| E08 | Nonce/timestamp modified in signed request | Invalid MAC or rejected by time/replay policy. |
| E09 | Exact replay of valid-MAC request | Subsequent call rejected as replay within same scope/window. |
| E10 | 32 concurrent requests with same nonce and valid MAC across replicas | At most one authenticated thanks to atomic replay registration. |
| E11 | Missing key ID, revoked/expired key, unavailable secret provider | No unverified request is authenticated. |
| E12 | Request routed through gateway rewriting path/query/host or body compression | Canonical bytes protected per contract; discrepancies rejected. |
| E13 | Valid MAC for principal A calling tenant B resource | Authenticates principal A properly; authorization denies. |
| E14 | High volume of bad MACs and unknown key IDs on staging | Bounded quota/resource consumption; no secrets or raw MACs in logs. |

To target E02/E03 accurately, preserve **exactly 32 bytes**, flip a single byte in the MAC, and re-encode Base64url. Flipping the final character of a Base64 string can accidentally alter only unused padding bits or fail format validation, never reaching MAC comparison. To test E09/E10, use **valid-MAC** requests; invalid signatures get blocked before the replay store, skewing test outcomes.

## 8. Operations: Reducing Oracles and Triaging `401` Spikes

Fixing `equals` does not replace protecting the system against floods of requests sent to measure timing. Apply **rate limiting, quotas, body/header/query size limits**, timeouts, and appropriate backpressure; monitor both invalid requests and impact on valid traffic. Never rely solely on IP or unverified key IDs to attribute tenant quotas, because key IDs can be spoofed or rotated continuously.

Public responses for invalid signatures, unknown keys, or revoked keys can share a generic authentication message per API contract to avoid leaking registry structure. Internal logs should still distinguish `malformed_signature`, `bad_mac`, `unsupported_profile`, `expired`, `replay`, `key_revoked`, `body_digest_mismatch`, and `authorization_denied` using **bounded-cardinality labels**. Never log shared secrets, raw MACs, full nonces, or bodies with sensitive data.

When clients report `401`, check in order: version/key policy, time/nonce, Base64url format and length, canonical request (method, path/query, headers, body digest), and whether gateways/proxies rewrote data. Never revert to `String.equals()` or drop signed fields to work around integration issues. In Spring Security Servlet, inspect filter ordering, body caching, and URI extraction; in WebFlux, verify `Flux<DataBuffer>` consumption and proper buffer release.

### Measuring Timing in Controlled Test Environments

For deep side-channel evaluation, test in isolated staging using test keys, identical payloads, and identical tag lengths; group **MAC failures at different byte positions** in an appropriate statistical evaluation tool. Account for JIT warm-up, GC/CPU noise, request rate, and gateway layers. Conclusions must rely on sufficient sample size and noise modeling—**never put `assertTrue(durationA == durationB)` in unit tests**. Even if timing benchmarks show no measurable difference, keep the crypto-library constant-time primitive.

## 9. Hands-on Exercise: Fixing a Verifier Using `String.equals`

A partner service using Spring Security accepts HMAC-SHA-256 signed `POST /v1/payments` requests with key ID, timestamp, nonce, and body digest. Legacy code converts the MAC to hex and compares it with the partner's header using `equalsIgnoreCase`. Invalid signatures usually return `401`, but the system lacks strict format validation, key-state checks, and replay control under load.

**Tasks:**

1. Define the exact wire format profile (e.g., 43-character unpadded Base64url), lock down canonical byte construction, and produce a golden vector with method/path/query, signed headers, body digest, and timestamp/nonce.
2. Replace `String.equals`/`equalsIgnoreCase` with signature decoding + canonical encoding/32-byte checks + `MessageDigest.isEqual(expectedMac, receivedMac)`.
3. Write positive and negative tests: valid MAC, flipped first/last byte, truncated tag, invalid padding, duplicate headers, and modified body. Do not attempt to assert constant-time via wall-clock timing in unit tests.
4. Verify key ID binds the right principal, unrevoked key, allowed version, and no fallback to other signature profiles on MAC failure.
5. Replay **the exact valid-MAC request** repeatedly across two replicas; verify the timestamp window and atomic nonce store accept only one request.
6. Send a request validly signed for principal A targeting a resource belonging to B; verify authentication succeeds while authorization denies.
7. Run contract tests through the gateway to verify URI/query/header/body parity between signer and verifier; check 401 metrics and ensure logs expose no secrets/signatures.

**Self-assessment questions:** Why can `String.equals()` return the right boolean result yet remain unsuitable for comparing MACs? When is `equals` still safe inside the same verifier? Why check public signature length before calling `MessageDigest.isEqual()`? If the comparison is fixed yet the nonce store lives only in each instance's local memory, what risk remains? Why is a valid MAC insufficient to let one principal call every tenant?

## 10. Checklist When Reviewing This Anti-Pattern

- [ ] Never use `String.equals`, `equalsIgnoreCase`, `Arrays.equals`, `startsWith`, or early-exit loops to decide secret MAC matches.
- [ ] MAC is computed via `javax.crypto.Mac` under an allowed profile, over **canonical bytes** agreed upon by client/server.
- [ ] Signature header is strictly parsed, decoded per Base64url/hex contract; full tag length and canonical encoding are verified.
- [ ] Expected and received MAC byte arrays of expected length are compared with `MessageDigest.isEqual` or an equivalent cryptographic API.
- [ ] Key ID selects the exact record binding principal/secret; key is active and profile/version is permitted by policy.
- [ ] HMAC protects method, URI/query, signed headers, body digest, timestamp, and nonce per contract; proxies/gateways do not introduce ambiguity into signed fields.
- [ ] Nonce is recorded only after a valid MAC; replay protection has a TTL covering the window and performs atomic inserts across replicas.
- [ ] Positive/negative tests cover flipped first/last MAC bytes, truncated tags, malformed encodings, tampering, and version mismatches.
- [ ] Authentication sets the principal after mandatory checks; tenant/resource authorization runs separately.
- [ ] Auth errors, rate limits, metrics, and logs avoid creating unnecessary oracles or leaking secrets, MACs, and sensitive data.

**Key takeaway:** replacing `equals()` with `MessageDigest.isEqual()` is a small yet essential fix at the HMAC verification boundary. Proper remediation must preserve the signed byte contract, enforce version and key controls, prevent replay via timestamp/nonce, test through proxies/gateways, and verify authorization after authentication succeeds.

# Code Review Comparison

## 1. Objective: Reviewing the Exact HMAC Signature Comparison Point

In HMAC HTTP request authentication, a client builds a **canonical request** from the method, URI, headers, and/or body, then computes a MAC using a shared secret. The server reconstructs the canonical request from the actual received HTTP request, computes its expected MAC, and compares it against the client-supplied signature.

A pull request can look reasonable at first glance:

```java
byte[] expected = hmac(secret, canonicalRequestBytes);
byte[] received = Base64.getDecoder().decode(signatureHeader);

if (Arrays.equals(expected, received)) {
    // Allow request to proceed.
}
```

When reviewing the **comparison** step, however, ask: can the comparison stop immediately at the first differing byte? Is tag length enforced? Are both sides comparing **MAC bytes** or **Base64 strings**? Was the HMAC computed from trusted data? And once the MAC matches, are timestamps, nonces, key rotation, and authorization omitted?

In the **Constant-time comparison** chapter of module **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`**, the lesson **Code Review Comparison** guides how to read, evaluate, and fix comparison code for HMAC signatures in an HTTP system. The module covers HMAC with shared secrets, canonical requests spanning method/URI/headers/body, signature verification, replay protection with timestamp/nonce, key rotation, proxy/gateway testing, and distinguishing authentication from authorization.

**Lesson Objectives:**

- Identify **early-exit comparisons**, string comparisons, and uncontracted truncated-tag bugs.
- Understand the role and limits of `MessageDigest.isEqual(...)` in Java.
- Review the full flow **Base64 → full tag → expected HMAC → compare → replay/authorization**.
- Fix an illustrative Java 17 verifier to validate formats and compare raw MAC bytes.
- Write tests for mismatches at the start/middle/end, wrong lengths, noncanonical Base64, and replay protection.
- Give concrete review feedback with **severity and evidence**, rather than merely commenting “this isn’t constant-time.”

## 2. What Is a Timing Leak and Under What Threat Model Do We Review?

A **timing side channel** arises when an operation’s runtime depends on information an adversary should not know. For MAC verification, what must be avoided is a comparison path that **exits early based on the first mismatched byte position**. An attacker capable of sending many probe signatures and measuring time accurately enough can exploit structured differences.

Example of a loop prone to timing leaks:

```java
static boolean badCompare(byte[] expected, byte[] received) {
    if (expected.length != received.length) {
        return false;
    }
    for (int i = 0; i < expected.length; i++) {
        if (expected[i] != received[i]) {
            return false; // Stops at the first difference.
        }
    }
    return true;
}
```

If the candidate fails at byte 0, the loop inspects very few bytes. If many leading bytes match, the loop runs longer. **Practical exploitability** depends on the application, probe rate, network jitter, load, CPU/JIT, and operational defenses; never claim every `equals` call leads immediately to a real-world exploit. Still, comparing MACs with a primitive designed to minimize content-based leaks is a **standard, low-cost defense**.

### 2.1. Scope Reviewers Must Inspect

```mermaid
flowchart TD
    A[HTTP request from client] --> B[Parse signed headers and bound inputs]
    B --> C[Base64 decode signature]
    B --> D[Canonicalize method URI headers body]
    D --> E[Resolve secret by client/key ID]
    E --> F[Compute expected HMAC]
    C --> G[Check raw tag exact length]
    F --> H[Compare raw HMAC tags]
    G --> H
    H --> I{MAC matches?}
    I -- No --> X[Reject]
    I -- Yes --> J[Check timestamp and atomically reserve nonce]
    J --> K{Nonce fresh and valid?}
    K -- No --> X
    K -- Yes --> L[Authorization + business logic]
```

**Constant-time comparison protects a narrow boundary:** comparing **cryptographic tags of fixed length**. It **does not guarantee the entire request handler runs in uniform time**. Parsers, key resolvers, databases, signature decoding, replay stores, and authorization all have branches with differing latencies.

In code reviews, state conclusions precisely:

- “MAC comparison can exit early on mismatch position; replace with an appropriate comparison primitive.”
- Do not conclude “the entire endpoint is constant-time” simply because a safer comparator was adopted.
- Also do not conflate timing leaks with **replay**, **request canonicalization**, or **authorization bypass**—those are distinct bug classes that must be reviewed together.

## 3. Check **MAC Byte** Comparison, Not Text Representation Comparison

The real output of `Mac.doFinal(...)` is a **byte sequence**. `Base64` or `hex` is merely transport encoding.

```text
canonicalRequestBytes --HMAC(secret)--> expectedTag: byte[32]
signatureHeader --Base64 decode------> suppliedTag: byte[32]
                                          |
                                 byte-wise MAC comparison
```

**Pattern to flag:**

```java
String expectedBase64 = Base64.getEncoder()
        .encodeToString(hmac(secret, canonicalBytes));

return expectedBase64.equals(signatureHeader); // BAD
```

`String.equals` is general-purpose equality, **not a stable-timing comparison contract for cryptographic data**. Valid optimizations of `equals` can exit early at the first differing character or branch on internal representation.

**Recommended pattern:**

```java
byte[] expectedTag = hmac(secret, canonicalBytes);
byte[] suppliedTag = Base64.getDecoder().decode(signatureHeader);

// Must verify suppliedTag is strictly 32 bytes before this line.
boolean valid = MessageDigest.isEqual(expectedTag, suppliedTag);
```

In Java, `java.security.MessageDigest.isEqual` is designed to compare digest bytes in a way that reduces timing dependence on **byte contents**. On Java 17 with a **fixed-length expectedTag**, it is the standard primitive preferred over `Arrays.equals` or hand-rolled loops.

**Limitation:** The API does not make surrounding code constant-time, and actual runtime behavior still depends on JDK/provider/VM/CPU. Reviewers must still verify **length**, **format**, **path to compare**, and **secret-handling branches**.

## 4. Anti-Pattern Table for Code Reviews

| Smell | Why It Must Be Fixed | Review Guidance |
| --- | --- | --- |
| `Arrays.equals(expected, received)` for MAC | No constant-time promise over content | Use `MessageDigest.isEqual` on equal-length tags |
| `expectedBase64.equals(header)` | Compares text, not raw MAC; no anti-early-exit contract | Strictly decode, validate format, and compare bytes |
| `expectedHex.equalsIgnoreCase(header)` | Accepts multiple encodings and compares strings | Pin encoding; strictly decode hex, compare bytes |
| `for ... if (a[i] != b[i]) return false` | Exits at first wrong position | Use recommended JDK primitive |
| `Arrays.mismatch(expected, received) == -1` | Designed to find first mismatch position, unfit for MAC | Never use for secrets |
| `String.compareTo(...) == 0` | Comparison may depend on prefix | Never use for MAC |
| `Objects.equals(expectedString, receivedString)` | Delegates to equality not meant for MACs | Compare raw tags |
| `expected == received` on `byte[]` | Compares array **identity**, not contents | Compare raw bytes via right API |
| `Arrays.copyOf(expected, received.length)` | Lets attacker pick tag length compared | Server pins full 32-byte tag |
| `expected[0] == received[0]` | Checks only one byte | Verify entire tag per contract |
| `Base64.getDecoder().decode(header)` alone | Decodable does not mean valid signature or canonical format | Check length, re-encode, HMAC |
| `try { ... } catch { return true; }` | Fail-open on crypto/decoder/store errors | Reject safely |
| Comparing SHA-256(body) instead of HMAC | Unkeyed digest, anyone can forge | HMAC over canonical request including body hash |
| Checking nonce/timestamp instead of MAC | Nonce/time does not prove sender holds secret | Verify HMAC before trusting principal or recording nonce |

**Note:** functions like `Arrays.equals` or `String.equals` are completely fine for comparing **ordinary public data**, such as config versions. They are unsuitable as **the decision point for secret MAC validity**.

## 5. First Review Step: Lock Down the Signature Contract

Do not look solely for the comparison call while ignoring the **protocol contract**. Reviewers must know **which tag the server expects, how long it is, and how it is encoded**.

In the learning example **`HMAC-SHA256-V1`**:

| Component | Contract |
| --- | --- |
| MAC algorithm | `HmacSHA256` |
| Secret | Active shared secret matching client + key ID |
| Canonical bytes | UTF-8 of method, raw URI, selected headers, body hash per contract |
| Tag output | **Full 32-byte** HMAC-SHA-256 |
| Wire signature | **Basic** RFC 4648 Base64, **padded** |
| Signature text length | **44 ASCII characters**, ending with **one `=`** |
| Header | `X-Signature`, **exactly one** value |
| Decoder | `Base64.getDecoder()`, no fallback to URL/MIME |
| Canonical check | Re-encode decoded bytes with Basic padded; must equal input |
| MAC compare | `MessageDigest.isEqual(expected32Bytes, supplied32Bytes)` |
| Post-MAC | Timestamp window + atomic nonce + key policy + authorization |

For a 32-byte tag, Base64 length calculation:

```text
32 bytes = 10 groups of 3 bytes + 2 remaining bytes
         = 10 * 4 + 4 = 44 characters
         = 43 data characters + one '='
```

**Never let attackers pick tag length** via header length. If a system supports a 16-byte truncated tag under another version, it must be **explicitly configured** with security policy and that version’s fixed length. Never try 16, 24, and 32 bytes until one matches.

### 5.1. Tag Length and Secret Length Are Two Distinct Parameters

A full HMAC-SHA-256 tag is **32 bytes** whether the secret is 20, 32, or 64 bytes. Reviews must catch bugs like:

```java
if (suppliedTag.length != secret.length) {
    return false; // WRONG: HMAC tag length != key length.
}
```

Tag length is set by **algorithm and truncation policy**; key length is governed by **key policy**. Production secrets need adequate entropy, yet tag byte counts are never derived from secret length.

## 6. Critical Bug: Comparing Prefixes by Attacker-Supplied Length

Consider this code:

```java
byte[] expected = hmac(secret, canonical);
byte[] received = Base64.getDecoder().decode(signatureHeader);

// BAD: MAC length decided by unauthenticated request.
return MessageDigest.isEqual(
        Arrays.copyOf(expected, received.length),
        received);
```

This flaw **is not saved by `MessageDigest.isEqual`**. Code uses `received.length` as the byte count to verify. If an attacker sends a 1-byte tag, the verifier checks only the first byte; with an empty tag, it can compare two empty arrays and return `true`.

| Supplied Tag Length | Checked Tag Bits | Consequence |
| --- | ---: | --- |
| 0 bytes | 0 bits | Can pass unconditionally if comparing two empty arrays |
| 1 byte | 8 bits | Guess probability ~1/256 per independent attempt |
| 2 bytes | 16 bits | Checks only 16 bits |
| 16 bytes | 128 bits | May fit a separate contract, **not V1** |
| 32 bytes | 256 bits | Exact full HMAC-SHA-256 V1 length |
| 33 bytes | Invalid | Must reject |

**Fix:**

```java
byte[] expected = hmac(secret, canonical);
byte[] received = Base64.getDecoder().decode(signatureHeader);

if (expected.length != 32 || received.length != 32) {
    return false;
}
return MessageDigest.isEqual(expected, received);
```

Checking length **before** comparison is valid here: wrong-length inputs are a **public format error**, and the contract accepts strictly 32 bytes. Reviewers should not demand equalized timing for malformed inputs; **cap and reject invalid inputs early**, then apply proper comparison to **right-length tags**.

### 6.1. Similar Signals in Kotlin, JavaScript, and Other Libraries

If code calls `substring` on a Base64 signature, `slice(0, userLength)` on a raw tag, or passes a parameter `length=signature.length` to a helper, suspect **attacker-controlled truncation**. Even with timing-safe primitives in any language, **length must stay fixed by protocol**.

Good review feedback: name the **attacker-controllable input**, calculate the **actual verified bit count**, demand **negative tests for 0/1/16/31/33 bytes**, and re-verify after the fix.

## 7. Base64 Canonicalization in Comparison Reviews

Many code reviews focus solely on `MessageDigest.isEqual` and overlook **how the signature is parsed**. In HTTP, signature headers are **text**, not `byte[]`.

Two representations:

```text
Padded Base64 Basic:
GMGNFyHLvQHRH53KE9+jTILR1qc0HauQJiX06bXm1n0=

Same raw tag with padding omitted:
GMGNFyHLvQHRH53KE9+jTILR1qc0HauQJiX06bXm1n0
```

Some Base64 decoders, including modes in the JDK, **decode unpadded strings** into the exact same bytes. Yet if the contract mandates **44-char padded Basic Base64**, only the first string is valid.

**Reviewers must verify:**

1. The header has **exactly one value** and was not proxy-merged from two `X-Signature` headers.
2. Length is bounded **before decoding**.
3. Strict Basic Base64—no MIME decoders accepting line breaks or out-of-alphabet characters.
4. Decodes to **strictly 32 bytes**.
5. Re-encodes with `Base64.getEncoder()` and equals the input string to check **canonical padding, alphabet, and pad bits**.
6. Compares raw tags via an appropriate primitive, never comparing signature text as proof of HMAC.

**Distinguish two comparisons:** `canonicalBase64.equals(signatureHeader)` checks **input encoding canonicality**, not a secret MAC against an expected MAC. `String.equals` is acceptable in the format check; the sensitive comparison must be **raw expected tag vs. raw supplied tag**.

### 7.1. Never Use `trim()` to “Fix” Signatures

If code calls `trim` on whitespace, converts `+` to space or vice versa, strips `=`, or falls back to Base64URL when Basic fails, it **relaxes the signing contract**. Define HTTP parser OWS boundaries properly and check exact format **at that boundary**.

```java
// BAD: do not "clean up" signature values to avoid errors.
String normalized = signatureHeader.trim().replace(" ", "+");
return compareWithExpected(normalized);
```

CORS/proxies, API gateways, or HTTP clients may accidentally mangle header characters. The proper fix is **testing and fixing transport**, not adding silent fallbacks inside the verifier.

## 8. Java 17: Properly Scoped HMAC-SHA-256 Verification Helper

Below is a utility **for a full 32-byte HMAC-SHA-256, padded Basic Base64 contract**. It accepts `canonicalBytes` built at the HTTP layer and a `secret` selected by a key resolver. This method **does not** check timestamps, nonces, key rotation, or authorization itself.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacTagComparisonV1 {
    private static final String ALGORITHM = "HmacSHA256";
    private static final int TAG_BYTES = 32;
    private static final int PADDED_B64_CHARS = 44;

    private HmacTagComparisonV1() {}

    public static byte[] calculate(
            byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {

        Objects.requireNonNull(secret, "secret");
        Objects.requireNonNull(canonicalBytes, "canonicalBytes");
        if (secret.length == 0) {
            throw new IllegalArgumentException("Missing secret");
        }

        // Never share mutable Mac instances across requests.
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));

        byte[] fullTag = mac.doFinal(canonicalBytes);
        if (fullTag.length != TAG_BYTES) {
            throw new GeneralSecurityException(
                    "Unexpected HMAC-SHA-256 tag length");
        }
        return fullTag;
    }

    public static String sign(
            byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        return Base64.getEncoder().encodeToString(
                calculate(secret, canonicalBytes));
    }

    public static boolean verify(
            byte[] secret, byte[] canonicalBytes,
            String signatureHeader)
            throws GeneralSecurityException {

        Objects.requireNonNull(secret, "secret");
        Objects.requireNonNull(canonicalBytes, "canonicalBytes");

        // 32-byte HMAC -> 44 chars padded Basic Base64.
        if (signatureHeader == null
                || signatureHeader.length() != PADDED_B64_CHARS) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(signatureHeader);
        } catch (IllegalArgumentException invalidBase64) {
            return false;
        }
        if (supplied.length != TAG_BYTES) {
            return false;
        }

        // Canonical Base64 guard: exact alphabet, '=', and pad bits.
        if (!Base64.getEncoder().encodeToString(supplied)
                .equals(signatureHeader)) {
            return false;
        }

        byte[] expected = calculate(secret, canonicalBytes);

        // Only two raw tags of equal 32-byte length are compared.
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

### 8.1. Why Does the Code Have Multiple `return false` Branches?

Those are **public syntax checks**: null, length, bad Base64, non-32-byte tag. Those branches **do not depend on how many expected MAC prefix bytes match attacker input**.

Once the candidate is **strictly 32 bytes**, the secret-dependent decision uses `MessageDigest.isEqual`. That is the core goal of **constant-time MAC comparison**, rather than trying to make the whole request handler—parsing, key lookup, and I/O—take strictly invariant wall-clock time.

### 8.2. Why Not Write a Custom XOR Function Instead of the JDK API?

A commonly seen hand-rolled helper:

```java
static boolean manualCompare(byte[] a, byte[] b) {
    if (a.length != b.length) return false;

    int diff = 0;
    for (int i = 0; i < a.length; i++) {
        diff |= a[i] ^ b[i];
    }
    return diff == 0;
}
```

At source level, the loop does not intentionally exit on mismatch. However, reviewers must not **assert blindly** that compiler/JIT/hardware will preserve desired timing properties. In everyday Java, prefer **the JDK-designed and maintained digest-comparison primitive** over manual code. When using a vetted crypto library, check its exact API contract, including length rules.

### 8.3. What the Utility Does Not Do

`HmacTagComparisonV1.verify` only checks the MAC over **caller-supplied `canonicalBytes`**. It **does not** verify that the caller canonicalized method, raw path/query, headers, body, or proxy rewrites properly; it **does not** verify key validity; and it **does not** record nonces.

Therefore, code review only approves this utility when **callers** enforce clear contracts, verify the MAC before writing to the replay store, and run authorization after authentication.

## 9. Reviewing the Full Path From HTTP Request to Comparison

An HTTP-layer example might follow these steps (pseudocode emphasizing responsibilities, not standalone compilable code):

```java
// Pseudocode: HTTP adapter must resolve raw request target
// and signed headers before calling HmacTagComparisonV1.

rejectDuplicateHeaders(
        "X-Client-Id", "X-Key-Id", "X-Timestamp",
        "X-Nonce", "X-Signature");

validateRequestSizeLimits();
validateContentEncodingAndBodyPolicy();

String clientId = readSingleHeader("X-Client-Id");
String keyId = readSingleHeader("X-Key-Id");
String timestamp = readSingleHeader("X-Timestamp");
String nonce = readSingleHeader("X-Nonce");
String signature = readSingleHeader("X-Signature");

if (!isAllowedTimestampSyntax(timestamp)
        || !timestampWithinWindow(timestamp, serverClock)
        || !isCanonicalNonce(nonce)) {
    rejectRequest();
}

ActiveKey active = keyResolver.resolveActive(clientId, keyId);
if (active == null) {
    rejectRequest();
}

// Must compute over actual received method/URI/headers and body bytes;
// never trust Internet-declared X-Original-URI or Content-Hash.
byte[] canonicalBytes = buildCanonicalFromActualHttpRequest();

boolean valid = HmacTagComparisonV1.verify(
        active.secret(), canonicalBytes, signature);

if (!valid) {
    rejectRequest();
}

// Only after valid HMAC, use authenticated principal to
// record nonce via atomic insert-if-absent.
if (!replayStore.reserveOnce(active.principalId(), nonce)) {
    rejectRequest();
}

authorize(active.principalId(), actualRoutedResource);
executeBusinessOperationWithIdempotency();
```

**Key review point:** a solid MAC comparison helper can still be misused if `canonicalBytes` is built from a **client-supplied hash** instead of `SHA-256(actual received body bytes)`, or from `URI.getPath()` decoded differently than what the sender signed. A signature **protects only fields included in the canonical request**.

### 9.1. Duplicate Headers and HTTP/2 vs. HTTP/1.1

HTTP header names are case-insensitive, so `X-Signature` and `x-signature` share the same name. One proxy might merge duplicates while a verifier picks the first or last value.

Reviews must verify:

- The signature header has **strictly one value** at a boundary where raw headers remain visible.
- Signed headers `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, and `X-Nonce` are also unambiguous.
- Gateways do not alter header values, `+`, `/`, `=`, or whitespace outside the contract.
- Canonicalization reflects **method/public URI/body** at the right boundary when HTTP/2 is translated to HTTP/1.1.

Picking one arbitrary header and passing MAC comparison **is insufficient** if another layer uses the other header for authorization or routing.

## 10. Severity-Ordered Code Reviews: Five Illustrative Changes

### 10.1. Case A — Comparing Base64 With `String.equals`

**Before:**

```java
String expected = Base64.getEncoder().encodeToString(
        calculateHmac(secret, canonicalBytes));

return expected.equals(signatureHeader);
```

**Reviewer comment:** “`expected` is a cryptographic signature. `String.equals` has no guarantee against early exit based on tag contents. Please decode the signature under the exact Base64 contract, verify 32-byte length, and use `MessageDigest.isEqual` on raw MAC tags. Add tests for first/middle/last byte mismatches.”

**Priority:** timing hardening issue. Practical exploitability depends on threat model and measurement environment, yet the fix is small and worthwhile.

### 10.2. Case B — Accepting Client-Determined Tag Lengths

**Before:**

```java
byte[] received = Base64.getDecoder().decode(signatureHeader);
byte[] expected = calculateHmac(secret, canonicalBytes);

return MessageDigest.isEqual(
        Arrays.copyOf(expected, received.length),
        received);
```

**Reviewer comment:** “Tag length is attacker-controlled. An attacker can supply a 0-byte tag or 1-byte prefix. The V1 contract mandates **strictly 32 bytes**. Reject all truncated tags before comparing; add negative tests for 0, 1, 16, 31, and 33 bytes.”

**Priority:** **critical**, as this is a **weakened-bit authentication bypass**, not merely timing.

### 10.3. Case C — Tag Compared Properly, Body Hash Supplied by Client

**Before:**

```java
String bodyHash = request.getHeader("X-Content-SHA256");
String canonical = method + "\n" + uri + "\n" + bodyHash;

return verifyHmac(secret, canonical, signatureHeader);
```

**Reviewer comment:** “The verifier signs a hash **declared by the client** without proving that hash matches the actual received body. Recompute SHA-256 over raw body bytes, compare against the header if used by the protocol, and build the canonical string from the verified digest. Check content coding and gateway transforms.”

**Priority:** **critical content-integrity flaw**, especially when downstream executes an unbound body.

### 10.4. Case D — MAC Compared Properly, Nonce Recorded Before Verification

**Before:**

```java
if (!replayStore.reserveOnce(clientId, nonce)) {
    return false;
}

return MessageDigest.isEqual(
        calculateHmac(secret, canonicalBytes),
        receivedTag);
```

**Reviewer comment:** “Nonce and client ID are untrusted before HMAC verification. A forged request can burn valid nonces and deny legitimate requests. Verify HMAC first, resolve the authenticated principal, and then call `reserveOnce` via atomic insert-if-absent. Store failures must fail closed.”

**Priority:** DoS/replay-control impact; severity depends on nonce predictability, endpoint access, and policy.

### 10.5. Case E — Request Dictates Algorithm/Tag Length

```java
String alg = request.getHeader("X-Mac-Algorithm");
int length = Integer.parseInt(
        request.getHeader("X-Tag-Length"));

Mac mac = Mac.getInstance(alg);
byte[] expected = Arrays.copyOf(
        mac.doFinal(canonicalBytes), length);
```

**Reviewer comment:** “`alg` and `length` are unauthenticated inputs. Never let requests pick weaker algorithms or shorter tags. The server must select `HmacSHA256` and **32-byte full tags** from trusted contract version/allowlists; any protocol changes require a separate version and test vectors.”

**Priority:** potentially critical if it permits downgrading authentication strength.

## 11. Constant-Time Comparison Does Not Make the Whole Endpoint Constant-Time

Even when `MessageDigest.isEqual` is used properly, response times can still differ due to:

- **Key lookup:** nonexistent key IDs may fail upfront while existing keys compute HMAC.
- **Canonicalization:** large bodies hash slower than empty bodies; ambiguous URIs can reject early.
- **Base64 parsing:** wrong-length signatures can be rejected immediately without computing HMAC.
- **Timestamp:** expired requests typically reject before comparison.
- **Nonce store:** only requests with valid HMACs trigger nonce-store I/O.
- **Authorization:** valid clients can be rejected for missing scope/tenant permissions.
- **JIT/GC/OS:** network request latency reflects far more than tag comparison.

Not every latency difference leaks part of the **expected MAC**. However, **key existence**, principal identity, privacy, and account status may themselves require protection under a separate threat model.

### 11.1. Should We Compute Dummy HMACs for Nonexistent Key IDs?

Some systems aim to narrow timing deltas between nonexistent `keyId`s and invalid signatures for valid keys. In such cases, **dummy-key work** using a trusted configuration can be considered to avoid leaking client/key existence via timing.

Yet this is a **threat-model and product decision**:

- Never use a dummy key to “create a principal” or accept a request.
- Never derive fake secrets from attacker-supplied inputs.
- Never assume one dummy HMAC branch makes the entire request path constant-time.
- Enforce rate limits, low-disclosure error responses, monitoring, and DoS risk reviews.

This lesson focuses on **MAC comparison given a fixed-length expected tag**. Do not add dummy-key complexity merely to satisfy a superficial checklist.

### 11.2. Wrong Length Is a Public-Format Error, Not a MAC-Prefix Leak

If a server rejects a 2-character string faster than a 44-character string, that is not inherently a **leak of HMAC contents**; the signature length sent by the client is already observable data.

What must be avoided is **two 32-byte candidates sharing valid format** having comparison times that shift systematically with **how many leading bytes match the expected MAC**. That is the sensitive property the chosen comparison primitive mitigates.

## 12. Testing With an Independent Golden Vector

A golden vector lets reviewers verify three layers cleanly: **HMAC computation**, **encoding**, and **comparison**. We can use a known HMAC-SHA-256 test vector from public test data:

```text
Key:
20 bytes, each byte equal to 0x0b

Message (ASCII):
Hi There

Expected HMAC-SHA-256 (32-byte hex):
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7

Expected padded Basic Base64:
sDRMYdjbOFNcqK/OrwvxK4gdwgDJgz2nJuk3bC4yz/c=
```

Because the tag is 32 bytes, Base64 has **44 characters with exactly one trailing `=`**. These key/message values are solely **public test vectors**; never use them as production secrets.

### 12.1. JUnit 5 Test Suite

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import org.junit.jupiter.api.Test;

class HmacTagComparisonV1Test {
    private static final byte[] KEY = new byte[20];
    private static final byte[] MESSAGE =
            "Hi There".getBytes(StandardCharsets.US_ASCII);

    private static final String EXPECTED_B64 =
            "sDRMYdjbOFNcqK/OrwvxK4gdwgDJgz2nJuk3bC4yz/c=";

    static {
        Arrays.fill(KEY, (byte) 0x0b);
    }

    @Test
    void matchesIndependentGoldenVector() throws Exception {
        byte[] expectedRaw =
                HexFormat.of().parseHex(
                  "b0344c61d8db38535ca8afceaf0bf12b"
                + "881dc200c9833da726e9376c2e32cff7");

        assertArrayEquals(expectedRaw,
                HmacTagComparisonV1.calculate(KEY, MESSAGE));
        assertEquals(EXPECTED_B64,
                HmacTagComparisonV1.sign(KEY, MESSAGE));
        assertTrue(HmacTagComparisonV1.verify(
                KEY, MESSAGE, EXPECTED_B64));
    }

    @Test
    void mismatchesAtFirstMiddleAndLastByteFail()
            throws Exception {
        byte[] original = Base64.getDecoder().decode(EXPECTED_B64);

        for (int position : new int[] {0, 15, 31}) {
            byte[] changed = original.clone();
            changed[position] ^= 0x01;
            String candidate =
                    Base64.getEncoder().encodeToString(changed);

            assertFalse(HmacTagComparisonV1.verify(
                    KEY, MESSAGE, candidate),
                    "Changed byte at position " + position);
        }
    }

    @Test
    void rejectsMissingPaddingAndWrongAlphabet()
            throws Exception {
        assertFalse(HmacTagComparisonV1.verify(
                KEY, MESSAGE,
                EXPECTED_B64.substring(0, EXPECTED_B64.length() - 1)));

        String urlSafe = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(
                    Base64.getDecoder().decode(EXPECTED_B64));
        assertFalse(HmacTagComparisonV1.verify(
                KEY, MESSAGE, urlSafe));
    }

    @Test
    void rejectsTruncatedAndMalformedTags()
            throws Exception {
        byte[] raw = Base64.getDecoder().decode(EXPECTED_B64);
        for (int size : new int[] {0, 1, 16, 31, 33}) {
            byte[] supplied = Arrays.copyOf(raw, size);
            String candidate =
                    Base64.getEncoder().encodeToString(supplied);

            assertFalse(HmacTagComparisonV1.verify(
                    KEY, MESSAGE, candidate),
                    "Wrong raw tag length " + size);
        }

        assertFalse(HmacTagComparisonV1.verify(
                KEY, MESSAGE, ""));
        assertFalse(HmacTagComparisonV1.verify(
                KEY, MESSAGE, EXPECTED_B64 + "="));
    }

    @Test
    void changedCanonicalMessageFails() throws Exception {
        byte[] changed = "Hi there"
                .getBytes(StandardCharsets.US_ASCII);

        assertFalse(HmacTagComparisonV1.verify(
                KEY, changed, EXPECTED_B64));
    }
}
```

These snippets require **Java 17+** and **JUnit 5**. Per the STEP 4 documentation task, they are provided as learning illustrations; Gradle/tests and specialized Content QA have not been run on them.

**Note on timing tests:** the assertions above verify **logical and format correctness**, **not** constant-time execution on a real CPU. Timing properties must rest on API contracts, code review, JDK versions, and proper side-channel evaluation.

### 12.2. Negative Test for “Noncanonical Pad Bits”

A permissive decoder can accept a Base64 signature with **nonzero pad bits** and decode it into the same raw tag. To guarantee canonical format, the utility verifies `re-encode equality`.

Reviews should require a test that **constructs a variant string by flipping pad bits in the final data character**, such that a decoder returns identical raw bytes yet `verify` **rejects** it as noncanonical Base64.

Never use `String.equals` on expected MAC text to “fix” this; this is a **Base64 format check**, separate from raw MAC comparison at the end.

## 13. Measuring Time: What to Do and What Never to Claim

A review may receive the request: “Write a unit test proving constant-time.” Respond carefully, since timing depends on the system and is noisy.

**Do not write:**

```java
long t1 = System.nanoTime();
verify(secret, canonical, wrongAtFirstByte);
long dt1 = System.nanoTime() - t1;

long t2 = System.nanoTime();
verify(secret, canonical, wrongAtLastByte);
long dt2 = System.nanoTime() - t2;

assertEquals(dt1, dt2); // WRONG: measured times cannot be expected to match.
```

Even one measurement is skewed by JIT warmup, GC, thread scheduling, CPU frequency scaling, caches, and background work. Even across 100 runs, claiming “no timing leak” remains unjustified.

**A more meaningful workflow:**

1. Perform static review confirming **no early exits driven by expected MAC contents** in team-owned code.
2. Use `MessageDigest.isEqual` or an equivalent primitive maintained by a security library.
3. Enforce full tag length before comparison.
4. Test functional correctness with mismatches at start/middle/end; assert all **fail**, never asserting equal nanoseconds.
5. If high-assurance side-channel evaluation is required, use sound benchmarking methodology (warmup, many samples, statistics, fixed CPU conditions) spanning JVM/CPU/provider/deployment.
6. Never log real secrets/tags and never interpret high-jitter network measurements as proof of “strictly constant-time.”

This document **does not require running benchmarks**; it serves as a review guide.

### 13.1. Constant-Time Does Not Mean Strictly Fixed Wall-Clock Time

A comparison algorithm may execute identical steps regardless of **two fixed-length tags’ contents**, while total wall-clock time still varies with the environment. Phrase outcomes accurately:

- **Accurate:** “Replaced early-exit-prone comparison with `MessageDigest.isEqual` over two 32-byte tags, backed by length/encoding/tampering unit tests.”
- **Inaccurate:** “The endpoint always responds in exactly N microseconds.”
- **Inaccurate:** “Since `MessageDigest.isEqual` is used, zero timing side channels remain.”

## 14. Review Key Rotation and Secret Selection Too

In HMAC request authentication, servers commonly select secrets by `X-Client-Id` + `X-Key-Id`. Beyond comparison, review:

- **Client ID/key ID prior to HMAC are unauthenticated lookup inputs.** Never establish a principal from headers before the MAC matches.
- Resolvers must return only **keys belonging to that client** within their valid lifecycle.
- **Revoked keys** must never pass even if the comparison matches.
- During key rotation with two simultaneously valid keys, policy selects the exact key by ID; never scan all secrets indefinitely or fall back to a revoked key.
- Never let clients pick `HmacMD5`, arbitrary truncated lengths, or `Base64URL` if disallowed by the protocol version.
- `Mac` is stateful; never share a mutable instance across concurrent requests or key IDs.
- Never log secrets or key material; protect memory handling and traces.

### 14.1. Comparing Key IDs vs. Secrets Are Two Different Operations

`String.equals` on a key ID or algorithm/version **compares public identifiers/configuration**, not an expected MAC. While you must still check for **key-existence oracles** if sensitive, do not mechanically replace every `equals` in the application with `MessageDigest.isEqual`.

Reviews should ask: **What value is being compared?** Is it a **cryptographic tag an attacker is trying to guess**, or merely public input undergoing validation?

## 15. Review Timestamp, Nonce, and Authorization After MAC

A path with proper comparison can still fail if:

```java
if (MessageDigest.isEqual(expectedTag, receivedTag)) {
    return processPayment(); // Missing timestamp/nonce/authz.
}
```

A valid HMAC **does not stop replay**. Copies of a signed request share identical expected and received tags. After comparison, require:

1. **Signed timestamp** checked within the acceptance window.
2. **Signed nonce**, formatted with contract-compliant entropy.
3. **Shared replay store** with atomic insert-if-absent; reserve the nonce **only after** MAC succeeds.
4. Nonce TTL covering the entire window during which the timestamp can still be accepted, including future skew.
5. **Key rotation**: the request’s key remains valid per policy.
6. **Authorization** scoped by authenticated principal and target resource.
7. **Idempotency** for retryable business operations like creating payments.

Reviewers should inspect ordering across the actual **call graph**, not merely inside a helper:

```text
parse -> canonicalize -> compute MAC -> compare
     -> authenticated principal -> reserve nonce
     -> authorization -> business/idempotency
```

Format checks and timestamp prechecks may run early to save work, but never **record nonces, execute business logic, or grant permissions** for a request whose MAC is unverified.

### 15.1. Do We Need Constant-Time Comparison for Nonces Against Replay Keys?

**Different threat model.** Comparing nonces in a replay store mainly requires **uniqueness, atomicity, consistency, and TTL**, not hiding a 256-bit secret MAC. Nonces can be public; the main risk is **a replay being accepted twice**, not guessing nonce prefixes.

Avoid conflating “constant-time comparison” with optimizing every string comparison in the system. Apply **the right control to the right risk**.

## 16. Reviewing a Real PR: Order and Required Evidence

When reviewing a PR touching verification code, follow this sequence.

### 16.1. Confirm the Contract First

Require documentation stating **algorithm, tag length, Base64 variant, padding policy**, canonical request components, version, key policy, and timestamp/nonce scope. Never accept a vague description like “compute HMAC and compare” when missing details could cause client/server divergence.

### 16.2. Locate Every Tag Comparison Point

Search for `X-Signature`, `Base64.decode`, `Mac.doFinal`, `Arrays.equals`, `String.equals`, `MessageDigest.isEqual`, `compareTo`, and custom helpers. Check whether the application has **multiple verification paths** such as HTTP filters, admin endpoints, webhooks, or batch jobs.

Fixing one path to use `MessageDigest.isEqual` while leaving a fallback path on `String.equals` **fails review**.

### 16.3. Trace Inputs Backward

From the `compare` call, trace backward:

- **Which secret** computed the expected tag, and is it still valid?
- Were canonical bytes built from **the actual received HTTP request** or a separately parsed/serialized object?
- Were any critical fields omitted from the signature?
- Was Base64 input `trim`med, `replace`d, MIME-decoded, or allowed to be short?
- Could duplicate headers let the verifier and business layer read two different values?
- Does the gateway rewrite method/path/body or strip signature padding?

### 16.4. Trace Outcomes Forward

After MAC matches:

- Are timestamp and nonce checked?
- Is the nonce reserved atomically in a shared store?
- Does replay-store failure fail closed?
- Is authorization enforced using the **authenticated principal**?
- Is idempotency enforced on side-effecting requests?
- Can any exception, null, or unexpected branch **fall into the success path**?

### 16.5. Require Test Evidence

A solid PR should include:

| Evidence | Why Needed? |
| --- | --- |
| Golden raw HMAC vector | Catches wrong secret/message/algorithm |
| Base64 format tests | Catches missing padding, URL alphabet, invalid pad bits |
| Tag length tests | Blocks 0/1/16/31/33-byte bypasses |
| First/middle/last mismatches | Proves all three fail |
| Canonicalization fixtures | Verifies method/URI/headers/body byte-for-byte |
| HTTP duplicate-header tests | Catches parser/gateway ambiguity |
| Anti-replay concurrency tests | Blocks duplicate nonces across multiple instances |
| Key rotation tests | Ensures revoked keys are rejected |
| Authorization tests | Valid HMAC never grants blanket permissions |
| Error-path tests | Exceptions/timeouts never fail open |

## 17. Direct Code-Review Checklist

Use this checklist when commenting on PRs; every item needs code or test evidence.

- [ ] **Expected MAC** is computed with `HmacSHA256` from exact canonical bytes and an active secret.
- [ ] Contract pins **full 32-byte tag**; inputs never dictate compared length.
- [ ] Input signature decodes from **padded Basic Base64** per version.
- [ ] `X-Signature` and signed headers require **strictly one value**, rejecting ambiguous duplicates/merges.
- [ ] Base64 input has **exact 44 characters**, decodes to 32 bytes, and passes **canonical re-encoding**.
- [ ] The HMAC decision uses **`MessageDigest.isEqual(expected32, received32)`**, not `String.equals`, `Arrays.equals`, prefix checks, or custom early-exit loops.
- [ ] No fallbacks for short tags, unpadded strings, weaker algorithms, or revoked keys unless contracted.
- [ ] `Mac` instances do not share mutable state across concurrent requests/key IDs.
- [ ] Canonical request protects method, public URI, signed headers, timestamp, nonce, and body/body hash.
- [ ] Server **computes body hash itself from actual received body bytes**; never trusts unverified client-supplied digests.
- [ ] Timestamp has clear format and window; nonce is HMAC-signed and reserved **after successful comparison**.
- [ ] Replay store uses **atomic insert-if-absent**, sufficient TTL, and fails closed on errors.
- [ ] Key resolver provides secrets only for valid matching principal/key IDs.
- [ ] Authorization and idempotency run after authentication on actual target resources.
- [ ] Responses/logs never expose secrets, raw expected HMACs, sensitive detailed oracles, or full signed requests in production.
- [ ] Golden vectors and negative tests exist; no single timing benchmark used to claim “absolute security.”
- [ ] Gateways/proxies preserve canonical values relied on by sender and verifier, or define a clear verification boundary.

**Workflow tip:** reviewers should state **code location, risk, reproduction condition, requested change, and missing tests**. E.g., “`Arrays.equals` on raw HMAC—replace with `MessageDigest.isEqual`” is far more actionable than a generic “crypto insecure” label.

## 18. Exercises: Spot the Bugs in Six Snippets

### Exercise 1 — Base64 Strings

```java
String expected = Base64.getEncoder().encodeToString(
        computeHmac(secret, canonicalBytes));
return expected.equals(receivedHeader);
```

Identify what is being compared and propose a fix per the **full 32-byte HMAC-SHA-256, padded Basic Base64** contract.

### Exercise 2 — Good Primitive, Wrong Length

```java
byte[] received = Base64.getDecoder().decode(header);
byte[] expected = computeHmac(secret, canonicalBytes);
return MessageDigest.isEqual(
        Arrays.copyOf(expected, received.length), received);
```

Why can calling `MessageDigest.isEqual` **still lead to a bypass**? List at least three test cases.

### Exercise 3 — Raw Bytes With Early Exit

```java
for (int i = 0; i < 32; i++) {
    if (expected[i] != received[i]) return false;
}
return true;
```

What happens when mismatches occur at byte 0, byte 15, and byte 31? Which primitive should replace this?

### Exercise 4 — Skipping the Body

```java
String suppliedDigest = request.getHeader("X-Body-SHA256");
String canonical = method + "\n" + uri + "\n" + suppliedDigest;
return verifyHmac(secret, canonical, signatureHeader);
```

Why does this snippet authenticate a client-declared hash without **proving the received body is protected**?

### Exercise 5 — Valid Comparison, Missing Replay Defense

```java
if (!MessageDigest.isEqual(expected, received)) {
    return false;
}
return true; // Proceed straight to business logic.
```

Analyze the risk if the exact same request is sent twice within 10 seconds. Propose timestamp, nonce, atomic replay store, and authorization checks.

### Exercise 6 — Gateway With Two Signature Headers

```http
X-Signature: <valid-signature>
x-signature: <different-signature>
```

The gateway merges both values and the backend picks one element. Can you conclude “safe because the backend uses `MessageDigest.isEqual`”? Why or why not?

### Suggested Answers

1. Comparing expected Base64 Strings is unsuitable for MACs; strictly decode, enforce 32 bytes, and use `MessageDigest.isEqual` on raw tags.
2. Attackers control how many MAC bytes are checked; 0-byte tags can cause empty comparisons, 1-byte tags are trivial to guess, 16-byte tags violate full V1. Test lengths 0, 1, 16, 31, and 33.
3. The loop runs until the mismatch index and exits; replace with the JDK’s digest-comparison primitive on fixed-length tags.
4. The server must compute `SHA-256(raw body bytes)` itself rather than trusting an unverified `X-Body-SHA256`.
5. HMAC remains valid on replays; signed timestamps and **signed nonces** must be verified, nonces atomically reserved post-MAC, and authorization plus idempotency enforced.
6. No. Duplicate headers create ambiguity across gateway, verifier, and downstream; reject duplicates at ingress before selecting any value.

## 19. Summary

**Reviewing comparisons in HMAC HTTP authentication is more than swapping one `equals` call.** First confirm **expected MAC vs. supplied MAC are compared**, distinguish raw tags from Base64 text, pin **algorithm/tag length/encoding**, and reject truncated tags or out-of-contract fallbacks.

In **Java 17**, the standard pattern is: validate headers and Base64 format strictly, decode to **exactly 32 bytes**, compute HMAC-SHA-256 from **actual received canonical request bytes**, and use **`MessageDigest.isEqual`** on **two fixed-length raw tags**. This mitigates early-exit leaks based on **tag content**, yet does not turn the whole endpoint into strictly constant-time execution.

Finally, a sound verifier still needs **timestamp and nonce replay protection, key rotation, consistent canonical method/URI/headers/body across proxies/gateways, fail-closed error handling, and independent authorization**. The best review evidence combines **clear contracts, zero early exits on expected MACs, golden vectors, negative tests, integration tests, and trust-boundary analysis**—not just a safe-sounding equality method.

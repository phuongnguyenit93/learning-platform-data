# Timing Attacks When Comparing HMAC Signatures in HTTP Request Authentication

> **Chapter:** Constant-time comparison  
> **Topic:** Timing attack  
> **Module Scope:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — Designing HTTP request authentication with HMAC using a shared secret and a canonical request protecting the method, URI, headers, or body. Learners practice signature verification, replay protection with timestamp/nonce, key rotation, proxy/gateway testing, and distinguishing authentication from authorization.

## 1. What Is a Timing Attack and Why Does It Relate to HMAC?

A **timing attack** is a form of **side-channel attack**: an adversary infers information from the time a program takes to respond or perform an operation, rather than reading the secret value directly. In HMAC-based HTTP authentication, the critical point to watch is **comparing the HMAC tag the server just computed** with **the tag sent by the client**.

A typical HMAC HTTP request follows this flow:

~~~text
HTTP Request
  method + path/query + signed headers + raw body
                |
                v
        Canonical request bytes
                |
    secret key + HMAC-SHA-256
                |
                v
      expectedTag = 32 bytes
                |
                +---- compare ---- receivedTag = decode(X-Signature)
                                      |
                                      v
                               accept or reject
~~~

The HMAC computation itself can be mathematically sound while the application still leaks information through **how the two tags are compared**. A careless comparison statement may stop as soon as it sees the first differing byte. When that happens, execution time can depend on **the position of the first mismatched byte**, which depends on the expected tag that the attacker does not know.

**Key takeaway:** use a comparison suited for fixed-length cryptographic data, rather than writing an early-exit loop or an arbitrary string comparison. However, “comparing tags in time with minimal data dependence” does **not** mean the entire HTTP endpoint has completely constant response latency.

### 1.1. A Minimal Example

Suppose the expected tag (shortened for observation, **not production HMAC-SHA-256 length**) is:

~~~text
Expected: [A1 B2 C3 D4]
Input 1:  [00 B2 C3 D4]   -> differs at byte 1
Input 2:  [A1 00 C3 D4]   -> differs at byte 2
Input 3:  [A1 B2 C3 00]   -> differs at byte 4
~~~

If the comparator scans from left to right and executes `return false` upon encountering a differing byte:

~~~text
Input 1: checks 1 byte then stops
Input 2: checks 2 bytes then stops
Input 3: checks 4 bytes then stops
~~~

This step count depends on **the length of the prefix matching the expected tag**. In principle, if an attacker can send many arbitrary signatures and measure a sufficiently accurate timing signal over many trials, they could exploit that signal as a **timing oracle**.

With a full 32-byte HMAC-SHA-256 tag and an Internet API subject to jitter, rate limits, and anti-replay, practical exploitation can be very difficult. That does **not make early-exit comparison a safe design**. The flaw can become more dangerous in an internal network, local process, with truncated tags, or on an endpoint with very stable latency.

### 1.2. Learning Objectives

After this lesson, learners can:

1. Describe a timing side channel and explain why **early-exit comparison** can leak the position of the first differing byte.
2. Distinguish **constant-time comparison of tags** from **constant-time behavior of the entire request verifier**.
3. Properly use `MessageDigest.isEqual` in Java 17 to compare **two fixed-length byte array tags**.
4. Verify a **full 32-byte** HMAC-SHA-256 signature after strict Base64URL decoding; reject truncated tags, non-canonical encodings, and duplicate signed headers.
5. Design a canonical request binding method, URI, headers, body digest, client ID/key ID, audience, timestamp, and nonce.
6. Write tests demonstrating early exit **by comparison count**, without relying on a noisy timing benchmark.
7. Analyze other timing oracles from key lookup, parsing, path rewrites, error responses, and key rotation.
8. Combine HMAC comparison with replay protection, gateway testing, and authorization on actual resources.

## 2. Threat Model: What Can an Attacker Measure?

A timing attack does not require the attacker to see the shared secret or expected tag. An attacker can typically:

- Send requests to an API and freely choose bytes of `X-Signature`, path, query, or body.
- Observe **response times**, HTTP status codes, or behavioral differences.
- Resend many requests or take repeated measurements within policy and network environment limits.
- Observe signals with less jitter than the public Internet if located close to the server.

An attacker does **not automatically** have visibility into CPU cycles or control over network jitter. Risk severity should be distinguished by boundary:

| Environment | Timing Channel Characteristics | How to Handle |
|---|---|---|
| In-process function call | Operation-count signals can be clearer | Do not let tag comparison exit early |
| Another process on the same machine | Cache, scheduler, and shared resources add noise but also open side channels | Use primitives designed for cryptographic data |
| Low-latency internal network | Easier to collect repeated samples | Constant-time tag compare, rate limits, and oracle control |
| Internet via CDN/TLS/gateway | Jitter, retries, caching, load balancing present | Do not rely on jitter to mask flaws; test end-to-end |
| Single-use nonce API | Harder to replay an identical request | Still require constant-time; attacker can craft new requests if endpoint access is allowed |

What matters is that **a concrete attack path must exist**. A malformed request may be rejected before reaching HMAC, whereas a well-formed request with an invalid tag may reach the comparison. The threat model must state which fields the attacker controls, how many attempts they get, and where the signal is measured.

### 2.1. Does “Knowing a Prefix of the Tag” Mean Knowing the Secret?

No. If a real timing oracle leaks the expected tag of **a fixed message**, leaking that tag **does not directly recover the HMAC secret**. However, if the attacker can construct a valid tag for a useful request before the timestamp/nonce expires, they can attempt to forge **that request**. Exploitation conditions typically depend on query count, signal quality, replay policy, and message stability.

Do not conclude that “with 256-bit HMAC, timing attacks are impossible,” nor claim that “measuring RTT alone suffices to extract a 32-byte tag.” Both statements ignore the very specific conditions of the oracle and deployment environment.

## 3. Why Is Early-Exit Comparison Dangerous?

### 3.1. Vulnerable Comparison Code

Example **not to be used in real authentication**:

~~~java
static boolean insecureEquals(byte[] expected, byte[] received) {
    if (expected.length != received.length) {
        return false;
    }
    for (int i = 0; i < expected.length; i++) {
        if (expected[i] != received[i]) {
            return false; // Stops immediately at the first differing byte.
        }
    }
    return true;
}
~~~

With a 32-byte tag, if the first byte differs, the loop may execute only once; if the first 31 bytes match, it must run many more iterations before returning false. In an environment with a sufficiently strong timing oracle, this difference can leak information about the expected tag.

### 3.2. “DIY Fixes” That Still Carry Risk

Some commonly seen approaches:

~~~java
// Do not use as the default security solution:
return Arrays.equals(expected, received);

// Do not use for MAC verification because it compares Strings:
return expectedHex.equals(receivedHex);

// Do not write a custom loop and claim it is constant-time:
int diff = 0;
for (int i = 0; i < expected.length; i++) {
    diff |= expected[i] ^ received[i];
}
return diff == 0;
~~~

- `Arrays.equals` or `String.equals` are value-comparison APIs and **make no security guarantee that execution time is independent of the differing byte/character position**.
- A loop accumulating `diff` does not self-prove constant-time execution across all JITs, compilers, architectures, and **differing lengths**.
- A hand-rolled comparator can accidentally introduce a `break` branch, unsafe indexed access, or content-dependent timing logic.
- Comparing hex/Base64 strings also mixes **encoding canonicality** with MAC byte comparison.

**Recommendation for Java 17:** use `MessageDigest.isEqual(expectedBytes, receivedBytes)` after verifying **exact 32-byte length**, instead of inventing a custom “constant-time” function.

### 3.3. Understanding the Exact Guarantee of the Java API

`MessageDigest.isEqual(byte[], byte[])` is designed by the Java API to compare digests/tags such that computation time **does not depend on the byte contents** of the arrays under the conditions described by the API. However, the implementation may depend on **array length** and platform/JDK; distinguish carefully:

~~~text
Guarantee we need:
   Both valid tags are 32 bytes long.
   Comparison time does not reveal the first differing byte position.

Do not overgeneralize:
   All of verify() always takes the exact same number of nanoseconds.
   Invalid-format requests take the same time as valid requests.
   Key lookup/serialization/nonce store have no side channels.
~~~

A request with a 4-byte signature can be rejected immediately during validation. **Signature length is public data sent by the attacker**, so rejecting early on wrong length does not leak the expected MAC prefix. What must be avoided is **a branch dependent on expected tag contents** when comparing two tags that already have valid lengths.

## 4. Designing HMAC-SHA-256 Tag Comparison Rules

In this module, assume the sample contract:

~~~text
Algorithm:            HmacSHA256
MAC length:           32 bytes (256 bits), NO truncation
Signature transport:  Base64URL without padding
Encoded length:       43 ASCII characters
Header name:          X-Signature
Header multiplicity:  Exactly one field value
MAC comparison:       MessageDigest.isEqual(expected32, received32)
~~~

### 4.1. Why Is Base64URL 43 Characters Long?

For a 32-byte HMAC:

~~~text
32 bytes = 256 bits
Base64URL: ceil(256 / 6) = 43 characters without padding
Standard Base64 with padding: 44 characters
Hex: 64 characters
~~~

These are merely **representations** of the same 32-byte tag. Do not compare a 43-character tag with a 64-character expected hex string, and do not let clients arbitrarily choose the algorithm or encoding.

### 4.2. Strict Decoding Before Comparison

The contract should specify:

1. Reject requests missing `X-Signature` or containing **multiple** `X-Signature` headers.
2. Reject headers containing CR/LF/control characters, non-ASCII Unicode, or comma-joined values.
3. Accept strictly **43 characters** from the alphabet `[A-Za-z0-9_-]`; **no `=` padding**.
4. Use `Base64.getUrlDecoder()`; the decoded result must be **32 bytes**.
5. Re-encode using `Base64.getUrlEncoder().withoutPadding()` and require **exact equality with the input string**.
6. Do not fall back to `Base64.getDecoder()`, `HexFormat.parseHex()`, or MIME decoders if the contract only supports unpadded Base64URL.
7. Recompute the HMAC from **canonical request bytes at the right trust boundary**, and compare tag bytes with `MessageDigest.isEqual`.

The re-encode step matters because **pad bits** in the final Base64URL character must be 0. For a 32-byte tag, the final character has **two low bits carrying no data**; a decoder that accepts nonzero pad bits could decode two different strings into the same 32 bytes. Round-tripping blocks this non-canonical representation.

### 4.3. Do Not Compare a Prefix or Truncated Tag

Avoid:

~~~java
// Wrong: comparing only a prefix or a client-requested byte count.
int len = received.length;
return MessageDigest.isEqual(
        Arrays.copyOf(expected, len), received);
~~~

If an attacker sends a very short tag and the server accepts a prefix comparison, forgery difficulty drops from 256 bits to very few bits. **Always confirm the received tag is exactly 32 bytes** and compare the full tag under this contract.

A protocol using truncated HMAC can be valid if it **fixes** a sufficiently strong length and is properly designed; never turn a full HMAC into “client-chosen length.”

### 4.4. Asking the Right Questions About Timing

| Condition | Should You Force Identical Timing? | Reason |
|---|---|---|
| Malformed tag, not 32 bytes | No need to run dummy HMAC just to hide public format | Format is public |
| 32-byte tag with wrong first/last byte | **Yes, do not leak mismatch position** | Expected tag content is non-public |
| 0-byte or 1 MB raw body | Cannot inherently be equal time | SHA-256 hashing takes time proportional to byte count |
| Different client/key IDs | Evaluate lookup side channels | Key store access time may vary |
| Used vs. unused nonce | Timing and response may differ | Replay policy, does not necessarily leak secret |
| Authorization for different resources | Not inherently constant-time | Requires policy, anti-enumeration, and leakage controls per threat model |

## 5. HMAC Request Authentication Has Multiple Boundaries Beyond Tag Comparison

A proper pipeline is not simply:

~~~text
expected = HMAC(secret, bytes)
return MessageDigest.isEqual(expected, received)
~~~

Instead, it is:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway/Proxy
    participant V as HMAC Verifier
    participant K as Key Store
    participant N as Atomic Nonce Store
    participant A as Authorization
    C->>C: Build canonical bytes, HMAC, and Base64URL
    C->>G: HTTP + X-Signature + keyId + timestamp + nonce
    G->>V: Request at verification point
    V->>V: Check framing, header count, and tag format
    V->>K: Look up key by clientId/keyId/audience
    K-->>V: Key state + proper secret
    V->>V: Validate timestamp and canonical request
    V->>V: HmacSHA256 and isEqual 32-byte tags
    V->>N: Reserve nonce after valid MAC
    N-->>V: Success/already used
    V->>A: Authenticated principal + parsed request
    A->>A: Check action/resource/tenant
~~~

### 5.1. Canonicalization Must Be Stable

An illustrative signing contract variant `hmac-timing-v1` consists of **10 lines**:

| Line | Component | Rule |
|---|---|---|
| 1 | Version | Literal `hmac-timing-v1` |
| 2 | Audience | Literal `payments-api-production` |
| 3 | Method | `POST` matching the actual method |
| 4 | Raw target | `/v1/transfers?mode=check` or `?mode=commit` |
| 5 | Content-Type | `application/json` |
| 6 | Client ID | `X-Client-Id` |
| 7 | Key ID | `X-Key-Id` |
| 8 | Timestamp | `X-Timestamp`, Unix epoch seconds |
| 9 | Nonce | `X-Nonce`, unpadded Base64URL of 16 CSPRNG bytes |
| 10 | Body digest | Lowercase hex SHA-256 of **raw request body bytes** |

Lines are joined with LF (`\n`), with no trailing LF; the string is encoded as UTF-8. HMAC-SHA-256 is computed over the canonical bytes using the 32-byte secret for the matching client/key/audience. The signature carries the unpadded Base64URL tag **outside** the canonical string (avoiding self-reference).

Example:

~~~http
POST /v1/transfers?mode=check HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <base64url-hmac-sha256>

{"transferId":"t-42","amount":150000}
~~~

Canonical string:

~~~text
hmac-timing-v1
payments-api-production
POST
/v1/transfers?mode=check
application/json
merchant-17
key-2026-11
1795824000
b75sZVQmhTBcfnX-bNbGqw
<sha256-hex-of-raw-body>
~~~

The last line is a **placeholder**: the actual digest must be computed from the received bytes. For an empty body, the SHA-256 digest is:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

This is strictly a **learning contract** for illustration; it is not automatically compatible with RFC 9421 or third-party HMAC APIs. A real contract must also specify path/query percent-encoding, duplicate signed headers, body encoding, method overrides, and host/audience.

### 5.2. A Wrong Canonical Request Cannot Be Fixed by Constant-Time Comparison

If the client signs path `/v1/transfers?mode=check` but the gateway rewrites it to `/v1/transfers?mode=commit`, the backend’s expected HMAC will differ. Even if `MessageDigest.isEqual` is used properly, verification will still **fail**—and **must fail** when the request has been altered.

Similarly, if the policy layer sees one query/path while the router processes another due to normalization, a valid MAC does not prove valid authorization. Constant-time comparison **does not cure** canonicalization flaws, HTTP parameter pollution, or method confusion.

## 6. Java 17: Prefix Comparison Flaw and Safe Verification

The following Java code is written to **run standalone on JDK 17+** without Gradle, Spring, or external libraries. It has two parts:

- **Safe step-count experiment:** `prefixComparisons` simulates how many bytes an early-exit comparison reads before returning false. It is not a network timing exploit program.
- **Verifier core:** strict unpadded Base64URL, full 32-byte HMAC-SHA-256, `MessageDigest.isEqual`, canonical request, along with tampering unit tests and the standard RFC 4231 HMAC vector.

### 6.1. Complete Source Code

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TimingSafeHmacDemo {
    private static final String ALGORITHM = "HmacSHA256";
    private static final String VERSION = "hmac-timing-v1";
    private static final String AUDIENCE = "payments-api-production";

    private TimingSafeHmacDemo() {}

    public record Request(
            String method, String rawTarget, String contentType,
            String clientId, String keyId, String timestamp,
            String nonce, byte[] rawBody) {
        public Request {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing body bytes");
            }
            rawBody = rawBody.clone();
        }
        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    // ONLY illustrates the problem: comparison count depends on matching prefix.
    // NEVER use as a production verifier.
    public static int prefixComparisons(
            byte[] expected, byte[] candidate) {
        if (expected.length != candidate.length) return 0;
        for (int i = 0; i < expected.length; i++) {
            if (expected[i] != candidate[i]) return i + 1;
        }
        return expected.length;
    }

    private static byte[] changedAt(byte[] input, int index) {
        byte[] result = input.clone();
        result[index] ^= 1;
        return result;
    }

    private static String asciiField(String input, int max) {
        if (input == null || input.isEmpty() || input.length() > max
                || input.chars().anyMatch(c -> c < 0x21 || c > 0x7E)) {
            throw new IllegalArgumentException("Bad signed field");
        }
        return input;
    }

    private static String canonicalContentType(String input) {
        if (input == null || input.length() > 128
                || input.chars().anyMatch(
                        c -> (c < 0x20 && c != '\t') || c > 0x7E)) {
            throw new IllegalArgumentException("Bad Content-Type");
        }
        String text = input.trim().toLowerCase(Locale.ROOT);
        if (!"application/json".equals(text)) {
            throw new IllegalArgumentException("Unsupported media type");
        }
        return text;
    }

    public static byte[] canonicalBytes(Request request)
            throws GeneralSecurityException {
        if (request == null || !"POST".equals(request.method())) {
            throw new IllegalArgumentException("Unsupported method");
        }
        String target = asciiField(request.rawTarget(), 2048);
        if (!target.matches(
                "/v1/transfers\\?mode=(?:check|commit)")) {
            throw new IllegalArgumentException("Unsupported raw target");
        }
        String client = asciiField(request.clientId(), 64);
        String keyId = asciiField(request.keyId(), 64);
        String time = asciiField(request.timestamp(), 20);
        String nonce = asciiField(request.nonce(), 24);
        if (!client.matches("[A-Za-z0-9_-]+")
                || !keyId.matches("[A-Za-z0-9_-]+")
                || !time.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Bad metadata");
        }
        final byte[] nonceBytes;
        try {
            nonceBytes = Base64.getUrlDecoder().decode(nonce);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid nonce", ex);
        }
        if (nonceBytes.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(nonceBytes).equals(nonce)) {
            throw new IllegalArgumentException("Non-canonical nonce");
        }
        byte[] body = request.rawBody();
        if (body.length > 64 * 1024) {
            throw new IllegalArgumentException("Body too large");
        }
        String bodyHex = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        String canonical = String.join("\n",
                VERSION, AUDIENCE, request.method(), target,
                canonicalContentType(request.contentType()),
                client, keyId, time, nonce, bodyHex);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] mac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        if (secret == null || secret.length == 0
                || canonical == null) {
            throw new IllegalArgumentException("Invalid HMAC input");
        }
        Mac engine = Mac.getInstance(ALGORITHM);
        engine.init(new SecretKeySpec(secret, ALGORITHM));
        return engine.doFinal(canonical);
    }

    public static String sign(Request request, byte[] secret)
            throws GeneralSecurityException {
        if (secret == null || secret.length != 32) {
            throw new IllegalArgumentException("32-byte test secret needed");
        }
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(mac(secret, canonicalBytes(request)));
    }

    public static byte[] decodeTagStrict(List<String> fields) {
        // The HTTP adapter must reject duplicate field occurrences
        // before processing if a proxy merged or dropped details.
        if (fields == null || fields.size() != 1) {
            throw new IllegalArgumentException(
                    "Exactly one X-Signature required");
        }
        String encoded = fields.get(0);
        if (encoded == null
                || !encoded.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException(
                    "Expected 43 Base64URL no-padding chars");
        }
        final byte[] decoded;
        try {
            decoded = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid Base64URL", ex);
        }
        if (decoded.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(decoded).equals(encoded)) {
            throw new IllegalArgumentException(
                    "Wrong length or non-canonical tag");
        }
        return decoded;
    }

    // This is ONLY the CORE: excludes key lookup/clock/nonce/authorization.
    public static boolean verifyMac(
            Request request, byte[] secret, List<String> fields)
            throws GeneralSecurityException {
        if (secret == null || secret.length != 32) return false;
        final byte[] received;
        try {
            received = decodeTagStrict(fields);
        } catch (IllegalArgumentException invalid) {
            return false;
        }
        final byte[] expected;
        try {
            expected = mac(secret, canonicalBytes(request));
        } catch (IllegalArgumentException invalidRequest) {
            return false;
        }
        // Both arrays are exactly 32 bytes here.
        return MessageDigest.isEqual(expected, received);
    }

    private static void require(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    private static void expectInvalid(Runnable operation) {
        boolean rejected = false;
        try {
            operation.run();
        } catch (IllegalArgumentException ex) {
            rejected = true;
        }
        require(rejected, "Input should be rejected");
    }

    private static void testRfc4231Case1()
            throws GeneralSecurityException {
        // RFC 4231 test case 1: key = 20 bytes of 0x0B,
        // message = "Hi There", expected HMAC-SHA-256:
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0B);
        byte[] message = "Hi There".getBytes(
                StandardCharsets.US_ASCII);
        String expectedHex =
                "b0344c61d8db38535ca8afceaf0bf12b"
              + "881dc200c9833da726e9376c2e32cff7";
        require(HexFormat.of().formatHex(mac(key, message))
                .equals(expectedHex), "RFC 4231 known-answer");
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        testRfc4231Case1();

        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);
        byte[] nonceBytes = new byte[16];
        new SecureRandom().nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);
        String timestamp = Long.toString(
                Instant.now().getEpochSecond());

        Request request = new Request(
                "POST", "/v1/transfers?mode=check",
                "application/json", "merchant-17", "key-2026-11",
                timestamp, nonce,
                "{\"transferId\":\"t-42\",\"amount\":150000}"
                        .getBytes(StandardCharsets.UTF_8));

        String signature = sign(request, secret);
        byte[] tag = decodeTagStrict(List.of(signature));
        require(tag.length == 32, "Full 32-byte tag");
        require(verifyMac(request, secret, List.of(signature)),
                "Valid HMAC");

        // Do not measure wall-clock time: count how many bytes the
        // insecure implementation must compare before hitting mismatch.
        require(prefixComparisons(
                tag, changedAt(tag, 0)) == 1,
                "First-byte mismatch uses one comparison");
        require(prefixComparisons(
                tag, changedAt(tag, 31)) == 32,
                "Last-byte mismatch uses 32 comparisons");

        // Different 32-byte tags that are still validly encoded:
        String wrongFirst = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(changedAt(tag, 0));
        String wrongLast = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(changedAt(tag, 31));
        require(!verifyMac(request, secret, List.of(wrongFirst)),
                "First-byte MAC mismatch must fail");
        require(!verifyMac(request, secret, List.of(wrongLast)),
                "Last-byte MAC mismatch must fail");

        Request changedMode = new Request(
                "POST", "/v1/transfers?mode=commit",
                request.contentType(), request.clientId(),
                request.keyId(), request.timestamp(),
                request.nonce(), request.rawBody());
        require(!verifyMac(changedMode, secret, List.of(signature)),
                "Changed signed target must fail");
        Request changedBody = new Request(
                request.method(), request.rawTarget(),
                request.contentType(), request.clientId(),
                request.keyId(), request.timestamp(),
                request.nonce(), "{\"amount\":900000}"
                        .getBytes(StandardCharsets.UTF_8));
        require(!verifyMac(changedBody, secret, List.of(signature)),
                "Changed body must fail");

        // Reject ambiguous/malformed signature representations.
        expectInvalid(() -> decodeTagStrict(List.of()));
        expectInvalid(() -> decodeTagStrict(
                List.of(signature, signature)));
        expectInvalid(() -> decodeTagStrict(
                List.of(signature + "=")));
        expectInvalid(() -> decodeTagStrict(
                List.of(" " + signature)));
        expectInvalid(() -> decodeTagStrict(
                List.of(signature + ",other")));
        expectInvalid(() -> decodeTagStrict(
                List.of(signature + "\r\nX-Key-Id: other")));

        // HMAC alone does not prevent replay: a second verify
        // still returns true; the nonce store will reject repeats.
        require(verifyMac(request, secret, List.of(signature)),
                "MAC correctness does not imply freshness");

        System.out.println("PASS HMAC timing-safe comparison tests");
    }
}
~~~

### 6.2. Running the Example

Save the code as `TimingSafeHmacDemo.java` and use JDK 17+:

~~~bash
javac TimingSafeHmacDemo.java
java TimingSafeHmacDemo
~~~

Expected output:

~~~text
PASS HMAC timing-safe comparison tests
~~~

### 6.3. What the Example Code Proves and Does Not Prove

**Proved by logic checks:**

- The RFC 4231 vector confirms HMAC-SHA-256 produces the expected tag against an independent known answer.
- An early-exit comparison has an operation count dependent on the mismatch position.
- Strict Base64URL decoding rejects missing/malformed tags; the received tag must be full 32 bytes.
- `MessageDigest.isEqual` is used on two 32-byte tags without prefix comparison.
- Modifying the URI, parameters, or body after signing causes the MAC not to match.
- Re-verifying the same request still matches at the **MAC layer**, showing anti-replay must be a separate step.

**Not proved / not implemented:** does not measure actual JVM latency across JIT/GC/CPU/network; lacks a key store, rotation, clock skew, nonce store, signed header multiplicity from an HTTP parser, servlet/gateway, or authorization. The example uses a random test secret and caps the body at 64 KiB. Never use `verifyMac` verbatim as production middleware.

## 7. Other Timing Oracles Beyond Tag Comparison

Using `MessageDigest.isEqual` is important but insufficient. Many other branches in a verifier can cause differing execution times.

### 7.1. Key Lookup and Key Enumeration

Imagine:

~~~text
X-Key-Id does not exist -> returns 401 very quickly
X-Key-Id exists         -> reads secret, computes HMAC, then returns 401
~~~

Timing and error messages can inadvertently help probe **which key IDs exist**. This is a different class of oracle that does not directly leak the HMAC prefix. Depending on the threat model, a system may consider performing an HMAC computation with an **internal fixed dummy key** on a lookup miss to reduce timing differences; however:

- A dummy key must **never** grant authorization, even if the MAC happens to match.
- This is not a universal requirement for every API and does not guarantee equal latency across the whole pipeline.
- CPU, input size limits, and rate limiting must be enforced to prevent turning key misses into a DoS vector.
- Using a dummy key must not erase the ability to distinguish internal errors during operations.

**Priority:** do not expose key existence or key state to untrusted clients; scope keys by client/audience, reduce unnecessary timing information, and test against the threat model.

### 7.2. Trying Every Secret When Key ID Is Wrong

A design flaw:

~~~text
keyId not found
    -> for each secret of every tenant
         compute HMAC and compare
    -> accept if any secret matches
~~~

The problem is not just that timing varies with the key’s position in the loop. It can cause **cross-tenant confusion**, waste CPU, and bypass rotation/audience policies. Instead, look up **one exact key record** by `(clientId, keyId, audience)`, check its status, and fail closed when the record is invalid.

### 7.3. Signed Headers, Parsers, and Format Errors

Malformed requests can be rejected before HMAC, for example:

- `X-Signature` is missing or contains 12 characters instead of 43.
- Duplicate `X-Signature` or duplicate signed headers are present.
- Path/query has invalid percent-encoding, or body is too large.
- Wrong Content-Type, or unparseable timestamp.

**Timing differences caused by malformed public data** do not automatically constitute a secret timing leak. However, error branches that return different details about whether a key exists, whether a principal has permissions, or whether a tag prefix matched can widen the oracle surface. Maintain a **uniform response policy where appropriate**, enforce input bounds, and keep internal logs at an appropriate detail level.

### 7.4. Timestamp/Nonce and Replay State

Response times for a request with an already-used nonce versus a fresh nonce may differ due to datastore access. This is not necessarily a constant-time comparison bug, but it can reveal request state or system activity.

In financial systems, evaluate whether letting callers observe “this nonce was already used” leaks sensitive information. Do not solve this by removing nonce checks: **anti-replay** is an independent security requirement.

### 7.5. Authorization and Timing

After a valid HMAC, resource permission checks may take different amounts of time for “resource does not exist,” “resource exists but belongs to another tenant,” and “resource exists in this tenant.” Depending on anti-enumeration policy, the API may need to reduce differences in status, body, or timing. **Authentication does not replace authorization**, and constant-time tag comparison does not prevent resource-existence leaks at the business layer.

## 8. Replay Protection and Key Rotation After a Valid HMAC

### 8.1. Timestamp and Nonce for Replay Protection

HMAC only confirms **the message was signed with the right secret** and remains intact per the contract. If an attacker replays the exact HTTP request and signature, tag comparison can continue returning true.

An illustrative policy:

~~~text
nowSeconds - 300 <= signedTimestamp <= nowSeconds + 300
clientId/keyId/audience verified
MAC matches looked-up secret
nonceScope = (clientId, keyId, audience, nonce)
atomic reserve nonce AFTER valid MAC, TTL covering the window
~~~

For example, Redis has an operation equivalent to `SET key 1 NX EX 600` for nonces; the ±300-second window and 600-second TTL are **illustrative parameters** that must be validated against clock skew and multi-node behavior. Never do GET then SET (race condition). Never reserve a nonce before the MAC is valid, as an attacker could use forged MACs to burn valid nonces. If the nonce store is unavailable and anti-replay is mandatory, **fail closed**.

For requests with side effects, retries with a **new** nonce can still create duplicate transactions. A separate idempotency key and business logic are required; if that key affects behavior, it must be protected inside the signed data.

### 8.2. Key Rotation and Key States

| Key State | Meaning | Result |
|---|---|---|
| `ACTIVE` | Secret is valid for verification | Can compute HMAC |
| `VERIFY_ONLY` | Old key during overlap window | Verify until deadline |
| `REVOKED` | Key has been revoked | Reject even if HMAC matches |
| Wrong client/audience | Lookup mismatches principal/service | Reject; do not try another tenant’s key |
| Non-existent | No valid key record | Reject; do not fall back to a default secret |

A safe rotation cycle can temporarily keep the old key in `VERIFY_ONLY` and transition it to `REVOKED` after the deadline. Senders must switch to the new key ID with an independent secret. In Java, each `Mac` computation must be `init`-ed with the right secret; `reset()` does not change the secret.

Whether the key store responds faster or slower for ACTIVE, REVOKED, or absent keys can form a timing channel depending on the threat model. However, reducing error information must never mean skipping key-state checks.

## 9. Gateways/Proxies and Constant-Time Comparison

An HMAC verifier may compare tags safely yet sit behind a proxy that alters requests:

~~~text
Client signs:      POST /v1/transfers?mode=check
Gateway rewrites:  POST /v1/transfers?mode=commit
Verifier computes: HMAC over mode=commit
Result:            MAC mismatch (as expected)
~~~

| Gateway/Framework Change | Risk | Test/Mitigation |
|---|---|---|
| Path rewrite / strip prefix | Canonical target differs | Verify before rewrite or use a trusted original target |
| Query reorder, encode/decode | Both sides sign different bytes | Lock down raw/canonical query contract |
| Auto-decompress request body | Body hash changes | Verify before transformation or use a separate decoded-body contract |
| Translating HTTP/2 `:path` to HTTP/1.1 | Changes URI representation | Test method/target at the verification point |
| Merging `X-Signature` headers | Lost multiplicity / comma-list | Reject at edge; adapter accepts only a single value |
| Proxy/SDK adds OWS to fields | Strict format may reject | Align HTTP parser/OWS rules |
| `X-Key-Id` header altered | Wrong key lookup, MAC fails | Sign the ID header; block internal metadata spoofing |
| Gateway sets its own “verified” marker | Backend might trust attacker headers | Strip client headers; authenticate proxy → backend channel |
| Load balancing across multiple nodes | Local nonces out of sync | Shared atomic nonce store |
| Cache returns response before verifier | Bypasses auth or policy | Block private access before auth/cache |

**Do not trust `X-Original-URI` or `X-Verified-Client` sent directly by clients.** Only a trusted proxy may set internal metadata after stripping external values, securing the proxy–backend link, and authenticating at the right signing boundary.

### 9.1. A Local Timing Test Does Not Prove End-to-End Security

Testing `MessageDigest.isEqual` in a unit test and concluding “the endpoint cannot suffer timing attacks” ignores key lookup, gateway latency, cache behavior, parsers, the nonce store, authorization, and exception handling.

Testing should be layered:

- **Unit:** signature decoding, fixed length, HMAC known-answer vectors, proper tag comparison.
- **Component:** HTTP request filter, duplicate headers, route grammar, raw body/target.
- **Integration:** HTTP/1.1/2 gateway, rewrites, decompression, key lookup, and caching.
- **Security review:** identify which secret data can alter branches/timing, rate limits, and error disclosure; if timing measurements are needed, use statistical methods and a repeatable environment.

## 10. Meaningful Timing Leak Testing

### 10.1. Unit Tests Without Nanosecond Timing

| Case | Input | Expected |
|---|---|---|
| 32-byte tag, valid MAC | Signed with valid secret | Verify true |
| First byte wrong | Same-length tag with byte 0 flipped | Verify false |
| Last byte wrong | Same-length tag with byte 31 flipped | Verify false |
| Illustrative early-exit compare | Number of bytes checked | Depends on mismatch position |
| RFC 4231 | Known-answer HMAC-SHA-256 | Exact byte-for-byte MAC |
| Missing signature | Header absent | Reject |
| Duplicate signature | Two field values | Reject |
| Truncated Base64URL | Fewer than 43 characters | Reject |
| Padded Base64URL | Appended `=` | Reject |
| Non-canonical pad bits | Modified non-data bits in final char | Reject |
| Hex signature | 64 characters instead of 43 | Reject |
| Wrong MAC, valid Base64URL | Arbitrary 32 bytes differing from expected | Verify false |
| Query/body/method changed after signing | Original tag kept | Verify false or reject validation |
| Replay same tag/timestamp/nonce | Second run has valid HMAC | Nonce store must reject |
| REVOKED key | Tag may match old key | Do not create authenticated principal |
| Key from different tenant/audience | Invalid key lookup | Reject |
| Valid auth, unauthorized resource | Principal has valid MAC | Authorization deny |

### 10.2. Why Not Use a Simple Timing Benchmark as Proof?

A loop like:

~~~java
long start = System.nanoTime();
boolean matches = MessageDigest.isEqual(expected, candidate);
long elapsed = System.nanoTime() - start;
~~~

is **insufficient** to conclude the presence or absence of a timing side channel. Results are affected by JIT warm-up, dead-code elimination, CPU frequency scaling, GC, cache, scheduler, and test ordering. Many comparisons can be optimized away by the compiler when inputs are known; a single benchmark does not measure security.

If an organization needs to evaluate timing on a real runtime:

1. Define a specific **secret-leakage hypothesis** (e.g., mismatch position).
2. Run on a **fixed fixture**, isolating the environment where possible and controlling warm-up.
3. **Randomize/interleave** test groups; avoid running a block of “first byte wrong” followed by a block of “last byte wrong.”
4. Collect a sufficiently large sample size and use statistical tests and confidence intervals rather than checking a single mean.
5. Compare against a **control** known to have early exit alongside the proper implementation.
6. Do not treat “no difference found” as absolute proof that the code is constant-time.
7. Never run timing-probing tests against third-party APIs without authorization.

For Java, verify the **capabilities and API contract of the exact JDK/version** deployed; never claim the entire program is constant-time from a single microbenchmark result.

### 10.3. Property-Based and Fuzz Tests

Useful properties:

- **Determinism:** same canonical bytes + secret → same HMAC bytes.
- **Equal-length validation:** accept only exact 32-byte tags.
- **Canonical Base64URL:** only one unpadded representation of a tag is accepted.
- **No prefix acceptance:** short tags matching many leading bytes must still be rejected.
- **Method/URI/body binding:** altering signed fields → different tag with overwhelming probability.
- **No duplicate signature:** multiple HTTP field occurrences must never be silently collapsed.
- **Key isolation:** a key ID must never resolve to another client’s secret.
- **Freshness:** replaying the same nonce despite a valid MAC → reject.
- **Policy:** an authenticated principal must not access unauthorized resources.

Fuzz only in test environments with bounded duration, request size, and rate; never use production secrets or attempt to brute-force real tags.

## 11. Authorization After Authentication

Suppose merchant `merchant-17` holds a shared secret and successfully signs:

~~~http
POST /v1/transfers?mode=commit HTTP/1.1
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <valid-hmac-for-this-request>
~~~

The body might request a transfer from an account belonging to `merchant-42`. Then:

~~~text
Authentication:
  MAC = valid
  Timestamp = in window
  Nonce = new
  Principal = merchant-17

Authorization:
  Action = transfers:commit
  Resource owner = merchant-42
  Principal = merchant-17
  Decision = DENY
~~~

**Constant-time comparison solves only one detail of the authentication step.** It does not grant a principal access to every account, protect against BOLA, replace tenant checks, or validate a request whose MAC is valid under a revoked key.

## 12. Common Pitfalls

1. **Comparing tags with an early-exit loop**: timing can depend on the mismatched byte position.
2. **Comparing hex/Base64 strings instead of raw tag bytes**: conflates encoding with cryptographic comparison.
3. **Comparing only a prefix up to the received length**: opens acceptance of truncated tags.
4. **Writing a custom “constant-time” function and trusting it blindly**: compiler/JIT/length/branches can break guarantees.
5. **Skipping length checks before comparison**: creates ambiguity between full and truncated HMACs.
6. **Accepting multiple signature headers**: proxy and app may pick different values.
7. **Skipping Base64URL canonicality checks**: allows multiple text representations for the same tag.
8. **Assuming `MessageDigest.isEqual` makes the whole endpoint constant-time**: key lookup, parser, and authorization still vary.
9. **Using a dummy key to grant access**: dummy paths may only reduce an oracle and must always deny.
10. **Trying all secrets across all tenants**: risks leaks, DoS, and cross-tenant confusion.
11. **Omitting signed URI/body**: the expected tag fails to protect actual behavior.
12. **Lacking replay protection**: signed requests can be reused.
13. **Failing to manage key rotation/revocation**: old secrets may still be accepted.
14. **Skipping authorization checks after MAC**: legitimate clients can still access unauthorized resources.

## 13. Practice Exercises

**Exercise 1 — Early exit:** Given a 4-byte expected tag `A1 B2 C3 D4`, count the byte comparisons when the candidate differs at the first, second, and last byte under `insecureEquals`. Which secret-dependent information is involved?

**Exercise 2 — Full tag:** Why does HMAC-SHA-256 produce 32 bytes and unpadded Base64URL usually have 43 characters? What is dangerous if a server accepts a tag with only a 4-byte matching prefix?

**Exercise 3 — Code review:** Refactor `expectedHex.equals(receivedHex)` into a safer Java 17 verification flow: header validation, strict Base64URL decoding, 32-byte enforcement, HMAC computation, and raw tag comparison.

**Exercise 4 — Benchmark:** A developer measures `System.nanoTime()` once for two candidates and concludes “constant-time.” Which factors invalidate that conclusion? Propose a logical test alternative.

**Exercise 5 — Key existence:** A server returns errors very quickly for nonexistent key IDs and slower for existing keys with wrong HMACs. What information is this an oracle for? Does it directly leak the HMAC prefix?

**Exercise 6 — Proxy rewrite:** A client signs `mode=check`, but the gateway rewrites it to `mode=commit` before the verifier. Does `MessageDigest.isEqual` ensure the request is accepted? Explain the right outcome.

**Exercise 7 — Replay:** Replay an identical request with a valid MAC, an in-window timestamp, and an already-used nonce. Why does the `verifyMac` core still return true while the receiver must reject?

**Exercise 8 — Rotation:** A key transitions from `VERIFY_ONLY` to `REVOKED`, yet an HMAC tag computed with that key still matches. Which layer decides to reject?

**Exercise 9 — Authorization:** Merchant 17 validly signs a request to transfer funds from merchant 42’s account. Distinguish the authentication, anti-replay, and authorization outcomes.

## 14. Implementation Checklist

| Area | Verification Question |
|---|---|
| **HMAC** | Is JCA `Mac.getInstance("HmacSHA256")` used with the right secret and canonical bytes? |
| **Tag length** | Is a **full 32-byte** tag enforced rather than accepting prefixes? |
| **Decoding** | Is the signature strictly 43 unpadded Base64URL characters, canonical, in a single header? |
| **Comparison** | Are decoded tags compared using `MessageDigest.isEqual`, without prefix-based early exit? |
| **Canonicalization** | Do method, raw target/query, signed headers, and body digest match the contract? |
| **Key identity** | Are client ID/key ID/audience bound to the right key and rotation state? |
| **Timing oracle** | Do differing responses/timings leak secrets or key/resource existence under the threat model? |
| **Replay** | Are timestamp/nonce signed, and is the nonce store atomically shared and fail-closed? |
| **Gateway** | Can a proxy rewrite target/header/body before verification? |
| **Authorization** | Does the principal have permission for the actual action/resource/tenant? |
| **Testing** | Are there known-answer HMAC vectors, negative tests, and gateway integration tests? |
| **Operations** | Are rate limits, size limits, consistent error responses, and secret-free logging in place? |

## 15. Conclusion

**Timing attacks in HMAC authentication** exploit the dependence of processing time on secret data, especially when comparing signatures in a way that **exits immediately at the first differing byte**. In Java 17, a practical defense is to **strictly decode the signature, enforce a full 32-byte HMAC-SHA-256 tag, and compare using `MessageDigest.isEqual`**; avoid string comparisons, prefix checks, or custom loops with early-exit branches. This is only **one layer**: a complete design still requires accurate canonical requests, secret/key rotation, replay protection via timestamp/nonce, proxy/gateway testing, oracle mitigation in key lookups, and **independent authorization**. Evaluate timing leakage against a realistic threat model instead of trusting a single nanosecond measurement.

**References:**

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): HMAC and message authentication.
- [RFC 4231 — HMAC-SHA-256 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): known-answer tests, including Test Case 1.
- [RFC 4648 — Base-N Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64URL, padding, and canonical representations.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP request methods, URIs, field values, and semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP framing and intermediary behavior.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): `:method`/`:path` pseudo-headers and HTTP/2 mapping.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): reference standard for signing HTTP components; `hmac-timing-v1` here is a **learning example**, not a claim of RFC 9421 compliance.
- [Java SE 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): `MessageDigest.isEqual`.
- [Java SE 17 — javax.crypto.Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): `getInstance`, `init`, and `doFinal`.
- [Java SE 17 — Base64](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Base64.html): URL-safe encoder/decoder and padding handling.

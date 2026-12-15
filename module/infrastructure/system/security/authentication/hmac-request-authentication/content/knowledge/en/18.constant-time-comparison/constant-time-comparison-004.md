# Do Not Use `equals` Arbitrarily When Comparing HMAC Signatures

## Learning Objectives

In the **Constant-time comparison** chapter, the topic **Do Not Use `equals` Arbitrarily** explains why the final step of **HMAC signature verification** should not rely on ordinary equality checks that can exit early depending on data, and how to compare MACs appropriately in Java.

This lesson belongs to module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, where learners design HTTP request authentication using **HMAC with a shared secret** and a **canonical request** containing the method, URI, headers, or body under a signing contract. Beyond signature verification, the system must defend against replay via timestamp/nonce, manage key rotation, test through proxies/gateways, and distinguish **authentication** from **authorization**.

After completing this lesson, you can:

- Describe a **timing side channel** and explain the problem with comparing MAC bytes using functions that can stop at the first difference.
- Distinguish `==`, `String.equals`, `Arrays.equals`, `Arrays.mismatch`, `Objects.equals`, and `MessageDigest.isEqual` when used on sensitive data.
- Decode a Base64URL signature into **raw MAC bytes**, validate length/canonical encoding, and compare against the server-computed MAC using `MessageDigest.isEqual(expected, received)`.
- Distinguish **comparison relatively independent of MAC contents** from the overbroad claim that **the entire HTTP verifier is constant-time**.
- Write Java 17 code to generate and verify HMAC-SHA256, testing valid/invalid signatures, flipped first/last bytes, wrong lengths, and invalid encodings.
- Integrate MAC comparison with canonicalization, timestamp/nonce checks, credential registry/key rotation, proxies/gateways, and authorization.

## 1. Why Does the Final Comparison Matter?

When an HTTP client signs a request:

```text
canonicalRequestBytes = UTF8(canonical(method, rawTarget, headers,
                                       bodyHash, timestamp, nonce, ...))
expectedMac = HMAC-SHA256(sharedSecretBytes, canonicalRequestBytes)
```

HMAC-SHA256 returns **32 binary bytes**. Clients typically encode those 32 bytes into **43 unpadded Base64URL characters** sent in the `X-Signature` header. The server reads the header, decodes it into `receivedMac`, computes `expectedMac` from the actual received request and the key in its registry, and decides:

```text
acceptAuthentication = secureCompare(expectedMac, receivedMac)
```

If the comparison checks from left to right and **stops immediately upon seeing a differing byte**, processing time can depend on **how many leading bytes match** between the client-supplied signature and the server’s expected MAC.

Example of an unsuitable hand-rolled comparison:

```java
static boolean unsafeCompare(byte[] expected, byte[] received) {
    if (expected.length != received.length) {
        return false;
    }
    for (int i = 0; i < expected.length; i++) {
        if (expected[i] != received[i]) {
            return false; // Stops at the first mismatched byte.
        }
    }
    return true;
}
```

Two strings of identical length differing at different positions can traverse **different numbers of check steps**. If an attacker measures response times with sufficient precision and repeats enough trials in a favorable environment, the difference can become a **side-channel signal** about the data the server is comparing.

This is a form of **timing side-channel**: information leaks not via response content, but via execution time. Real-world exploitability is shaped by network noise, JIT, CPU caches, scheduling, rate limits, check ordering, and protocol structure. You should not claim every API using `equals` is trivially exploitable remotely, nor should you **invite unnecessary risk** by using an early-exit comparison at MAC verification.

### 1.1. Visualizing Early-Exit Comparison

```text
expected: [A1 B2 C3 D4  E5 F6 ...] (server-computed MAC)
guess A : [00 00 00 00  00 00 ...] -> fails byte 0 -> stops
guess B : [A1 00 00 00  00 00 ...] -> fails byte 1 -> stops
guess C : [A1 B2 00 00  00 00 ...] -> fails byte 2 -> stops
```

These hex values are **illustrative**, not real HMAC test vectors. The risk lies in the mismatched byte position being reflected in **the amount of work** the comparator performs. A suitable comparison function strives to make execution independent of **byte contents**, within the scope and assumptions stated in the API documentation.

### 1.2. What Does Constant-Time Mean in Practice?

In applied cryptography, **constant-time comparison** is commonly used in a pragmatic sense: comparing fixed-length secret data must not base early exits or loop counts on **where bytes differ**.

Do not interpret it as a promise that every comparison takes **the exact same number of nanoseconds** regardless of machine, JDK, JIT, OS, or load conditions. The term “constant-time” describes a **desired property of control flow and sensitive-data dependence**, not an absolute SLA certificate for an entire HTTP service.

## 2. Java Comparisons: Where Are They Misused?

| Comparison Approach | Suitable for HMAC Verification? | Reason |
| --- | --- | --- |
| `expected == received` on `byte[]` | **No** | Compares **array object references**, not contents. |
| `expected.equals(received)` on `byte[]` | **No** | Arrays inherit `Object.equals`, which is also reference equality. |
| `Arrays.equals(expected, received)` | **Should not be used** | Compares contents, but the API **does not guarantee** timing properties suited for MAC checks and may exit on mismatch. |
| `Arrays.mismatch(expected, received)` | **No** | Designed to locate the first mismatch position, not for secure MAC comparison. |
| `String.equals` on Base64/hex strings | **Should not be used** | Standard string equality has no timing-safe contract and skips MAC byte decoding/validation. |
| `Objects.equals(a, b)` | **No** | Delegates to the object’s `equals`, adding no timing protection. |
| `String.compareTo` or lexicographic compare | **No** | Intended for ordering, not MAC verification. |
| `MessageDigest.isEqual(expectedMac, receivedMac)` on `byte[]` | **Recommended** | JDK API with computational properties suited for digest/MAC comparison per JDK docs; compares **byte contents**. |

Saying “do not use `equals` arbitrarily” **does not mean banning all `equals` calls across the application**. `"POST".equals(method)`, comparing public key IDs, route names, or enum values remain normal in parsing and business logic. What needs protection is **comparing secret authentication values or cryptographically derived values whose timing correlation could create a side channel**, especially MACs and authentication tokens.

### 2.1. `==` and `byte[].equals`: A Logic Bug, Not Just Timing

```java
byte[] a = {1, 2, 3};
byte[] b = {1, 2, 3};

System.out.println(a == b);              // false
System.out.println(a.equals(b));          // false
System.out.println(java.util.Arrays.equals(a, b)); // true
```

Two arrays hold **identical bytes** yet are **two distinct objects**. Using `a == b` for signature verification rejects every valid MAC decoded from a request. Although `Arrays.equals` yields the right content boolean, it is not the safe choice for MAC verification due to timing concerns.

### 2.2. `String.equals` on Base64URL Signatures Is Not the Answer

Some request-signing code does:

```java
String expectedText = Base64.getUrlEncoder()
        .withoutPadding().encodeToString(expectedMac);
return expectedText.equals(headerSignature);
```

This may return the right logical result for a controlled text representation, **but fails the recommended practice for MAC comparison in an authenticator**. Moreover, without format validation:

- Multiple distinct Base64 strings can decode to the same bytes if the decoder is permissive.
- Header signatures could have `=` padding added, standard Base64 substituted for Base64URL, or whitespace injected.
- Converting raw binary MAC bytes to a `String` (`new String(macBytes, UTF_8)`) corrupts arbitrary byte sequences.
- Checking “string equality” and “MAC byte equality” are distinct operations; the contract must clearly define valid strings.

The consistent approach is to **validate and strictly decode the signature header**, then compare **MAC bytes**.

### 2.3. `Arrays.equals` Remains Useful in Non-Sensitive Contexts

Not every `byte[]` comparison requires constant-time behavior. Checking file magic bytes, comparing public test fixture structures, or comparing ordinary buffers can safely use `Arrays.equals`.

Do not turn a cryptographic requirement into a blind rule banning `equals` project-wide. Classify **which data is secret or tied to authenticity checks** and choose the right primitive at **security boundaries**.

## 3. Using `MessageDigest.isEqual` in Its Proper Role

Java provides:

```java
import java.security.MessageDigest;

boolean valid = MessageDigest.isEqual(expectedMacBytes, receivedMacBytes);
```

In JDK 17, the API docs state that the computation inspects all bytes of the first array `digesta`, and execution time depends on **the length of the first array**, not on **the contents of the two arrays**, within the method’s documented scope. Pass the **fixed server-computed MAC** as the first argument to enforce a fixed expected length (32 bytes for HMAC-SHA256).

Key points to understand accurately:

1. **`MessageDigest.isEqual` compares `byte[]`**; beforehand you must decode `X-Signature` and confirm valid length.
2. An HMAC-SHA256 MAC is **32 bytes**; unpadded Base64URL represents it as **43 ASCII characters**. Never compare 43 UTF-8 header bytes against a 32-byte MAC.
3. **Length and null** are input preconditions. Validators typically reject out-of-schema strings **before** computing the MAC. Expected signature length is public per algorithm; distinguish leaking **public metadata** from leaking **secret MAC bytes**.
4. The API name does not certify the entire request path as constant-time: key lookup, timestamp checks, Base64 decoding, nonce stores, authorization, and databases **can have differing branches and latencies**.
5. For other sensitive secrets like passwords, do not use `MessageDigest.isEqual` as a substitute for **salted, costed password hashing** (Argon2id/bcrypt/PBKDF2 per policy); password storage and verification are a separate problem.

### 3.1. Minimal Secure Flow

```text
receivedSignatureText (HTTP header)
            |
            v
[Single header; check syntax/alphabet/length]
            |
            v
[Base64URL decode: exact 32 bytes, canonical re-encode]
            |
            v
receivedMacBytes (32 bytes)
            |
            v
expectedMacBytes = HMAC-SHA256(serverKey, canonicalActualRequest)
            |
            v
MessageDigest.isEqual(expectedMacBytes, receivedMacBytes)
            |
            v
MAC valid/invalid boolean (followed by replay/authz)
```

### 3.2. Why Strict Base64URL Is Needed Before Comparison

Suppose the contract states `X-Signature` must contain **exactly 43 characters** in alphabet `[A-Za-z0-9_-]`, unpadded. The validation sequence is:

```text
1. Header appears exactly once; contains no CR/LF.
2. String matches ^[A-Za-z0-9_-]{43}$.
3. Base64URL-decode; result must be exactly 32 bytes.
4. Re-encode unpadded Base64URL; result must equal received text.
5. Compare expected MAC bytes with decoded bytes via MessageDigest.isEqual.
```

The re-encode step eliminates **noncanonical representations**, including lenient decoders accepting nonzero **pad bits** in the last character. For 32 bytes, the 43rd character carries 2 pad bits that must be 0 per RFC 4648. Do not repair non-compliant text and allow the request; reject it.

**Why avoid `Base64.getMimeDecoder()`?** This header contract does not allow MIME-style line breaks or out-of-alphabet characters. Choose `Base64.getUrlDecoder()` with a strict validator, not a decoder that silently skips unrelated characters.

## 4. HMAC-SHA256 and the Scope Protected by Comparison

Place comparison properly within the system:

```text
HTTP request
   |
   v
method + raw target + signed headers + exact body bytes
   |
   v
canonicalRequestBytes  <----- timestamp + nonce + clientId + keyId
   |
   v
HMAC-SHA256(secret from registry) -> expected 32 MAC bytes
   |
   +------ strict decode(X-Signature) -> received 32 MAC bytes
   |
   v
MessageDigest.isEqual(expected, received)
   |
   v
timestamp freshness + nonce replay claim + authenticated principal
   |
   v
authorization by scope/tenant/resource/action
   |
   v
business operation
```

A proper comparison **cannot protect data omitted from the canonical request**. For example:

- If raw method `POST` is signed but the gateway honors a method override to execute `DELETE`, the MAC may still match the **pre-override method**; the system must govern actual execution.
- If query `?tenant=a&tenant=b` is parsed differently by verifier and backend, a valid MAC on the raw query **does not prove the final tenant is right**.
- If the server hashes **re-serialized JSON** instead of exact HTTP body bytes, the HMAC may differ from the client’s; secure comparison cannot fix a canonicalization mismatch.
- If a client holds a secret yet **lacks write permission** on a resource, `isEqual` can return `true`, while authorization must return `403`.
- If an attacker **replays an intact valid request**, the MAC matches identically; timestamp and nonce stores detect the replay.

### 4.1. Comparison Cannot Fix Other Cryptographic Mistakes

Do not take the output of `SHA-256(body)`, compare it to `X-Signature`, and call that HMAC authentication. SHA-256 is unkeyed. Never use homemade hashes, weak secret bytes, or arbitrarily truncated HMAC prefixes for “optimization.”

Wrong example:

```java
// Do not use: truncating signature to just a few bytes for comparison.
return MessageDigest.isEqual(
        Arrays.copyOf(expectedMac, 4),
        Arrays.copyOf(receivedMac, 4));
```

Even though the 4-byte comparison is constant-time, the system has **drastically weakened MAC forgery resistance** (down to 32 bits). The sample contract mandates **all 32 bytes** of HMAC-SHA256. If a real protocol uses a truncated MAC, its length and trade-offs must be explicitly designed and analyzed—never silently shortened in the verifier.

## 5. The `compare-v1` MAC Verification Contract

No single HMAC canonical request exists for all HTTP APIs. The following **`compare-v1`** example is a teaching contract tailored to this **Do Not Use `equals` Arbitrarily** lesson.

Illustrative request:

```http
POST /v1/transfers?tenant=merchant-42 HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: transfer-worker-prod
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: BVLOV3evw9S3Zewpz5JgYQ
X-Content-SHA256: <body-sha256-base64url>
X-Signature: <hmac-sha256-base64url>

{"amount":120000,"currency":"VND"}
```

`<...>` strings are only placeholders, **not** real signatures or hashes; the fixed timestamp is illustrative and must be replaced with current time when sending a request.

### 5.1. 11-Line Canonical Request

```text
HMAC-SHA256
compare-v1
payments-api-prod
transfer-worker-prod
key-2026-11
POST
/v1/transfers?tenant=merchant-42
application/json
<body-sha256-base64url>
1795800000
BVLOV3evw9S3Zewpz5JgYQ
```

| Line | Field | Rule |
| --- | --- | --- |
| 1 | `HMAC-SHA256` | Algorithm label in the contract; Java uses `Mac.getInstance("HmacSHA256")`. |
| 2 | `compare-v1` | Fixed contract version; no fallback driven by signature. |
| 3 | `payments-api-prod` | Audience from trusted configuration, bound to the key in registry. |
| 4 | `transfer-worker-prod` | Request-declared client ID, signed, untrusted until verified. |
| 5 | `key-2026-11` | Signed key ID, looked up as exact pair `(clientId, keyId)`. |
| 6 | `POST` | Exact method; method override disallowed on this endpoint. |
| 7 | Raw target | `/v1/transfers?tenant=[A-Za-z0-9_-]{1,64}`; no rewrites outside contract. |
| 8 | `application/json` | Exact Content-Type; duplicate headers rejected. |
| 9 | Body hash | Unpadded Base64URL of SHA-256 over exact body bytes. |
| 10 | Timestamp | Unix epoch in seconds, MAC-protected. |
| 11 | Nonce | Unpadded Base64URL of 16 CSPRNG bytes. |

The canonical string is **UTF-8**, joined by single LF (`\n`) bytes, **with no trailing LF**. Text fields forbid CR/LF or ambiguous syntax; the server extracts them from **the actual received request at the defined boundary**, never trusting a client-assembled canonical string.

```text
bodyHashText = Base64URL_NoPadding(SHA256(exactBodyBytes))
canonicalText = join(LF, 11 fields)
expectedMacBytes = HMAC_SHA256(serverSecretBytes, UTF8(canonicalText))

receivedMacBytes = StrictBase64URLDecode(X-Signature)
isMacValid = MessageDigest.isEqual(expectedMacBytes, receivedMacBytes)
```

Signature format: **32-byte MAC**, transmitted as **43 unpadded Base64URL characters**. Validators must enforce total length, alphabet, canonical encoding, and duplicate-header rejection. `X-Signature` is excluded from its own canonical input.

### 5.2. Input Rules Before Comparison

1. HTTP parser must reject invalid framing/headers; every signed header must have a single value.
2. Accept only `POST /v1/transfers?tenant={id}` per published grammar; do not auto-sort queries or double-decode.
3. `Content-Type` must be exact `application/json`; `Content-Encoding` may only be absent or `identity` under this illustrative contract.
4. Hash exact body bytes (e.g., 1 MiB limit); if `X-Content-SHA256` is present, verify it matches the server-computed digest.
5. `clientId`/`keyId` must match ID allowlists; the registry verifies the key belongs to the client and `payments-api-prod` audience, is unexpired, and is not revoked.
6. `timestamp` in epoch seconds and `nonce` as Base64URL of 16 random bytes; both sit inside HMAC and block replays.
7. Strictly decode `X-Signature` to **32 bytes**, compute expected HMAC with the **registered secret**, and compare via `MessageDigest.isEqual`.
8. Never create an authenticated principal, invoke business services, or allow side effects **before** authentication/replay and authorization pass.

**Remember:** Rejecting malformed signatures early **is not a secret-prefix timing bug** when format/length are published public constraints. Still bound input sizes and curb other oracles if responses or latency expose internal credential info.

## 6. Java 17: Signing and Verifying HMACs Without Arbitrary `equals`

The following example uses **Java 17+** with no external frameworks or libraries outside the JDK. It builds requests, computes HMAC-SHA256, encodes Base64URL, and demonstrates checks:

- Valid signature → `true`.
- Signature altered at **first byte** or **last byte** → `false`, both compared via `MessageDigest.isEqual`.
- Padded, wrong-length, or noncanonical-pad-bit signatures → rejected **before** MAC comparison.
- Changing method, URI, or body after signing → rejected.
- Rejects client ID / key ID mismatches against the simulated registered credential.

**Demo scope:** Simulates HTTP request fields already parsed into Java records and a single-client/single-key registry; omits a distributed nonce store, key rotation states, timestamp freshness checks, duplicate headers, authorization, and a real gateway. Those missing pieces are discussed after the code.

### 6.1. Complete Source Code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.Objects;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ConstantTimeHmacDemo {
    private static final String AUDIENCE = "payments-api-prod";
    private static final String CLIENT_ID = "transfer-worker-prod";
    private static final String KEY_ID = "key-2026-11";
    private static final String ALGORITHM = "HmacSHA256";

    private static final Pattern RAW_TARGET = Pattern.compile(
            "/v1/transfers\\?tenant=[A-Za-z0-9_-]{1,64}");
    private static final Pattern IDENTIFIER = Pattern.compile(
            "[A-Za-z0-9_-]{1,64}");
    private static final Pattern TIMESTAMP = Pattern.compile(
            "[1-9][0-9]{0,18}");

    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64_DECODER =
            Base64.getUrlDecoder();
    private static final String B64_ALPHABET =
            "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
          + "abcdefghijklmnopqrstuvwxyz0123456789-_";

    private ConstantTimeHmacDemo() {}

    record RequestData(
            String method, String rawTarget, String contentType,
            byte[] body, String clientId, String keyId,
            String timestamp, String nonce) {
        RequestData {
            body = Objects.requireNonNull(body, "body").clone();
        }

        @Override public byte[] body() {
            return body.clone();
        }
    }

    record SignedHeaders(String bodyHash, String signature) {}

    static byte[] strictDecodeBase64Url(
            String text, int chars, int expectedBytes) {
        if (text == null || text.length() != chars
                || !text.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid Base64URL syntax");
        }
        byte[] decoded = B64_DECODER.decode(text);
        if (decoded.length != expectedBytes
                || !B64.encodeToString(decoded).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return decoded;
    }

    static void validate(RequestData r) {
        if (r == null
                || !"POST".equals(r.method())
                || !"application/json".equals(r.contentType())) {
            throw new IllegalArgumentException("Method/Content-Type");
        }
        if (r.rawTarget() == null
                || !RAW_TARGET.matcher(r.rawTarget()).matches()) {
            throw new IllegalArgumentException("Raw request-target");
        }
        if (r.clientId() == null
                || !IDENTIFIER.matcher(r.clientId()).matches()
                || r.keyId() == null
                || !IDENTIFIER.matcher(r.keyId()).matches()) {
            throw new IllegalArgumentException("Client/key identifier");
        }
        if (r.body().length > 1024 * 1024) {
            throw new IllegalArgumentException("Body too large");
        }
        if (r.timestamp() == null
                || !TIMESTAMP.matcher(r.timestamp()).matches()) {
            throw new IllegalArgumentException("Timestamp format");
        }
        strictDecodeBase64Url(r.nonce(), 22, 16);
    }

    static byte[] sha256(byte[] bytes)
            throws GeneralSecurityException {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    }

    static String canonical(RequestData r, String bodyHashText) {
        validate(r);
        // Body hash is computed by signer/verifier over exact payload bytes.
        return String.join("\n",
                "HMAC-SHA256",
                "compare-v1",
                AUDIENCE,
                r.clientId(),
                r.keyId(),
                r.method(),
                r.rawTarget(),
                r.contentType(),
                bodyHashText,
                r.timestamp(),
                r.nonce());
        // 11 UTF-8 lines, LF, no trailing LF.
    }

    static byte[] computeMac(byte[] rawSecret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(rawSecret, ALGORITHM));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static SignedHeaders sign(RequestData request, byte[] secret)
            throws GeneralSecurityException {
        byte[] digest = sha256(request.body());
        String bodyHashText = B64.encodeToString(digest);
        byte[] mac = computeMac(secret, canonical(request, bodyHashText));
        return new SignedHeaders(
                bodyHashText,
                B64.encodeToString(mac));
    }

    static boolean verifyMac(RequestData request, SignedHeaders h,
                             byte[] registeredSecret)
            throws GeneralSecurityException {
        if (h == null || registeredSecret == null) {
            return false;
        }
        try {
            validate(request);

            // Mock registry: credential must match proper client/key.
            if (!CLIENT_ID.equals(request.clientId())
                    || !KEY_ID.equals(request.keyId())) {
                return false;
            }

            // Public digest header is strictly decoded and recomputed.
            byte[] actualBodyDigest = sha256(request.body());
            byte[] declaredDigest =
                    strictDecodeBase64Url(h.bodyHash(), 43, 32);
            if (!MessageDigest.isEqual(actualBodyDigest, declaredDigest)) {
                return false;
            }
            String bodyHashText = B64.encodeToString(actualBodyDigest);

            // Extract MAC bytes from Base64URL; do not compare Strings.
            byte[] receivedMac =
                    strictDecodeBase64Url(h.signature(), 43, 32);
            byte[] expectedMac = computeMac(
                    registeredSecret, canonical(request, bodyHashText));

            // First argument has fixed 32-byte MAC length.
            return MessageDigest.isEqual(expectedMac, receivedMac);
        } catch (IllegalArgumentException ex) {
            // Grammar/encoding error: reject instead of auto-"fixing" input.
            return false;
        }
    }

    static RequestData withMethod(RequestData r, String method) {
        return new RequestData(
                method, r.rawTarget(), r.contentType(), r.body(),
                r.clientId(), r.keyId(), r.timestamp(), r.nonce());
    }

    static RequestData withTarget(RequestData r, String target) {
        return new RequestData(
                r.method(), target, r.contentType(), r.body(),
                r.clientId(), r.keyId(), r.timestamp(), r.nonce());
    }

    static SignedHeaders withSignature(SignedHeaders h, String signature) {
        return new SignedHeaders(h.bodyHash(), signature);
    }

    static String nonCanonicalLastChar(String text) {
        // 32 bytes -> 43 Base64URL chars. 2 pad bits in final char.
        int last = text.length() - 1;
        int index = B64_ALPHABET.indexOf(text.charAt(last));
        if (index < 0 || (index & 3) != 0) {
            throw new IllegalArgumentException("Expected canonical base64");
        }
        // Keep 4 data bits, flip one pad bit from 0 to 1.
        char changed = B64_ALPHABET.charAt(index | 1);
        return text.substring(0, last) + changed;
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom random = new SecureRandom();
        byte[] secret = new byte[32];
        random.nextBytes(secret);

        byte[] nonceBytes = new byte[16];
        random.nextBytes(nonceBytes);
        byte[] body = "{\"amount\":120000,\"currency\":\"VND\"}"
                .getBytes(StandardCharsets.UTF_8);
        RequestData r = new RequestData(
                "POST", "/v1/transfers?tenant=merchant-42",
                "application/json", body,
                CLIENT_ID, KEY_ID,
                Long.toString(Instant.now().getEpochSecond()),
                B64.encodeToString(nonceBytes));

        SignedHeaders signed = sign(r, secret);
        System.out.println("Valid signature: "
                + verifyMac(r, signed, secret));

        byte[] originalMac =
                strictDecodeBase64Url(signed.signature(), 43, 32);

        byte[] wrongFirst = originalMac.clone();
        wrongFirst[0] ^= 0x01;
        System.out.println("First byte changed accepted: "
                + verifyMac(r,
                    withSignature(signed, B64.encodeToString(wrongFirst)),
                    secret));

        byte[] wrongLast = originalMac.clone();
        wrongLast[31] ^= 0x01;
        System.out.println("Last byte changed accepted: "
                + verifyMac(r,
                    withSignature(signed, B64.encodeToString(wrongLast)),
                    secret));

        System.out.println("Padded Base64URL accepted: "
                + verifyMac(r,
                    withSignature(signed, signed.signature() + "="),
                    secret));

        System.out.println("Noncanonical pad bits accepted: "
                + verifyMac(r,
                    withSignature(signed,
                        nonCanonicalLastChar(signed.signature())),
                    secret));

        System.out.println("Changed method accepted: "
                + verifyMac(withMethod(r, "DELETE"), signed, secret));
        System.out.println("Changed URI accepted: "
                + verifyMac(withTarget(r,
                    "/v1/transfers?tenant=merchant-99"), signed, secret));

        byte[] changedBody = r.body();
        changedBody[0] ^= 0x01;
        RequestData altered = new RequestData(
                r.method(), r.rawTarget(), r.contentType(), changedBody,
                r.clientId(), r.keyId(), r.timestamp(), r.nonce());
        System.out.println("Changed body accepted: "
                + verifyMac(altered, signed, secret));

        Arrays.fill(secret, (byte) 0);
        Arrays.fill(originalMac, (byte) 0);
        Arrays.fill(wrongFirst, (byte) 0);
        Arrays.fill(wrongLast, (byte) 0);
        Arrays.fill(changedBody, (byte) 0);
        Arrays.fill(body, (byte) 0);
    }
}
```

Expected output:

```text
Valid signature: true
First byte changed accepted: false
Last byte changed accepted: false
Padded Base64URL accepted: false
Noncanonical pad bits accepted: false
Changed method accepted: false
Changed URI accepted: false
Changed body accepted: false
```

Nonce, secret, and signature values are generated with `SecureRandom`, so each run produces different bytes. For both mutations—“wrong first byte” and “wrong last byte”—the **boolean result** must be `false`; the program **does not assert** that measured wall-clock execution time on your machine is strictly equal.

### 6.2. Why Does the Example Use Both `equals` and `isEqual`?

In the code:

```java
// Comparing PUBLIC identifiers/syntax may use equals:
"POST".equals(r.method())
CLIENT_ID.equals(r.clientId())
KEY_ID.equals(r.keyId())

// Comparing strings to check canonical Base64URL representation:
B64.encodeToString(decoded).equals(text)

// MAC bytes: use the proper digest comparison API, not Arrays.equals:
MessageDigest.isEqual(expectedMac, receivedMac)
```

This is a **deliberate choice**. Public identifiers and text representation rules are handled at the parsing layer, whereas `expectedMac` is secret-derived data. `String.equals` in checking **canonical Base64URL representation** does not replace MAC comparison and is never used to decide “MAC valid.”

### 6.3. Why Not Convert MAC to Hex and Compare With `String.equals`?

`HexFormat` can display a 32-byte MAC as 64 hex characters. That is a valid format **if a real API specifies hex**, yet the verifier should still:

1. Check the contracted text (e.g., exactly 64 lowercase hex characters).
2. Decode to 32 raw bytes.
3. Recompute expected 32 bytes via `Mac`.
4. Use `MessageDigest.isEqual(expected, received)`.

Never substitute lexicographic or string comparisons for MAC byte verification merely because hex strings are easier to read.

### 6.4. What the Demo Does Not Yet Protect

`verifyMac` performs validation and signature comparison on an in-memory `RequestData`, but it **does not**:

- Read headers from an HTTP parser and detect duplicate `X-Signature` headers.
- Inspect `Content-Encoding`, framing, or route rewrites at a proxy/gateway.
- Look up key/audience/scope states from a production registry or handle rotation.
- Check whether the timestamp is actually in-window or whether the nonce was already used.
- Enforce authorization by scope, tenant, object, and actual action.

In a real deployment, the HTTP ingestion layer must uphold those invariants. **A constant-time comparison does not turn an entire verifier into a secure authentication system by itself.**

## 7. Practical Limits of Timing-Attack Protection

### 7.1. Constant-Time Comparison Does Not Mean Constant-Time Response

An API can call `MessageDigest.isEqual` accurately while overall response times still vary because:

- Malformed signatures are rejected before computing HMAC.
- Nonexistent client IDs/key IDs return faster from the registry than existing keys.
- Expired timestamps halt requests before body reading/hashing.
- Larger bodies take longer for SHA-256/HMAC and I/O.
- Duplicate vs. fresh nonces take different paths in Redis/databases.
- Authorization hitting databases or caches creates timing differences by resource state.
- JIT compilation, garbage collection, OS scheduling, and networking add observation noise.

Therefore, the accurate statement is: **raw MAC byte comparison uses a timing-appropriate primitive**, while the full path still requires **side-channel and error-disclosure evaluation** under a threat model. Never claim “HTTP authentication is completely constant-time” simply for calling one API.

### 7.2. Which Early Differences Are Acceptable?

Not every early branch is a vulnerability:

| Branch | Inspected Value | Security Perspective |
| --- | --- | --- |
| Missing/non-43-char header | Publicly specified format | Early reject is fine; still enforce load limits and consistent errors. |
| Decoded nonce is not 16 bytes | Public format | Reject per contract; no need to compute MAC on malformed data. |
| Body exceeds 1 MiB limit | Public/observable request size | Early reject protects resources. |
| Method outside allowlist | Public semantics | Reject per route policy. |
| Key ID does not exist | **Registry state can be sensitive** | Consider identity enumeration oracles via timing/status, rate limits, and error policies. |
| MAC byte mismatch at index 0 vs. 31 | **Secret-derived** data | Never use early-exit routines; use `MessageDigest.isEqual`. |
| Insufficient authorization | Principal/resource/policy | Cannot assume constant-time; avoid leaking unauthorized resources. |

Some public fields, when combined with internal state, can still create an **oracle**. For instance, a response revealing that a key ID exists can aid enumeration even when MAC bytes are safely compared. Assess information sensitivity and error interfaces carefully.

### 7.3. Do Not Hand-Roll “Constant-Time” Loops Without Verification

Code like this sometimes appears:

```java
int diff = 0;
for (int i = 0; i < expected.length; i++) {
    diff |= expected[i] ^ received[i];
}
return diff == 0;
```

It avoids `return` inside the loop, yet is **insufficient** to claim constant-time execution in every environment:

- If the two arrays differ in length, indexing can throw an exception or require branching.
- Compiler/JIT and runtime optimizations can alter execution; custom code lacks the contract and verification level of a standard primitive.
- Developers can accidentally skip tail bytes, compare only prefixes, or introduce bugs when changing algorithms/MAC lengths.

**Prefer standard library APIs designed for this purpose** over proving bitwise loops yourself. Read the documentation for your exact JDK version and test both valid and invalid input paths.

### 7.4. Should You Try Measuring With `System.nanoTime()`?

An ad-hoc microbenchmark running `System.nanoTime()` over a few thousand iterations **proves neither** that a function is constant-time nor that it is exploitable:

- JVM startup, warmup, JIT, GC, CPU frequency, branch prediction, and OS noise skew results.
- Local measurements on one JDK build do not represent every deployment.
- End-to-end network measurements also suffer latency, load balancing, TLS, and retries.
- Compilers may optimize away test calls if outputs go unused or fixtures are poorly constructed.

If side-channel investigation is needed, use rigorous testing/benchmarking methodology in controlled environments, specialist reviews, and a clear threat model. In this lesson, **checking the API contract** and functional MAC-protection tests come first; never treat noisy timing charts as “proof” of safety.

## 8. Production HMAC Verification Flow: MAC Comparison Is One Step Among Many

For a service receiving `POST /v1/transfers?tenant=merchant-42`, a verification flow can look like this:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / Edge
    participant V as HMAC verifier
    participant K as Credential registry
    participant N as Shared nonce store
    participant B as Business service
    C->>G: Request + Base64URL X-Signature
    G->>V: Method/URI/headers/body at trust boundary
    V->>V: Validate framing, syntax, duplicate headers, size
    V->>K: Look up (clientId, keyId), audience, key status
    K-->>V: Registered shared secret and principal policy
    V->>V: Timestamp range, SHA-256(body), canonical compare-v1
    V->>V: Strict-decode 43 chars into 32 MAC bytes
    V->>V: HMAC-SHA256(expected)
    V->>V: MessageDigest.isEqual(expected, received)
    alt Bad MAC or bad key policy
        V-->>C: Reject auth, create no principal
    else Valid MAC
        V->>N: Atomic claim (audience, clientId, keyId, nonce)
        alt Nonce already used / store error
            N-->>V: Replay/fail-closed
            V-->>C: Reject
        else Fresh nonce
            N-->>V: Claim succeeded
            V->>B: Authenticated principal + signed request
            B->>B: Authorization scope/tenant/resource/action
            alt Unauthorized
                B-->>C: 403 or policy-defined response
            else Authorized
                B->>B: Check business rules and commit
                B-->>C: Business result
            end
        end
    end
```

### 8.1. Do Not Trust a Client-Supplied Canonical String

An anti-pattern:

```java
// DO NOT DO THIS: computing MAC solely over a client-supplied string.
String receivedCanonical = header("X-Canonical-Request");
byte[] expected = hmac(serverSecret, receivedCanonical);
return MessageDigest.isEqual(expected, receivedMac);
```

If the server fails to reconcile `receivedCanonical` fields against **the actual received method/URI/headers/body**, a client can sign a cryptographically valid string that **does not reflect the executed request**.

The server must build the canonical string itself per contract using data at the right trust boundary. A matching HMAC cannot fix discrepancies between the signed request and the post-rewrite or post-normalization request.

### 8.2. Replay Protection Must Be Independent of `MessageDigest.isEqual`

Even when:

```text
MessageDigest.isEqual(expectedMac, receivedMac) == true
```

an old, still-valid request can be replayed **verbatim**. HMAC has no memory. To stop replays, the system needs:

- **Signed timestamp** (e.g., Unix epoch seconds) checked within a window, illustratively `±300 seconds`.
- **Signed nonce**, 16 random bytes encoded as unpadded Base64URL in the sample contract.
- After a valid MAC, **claim the nonce once** scoped to `(audience, clientId, keyId, nonce)` via an **atomic insert-if-absent** operation in a store shared across instances.
- If the nonce store errors or the nonce is already claimed, reject per policy; never skip replay protection.
- Nonce TTL must cover the entire window during which the request can be replayed. With a `±300-second` window, a TTL of around **610 seconds from claim time** provides margin for requests received at the very start of the window.

Note that **business idempotency** is a separate mechanism: a fresh request with a new nonce/signature for the same transfer can still trigger duplicate transactions. If the API must prevent double payments, it needs a signed Idempotency-Key and proper transaction/result storage.

### 8.3. Check Permissions on the Real Resource, Not Just the Signature

Suppose the registry confirms `transfer-worker-prod`’s credentials, yet the principal is only allowed to transfer funds for `merchant-42`. If the client holding a valid secret self-signs a request for `merchant-99`:

- `MessageDigest.isEqual` **may return true**: the request genuinely was signed by a valid client.
- **Authorization must return false**: the principal is not allowed to act on that tenant.
- Never let the gateway verify HMAC on path A while the backend executes rewritten path B; permissions must be checked on the **effective resource/action**.

Constant-time MAC comparison does not replace registry identity checks, scope checks, object/tenant authorization, business validation, or transactions/idempotency.

## 9. Key Rotation, Multi-Client Setups, and Key Selection

An M2M API typically serves multiple clients, and each client may simultaneously have old and new keys during a rotation window.

### 9.1. Look Up Keys by Signed Metadata

```text
HTTP header:
  X-Client-Id = transfer-worker-prod
  X-Key-Id    = key-2026-11

Registry:
  (transfer-worker-prod, key-2026-11)
     -> audience=payments-api-prod
     -> algorithm=HmacSHA256
     -> status=ACTIVE
     -> secretBytes=[securely held bytes]
```

The server uses the **untrusted** identifier pair to locate one scoped record. Only after checking key status, audience, and a valid HMAC is an authenticated principal created. `keyId` is a **key-lookup hint**, not a shared secret and not self-proving identity.

### 9.2. Why Not “Try Every Key Until a MAC Matches”?

Anti-pattern:

```text
for each registeredSecret in everyClientKey:
    if MessageDigest.isEqual(
         HMAC(registeredSecret, canonical), receivedMac):
        accept as that client
```

Even though the MAC comparison has good timing properties, a “try all keys” architecture causes:

- HMAC computation cost and latency to depend on **the matching key’s position**.
- Increased key/client enumeration oracle risk and a wider DoS surface.
- Easy omission of revoked/expired, audience, and contract checks on fallback keys.
- Identity ambiguity if a shared secret spans multiple clients without clear policy.

Instead, **locate the key from `(clientId, keyId)`** plus audience/contract, verify status, and validate against that single key. If a different specification genuinely requires trying a bounded set of credentials, it needs a dedicated design and threat model; never add fallbacks just to let signatures “pass.”

### 9.3. During Key Rotation

| Key State | Impact on Comparison Step |
| --- | --- |
| `ACTIVE` | Permitted for verification using the registered secret and raw MAC comparison. |
| `RETIRING` | May be permitted during a bounded overlap window per policy, then rejected. |
| `REVOKED` | Reject **even if the raw MAC mathematically matches** under the old secret. |
| Nonexistent Key ID | Create no principal; responses designed to avoid exposing unnecessary registry details. |
| Client/contract/audience mismatch | Reject per policy; do not try other secrets. |

**Key rotation does not change how MACs are compared.** While the algorithm remains HMAC-SHA256, the MAC remains 32 bytes and `MessageDigest.isEqual` still applies. Each new key must have an **independently generated secret with sufficient entropy**, provisioned securely; renaming a key ID or re-encoding an old secret is not real rotation.

### 9.4. Considering Key Enumeration Timing

If the path for an **existing** key ID takes noticeably longer than a **nonexistent** key ID, an external observer may spot a difference even when MACs are compared safely. Depending on the threat model, you can:

- Return consistent public authentication errors without announcing “this key exists but MAC is wrong.”
- Rate-limit requests, cap input sizes, and bound HMAC computations triggerable per caller.
- Use registries/caches with appropriate access policies and timeouts.
- Evaluate equalizing path timing **when truly necessary**, avoiding brittle sleep delays that invite DoS or still leak variance.

There is no universal “fixed 100 ms sleep” cure for timing oracles; network latency, backends, queues, and other branches can still leak signals while sleep degrades throughput.

## 10. Gateways, API Frameworks, and Subtle Errors

### 10.1. Proxy Rewrites Are Not a Bug in `MessageDigest.isEqual`

Example:

```text
Client signs:
POST /external/v1/transfers?tenant=merchant-42

Gateway forwards:
POST /internal/v1/transfers?tenant=merchant-42
```

If the backend builds its canonical request from the **post-rewrite** raw target, it computes a different expected MAC and `isEqual` returns false. **Do not “fix” this by switching to `String.equals`, dropping URI signing, or trying multiple canonical strings.**

Two architectural patterns exist:

1. **Verify at the gateway before rewriting**, then pass the authenticated principal and bound operation to the backend over a secured internal channel, stripping any external self-declared principal headers.
2. **Verify at the backend using trusted original data**, preserved by the gateway or forwarded via tamper-resistant internal metadata bound to the exact request. Never trust an external `X-Original-URI`.

### 10.2. Other Transformations That Change Expected MACs

| Transformation | Affected Field | What to Check |
| --- | --- | --- |
| Reordering query params | Raw target | Does the contract sign raw queries or parsed canonical queries? |
| Decoding `%2F` or dot segments | Path | Do gateway and backend resolve the same effective resource? |
| Method override | HTTP method | Does the MAC protect the method the handler actually executes? |
| Appending `charset=UTF-8` | Content-Type | Was a signed header mutated before the verifier? |
| JSON parse then reserialize | Exact body bytes | Does the body hash still match the bytes the client signed? |
| Changing chunk framing with same payload | HTTP transfer framing | Never include chunk sizes in body SHA-256 if the contract signs content bytes. |
| Gzip decompression before verify | Body/Content-Encoding | Choose the right signing boundary; never silently transform. |
| Duplicate `X-Signature` | Header parsing | Reject; do not pick an arbitrary header. |
| Standard Base64 instead of Base64URL | Signature encoding | Strictly decode per contract; no fallback. |

The verifier must construct **one exact canonical representation** per contract version and **compare exact raw MAC bytes**. Parser/gateway mismatches must be fixed at the trust boundary or contract, not by loosening verification.

### 10.3. Format Errors and MAC Errors Do Not Require Identical Internal Statuses

The system can internally distinguish:

- `INVALID_SIGNATURE_FORMAT`: invalid canonical Base64URL.
- `INVALID_CANONICAL_REQUEST`: method/URI/headers/body violate contract.
- `INVALID_MAC`: valid format, but raw MAC mismatches.
- `EXPIRED_TIMESTAMP` / `REPLAYED_NONCE`: HMAC may be valid, but request fails freshness.
- `REVOKED_KEY`: invalid credential.
- `FORBIDDEN_RESOURCE`: valid authentication, insufficient permissions.

Logging granular error codes **in internal telemetry** is very useful. Public responses, however, must follow the API contract and avoid disclosing key existence, mismatched byte positions, or unauthorized resource details. Never log shared secrets, sensitive raw bodies, expected MACs, or values usable for replays. Use correlation IDs and appropriate aggregated metrics/hashes for debugging.

## 11. Test Matrix: Valid/Invalid and Sensitive Scenarios

Test both **the comparison** and **the entire authentication flow**.

| Test Case | Input | Expected |
| --- | --- | --- |
| Valid MAC | Exact 32-byte HMAC → 43-char Base64URL | Strict decode to 32 bytes; `MessageDigest.isEqual` returns true. |
| Wrong first byte | Flip `receivedMac[0]` | False, without exposing mismatched byte index. |
| Wrong last byte | Flip `receivedMac[31]` | False, without exposing mismatched byte index. |
| Different array objects, same bytes | `a.clone()` compared to `a` | `==` is false, `MessageDigest.isEqual` is true. |
| Wrong signature length | 42 or 44 characters | Reject per contract before MAC. |
| Padded Base64URL | Appended `=` | Reject even if a lenient decoder yields the same bytes. |
| Hex signature | 64 hex chars | Reject if contract uses Base64URL only. |
| Standard Base64 alphabet | `+` or `/` | Reject; do not auto-translate alphabets. |
| Noncanonical pad bits | Final Base64URL char has wrong pad bits | Strict decode/re-encode detects and rejects. |
| Embedded whitespace in signature | Spaces/tabs/CRLF | Reject per contract; do not strip arbitrarily. |
| Duplicate `X-Signature` header | Two distinct values | Reject before choosing either value. |
| Wrong body hash | Body modified after signing | HMAC/body check fails; no business execution. |
| Method changed after signing | POST → DELETE | Fails due to method/grammar/canonical mismatch. |
| Raw URI altered | Different tenant or reordered query | HMAC fails or query rejected. |
| Key ID swapped | Old signature with new `X-Key-Id` | Reject/fail verification; no key fallback. |
| Revoked key | MAC mathematically valid with old key | Reject per credential policy. |
| Stale timestamp | Outside `±300s` window | Reject even with valid MAC. |
| Replayed request | Repeated nonce and valid MAC | Atomic nonce store rejects. |
| Concurrent same nonce on two nodes | Simultaneous requests on two instances | At most one nonce claim succeeds. |
| Valid client lacking permissions | Out-of-scope tenant | MAC may match; **authorization denies**. |
| Gateway target rewrite | Client and backend build different canonical strings | Block mismatch or verify at proper boundary; never drop URI signing. |
| Gateway alters Content-Type/body | Signed bytes altered | Reject or fix transform at trust boundary. |
| Nonexistent Key ID | Metadata lookup fails | Do not expose registry internals; rate-limit per policy. |
| Multiple SDKs | Java/Go/Node share same test vector | MAC bytes and Base64URL must match regardless of charset/line-ending defaults. |

### 11.1. Independent HMAC Test Vector

Before testing HTTP canonical requests, verify HMAC-SHA256 against a public test vector such as **RFC 4231 test case 1**:

```text
Key: 20 bytes, each byte 0x0b
ASCII Message: "Hi There"

Expected HMAC-SHA256 hex:
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

Illustrative Java snippet:

```java
byte[] testKey = new byte[20];
java.util.Arrays.fill(testKey, (byte) 0x0b);

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(testKey, "HmacSHA256"));
byte[] actual = mac.doFinal(
        "Hi There".getBytes(StandardCharsets.US_ASCII));

byte[] expected = java.util.HexFormat.of().parseHex(
        "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7");

System.out.println(MessageDigest.isEqual(expected, actual)); // true
```

This snippet belongs **inside `main` or a method with matching imports**, not as a standalone Java file. The vector verifies the HMAC algorithm and raw byte comparison; it does **not** verify HTTP canonical requests, key registries, timestamps, nonces, or authorization.

### 11.2. Canonical Request Test Vectors Across Multiple SDKs

Beyond the basic HMAC vector, provide a fixture using a **dummy secret** containing:

1. Method and raw path/query, Content-Type, exact body bytes (hex/Base64), and body SHA-256.
2. Client ID, key ID, audience, timestamp, nonce, and contract version.
3. **11-line UTF-8** canonical request, LF with no trailing LF, plus the hex-encoded byte sequence.
4. 32-byte raw MAC and 43-character unpadded Base64URL signature.
5. Mutations: flipped first/last bytes, bad pad bits, altered URI/body, revoked key, nonce replay, and unauthorized tenant.

Do not verify timing safety by eyeballing a few nanosecond readings on a laptop. Functional tests must verify **proper accept/reject cases**; timing evaluation requires a dedicated plan and methodology.

## 12. Hands-On Lab

Build a Java 17 verifier for `POST /v1/transfers?tenant={tenantId}` with HMAC-SHA256.

1. **Design the `compare-v1` contract:** 11 canonical lines, UTF-8, LF with no trailing LF; method, raw target, Content-Type, body hash, timestamp, nonce, clientId, keyId, and audience all signed.
2. **Provision secrets:** use `SecureRandom` to generate a 32-byte raw secret assigned to `(clientId, keyId)` in a test registry; never place secrets in HTTP headers.
3. **Write the signer:** SHA-256 of exact body, HMAC-SHA256 over canonical bytes, unpadded Base64URL of raw MAC. Save test vectors for cross-SDK checks.
4. **Write a strict decoder:** accept only 43 chars `[A-Za-z0-9_-]`, decode strictly to 32 bytes, re-encode to check canonical pad bits.
5. **Write the verifier:** read actual received method/URI/headers/body, look up the secret from the registry, compute `expectedMac`, and use `MessageDigest.isEqual(expectedMac, receivedMac)` rather than `String.equals` or `Arrays.equals`.
6. **Test object-equality bugs:** create `byte[] cloned = expected.clone()`, compare `expected == cloned` vs. `MessageDigest.isEqual(expected, cloned)` to observe the difference.
7. **Test mutations:** flip first and last MAC bytes, alter Content-Type/body/URI, add padding, craft noncanonical Base64URL; verify each fails at the right layer.
8. **Add timestamp and nonce store:** `±300 seconds`, 16-byte nonce, atomic claim with TTL covering the full window. Replay the exact request and test duplicate nonces across two nodes.
9. **Add key rotation:** new key with fresh secret, bounded overlap; revoked keys rejected even if MAC matches the old secret. Never try multiple keys/algorithms to find a match.
10. **Test gateway behavior:** enable path rewrites, query normalization, or body transforms; prove errors stem from canonical bytes/trust boundaries, not `isEqual`.
11. **Enforce authorization:** a client with a valid MAC lacking permission for another tenant must be blocked **after authentication**.
12. **Review timing and errors:** separate public format checks from sensitive MAC data; never emit expected MACs, secrets, or sensitive raw bodies into public logs.

**Self-Evaluation Questions:**

- Why is `a.equals(b)` on two `byte[]` arrays different from `Arrays.equals(a, b)`?
- Why can `Arrays.equals` produce the right content result yet fail to be the recommended MAC comparison primitive?
- Why should the fixed-length `expectedMac` be passed as the first argument to `MessageDigest.isEqual`?
- Why must a 43-character Base64URL signature be decoded into a 32-byte MAC before comparison?
- Can an invalid-length signature be rejected before computing HMAC? When does an early branch become a sensitive oracle?
- Does a request with a valid MAC guarantee it is not a replay or that the client is authorized for the tenant?
- If a gateway mutates the URI and the MAC fails, does replacing `MessageDigest.isEqual` with another comparator solve the real problem?
- Why can an entire HTTP endpoint not be declared constant-time from a single `isEqual` call?
- Why can an old revoked HMAC key still produce a mathematically valid MAC yet be rejected by the server?

## 13. References

- **Java SE 17 — `java.security.MessageDigest.isEqual(byte[], byte[])`:** specification of digest comparison and timing properties; verify against the exact JDK version in production.
- **Java SE API — `java.util.Arrays`, `java.util.Objects`, `java.lang.String`:** semantics of ordinary equality operations and their limits for MAC verification.
- **Java SE API — `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.util.Base64`:** HMAC-SHA256, raw secrets, and signature encoding/decoding.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** cryptographic foundation of HMAC.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA Algorithms:** HMAC-SHA256 test vectors for cross-SDK verification.
- **RFC 4648 — The Base16, Base32, and Base64 Data Encodings:** Base64URL, length/padding, and canonical pad bits.
- **RFC 9110 — HTTP Semantics:** HTTP methods, request URIs, fields, and message semantics.

**Conclusion:** In HMAC request authentication, **never use `equals` arbitrarily at the signature comparison step**. Choose a deterministic canonical request contract, strictly decode the signature to **raw MAC bytes**, compute expected HMAC on the server using the registered secret, and call **`MessageDigest.isEqual(expectedMac, receivedMac)`**. Understand the exact scope of protection: a timing-appropriate comparison protects **only one link**. Gateways, canonicalization, nonce replay, key rotation, authorization, and business logic must still be verified independently for HTTP request authentication to truly be secure.

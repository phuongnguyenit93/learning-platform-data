# MAC output: HMAC results, encoding, and request signature verification

In the **HMAC** chapter, the term **MAC output** refers to the **resulting byte sequence** returned by a *Message Authentication Code* algorithm after processing a message with a secret key. For HTTP request authentication using HMAC (*Hash-based Message Authentication Code*), the input message is typically a **canonical request** agreed upon by client and server; the key is a **shared secret** bound to the client's credential.

For example, with HMAC-SHA256, the output is **32 bytes (256 bits)**. Clients usually encode these 32 bytes as Base64 or hex to send in an HTTP header. The server does not compare the "meaning" of the request or blindly trust the received signature string: the server must reconstruct the exact signed data, compute the **expected MAC output** using the shared secret, and compare the bytes securely.

This lesson belongs to module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`: designing HMAC request authentication with a canonical request covering method, URI, headers, or body per signing contract; verifying signatures; preventing replay with timestamps/nonces; key rotation; and testing through proxies/gateways. The central topic here is **MAC output** and how to handle this result properly in the protocol.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish HMAC input data, shared secrets, binary MAC output, and encodings used to transmit the output over HTTP.
2. Explain why HMAC-SHA256 returns 32 bytes, while Base64/hex only change representation without changing the MAC.
3. Generate, encode, decode, and verify MAC output in Java 17 using `Mac`, `SecretKeySpec`, `Base64`, and `MessageDigest.isEqual`.
4. Identify integration bugs related to tag length, Base64 variants, signing wrong bytes, algorithm mismatch, proxied requests, and uncontracted MAC truncation.
5. Combine MAC verification with timestamps, nonces, key rotation, and authorization to protect real-world APIs.

## 2. What is MAC output really?

An HMAC function takes two inputs:

- **Secret key** `K`: a secret byte sequence shared by the MAC generator and verifier.
- **Message** `M`: the byte sequence to authenticate; in APIs this is typically the UTF-8 bytes of the canonical request, possibly containing a body hash.

Output:

\[
T = \operatorname{HMAC}_{K}(M)
\]

Here `T` is the **MAC output**, also called the **authentication tag**. HMAC is constructed from a cryptographic hash function; for example, HMAC-SHA256 uses SHA-256. Per the HMAC construction:

\[
\operatorname{HMAC}_{K}(M) =
H\left((K' \oplus \mathrm{opad}) \parallel
H((K' \oplus \mathrm{ipad}) \parallel M)\right)
\]

Where `K'` is the key processed and padded to the hash function's block size, `\oplus` is XOR, `\parallel` is byte concatenation, and `ipad` and `opad` are two fixed padding sequences. For SHA-256, the block size is **64 bytes** and the digest output size is **32 bytes**, so a full HMAC-SHA256 MAC output is also **32 bytes** long.

In Java applications, use the standard `javax.crypto.Mac` API; do not implement the HMAC formula yourself. Naively concatenating `SHA256(secret || message)` or `SHA256(message || secret)` is **not equivalent to HMAC** and can introduce security vulnerabilities.

### Properties to understand accurately

| Property | Practical meaning |
| --- | --- |
| Key-dependent | The same message with a different shared secret generally produces a different MAC. Knowing only the message and tag is insufficient to deduce a strong secret. |
| Message-dependent | Changing one byte in the **signed** data almost certainly produces a different tag. An **unsigned** byte can be altered without HMAC detecting it. |
| Deterministic | Given the **exact same key bytes, message bytes, and algorithm**, the output is always identical. HMAC adds no randomness of its own. |
| Fixed length | Full HMAC-SHA256 returns 32 bytes and HMAC-SHA512 returns 64 bytes, regardless of message length. |
| Does not encrypt | MAC output does not conceal the body. HTTPS/TLS is still required for transport confidentiality. |
| Authentication capability | A valid MAC supports concluding that the sender can use the right secret; it does not prove end-user identity or resource permissions. |

**Common misconception:** HMAC is a symmetric MAC; the server also holds the secret and can produce tags just like the client. Thus "signature" in a header name is usually a **protocol-level term**, not synonymous with an asymmetric digital signature or non-repudiation proof.

## 3. From 32 bytes of MAC output to a header value

HTTP headers carry text data, whereas MAC output is binary data. Therefore, the protocol must specify how those **same 32 bytes** are represented as a string:

| Full HMAC-SHA256 representation | Size | Notes |
| --- | --- | --- |
| Raw bytes | 32 bytes | True output of `Mac.doFinal()`; cannot be placed directly into a text header. |
| Lowercase hex | 64 ASCII chars | Easy to inspect visually; twice as many characters as bytes. |
| Standard Base64, padded | 44 ASCII chars, ending with one `=` | More compact than hex; contract must specify padding and the standard Base64 alphabet. |
| Base64URL, unpadded | 43 ASCII chars | Convenient when using a URL-safe alphabet; **different encoding rules** from standard Base64. |

Illustrative example of a **real** HMAC-SHA256 output (public test vector RFC 4231, case 1):

```text
Algorithm : HmacSHA256
Key       : 20 bytes, each byte is 0x0b
Message   : "Hi There" (ASCII, without quotes)
MAC (hex) : b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
Length    : 32 bytes = 256 bits = 64 hex characters
```

This is a vector for testing the **HMAC calculation**: the key and message are public, so never use them as real credentials. It is not yet an HTTP request signature, as it lacks a canonical request or bound credential/audience/timestamp/nonce.

> **Important rule:** Base64 is not security encryption. Converting `raw MAC -> Base64 -> raw MAC` must preserve **every single byte**. Never convert MAC output via `new String(bytes, UTF_8)`: HMAC data is arbitrary binary that may contain invalid UTF-8 byte sequences, causing replacement characters on decoding.

### Choose a single wire format

Suppose API protocol `HMAC-SHA256-V1` specifies:

```http
X-Signature: v1=<BASE64_STANDARD_PADDED_OF_FULL_32_BYTE_HMAC>
```

Then the verifier must validate completely:

1. The version prefix is exactly `v1=`.
2. The remainder is standard Base64 with padding per contract, with no whitespace, newlines, or out-of-alphabet characters.
3. It decodes to exactly **32 bytes**; never implicitly accept a 16-byte tag or an empty string.
4. If the protocol requires canonical Base64, re-encoding the decoded bytes must yield the exact input string.
5. Compare **bytes** against the output computed by the server via HMAC-SHA256, not case-insensitive or ad-hoc string comparisons.

A contract may choose hex or Base64URL instead of standard Base64, but all clients and verifiers must follow the same convention. Having the backend arbitrarily "try Base64 then try hex" makes the protocol ambiguous, widens the bug surface, and complicates cross-language testing.

## 4. Where does MAC output sit in HMAC HTTP request authentication?

Diagram illustrating the difference between **computing the body hash**, **computing HMAC over the canonical request**, **encoding the tag**, and **verifying the tag**:

```mermaid
flowchart TD
    subgraph CLIENT["Client"]
      A["Method + raw URI + selected headers + raw body"] --> B["SHA-256(raw body bytes)"]
      A --> C["Canonical request per V1 contract"]
      B --> C
      D["Shared secret"] --> E["HMAC-SHA256(secret, UTF8(canonical))"]
      C --> E
      E --> F["Raw MAC output: 32 bytes"]
      F --> G["Base64 + prefix v1="]
      G --> H["HTTP request X-Signature"]
    end
    subgraph SERVER["Server / Gateway"]
      I["X-Key-Id looks up active secret"] --> J["HMAC-SHA256 on server-built canonical"]
      K["Actually received method / URI / headers / body"] --> J
      J --> L["Expected 32 bytes"]
      H --> M["Check format, Base64 decode"]
      M --> N["Supplied 32 bytes"]
      L --> O["Secure MAC byte comparison"]
      N --> O
    end
```

The body hash function and the HMAC function serve **two different purposes**:

- `SHA256(rawBody)` is an **unkeyed digest**. Putting the digest in the canonical request binds the body content without embedding the entire body in the signing string.
- `HMAC-SHA256(secret, canonicalBytes)` is a **keyed MAC**. Its 32-byte result is the value encoded into the signature header.

Never send `SHA256(body)` and call it an "HMAC signature": anyone can compute SHA-256 of the body since no secret is involved. Nor may you trust a client-sent `bodyDigest` without the server computing it from the raw body the request actually carries.

### Canonical request contract example

To clarify how inputs affect MAC output, consider an orders API with the following illustrative contract version (not a universal standard across all APIs):

| Component | V1 Convention |
| --- | --- |
| Algorithm | `HmacSHA256`, **full 32-byte** output, signature header uses standard padded Base64. |
| Key | `X-Key-Id` identifies a single active secret belonging to one client and audience. |
| First line | `HMAC-SHA256-V1`, followed by fixed audience `orders-api-prod`. |
| Method | E.g., `POST`, kept uppercase per contract. |
| URI | Raw path and raw query in the **actual order sent**, excluding fragment. |
| Headers | `content-type`, `x-key-id`, `x-timestamp`, `x-nonce` in the exact specified format. |
| Body | `sha256:` followed by lowercase hex of SHA-256 computed from **raw bytes**, even when body is empty. |
| Line joining | UTF-8; LF (`\n`) between lines; **no** trailing LF. |

Request sent by client:

```http
POST /v1/orders?currency=VND&channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: AFx3PZPdw2StlFvc4KcTmA
X-Signature: v1=<BASE64_OF_HMAC_OUTPUT>

{"sku":"BK-42","quantity":2}
```

Corresponding canonical request:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?currency=VND&channel=partner
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:AFx3PZPdw2StlFvc4KcTmA
sha256:<64_LOWERCASE_HEX_CHARS_FOR_RAW_BODY>
```

Values in `<...>` are **placeholders** highlighting data to compute, not valid signatures. The client computes `SHA256(bodyBytes)`, replaces the `sha256:...` line with the exact hex digest, and then:

```text
canonicalBytes   = UTF8(canonicalRequest)
rawMacOutput     = HMAC_SHA256(secretBytes, canonicalBytes)  // 32 bytes
encodedMacOutput = Base64_STD_WITH_PADDING(rawMacOutput)     // 44 ASCII chars
X-Signature      = "v1=" + encodedMacOutput
```

The server reads `X-Key-Id` to select the secret, yet **only assigns client identity after successful verification**. The server recomputes the digest from the raw body and builds the canonical request from the received request, uses the retrieved secret to produce `expectedMac`, and compares against the client-sent tag.

### Why does MAC output change with the same credential?

The same shared secret produces a new tag whenever any part of the canonical request changes:

- Changing `POST` to `PUT` changes canonical bytes.
- Changing raw query `?a=1&b=2` to `?b=2&a=1` changes the tag under a raw-query contract.
- Adding a space or newline to the JSON body changes `SHA256(body)`, changing the tag.
- Changing a signed timestamp or nonce changes the tag, even if method/URI/body are identical.
- Switching to a new key during rotation also produces a different tag even with identical canonical bytes.

Conversely, **if you omit** a header or parameter affecting routing/business logic from signing, changing that value may leave the tag unchanged. Thus protection quality depends on the **signed data contract**, not solely on MAC output length.

## 5. Java 17: computing MAC output, Base64 encoding, and verifying

The following example uses **Java 17**. It covers cryptography and tag format checks; a real-world HTTP adapter is responsible for reading raw method/URI/headers/body, validating each header's format, and **reliably** building the canonical request.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class MacOutputDemo {
    private static final String ALGORITHM = "HmacSHA256";
    private static final String WIRE_PREFIX = "v1=";
    private static final int SHA256_MAC_BYTES = 32;

    private MacOutputDemo() {}

    // Generates binary MAC output. Shared secret and canonicalBytes must come
    // from a trusted source and match the signing contract.
    public static byte[] macOutput(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        if (secret == null || secret.length == 0 || canonicalBytes == null) {
            throw new IllegalArgumentException("Missing HMAC input");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(canonicalBytes);
    }

    // Encodes 32-byte HMAC-SHA256 per V1 protocol.
    public static String encodeSignature(byte[] rawMac) {
        if (rawMac == null || rawMac.length != SHA256_MAC_BYTES) {
            throw new IllegalArgumentException("Invalid MAC length");
        }
        return WIRE_PREFIX + Base64.getEncoder().encodeToString(rawMac);
    }

    // Server computes expected MAC using the secret looked up via keyId.
    // canonicalBytes must be REBUILT from the actually received HTTP request.
    public static boolean verify(
            byte[] serverSecret,
            byte[] canonicalBytes,
            String suppliedHeader)
            throws GeneralSecurityException {
        if (serverSecret == null || serverSecret.length == 0
                || canonicalBytes == null || suppliedHeader == null
                || !suppliedHeader.startsWith(WIRE_PREFIX)) {
            return false;
        }

        String suppliedBase64 =
                suppliedHeader.substring(WIRE_PREFIX.length());
        byte[] suppliedMac;
        try {
            suppliedMac = Base64.getDecoder().decode(suppliedBase64);
        } catch (IllegalArgumentException ex) {
            return false;
        }

        // Reject truncated tags and non-canonical Base64 forms.
        if (suppliedMac.length != SHA256_MAC_BYTES
                || !Base64.getEncoder().encodeToString(suppliedMac)
                          .equals(suppliedBase64)) {
            return false;
        }

        byte[] expectedMac = macOutput(serverSecret, canonicalBytes);
        return MessageDigest.isEqual(expectedMac, suppliedMac);
    }

    // HMAC-SHA256 test vector from RFC 4231, test case 1.
    // The key below is purely public test data.
    public static void main(String[] args) throws Exception {
        byte[] testKey = new byte[20];
        Arrays.fill(testKey, (byte) 0x0b);
        byte[] testMessage = "Hi There".getBytes(StandardCharsets.US_ASCII);
        byte[] result = macOutput(testKey, testMessage);

        String expectedHex =
                "b0344c61d8db38535ca8afceaf0bf12b" +
                "881dc200c9833da726e9376c2e32cff7";
        String actualHex = HexFormat.of().formatHex(result);
        if (!expectedHex.equals(actualHex)) {
            throw new AssertionError("RFC 4231 HMAC test vector mismatch");
        }

        String wire = encodeSignature(result);
        if (!verify(testKey, testMessage, wire)) {
            throw new AssertionError("Expected valid signature");
        }

        byte[] alteredMessage = "Hi there"
                .getBytes(StandardCharsets.US_ASCII);
        if (verify(testKey, alteredMessage, wire)) {
            throw new AssertionError("Altered message was accepted");
        }

        System.out.println("MAC output (hex): " + actualHex);
        System.out.println("MAC output (Base64 wire): " + wire);
    }
}
```

The program uses a **20-byte** test key because that is the standard input of the RFC 4231 vector, not a recommendation for production key policy. When provisioning credentials for a new system, generate shared secrets from a cryptographic random number generator with sufficient length, such as **32 random bytes**, store them in a secret manager, and never log secrets.

### Breakdown of each operation

**`Mac.getInstance("HmacSHA256")`:** selects the Java cryptographic provider's HMAC-SHA256 implementation. **`SecretKeySpec`** supplies the byte key; **`doFinal(canonicalBytes)`** returns the raw 32-byte MAC output.

**`Base64.getEncoder()`:** solely handles representing the 32 bytes as an ASCII string. This is not a new authentication algorithm. On the receiving end, use **`Base64.getDecoder()`** to convert the string back to bytes before comparing.

**Checking 32 bytes and canonical Base64:** avoids accidentally accepting truncated strings, stripped padding, or multiple representations in a protocol that specifies one exact form. Do not call `trim()` to "fix" an invalid header; inputs must conform to the contract upfront.

**`MessageDigest.isEqual(expectedMac, suppliedMac)`:** is the right Java API for comparing authentication tag bytes, rather than a loop that exits early at the first differing byte. The server must still rate-limit failed requests, return generic error messages, and avoid leaking secrets in logs or diagnostics.

**`byte[]` instead of Unicode strings:** the canonical request is converted to UTF-8 **once** per contract; MAC output stays in bytes until Base64 encoding. Never parse and re-serialize a JSON body just to compute the signature if the contract specifies hashing raw bytes.

This is an illustrative **cryptographic core** and does not yet cover credential lookup, ACTIVE key status checks, audience, timestamp, nonce, or authorization. In production integration, these checks are mandatory in the authentication pipeline.

## 6. Why must MAC output comparison be strict?

When the server receives `X-Signature`, that value is **untrusted**. A valid request must satisfy all of the following simultaneously:

1. `keyId` points to an active key for the right API and environment; the actual secret is retrieved from a protected store.
2. The server computes the exact canonical bytes under the same **contract version**, never trusting a pre-built canonical string sent by the client.
3. Algorithm, tag size, encoding format, and version prefix match the specification, with no version/algorithm downgrade.
4. The tag decoded from the header matches the **entire** expected MAC output at the byte level via secure comparison.
5. Replay protection and client policies are validated before any business side effects occur.

### Comparison mistakes to avoid

| Incorrect practice | Why it is dangerous / causes bugs | Correct practice |
| --- | --- | --- |
| Comparing `new String(rawMac, UTF_8)` | Raw tags are not UTF-8 text; bytes can be lost or corrupted. | Keep raw bytes; only encode/decode with Base64/hex per contract. |
| Hand-written MAC string comparison exiting on first mismatch | Processing time may leak the position of the wrong byte in the tag. | Use a proper byte-comparison API like `MessageDigest.isEqual` after format/length validation. |
| Comparing only the first 4 or 8 bytes because they look "unique enough" | Severely reduces tag length and forgery resistance. | Verify all 32 bytes; any truncation requires an explicit contract and separate security review. |
| Accepting whatever algorithm the client puts in a header | Opens paths for downgrade or algorithm confusion. | Server permits only explicitly configured versions/algorithms. |
| Trying every secret in the store until a MAC matches | Blurs identity, high cost, hard to audit and revoke keys. | Look up the right secret by `keyId`, checking audience and policy. |
| Trusting a client-declared body digest without hashing the received body | Attacker can alter the executed body outside protected data. | Compute the digest from the **actually received raw body** on the verifier side. |
| Logging full tags/secrets for debugging | Increases credential exposure and risk of replaying valid requests. | Log error code, request ID, authenticated client ID/key ID, and relevant timestamp; restrict sensitive data. |

A request with a valid MAC output yet lacking permissions must still be blocked: MAC verification is **authentication**; permission to act on a resource is **authorization**. Do not confuse signature validity with client authorization.

## 7. Can MAC output be truncated?

In some protocols, the transmitted tag may be the **first n bytes of the full MAC** (*truncated MAC*). This is a protocol design decision, not an arbitrary client choice. For example, a **128-bit (16-byte)** tag permits up to \(2^{128}\) distinct tag values; forgery probability in an ideal model scales roughly with the number of attempts relative to the tag space. Truncating down to 32 bits makes guessing succeed with alarming probability once attempt counts grow.

Using truncation safely requires explicit definition and control:

- The underlying algorithm (e.g., HMAC-SHA256), **number of retained bytes**, truncation method (typically leading bytes), encoding, and **protocol version**.
- Security policy aligned with threat model and maximum guess attempts; in practice, **at least 128 bits** is commonly chosen when truncation is needed and properly evaluated. Never assume "shorter Base64" equals truncated tag: encoded string length is not tag length.
- The verifier computes the **full MAC** and truncates to the exact contracted byte count before secure comparison. Never compare a prefix whose length is arbitrarily chosen by the sender.
- Rate limiting, key management, and replay protection remain mandatory. For payment/order APIs, keeping the **full 32-byte HMAC-SHA256** is a clear, simple, easily testable choice.

**Bad example:** client sends the first 6 bytes, server compares only 6 bytes because it "compares whatever was sent." An attacker can send an empty or ultra-short tag and bypass the flawed check. **Good example:** if the contract specifies 32 bytes, the verifier rejects any tag that does not decode to exactly 32 bytes.

## 8. Why is a valid MAC output still not secure enough?

HMAC produces a deterministic tag. Thus a signed request can be re-sent **verbatim** and yield the exact same tag; if the verifier checks only the MAC without checking freshness, replay can succeed.

### Timestamp and nonce

In the signing contract, timestamp and nonce must be **included in the canonical request**. The server:

1. Accepts timestamps only within a predefined window (e.g., ±5 minutes max skew); validates clocks and format.
2. Once the MAC is valid, uses a shared nonce store across instances to atomically claim `(keyId, nonce)`; already-used nonces must be rejected.
3. Retains nonces until the timestamp window can no longer accept the request. With a ±5-minute window and a timestamp 5 minutes in the future, nonce retention needs to cover up to 10 minutes from earliest receipt, plus a safety margin.
4. If the nonce store is unavailable, chooses **fail closed** for endpoints requiring replay protection instead of silently skipping the check.

A fresh nonce alters the canonical bytes, changing MAC output for each new request. However, **distinct nonces and valid tags do not prevent business-level duplication** from retries: an order-creation endpoint still needs an `Idempotency-Key` or equivalent mechanism so a transaction does not create two identical orders.

### Key rotation

A client may have multiple `keyId` values during a transition period. Each key ID maps to a distinct secret, used to compute the expected MAC output for **that credential only**. For example:

| Key ID | Client principal after auth | Status | Verification handling |
| --- | --- | --- | --- |
| `partner-a-202611` | `partner-a` | ACTIVE during overlap | HMAC with secret A. |
| `partner-a-202702` | `partner-a` | New ACTIVE | HMAC with secret B, distinct from A. |
| `partner-a-202608` | `partner-a` | REVOKED | Reject before business execution. |

Never send secrets in requests, guess keys, or iterate through multiple keys when a signature fails. When secret leakage is suspected, revoke the compromised credential, issue a new key, review audit logs, and promptly invalidate verifier caches. Changing the key ID while **keeping the exposed secret** does not remediate the incident.

### Authentication vs. authorization

A valid MAC proves the request was generated with the credential's secret, assuming the secret remains confidential. The server can then attach principal `clientId`, and subsequently **separately verify** scopes, tenants, resources, and business policies. For instance, a client with `orders:create` lacking `orders:cancel` must still be denied when cancelling an order even if the MAC is completely valid.

## 9. End-to-end testing through proxies/gateways

In production environments, clients often traverse a CDN/WAF, reverse proxy, and API gateway before reaching the backend. MAC output depends on **canonical bytes**; small alterations by intermediate layers can cause client and server signatures to diverge:

| Proxy transformation | Impact on MAC output |
| --- | --- |
| Rewrites `/public/v1/orders` to `/v1/orders` | If client signs raw path before rewrite, backend signing post-rewrite path computes a different MAC. |
| Decodes `%2F` to `/` or normalizes `%2f` | Raw URI differs, canonical bytes differ. |
| Reorders query `a=1&b=2` | If contract signs raw query, MAC changes even though parameters appear equivalent. |
| Alters `Content-Type`, merges duplicate headers, trims/adds whitespace | Signed header value changes or becomes ambiguous. |
| Decompresses body, parses and re-serializes JSON | SHA-256 of raw body changes; final MAC changes too. |
| Accepts external client principal headers | Cannot trust such headers as identity unless verified and sanitized by the gateway. |

**An easily controlled architecture:** verify at the gateway **before** rewriting, then pass the authenticated principal to the backend over a protected internal channel. If verifying at the backend, define a reliable mechanism for forwarding raw request data and test end-to-end. Never trust `X-Original-URI`, `X-Forwarded-*`, or "original" headers supplied by the client.

When debugging a "signature mismatch," never print secrets or full production MACs to logs. Use fixed test vectors in staging and compare **sanitized, non-sensitive canonical data**, byte lengths, algorithm versions, audiences, key IDs, body digests, and byte encodings to pinpoint discrepancies.

## 10. MAC output test matrix

| Scenario | Expected result |
| --- | --- |
| RFC 4231 test case 1: 20-byte `0b` key, message `Hi There` | HMAC-SHA256 hex matches the exact 64-char vector in Section 3. |
| Same secret + same canonical bytes + HmacSHA256 | MAC output is always the exact same 32 bytes. |
| Same canonical bytes, different secret | Tag does not match the old secret. |
| Change 1 byte of body, method, URI, query, or signed header | Expected MAC changes; old signature is rejected. |
| Reorder JSON keys or add a newline to body | If contract hashes raw bytes, digest and MAC change. |
| Use full 32-byte standard Base64 tag with `v1=` | Parses cleanly; proceeds to MAC, timestamp, and nonce checks. |
| Empty tag, corrupt Base64, missing padding, Base64URL instead of standard Base64 | Rejected per V1 contract; do not auto-correct input. |
| 16-byte tag when contract requires 32 bytes | Rejected; no prefix comparison. |
| Wrong version prefix or requesting an unsupported algorithm | Rejected; no automatic downgrade. |
| Wrong key ID, revoked credential, expired, wrong audience | Authentication fails. |
| Replay verbatim signed request with same nonce | Replay rejected even though MAC matches. |
| Timestamp too old or too far in the future | Rejected despite valid MAC. |
| Two concurrent requests with same key ID and nonce to two instances | Atomic nonce claim: at most one request accepted. |
| Client signs before proxy, backend verifies after request rewrite | Integration test catches mismatch; adjust verification point or contract. |
| Valid MAC but client lacks permission to cancel order | Authentication may succeed; **authorization** rejects. |

Maintain **cross-language test vectors** per signing version, containing: test secret bytes, HTTP method, raw URI, signed headers, raw body, body SHA-256, UTF-8 canonical string, **raw MAC output in hex**, and encoded signature header string. Run the exact same vectors in Java and other SDKs to catch UTF-8, newline, query encoding, header, and Base64 bugs.

## 11. Practice exercises

### Exercise 1 — Distinguishing "32-byte" values

An application sends a JSON body and sets `X-Signature: v1=...`. In the pipeline, two 32-byte arrays appear: `sha256(rawBody)` and `hmacSha256(secret, canonicalBytes)`.

**Task:** State which array goes into `X-Signature`, which goes into the canonical request, and why the two values are not interchangeable.

**Suggested answer:** The body's SHA-256 digest is unkeyed, so it reflects only body content; the contract places that digest as part of the message to be signed. The 32-byte HMAC output computed **with the secret** over the canonical request is the tag placed in `X-Signature`. Both being 32 bytes long does not mean they serve the same role.

### Exercise 2 — Base64 length

A client uses full HMAC-SHA256 but sends a 43-character unpadded Base64URL signature; the server expects standard padded Base64.

**Task:** Should the server automatically append `=` and accept it?

**Suggested answer:** No—do not adapt outside the contract. Since the server requires standard padded Base64, it should reject non-conforming encodings. While both strings may encode the same raw MAC, the protocol needs **one** wire rule for unambiguous verification and interoperability; supporting Base64URL requires an explicit version or agreement.

### Exercise 3 — Valid MAC yet request still fails

HMAC over the canonical bytes is valid, yet the request is rejected with `replay_detected`.

**Task:** Explain why a valid MAC is insufficient and what the client must do on retry.

**Suggested answer:** HMAC authenticates data and secret possession, yet the same request and tag can be replayed. The server uses timestamps/nonces to block replays. The client must generate a fresh nonce/timestamp and recompute the HMAC; for operations with business side effects like creating orders, also use an appropriate idempotency key to prevent duplicate execution.

### Exercise 4 — Code review

A developer replaces `MessageDigest.isEqual(expected, supplied)` with the following check:

```java
// WRONG: accepts a truncated tag as a valid prefix.
boolean accepted = true;
for (int i = 0; i < supplied.length; i++) {
    if (expected[i] != supplied[i]) {
        accepted = false;
        break;
    }
}
```

**Task:** Identify two issues and explain how to fix them.

**Suggested answer:** (1) It does not check `supplied.length == 32`, allowing an empty or short tag to be accepted; (2) the loop exits early on the first mismatching byte, risking timing side-channel leaks. Enforce exact length and compare raw MAC bytes using a suitable API, after validating signature format.

## 12. Summary

**MAC output is the byte sequence produced by HMAC; for full HMAC-SHA256, that is 32 bytes.** Hex or Base64 merely transports the same tag over HTTP. Having the right 32 bytes is not enough to treat a request as valid: the verifier must look up the right secret via `keyId`, reconstruct the same canonical request, verify the full tag with secure comparison, check timestamp/nonce, and enforce authorization separately.

When designing HMAC HTTP authentication, test **input bytes, MAC output bytes, and header encoding**, especially across the client–proxy–gateway–backend boundaries. Most "invalid signature" failures stem from both sides signing **different bytes** or interpreting the tag under **different contracts**, even when both use HMAC-SHA256.

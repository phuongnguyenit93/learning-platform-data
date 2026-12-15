# Validating Signature Format in HMAC Request Authentication

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **format validation** from **cryptographic signature verification** and from **authorization**.
- Define an unambiguous wire format contract for HMAC-SHA256 signatures: HTTP header location, algorithm, encoding alphabet, length, padding rules, and version.
- Block missing, duplicate, wrong-encoding, wrong-length signatures, or ones containing whitespace/control characters or non-canonical Base64URL representations.
- Write Java using `Base64.getUrlDecoder()`, `javax.crypto.Mac`, and `MessageDigest.isEqual()` to strictly parse and then verify tags.
- Identify reverse proxy/API gateway pitfalls: header merging, request transformation, parser differentials, and size limits.
- Combine format validation with the canonical request contract, timestamp/nonce replay protection, key rotation, and business permission checks.

> **Scope:** This lesson belongs to the **Request signature** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. Examples use a shared secret, HMAC-SHA256, and a canonical request contract covering method, URI, headers/body. The `X-*` header names, version, and encoding rules below are an **illustrative contract**, not a universal specification for all APIs.

## 1. What Does "Well-Formed Signature" Mean?

In HMAC request authentication, the client computes a **MAC tag** from secret key `K` and canonical byte sequence `M`:

```text
tagBytes = HMAC-SHA256(K, M)                 // 32 bytes
signature = Base64URL_NoPadding(tagBytes)    // 43 ASCII chars
```

The server receives `signature` as a string over HTTP. Before comparing signatures, the server must decide whether that string conforms to the **published protocol format**: where it is sent, how many values appear, which characters are allowed, its exact length, and how it is decoded and normalized.

**A well-formed signature does not prove the request is valid.** Any 43-character string from the Base64URL alphabet could be completely attacker-chosen data. Only once the server reconstructs canonical bytes, looks up the right client's key, computes HMAC, and matches successfully is there basis to authenticate key usage.

| Validation layer | Question to answer | Example |
|---|---|---|
| **HTTP wire format** | Is the header in the right place, right count, right structure? | Exactly one `X-Signature` |
| **Encoded signature format** | Does the string match exact alphabet, length, padding, and canonical encoding? | Unpadded Base64URL, exact 43 chars |
| **Cryptographic verification** | Does recomputed HMAC with the right key match the decoded tag? | `MessageDigest.isEqual(expected, received)` |
| **Replay protection** | Is the request within the time window and the nonce unused? | Valid timestamp, atomic nonce insert |
| **Authorization** | Does the authenticated principal have permission for action/resource/tenant? | Partner A cannot act on tenant B |

These five layers solve distinct problems. Never use a `formatValid=true` result to skip HMAC, timestamp/nonce, or authorization.

## 2. Defining a Testable Format Contract

Suppose the API chooses **contract version 1**, with server-enforced rules:

| Property | Example convention | Purpose |
|---|---|---|
| MAC algorithm | `HmacSHA256` | Prevents client from picking `none` or weak algorithms |
| Full MAC length | 32 bytes (256 bits) | Keeps full tag, no arbitrary truncation |
| Wire encoding | RFC 4648 unpadded Base64URL | Strictly `A-Z`, `a-z`, `0-9`, `-`, and `_` |
| Signature string length | **43 ASCII characters** | Catches missing/extra characters early |
| Location | One `X-Signature` header | Disallows reading signatures arbitrarily from body/query |
| Occurrence count | **Exactly one value** after HTTP parsing | Prevents ambiguity when layers select different headers |
| Padding | **`=` rejected** | Single unique representation |
| Whitespace in value | Rejected; OWS at header edges must follow consistent parse policy | Avoids differing trim behavior across components |
| Version | `hmac-v1` chosen by endpoint config or fixed-rule version identifier | Prevents downgrade/format confusion |
| Supporting fields | `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce` | Parsed separately with bounds and included in signed scope |

Example request (values inside `<...>` are **placeholders**, not a sendable request yet):

```http
POST /v1/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: <unix-seconds>
X-Nonce: <random-nonce>
X-Signature: <43-char-base64url-tag>

{"orderId":"O-42","amount":120000}
```

`X-Signature` is the **transported tag**, `X-Key-Id` indicates **key version**, and `X-Client-Id` is the **self-claimed identity**. None of these three fields may be trusted before verification. The secret resides only on the client/verifier or authorized key management system, **never transmitted over the network**.

If an API uses `Authorization: HMAC-V1 Credential=...,Signature=...` instead of `X-Signature`, define the exact grammar for that scheme: delimiters, parameter order, quoting, duplicate parameters, casing, and size limits. **Never borrow a parser from another scheme and assume compatibility.**

## 3. Why Does Full HMAC-SHA256 Encode to 43 Characters?

HMAC-SHA256 outputs 256 bits = 32 bytes. Base64 encodes 3 bytes into 4 characters; for 32 bytes:

```text
32 = 10 * 3 + 2 bytes
10 full 3-byte groups     -> 10 * 4 = 40 chars
2 remaining bytes         -> 3 Base64 chars + 1 "=" if padded
Standard padded Base64    -> 44 chars
Unpadded Base64URL        -> 43 chars
```

Base64URL differences: standard Base64 `+` and `/` are replaced with `-` and `_`; in an **unpadded** contract, `=` is also omitted.

| Representation of 32-byte HMAC-SHA256 tag | Characters / length | Accepted in example contract? |
|---|---|---|
| Raw tag | 32 binary bytes | Used internally for comparison, not a header format |
| Lowercase hex | 64 chars `0-9a-f` | No |
| Standard Base64 with padding | 44 chars; may contain `+`, `/`, and ends with `=` | No |
| **Unpadded Base64URL** | **43 chars `A-Za-z0-9_-`** | **Yes**, if canonical decode and tag match |
| Padded Base64URL | 44 chars, trailing `=` | No |
| Truncated Base64URL | Fewer than 43 chars | No; protocol forbids truncated tags |

These 32/43/44/64 numbers apply only to a **full HMAC-SHA256 tag**. If a system uses HMAC-SHA512, HMAC-SHA384, or deliberate tag truncation, recalculate lengths per the corresponding specification. Never apply a "43-character" check mechanically across all algorithms.

### Trap: decoder-accepted does not mean canonical representation

Base64 has **non-data-carrying padding bits** in the final character of a partial group. For 32 bytes, 2 low-order bits in the final Base64 character are unused; canonical encoding sets them to 0. Some decoders ignore these bits and decode **the exact same byte array** from different character strings.

For example, for 32 zero bytes (`0x00`), canonical unpadded Base64URL is 43 `A`s. Changing the final character to `B` may be accepted by lenient decoders and still yield the exact same 32 bytes. Therefore:

```text
Match regex and exact length
        ↓
Base64URL decode
        ↓
Exact 32 bytes
        ↓
Re-encode as unpadded Base64URL
        ↓
Compare against received string: must be identical
```

**Decode → re-encode → match** cleanly rejects non-canonical representations even when the underlying decoder is lenient. It also gives logging/caching/verification one unique representation per tag.

## 4. Strict HTTP Header Parsing Before Decoding

### 4.1. Accept strictly one signature field

HTTP header names are **case-insensitive**: `X-Signature` and `x-signature` are the same name. An attacker may send two values with differing case:

```http
X-Signature: abc...
x-signature: xyz...
```

One framework may take the first value, another may take the last, or a proxy may merge them into `abc..., xyz...`. The verifier must **detect and reject all duplicates/ambiguity**, rather than arbitrarily picking one.

Do not simply call an API like `getHeader("X-Signature")` and assume the header appeared once: that API may silently return only the first value. Use an HTTP parser/framework mechanism exposing **all occurrences/values**, and configure proxies not to hide detection signals. If a gateway has already merged values, reject strings containing commas (outside the example contract's Base64URL alphabet).

### 4.2. Bound inputs before cryptographic work

Even though a valid tag is only 43 characters, an attacker can send huge headers, thousands of headers, or malformed values. At ingress and verifier:

- Cap total header and request size, header count, and per-value length.
- Reject duplicate headers, empty values, commas, CR/LF, control characters, non-contract ASCII characters, and internal whitespace within the tag.
- Align **OWS** (optional whitespace at field-value edges) rules with proxies and HTTP libraries: a standard HTTP parser may strip OWS before validation, yet never trim arbitrarily in one component while another uses differing raw bytes.
- Validate `clientId`, `keyId`, `timestamp`, and `nonce` format/length **before** querying the key store or nonce store; these values are untrusted caller inputs.
- Determine signing contract version from allowed configuration; if multiple versions are supported, validate the version value against an allowlist and bind version/algorithm into signed data to prevent protocol confusion.

Format validation should use a **strict allowlist** rather than multi-pass string replacements or ambiguous normalization. In particular, never auto-"repair" a malformed signature by appending `=`, converting `+` to `-`, or stripping whitespace before checking: that silently widens accepted inputs.

## 5. Pipeline from Header to Authentication Result

```mermaid
flowchart TD
    A["HTTP request from network: untrusted"] --> B["Ingress: size limits, consistent parser"]
    B --> C{"Exactly one signature header?"}
    C -->|No| R["Reject"]
    C -->|Yes| D{"Format: alphabet, 43 chars, no padding?"}
    D -->|Invalid| R
    D -->|Valid| E["Base64URL decode"]
    E --> F{"32 bytes and re-encode matches original?"}
    F -->|Invalid| R
    F -->|Valid| G["Parse metadata; select key by clientId/keyId/env"]
    G --> H["Build canonical bytes from received request"]
    H --> I["HMAC-SHA256 and compare tags"]
    I --> J{"Tag matches, key valid?"}
    J -->|No| R
    J -->|Yes| K["Check timestamp window, atomic nonce insert"]
    K --> L{"Timestamp/nonce valid?"}
    L -->|No| R
    L -->|Yes| M["Authenticated principal"]
    M --> N["Authorization by action, tenant, resource"]
```

The diagram emphasizes **logical conditions**. A practical implementation may check timestamp format and reject expired timestamps **before HMAC** to save CPU, yet only after HMAC succeeds is it known that the timestamp was signed by a key holder. Writing the nonce to the store must happen **after HMAC verification**, preventing attackers from exhausting nonce space with forged signatures.

Distinguish failure categories:

- **Format error:** unparseable header or non-compliant tag.
- **Verification failure:** valid tag format yet HMAC mismatches, or key missing/not permitted to verify.
- **Replay rejection:** valid tag yet nonce already used, or timestamp outside window.
- **Authorization denial:** identity authenticated yet lacks permission for the operation.

APIs may return `400` for syntax errors, `401` for authentication errors, and `403` for authorization errors per contract. Never return secrets, sensitive canonical bytes, or detailed key lookup internals to callers.

## 6. Java Code: Validating Canonical Base64URL and Verifying HMAC

The example below uses only the Java standard library, framework-independent. It **accepts a single signature header value already checked for occurrence count** and receives `canonicalBytes` **reconstructed server-side** per the signing contract.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSignatureFormat {
    private static final String ALGORITHM = "HmacSHA256";
    private static final int TAG_LENGTH = 32;
    private static final Pattern ENCODED_TAG =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();

    private HmacSignatureFormat() {}

    /** Parse a single X-Signature value, per example contract. */
    public static byte[] decodeStrict(String signature) {
        if (signature == null ||
                !ENCODED_TAG.matcher(signature).matches()) {
            throw new IllegalArgumentException("Invalid signature format");
        }

        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException invalidBase64) {
            throw new IllegalArgumentException(
                    "Invalid signature format", invalidBase64);
        }

        // Reject wrong length and non-canonical Base64URL representation.
        if (bytes.length != TAG_LENGTH ||
                !ENCODER.encodeToString(bytes).equals(signature)) {
            throw new IllegalArgumentException("Invalid signature format");
        }
        return bytes;
    }

    private static byte[] hmac(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        // Create a fresh Mac per request; never share one mutable
        // instance across threads or tenants.
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(canonicalBytes);
    }

    /** Client signs canonical bytes finalized per contract. */
    public static String sign(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        return ENCODER.encodeToString(hmac(secret, canonicalBytes));
    }

    /** Verifier calls after looking up secret by client/key ID. */
    public static boolean verify(
            byte[] secret, byte[] canonicalBytes, String signature)
            throws GeneralSecurityException {

        final byte[] received;
        try {
            received = decodeStrict(signature);
        } catch (IllegalArgumentException invalidFormat) {
            return false;
        }

        byte[] expected = hmac(secret, canonicalBytes);
        return MessageDigest.isEqual(expected, received);
    }

    // Self-contained check using RFC 4231 test case 1.
    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b); // Public test vector; not for production.
        byte[] message = "Hi There".getBytes(StandardCharsets.US_ASCII);

        String valid = sign(key, message);
        if (!verify(key, message, valid)) {
            throw new AssertionError("Valid tag rejected");
        }
        if (verify(key, "Hi there".getBytes(StandardCharsets.US_ASCII),
                   valid)) {
            throw new AssertionError("Tampered message accepted");
        }
        if (verify(key, message, valid + "=")) {
            throw new AssertionError("Padded tag accepted");
        }
        if (verify(key, message, valid.substring(0, 42))) {
            throw new AssertionError("Short tag accepted");
        }

        System.out.println("Signature format and HMAC checks: PASS");
    }
}
```

**What the example demonstrates:**

1. Regex enforces **exactly 43 ASCII characters** from the Base64URL alphabet, no `=` or whitespace.
2. Decoder converts text to bytes, checks **32-byte** length, and re-encodes to reject non-canonical encodings.
3. `Mac` runs HMAC-SHA256 with the server-resolved scoped secret.
4. `MessageDigest.isEqual` compares **two equal-length tags**, avoiding per-byte early-exit timing leaks.
5. `verify` returns `false` on malformed format or mismatched tag. Infrastructure provider/key errors must still be handled by middleware per policy.

**Critical boundary:** this code **does not** count header occurrences, parse HTTP request-targets, verify timestamp/nonce, manage key rotation, or check permissions. The HTTP layer must own those steps. Never trust client-sent `canonicalBytes`; the server must **build them itself from the received HTTP request**.

### Why not compare two Base64URL strings directly?

A weaker choice is `expectedSignature.equals(receivedSignature)`. When verifying a MAC, the sounder pattern is **strict parse → decode to bytes → compare tags with an appropriate comparison function**, such as `MessageDigest.isEqual`. Having one canonical format also reduces mismatches across caches, audits, and proxy tiers.

However, you cannot declare an entire endpoint "constant-time" merely for calling `isEqual`. Key lookup branches, body read times, parser errors, and nonce stores still exhibit timing variance. Apply rate limiting, cautious error messages, and pipeline-wide side-channel controls.

## 7. Validating Format of Metadata Accompanying the Signature

An HMAC signature can be perfectly formatted while **supporting authentication headers** remain malformed. Specify them under the same contract version.

| Field | Example format policy | Why needed? |
|---|---|---|
| `X-Client-Id` | Single value, bounded length, valid identifier alphabet | Prevents arbitrary lookups and identity ambiguity |
| `X-Key-Id` | Single value, bounded chars/length, belongs to looked-up client | Selects exact key version, supports rotation |
| `X-Timestamp` | Canonical decimal Unix seconds, digit cap, no `+`/whitespace | Avoids parser divergence and overflow |
| `X-Nonce` | Single value, e.g. unpadded Base64URL of **16 random bytes** (22 chars), canonical | Ensures sufficient randomness/uniqueness for replay state |
| `X-Signature` | Single 43-char unpadded Base64URL string for HMAC-SHA256 | Catches transport errors and grammar-violating inputs |
| Version/algorithm ID | Single value from server-defined allowlist | Prevents downgrade or algorithm confusion |

"16-byte nonce → 22 unpadded Base64URL chars" is an **example contract choice**; if a system picks hex or UUID, the format differs. **Nonces need sufficient entropy and uniqueness**, not merely string length.

All security-relevant fields such as `clientId`, `keyId`, timestamp, nonce, contract version, and action-controlling headers must be **bound inside the canonical request** or by an equivalent mechanism. Format parsing only checks *syntax*; it does not prove the client is authorized to assert those values.

**Key rotation:** the verifier may accept `k1` and `k2` during transition, yet only when each key belongs to the right `clientId` and environment and remains in a state permitted to verify. If an old key is revoked, a perfectly formatted signature must still be rejected.

## 8. How Signature Format Differs from Canonical Request Format

Two format layers are related yet distinct:

- **Signature format:** how the **HMAC output** is carried on the wire, e.g. `X-Signature: <43 Base64URL chars>`.
- **Canonical request format:** how the **exact input bytes to HMAC** are built, possibly including method, path/query, host, content type, client ID, key ID, timestamp, nonce, and body SHA-256.

Illustrative signing contract example:

```text
POST
/v1/orders?currency=VND
host:api.example.test
content-type:application/json
x-client-id:partner-17
x-key-id:k2
x-timestamp:<unix-seconds>
x-nonce:<random-nonce>
body-sha256:<base64url-sha256-of-exact-body-bytes>
```

Rules to state explicitly: UTF-8, LF delimiter, no trailing LF, lowercase header names, value normalization, line order, and hashing **raw body bytes**. `<...>` values are placeholders to be replaced with real data before signing.

Validating `X-Signature` as 43-char Base64URL **will not catch** a case where the client signed `/api/v1/orders` while the gateway rewrote it to `/v1/orders`. When both sides build different canonical requests, HMAC mismatches. Worse still is when the verifier checks one representation while the backend executes another: align the contract and control request mutations across hops.

**Never treat a body hash as a signature.** `SHA-256(rawBody)` is an unkeyed digest that can be placed **inside the canonical request** so HMAC protects the body. A digest alone does not authenticate the sender.

## 9. How Proxies/Gateways Can Break Format Validation

As requests pass through CDNs, load balancers, reverse proxies, or API gateways, layers may:

- Normalize header names, trim OWS, or merge duplicate headers into one comma-separated value.
- Truncate/strip oversized headers, rewrite `Host` or path/query, or split `Authorization` differently from the backend framework.
- Permit multiple duplicate values where the verifier reads the first and the backend reads the last.
- Add `Forwarded` or `X-Forwarded-*`, or accept them from the Internet if not configured to strip/overwrite.
- Decompress bodies, transcode charsets, or re-serialize JSON, changing canonical bytes.

To address this:

1. Agree on where the verifier checks signatures and which headers are preserved up to that point.
2. Test **duplicate headers** through real proxies, including differing header-name casing; never assume frameworks retain every occurrence.
3. Enforce header limits at **edge and verifier** with consistent parsers; reject merged signatures, commas, or non-allowlist characters.
4. Lock handling of signed host/URI/body; trust forwarding headers only when generated or overwritten by an **authorized** proxy.
5. After authentication, strip/overwrite all internal identity headers from the client and forward the principal to the backend over a trusted channel.

Even when a request carries a well-formed signature, calling the backend **directly to bypass the verifier** causes severe security failure. Protect the boundary between gateway and backend, and always enforce authorization on the authenticated principal.

## 10. Negative Test Cases That Must Be Tested

| Input or scenario | Layer catching it | Expected result |
|---|---|---|
| Missing `X-Signature` | HTTP parser | Reject |
| Two `X-Signature` headers, including differing header casing | HTTP parser/gateway | Reject, do not pick arbitrarily |
| Single header containing `tag1,tag2` | Format validator | Reject because commas are invalid |
| Empty, too short, or too long signature | Format validator | Reject |
| `+`, `/`, `=`, or whitespace in tag | Format validator | Reject under unpadded Base64URL contract |
| Unicode, CR/LF, or control characters | HTTP parser/format validator | Reject |
| 43-char valid-alphabet tag not decoding to 32 bytes | Decoder/length check | Reject |
| Tag decoding to 32 bytes whose re-encoding mismatches | Canonical encoding check | Reject |
| Valid canonical tag signed with wrong secret | HMAC verification | Reject |
| Tag valid for old body yet body modified | HMAC verification | Reject if body is signed |
| Malformed `clientId`/`keyId` or targeting another client's key | Metadata parser/key lookup | Reject |
| Timestamp too old or too far in future | Time policy | Reject |
| Replayed valid tag, timestamp, and used nonce | Shared nonce store | Reject replay |
| Concurrent identical nonce across two replicas | Atomic insert-if-absent | At most one request proceeds |
| Valid tag for a revoked key | Key status check | Reject |
| Valid signature yet principal lacks tenant permission | Authorization | Reject business action |
| Proxy merges/trims headers or rewrites URI | End-to-end ingress test | Format/semantics per contract; reject when ambiguous |

Some decoders accept multiple Base64 variants; build **non-canonical test vectors** to prove the re-encode check works. Do not test only un-decodable garbage strings, as those fail to exercise *pad bits* bugs.

### Additional unit test snippet for validator

With the `HmacSignatureFormat` class from Section 6, you can verify:

```java
// Example: 32 zero bytes -> 43 'A' chars.
String canonical = "A".repeat(43);
String nonCanonical = "A".repeat(42) + "B";

if (HmacSignatureFormat.decodeStrict(canonical).length != 32) {
    throw new AssertionError("Valid Base64URL tag format rejected");
}

try {
    HmacSignatureFormat.decodeStrict(nonCanonical);
    throw new AssertionError("Noncanonical pad bits were accepted");
} catch (IllegalArgumentException expected) {
    // PASS: decode then re-encode did not match input representation.
}
```

This tests **format**, not meaning that 32 zero bytes is a valid HMAC for a request. HMAC verification must still compute the expected tag using the actual secret.

## 11. Practice: Designing a Signature-Format Gate for a Java API

Suppose API `POST /v1/transfers?tenant=alpha` accepts requests from two partners; traffic flows through a reverse proxy to two verifier replicas. The system uses HMAC-SHA256 and has provisioned keys `k1`, `k2` per partner.

Design a `SignatureFormatValidator` class and middleware:

1. Define the **wire contract** for `X-Signature`: single header, ASCII unpadded Base64URL, 43 chars, decodes to 32 bytes, re-encoding must match.
2. Define grammar and length limits for `clientId`, `keyId`, timestamp, and nonce; handle duplicate headers, invalid HTTP inputs, and unknown versions.
3. Write a method solely to **parse format**, returning `byte[32]` or a clear error; write a separate **verify HMAC** method using `javax.crypto.Mac` and `MessageDigest.isEqual`.
4. Build canonical bytes from **server-received method, URI, headers/body** per published contract; reject requests where a proxy strips signed data.
5. Look up the exact secret `(clientId, keyId, environment)`, check whether the key is permitted to verify, without cross-tenant probing or arbitrary algorithms.
6. Only when HMAC passes, write the nonce atomically to the shared store; enforce authorization over principal and resource.
7. Test at least eight negative cases from the table above, including **duplicate headers through gateway**, **non-canonical Base64URL**, **revoked key**, and **replay across two replicas**.

**Success criteria:** Evidence that the format validator accepts **only one canonical representation** for an HMAC-SHA256 tag; the verifier never treats a well-formed signature as valid proof; anti-replay, key rotation, and authorization are enforced downstream/outside format checking per clear separation of concerns.

---

## Key Takeaways

In `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, signature format validation is the **entry gate** rejecting non-compliant wire contracts before HMAC verification. For **full HMAC-SHA256 + unpadded Base64URL**, a format-valid tag must be **43 ASCII characters**, decode to **32 bytes**, and re-encode identically to the original string. This does not replace checking the **canonical request**, **shared secret and key state**, **timestamp/nonce anti-replay**, **proxies/gateways**, or **authorization**.

# Choosing a signature format: hex, Base64, or Base64URL for HMAC HTTP requests?

> **Chapter:** Signature encoding  
> **Lesson:** Choosing a signature format  
> **Context:** Designing HTTP request authentication using HMAC with a shared secret. Client signs a canonical request containing HTTP method, URI, headers, and/or body per signing contract; server verifies signature, checks timestamp/nonce against replay, manages key rotation, tests proxies/gateways, and separates authentication from authorization.

## 1. Problem: HMAC outputs bytes; HTTP needs an explicit transport format

When calling `Mac.doFinal(...)` in Java, the output of HMAC-SHA256 is **32 binary bytes**:

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(sharedSecret, "HmacSHA256"));
byte[] tagBytes = mac.doFinal(bytesToSign); // 32 bytes
```

Meanwhile, a custom HTTP protocol typically must carry the signature as **text** in a header, such as:

```http
X-Signature: v1=<ENCODED_HMAC_TAG>
```

**Choosing a signature format** means specifying precisely how `tagBytes` are converted to text for transport, how they are parsed back on the server, versioning rules, and which invalid representations must be rejected.

Key goals:

- The same **32-byte tag** always maps to **one canonical text form**.
- Client and server agree on **alphabet**, casing, padding, prefix, length, and signature placement.
- Parsers at the gateway, framework, and verifier cannot interpret the same header differently.
- **Encoding does not change the HMAC algorithm**, does not hide the tag, does not replace the shared secret, and does not prevent replay on its own.

A common mistake is treating `SHA-256`, `HmacSHA256`, and `Base64URL` as competing signing methods. They are **three separate layers**: digest/hash, keyed MAC, and byte-representation encoding.

### Correct sequence of operations

```mermaid
flowchart LR
    A["HTTP request"] --> B["Canonicalize method, URI, headers, body digest"]
    B --> C["bytesToSign per contract version"]
    K["Shared secret from credential"] --> D["HMAC-SHA256"]
    C --> D
    D --> E["32 raw tag bytes"]
    E --> F["Base64URL/hex encode"]
    F --> G["HTTP header carrying signature"]
    G --> H["Server strict parse + decode"]
    H --> I["Compare tag bytes with server-computed HMAC"]
```

**Distinguish:**

| Concept | Example | Responsibility |
| --- | --- | --- |
| Body digest | `SHA-256(rawBodyBytes)` | Binds body contents if digest is covered by HMAC. |
| Canonical request | Method + canonical URI + signed headers + digest | Specifies which HTTP bytes are protected. |
| MAC algorithm | `HmacSHA256` in Java JCA/JCE | Computes keyed tag over `bytesToSign`. |
| Raw tag | 32 bytes | Authenticating value compared after decoding. |
| Signature encoding | Hex, Base64, Base64URL | Converts tag bytes into text with a strict grammar. |
| Signature transport | `X-Signature`, custom `Authorization`, RFC 9421... | Carries text/metadata over HTTP. |
| Credential lookup | `X-Key-Id` → secret/key handle | Selects the right key and trusted principal. |
| Replay/authorization | Timestamp, nonce store, policy | Verifies request freshness and permission to execute. |

## 2. Comparing common formats

For a **full 32-byte HMAC-SHA256 tag**, sizes are determined as follows:

| Format | Alphabet / rules | Text length for 32 bytes | Notes |
| --- | --- | --- | --- |
| **Lowercase hex** | `0123456789abcdef`; 1 byte → 2 chars | **64 chars** | Easy to debug, no padding needed; longer. |
| **Uppercase hex** | `0123456789ABCDEF` | **64 chars** | Byte-equivalent, yet **different text** from lowercase hex. |
| **Padded standard Base64** | `A-Z a-z 0-9 + /`, trailing `=` | **44 chars**, ends with **one `=`** | Compact; `+`, `/`, `=` are awkward if put in queries unencoded. |
| **Padded Base64URL** | `A-Z a-z 0-9 - _` and `=` | **44 chars**, one trailing `=` | Safer for URLs yet still needs padding rules. |
| **Unpadded Base64URL** | `A-Z a-z 0-9 - _`; no `=` | **43 chars** | Compact, easy to carry in headers or URLs; needs strict canonical decoding. |
| **Raw binary** | Arbitrary 256 bits, may contain NUL/control bytes | **32 bytes** | Suitable for binary protocols with explicit framing; **never** place directly in HTTP field values. |

Base64 length arises from 3-byte → 4-character grouping. 32 bytes yield 10 full 3-byte groups plus 2 remainder bytes, so standard Base64 produces **44 characters** with **one `=` padding**. Dropping padding leaves **43 characters**. Hex always doubles the byte count.

### Single-byte value example

```text
Original byte:   0xFB
Lowercase hex:   fb
Uppercase hex:   FB
Standard Base64: +w==
Base64URL:       -w==
Unpadded Base64URL: -w
```

This example only shows **alphabet and padding** differences; an actual HMAC-SHA256 tag is 32 bytes, not one byte.

### Pros and cons

**Hex:**
- Easy to read byte-by-byte, convenient in test logs or `HexFormat`.
- Low risk of `+` turning into a space when passing through forms/queries.
- Takes 64 characters for an HMAC-SHA256 tag; must mandate **lowercase-only** or **uppercase-only**. A parser accepting both creates two equivalent texts when the contract requires canonical form.

**Standard Base64:**
- More compact than hex, widely supported across binary systems.
- Contains `+` and `/`; in queries/forms, some libraries convert `+` to space, and `/` may undergo unwanted handling in URL tooling.
- Must lock down `=` padding requirements; never let senders arbitrarily add or omit padding.

**Unpadded Base64URL:**
- Uses `-` and `_` instead of `+`, `/`; no trailing `=`.
- 43-character text for a 32-byte tag, well-suited for custom API headers.
- Requires **enforcing alphabet, length, implicit pad bits, and canonical re-encoding**; ordinary decoders may accept secondary representations.

**No format makes HMAC stronger.** Cryptographic strength depends on algorithm, secret, tag length, signed content, and verification flow. Choosing a format is primarily a **protocol/interoperability and parser-safety** decision.

## 3. Criteria for selecting a signature format

Before locking in an encoding, answer:

1. **Transport location:** custom HTTP header, `Authorization`, JSON envelope, presigned URL query, or the HTTP Message Signatures standard?
2. **Integrators:** which Java, JavaScript, Go, Python, mobile clients, proxies, or gateways are involved? Do any libraries automatically parse/re-encode values?
3. **Canonicality:** are two distinct text strings permitted to decode to the same tag? If not, define a single representation.
4. **Constraints:** does the HMAC tag use the full 256 bits, or does the protocol specify truncation? Are there header/body/query length limits?
5. **Versioning:** which signing contract does wire format `v1` bind to? Does the server select the algorithm by credential/policy, or can the client declare it?
6. **Lifecycle:** does rotating secrets/key IDs require changing the format, or only swapping credentials?
7. **HTTP normalization:** might proxies trim, merge duplicates, change header-name casing, or strip `Authorization`?
8. **Failure behavior:** when parsing fails, will the system fail closed or accidentally skip authentication?
9. **Testability:** are golden vectors available for raw tag bytes, hex, and Base64URL?
10. **Observability/logging:** could signature headers be logged or leak into URL history?

### Recommended choice for this lesson

For **internal HTTP APIs** using HMAC-SHA256 with a shared secret, **unpadded Base64URL** in a dedicated header is compact and straightforward to implement:

```text
X-Signature: v1=<43 unpadded Base64URL characters>
```

However, this is only a **recommended contract**, not a mandatory standard. If a system already runs a consistent, secure lowercase hex protocol, there is no need to switch just because Base64URL is shorter. If third-party interoperability is needed, consider **RFC 9421 HTTP Message Signatures** instead of inventing custom headers.

## 4. Defining an illustrative encoding contract: `SIG-B64URL-V1`

Deciding "use Base64URL" is not enough. Specify down to every character.

### 4.1. Wire format

```http
POST /v1/payments?orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-42-k2
X-Timestamp: 1795800000
X-Nonce: 5b4fc54cfaec467991729bb47a848c92
X-Signature: v1=<TAG_B64URL_NO_PADDING_43_CHARS>

{"amount":100000}
```

`<TAG_B64URL_NO_PADDING_43_CHARS>` is a **placeholder**, not a real signature. The timestamp and nonce in the example are fixtures, never to be reused on real requests.

Conventions:

- **MAC algorithm:** solely `HMAC-SHA256`, invoked via `Mac.getInstance("HmacSHA256")`.
- **Raw signature:** **exact 32-byte HMAC tag**, **no truncation**.
- **Encoding:** `Base64.getUrlEncoder().withoutPadding()` (Java), alphabet `A-Z a-z 0-9 - _`.
- **Encoded tag length:** exactly **43 characters**.
- **Header value form:** `v1=` + encoded tag → total **46 characters**.
- **Prefix:** exact lowercase `v1=`, never `V1=`, `v01=`, or `algorithm=none`.
- **Padding:** no `=` characters after the tag; the sole `=` after `v1` is the **prefix delimiter**.
- **Whitespace:** forbid leading/trailing or internal whitespace in the **application value after the HTTP adapter handles field OWS**.
- **Field occurrence:** require **exact single** `X-Signature` and exact single `X-Key-Id`, `X-Timestamp`, `X-Nonce`. Reject duplicates, including case-variant header names.
- **Parsing:** full-match regex, decode, verify 32 bytes, **re-encode and compare against original string**.
- **Verification:** server computes HMAC independently and compares **raw tag bytes**, never comparing Base64URL strings against arbitrarily normalized text.
- **Success:** only after tag matches, freshness holds, nonce is unused, and credential is active; afterward enforce authorization.

### 4.2. Illustrative grammar

```text
signature-value = "v1=" encoded-tag
encoded-tag    = 43*( ALPHA / DIGIT / "-" / "_" )

Total signature-value = 46 ASCII characters.
```

The `43*` notation here expresses **exact 43 characters** in prose (not full ABNF syntax). In code, use regex:

```regex
^v1=[A-Za-z0-9_-]{43}$
```

**Regex checks alphabet and length only; that is insufficient.** For a 32-byte tag, the final Base64URL character carries **implicit pad bits** that must be 0 in canonical encoding. Therefore, after decoding, **re-encode with an unpadded URL encoder** and confirm the output matches the input verbatim.

### 4.3. Should multiple formats be allowed?

Do not arbitrarily accept all of:

```text
v1=<Base64URL-no-padding>
v1=<Base64-padded>
v1=<hex-lowercase>
v1=<hex-uppercase>
```

without a field identifying encoding and grammar. If a verifier sequentially tries decoders until one returns a matching tag, the protocol becomes ambiguous, hard to audit, and exploitable via parser differentials.

If a legacy format must be supported, tie it to an **explicit version/credential policy** with a deprecation plan, e.g.:

```text
v1=... : Unpadded Base64URL, full HMAC-SHA256 tag
v2=... : Only when an actual new approved signing contract exists
```

**Never use the same `v1` prefix to represent two arbitrary encodings.** Changing encoding alters the wire contract, requiring either a new version or explicit trusted negotiation rules.

## 5. Encoding happens **after** HMAC, without altering signed data

The signature is computed over **`bytesToSign`**, not over the Base64URL text produced afterward.

```text
rawBodyBytes
    |
    v
SHA-256(rawBodyBytes)
    |
    v
canonicalRequest = method + URI + signedHeaders + bodyDigest + ...
    |
    v
bytesToSign = UTF8("HMAC-SHA256/v1\n" + canonicalRequest)
    |
    v
tagBytes = HMAC-SHA256(sharedSecretBytes, bytesToSign)
    |
    v
tagText = BASE64URL_NO_PADDING(tagBytes)
    |
    v
X-Signature = "v1=" + tagText
```

Things to distinguish:

- **String-to-sign encoding:** e.g., `UTF-8` converts the canonical string into **bytes to compute HMAC**.
- **Signature encoding:** `Base64URL` converts **bytes returned by HMAC** into text for transport.
- **Body digest encoding:** e.g., `lowercaseHex(SHA256(rawBody))` represents the digest inside the canonical request.

These three steps sit at distinct stages and **cannot be reordered**.

### Common mistake example

Wrong:

```java
// Protocol bug if contract is HMAC over bytesToSign.
byte[] tag = mac.doFinal(
    Base64.getUrlEncoder().encode(bytesToSign));
```

Right:

```java
byte[] tag = mac.doFinal(bytesToSign);
String encodedTag = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(tag);
```

If the client signs a Base64 representation of the canonical string while the server signs the original bytes, the HMAC fails even though every preceding HTTP component matches.

## 6. Choosing where to carry the signature: header, Authorization, or query?

**Encoding format** and **signature transport** are related yet separate decisions.

| Location | Usage | Benefits | Caveats |
| --- | --- | --- | --- |
| **Dedicated header** | `X-Signature: v1=<tag>` | Easy to define concise grammar and simple parser. | Gateways/WAFs may strip custom headers; must reject duplicates. |
| **Custom Authorization scheme** | `Authorization: HMAC ...` | Frameworks often have auth pipelines for this header. | Must define exact scheme syntax; middleware may block/overwrite. |
| **Query string** | Presigned URL with `signature=...` | Fits short-lived shareable links when explicitly designed. | URLs leak into logs, browser history, monitoring, and can be replayed within validity. |
| **JSON/body envelope** | `{"signature":"v1=...","data":...}` | Useful for custom messaging APIs. | Must define exact signed body bytes, avoid circularly signing signature field, and avoid parse/re-serialize drift. |
| **RFC 9421** | Standard `Signature-Input` and `Signature` | Interoperates per standard HTTP Message Signatures. | Never apply custom `v1=...` format to standard fields and claim compliance. |

For **custom HMAC HTTP APIs**, pick one stable location and ensure the verifier receives **one intact signature value**. Putting signatures into URLs should only be a deliberate choice for **presigned URLs** with explicit scopes and lifetimes; never migrate an existing header scheme to query parameters casually.

**Note:** Header field names are case-insensitive, so `X-Signature` and `x-signature` share the same HTTP name semantics. Yet the **encoded tag value is case-sensitive**; Base64URL must never be lowercased!

## 7. Parser bugs that lead to accepting ambiguous inputs

### 7.1. Using a Base64 decoder with the wrong alphabet

Java provides distinct APIs:

```java
Base64.getEncoder();       // Standard Base64: + / with padding
Base64.getUrlEncoder();    // Base64URL: - _
Base64.getUrlDecoder();    // Decoder for Base64URL
Base64.getMimeDecoder();   // MIME decoder with whitespace-handling rules
```

Never use `getMimeDecoder()` for strict custom HMAC headers when the contract forbids line breaks/ignored characters. Never use standard Base64 and "patch" `+`, `/`, `=` with string replacements scattered across layers.

### 7.2. Inconsistent padding

Base64URL of 32 bytes can appear across systems with or without a trailing `=` if the decoder permits it. In `SIG-B64URL-V1`, **only the unpadded form** is valid.

```text
v1=<43 Base64URL chars>       // Permitted canonical form
v1=<43 Base64URL chars>=      // Invalid under SIG-B64URL-V1
```

Never call `trimEnd('=')` and treat every input as valid; doing so accepts multiple representations and hinders auditing.

### 7.3. Noncanonical implicit pad bits

For a 32-byte tag, the 43rd Base64URL character carries only **4 data bits**, so the **2 low bits** of the final sextet must equal 0 in canonical encoding. An overly permissive decoder can ignore those pad bits, making **two different text strings** yield the same raw bytes.

Simple safeguard:

```text
decoded = Base64URL.decode(encoded)
assert decoded.length == 32
assert BASE64URL_NO_PADDING(decoded) == encoded
```

This comparison checks **representation canonicality**. It is a syntax check **before** comparing cryptographic tags. Avoid keying caches/rate limits by noncanonical signature text, since multiple texts could represent one tag.

### 7.4. Library/HTTP framework duplicate handling

Example:

```http
X-Signature: v1=<tagA>
x-signature: v1=<tagB>
```

One layer might take the first value, another takes the last, or joins them with a comma. Verifier and backend could end up acting on two different signatures.

Contract `SIG-B64URL-V1` requires **exact single field occurrence**, rejecting `v1=<tagA>, v1=<tagB>`. The HTTP adapter/gateway must check the occurrence count **before** calling the value parser and never rely solely on `getFirst(...)`.

If a framework **has already merged** headers and original occurrence count cannot be recovered, enforce rejection at a trusted ingress or pick an API exposing raw occurrences. Never silently ignore it.

### 7.5. Whitespace, control characters, and header injection

In HTTP, OWS around field values has protocol rules. Yet once the adapter hands off the **application value**, the signature parser should accept **only the exact grammar** described.

Reject:

- Strings starting/ending with space or tab when disallowed by contract.
- Strings containing CR/LF/control characters.
- Strings containing commas joining multiple tags, or repeated prefixes.
- Excessively long strings causing resource exhaustion.
- Strings containing Unicode characters outside the ASCII alphabet.

Never call `trim()`/`replaceAll("\\s", "")` on signature text and ignore the raw format. If HTTP OWS normalization is needed, **pin a single layer** and test interoperability with the gateway.

## 8. Java 17+: strict signature codec and test vector

This is a self-contained Java 17+ program using standard Java SE. It demonstrates:

1. HMAC-SHA256 per RFC 4231 test case 1.
2. `v1=` + unpadded Base64URL, **32-byte tag**.
3. Full-match parser, decode, length check, and canonical re-encode.
4. Byte-wise tag comparison with `MessageDigest.isEqual`.
5. Negative tests for padding, alphabet, prefix, whitespace, length, noncanonical pad bits, and tampered signatures.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignatureFormatDemo {
    // v1= + exactly 43 Base64URL characters for a 32-byte full tag.
    private static final Pattern WIRE =
            Pattern.compile("v1=([A-Za-z0-9_-]{43})");
    private static final String ALPHABET =
            "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
    private static final HexFormat HEX = HexFormat.of();

    private SignatureFormatDemo() {}

    public static byte[] hmacSha256(byte[] key, byte[] bytesToSign)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(bytesToSign);
    }

    public static String encode(byte[] tag) {
        if (tag == null || tag.length != 32) {
            throw new IllegalArgumentException("Expected full 32-byte HMAC tag");
        }
        return "v1=" + Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(tag);
    }

    public static byte[] decode(String headerValue) {
        if (headerValue == null || headerValue.length() != 46) {
            throw new IllegalArgumentException("Invalid signature length");
        }
        Matcher matcher = WIRE.matcher(headerValue);
        if (!matcher.matches()) {
            throw new IllegalArgumentException("Invalid signature grammar");
        }

        String encoded = matcher.group(1);
        byte[] tag;
        try {
            tag = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException badBase64) {
            throw new IllegalArgumentException(
                    "Invalid Base64URL signature", badBase64);
        }
        if (tag.length != 32) {
            throw new IllegalArgumentException("Wrong HMAC tag length");
        }

        // Reject multiple textual representations of the same raw tag.
        String canonical = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(tag);
        if (!encoded.equals(canonical)) {
            throw new IllegalArgumentException(
                    "Noncanonical Base64URL representation");
        }
        return tag;
    }

    // expectedTag must come from the trusted server-side HMAC computation.
    public static boolean verifyRawTag(
            byte[] expectedTag, String suppliedHeader) {
        if (expectedTag == null || expectedTag.length != 32) {
            throw new IllegalArgumentException("Bad verifier configuration");
        }
        final byte[] suppliedTag;
        try {
            suppliedTag = decode(suppliedHeader);
        } catch (IllegalArgumentException invalidInput) {
            return false;
        }
        return MessageDigest.isEqual(expectedTag, suppliedTag);
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static void expectRejected(String header) {
        try {
            decode(header);
            throw new AssertionError("Must reject malformed signature");
        } catch (IllegalArgumentException expected) {
            // Only the malformed-input exception counts as expected.
        }
    }

    public static void main(String[] args) throws Exception {
        // RFC 4231 test case 1: public KAT, never use this as prod secret.
        byte[] testKey = new byte[20];
        Arrays.fill(testKey, (byte) 0x0b);
        byte[] message = "Hi There".getBytes(StandardCharsets.US_ASCII);
        byte[] tag = hmacSha256(testKey, message);

        String expectedHex =
                "b0344c61d8db38535ca8afceaf0bf12b" +
                "881dc200c9833da726e9376c2e32cff7";
        require(HEX.formatHex(tag).equals(expectedHex),
                "RFC 4231 HMAC-SHA256 test vector failed");

        String wire = encode(tag);
        require(wire.length() == 46, "Header length must be 46");
        require(wire.startsWith("v1="), "Version prefix mismatch");
        require(Arrays.equals(tag, decode(wire)),
                "Base64URL encode/decode roundtrip failed");
        require(verifyRawTag(tag, wire), "Valid tag rejected");

        // Every mutation below must be rejected by the strict parser.
        expectRejected(null);
        expectRejected("");
        expectRejected("V1=" + wire.substring(3));   // version case
        expectRejected("v2=" + wire.substring(3));   // unsupported version
        expectRejected(wire + "=");                  // padded Base64URL
        expectRejected(" " + wire);                  // extra whitespace
        expectRejected(wire + " ");                  // extra whitespace
        expectRejected(wire.substring(0, 45));      // truncated tag
        expectRejected(wire + ",v1=" + wire.substring(3)); // combined
        expectRejected("v1=+" + wire.substring(4)); // standard Base64 '+'
        expectRejected("v1=/" + wire.substring(4)); // standard Base64 '/'

        // For 32-byte tag, the final Base64URL sextet has 2 zero pad bits.
        // Change only these bits: a permissive decoder might still produce
        // the same 32 bytes, but canonical re-encoding MUST reject it.
        String encoded = wire.substring(3);
        int lastIndex = ALPHABET.indexOf(
                encoded.charAt(encoded.length() - 1));
        require(lastIndex >= 0 && lastIndex % 4 == 0,
                "Unexpected last Base64URL sextet");
        String noncanonical = "v1="
                + encoded.substring(0, encoded.length() - 1)
                + ALPHABET.charAt(lastIndex + 1);
        expectRejected(noncanonical);

        // A changed but well-formed tag can parse; HMAC comparison fails.
        char different = encoded.charAt(0) == 'A' ? 'B' : 'A';
        String tampered = "v1=" + different + encoded.substring(1);
        require(!verifyRawTag(tag, tampered),
                "Tampered signature must not verify");

        // The signature encoding must not depend on the platform charset.
        require(HEX.parseHex(expectedHex).length == 32,
                "Expected HMAC output size");

        System.out.println("PASS: strict HMAC signature encoding");
        System.out.println("Raw tag bytes: " + tag.length);
        System.out.println("Wire header chars: " + wire.length());
    }
}
```

How to run once JDK 17+ is installed and saved under the matching class name:

```bash
javac SignatureFormatDemo.java
java SignatureFormatDemo
```

**Never use `testKey` from RFC 4231 as a real secret.** Public test vectors are solely for verifying the implementation.

### Reading the output and what the code does not do yet

- `PASS` means the codec tests **per the example logic** pass when you actually run them; this document **does not claim execution** in a production environment.
- `decode(...)` checks **a single extracted header value**. It cannot tell if the original request carried two `X-Signature` headers; duplicate rejection must occur at the HTTP ingress/adapter.
- `verifyRawTag(...)` only compares an already-computed tag. In a real application, `expectedTag` must come from `Mac.doFinal(bytesToSign)` using the **secret looked up by key ID** and data canonicalized from the received request.
- `Pattern`/`Base64` neither authenticates callers, prevents replay, nor checks permissions.
- The demo does not act as an HTTP server, build a canonical request, manage key rotation, or use a nonce store.

**On input errors**, the parser should return an authentication failure at the HTTP layer; never proceed with business execution merely because the codec failed to decode.

## 9. Lowercase hex option: equally secure when designed properly

If an API selects hex instead of Base64URL, define a **separate, single** contract, such as:

```text
X-Signature: v1=<64 chars in 0-9a-f>
```

In Java 17:

```java
import java.util.HexFormat;

// Encode HMAC-SHA256 full tag (32 bytes -> 64 lowercase hex chars).
String encoded = HexFormat.of().formatHex(tagBytes);

// Strict contract: don't silently accept uppercase or whitespace.
if (!encoded.matches("[0-9a-f]{64}")) {
    throw new IllegalArgumentException("Invalid hex signature");
}

byte[] decodedTag = HexFormat.of().parseHex(encoded);
if (decodedTag.length != 32) {
    throw new IllegalArgumentException("Wrong HMAC tag length");
}
```

The snippet above is an example fragment: `tagBytes` must be computed beforehand with `Mac`. In a real implementation, the parser must validate the **wire text received** before `parseHex`; the example uses `encoded` to illustrate grammar, not server-side verification.

**Strengths:** easy to copy/paste and compare with hex SHA-256/HMAC KATs, no padding. **Weaknesses:** longer than Base64URL, and still requires rules for hex casing, prefixes, versions, duplicate headers, and length.

Some partners may emit uppercase hex. When the contract mandates lowercase, **reject** rather than silently lowercasing, or publish a controlled upgrade. Avoid two wire representations for the same raw tag unless necessary.

## 10. How does tag encoding relate to algorithms and truncation?

### 10.1. Do not confuse HMAC-SHA256 with SHA-256

`SHA-256(bodyBytes)` is an **unkeyed** digest. `HmacSHA256(secret, signingBytes)` produces a **keyed** tag. Both are typically 32 bytes long, so their **Base64URL/hex representations look the same length**, yet their purposes are completely different.

Never put a body digest into `X-Signature` and assume the client is authenticated.

```text
Body digest:       SHA256(rawBodyBytes)            // Unkeyed
Signing input:     canonical method, URI, headers,
                   bodyDigest, timestamp, nonce, ...
HMAC signature:    HMAC-SHA256(secret, bytesToSign) // Keyed
Encoded signature: Base64URL-no-padding(tagBytes) // Representation only
```

### 10.2. Tag truncation must be a controlled protocol choice

Some systems transmit only part of an HMAC tag (truncated MAC). However:

- `SIG-B64URL-V1` in this lesson **accepts only the full 32-byte tag**.
- **Never** accept a 16-byte tag simply because the Base64 decoder decodes it.
- Never slice Base64URL text with `substring(...)` to truncate; truncation must happen at the **byte layer** under an approved cryptographic design.
- Shorter tags change forgery-guessing probabilities and require analysis alongside rate limits, attempt budgets, and security requirements.
- Upgrading from full tag to truncated or vice versa requires a **distinct contract/version** and server-side policy.

Key takeaway: **text encoding is not a measure of HMAC strength**. True tag length is measured in bytes/bits after decoding.

### 10.3. Never let callers downgrade the algorithm

Dangerous examples:

```http
X-Algorithm: none
X-Signature: anything
```

or:

```http
X-Algorithm: HmacSHA1
X-Signature: ...
```

If a server picks an algorithm solely from a sender-supplied header, an attacker can attempt **downgrade** attacks, confusion, or authentication bypasses. Enforce an **algorithm and version allowlist** tied to the credential, endpoint, and policy:

```text
protocol v1 → HMAC-SHA256, full 32-byte tag,
              Base64URL without padding
```

An algorithm-declaring header is merely untrusted request data, with no authority to override server policy.

## 11. Key ID, version, and key rotation in signature formats

A request typically transmits side by side:

```http
X-Key-Id: merchant-42-k2
X-Timestamp: 1795800000
X-Nonce: 5b4fc54cfaec467991729bb47a848c92
X-Signature: v1=<TAG_B64URL>
```

These fields must not be confused:

| Field | Meaning | What must be checked |
| --- | --- | --- |
| `v1` | Version of the **signing + encoding contract**. | Server validates permitted version; `bytesToSign` must bind version/domain. |
| `merchant-42-k2` | Credential/key ID. | Registry looks up exact secret, principal, status, validity dates. |
| `X-Timestamp` | Validity time bound. | Grammar and freshness; value **is signed**. |
| `X-Nonce` | Single-use value for anti-replay. | Signed; stored atomically per key ID/principal policy. |
| `tag` | 32 HMAC bytes after decoding. | HMAC bytes must match server-computed tag. |

During **rotation from k2 to k3**, the `v1` format and Base64URL **do not need to change** if the signing contract stays the same. What changes is the key ID, secret/key handle, and the tag computed with the new secret.

Typical server flow:

1. Strictly parse the signature header **and** verify occurrence counts of authentication headers.
2. Validate key ID/version/timestamp/nonce against grammar and size limits.
3. Query trusted registry: `keyId → secretRef, principal, status, notBefore/notAfter, allowedAlgorithm/version`.
4. Reject revoked/expired keys or keys belonging to the wrong environment.
5. Rebuild canonical request from the HTTP request at the verification point; **bind key ID, timestamp, nonce, and version** inside signing input per contract.
6. Compute HMAC-SHA256 with the exact secret; decode signature and compare tag bytes.
7. Check freshness, **atomically claim nonce** after tag succeeds; reject replays.
8. From the verified principal, enforce authorization on the endpoint, tenant/resource, and action.

Never try all old/new secrets until a matching tag is found. Doing so creates credential ambiguity and risks accepting revoked keys or crossing tenants. **Select the key by validated trusted key ID** and verify.

Java's `Mac.reset()` only resets state on an already-initialized instance and **does not switch secrets**; changing keys requires `Mac.init(newKey)` or a separate instance.

## 12. Encoding does not solve replay, idempotency, or authorization

### 12.1. Replay

An attacker can capture an entire valid request—method, path, body, and signature text—and replay it. Whether using hex, Base64, or Base64URL, the **tag remains valid** because the entire signing input and secret are unchanged.

You need signed timestamp + nonce, a freshness window, and a shared nonce store with atomic insert-if-absent. The TTL must cover the entire window during which the timestamp remains acceptable. For instance, a symmetric `±300 seconds` window means a timestamp can stay valid nearly `600 seconds` from earliest arrival; a 300-second TTL from earliest claim would expire too early.

### 12.2. Idempotency of POST

Valid HMAC and a fresh nonce do not stop an authorized client from sending **two POSTs with the same business intent**. For payment APIs, use a signed `Idempotency-Key` along with a business fingerprint and atomic storage to handle retries without duplicating side effects. An idempotency key is not a nonce.

### 12.3. Authentication is not authorization

If client A holds a valid secret and signs `POST /v1/tenants/B/payments`, a valid tag proves **who can use credential A**, not authorization to execute transactions for tenant B.

Authorization must rely on the principal resolved from the credential registry and the actual target resource/action. Encoding never changes this boundary.

## 13. Proxies, gateways, and points prone to corrupting signature text

An HMAC API typically follows this path:

```mermaid
flowchart LR
    A["Client: encode Base64URL tag"] --> B["WAF / Load balancer"]
    B --> C["API gateway"]
    C --> D["HMAC verifier"]
    D --> E["Replay/nonce store"]
    D --> F["Authorization"]
    F --> G["Business service"]
```

| Transformation or configuration | Impact on signature format | Control |
| --- | --- | --- |
| Gateway **strips `X-Signature`** | No tag left to verify. | Fail closed; configure header forwarding properly. |
| Gateway merges duplicate `X-Signature` | May produce comma-separated text. | Reject duplicates at trusted ingress; never pick first element. |
| Header name casing changed | No impact on HTTP field name semantics. | Match names case-insensitively; **never** change encoded value casing. |
| Middleware trims whitespace | Can break grammar if both sides disagree. | Pin OWS normalization layer and check exact value. |
| Form/query turns `+` into space | Breaks standard Base64 in URLs. | Never switch header scheme to query casually; consider Base64URL and parse strictly. |
| Gateway decodes/re-encodes percent escapes | May alter wire text in presigned URLs. | Explicit query signing rules; test real URLs. |
| Middleware rewrites URI, headers, body | MAC mismatch even when signature text is unchanged. | Verify at a point consistent with canonicalization. |
| Proxy resends request after redirect | May send old signature to a new host/path. | Never forward credentials across authorities; re-sign for target if permitted. |
| Gateway verifies then passes `X-Principal` | Spoofable if backend trusts client-supplied headers. | Strip/overwrite untrusted identity headers, secure internal channel, block bypasses. |
| Gateway masks `Authorization` in logs | Limits credential leakage. | Custom headers also need masking policies; avoid logging raw signatures. |

**Never use a signal like "request has `X-Signature`" to let traffic bypass the gateway.** The gateway/verifier must actually verify the tag and full credential policy.

### Observability and logging

An HMAC tag is not a shared secret, yet allows attackers to **replay requests** if replay protection fails, and uniquely identifies requests in logs. Avoid writing full signatures or presigned URLs into public access logs. Record only correlation ID, status (`signature_missing` / `malformed_signature` / `bad_signature`), sanitized key ID if needed, and accepted version.

**Never log shared secrets.** Signature decode failures must not return algorithm/credential details that attackers can use to probe the registry.

## 14. Testing signature formats before production

### 14.1. Independent golden vectors

A good fixture contains:

```yaml
fixtureId: hmac-sha256-signature-v1
algorithm: HMAC-SHA256
keyHex: <test key, public in tests>
bytesToSignHex: <UTF-8 signing input bytes>
expectedTagHex: <64 lowercase hex chars>
expectedTagBase64Url: <43 ASCII URL-safe chars, no padding>
headerValue: v1=<expectedTagBase64Url>
expectedRawTagLength: 32
expectedHeaderLength: 46
```

This is an **illustrative schema**. In actual runs, placeholders must be filled with concrete **independently verified** values—never copy the output of code under test into expected fields.

Recommendation: verify RFC 4231 test case 1 in Java and an independent second implementation; then add official fixtures of the **internal canonical request** to catch UTF-8/LF/path/query/header/body-digest bugs prior to encoding.

### 14.2. Codec, protocol, and HTTP test matrix

| # | Case | Expected |
| --- | --- | --- |
| 1 | HMAC-SHA256 RFC 4231 case 1. | Tag bytes equal known-answer vector. |
| 2 | Full 32-byte HMAC encoded as unpadded Base64URL. | Exact 43 chars; `v1=` + tag length is 46. |
| 3 | Encode/decode same 32 bytes. | Round-trip preserves all bytes. |
| 4 | Encode/decode all-`0x00` tag. | No lost NULs; yields 43-char canonical text. |
| 5 | Encode/decode tag with `0xFF` and `0x80`. | Never coerce binary into `String` before encoding. |
| 6 | Lowercase hex from 32 bytes. | Exact 64 chars and decodes back to original tag. |
| 7 | Client sends standard Base64 with `+` or `/`. | Reject under `SIG-B64URL-V1`. |
| 8 | Client appends `=` padding. | Reject, never auto-strip. |
| 9 | Prefix `V1=` or `v01=`. | Reject if version violates grammar. |
| 10 | Unsupported `v2=` prefix. | Reject, no fallback. |
| 11 | Missing header or empty value. | Reject authentication. |
| 12 | Header 1 character too long or short. | Reject length before decoding. |
| 13 | Header contains space, tab, or CR/LF. | Reject per grammar/HTTP ingress. |
| 14 | Base64URL with noncanonical pad bits in last char. | Re-encode mismatch → reject. |
| 15 | Header contains non-ASCII Unicode. | Reject, never guess charset. |
| 16 | Two `X-Signature` headers, including different name casing. | Reject duplicates before selecting a value. |
| 17 | Header merged by gateway with comma. | Reject ambiguous value. |
| 18 | Tag mutated by one char yet grammar remains valid. | Decodes cleanly yet HMAC comparison fails. |
| 19 | Same raw tag yet client switches hex casing. | Reject format outside policy. |
| 20 | Only 16-byte tag encoded. | Reject full-tag length; never accept arbitrary truncation. |
| 21 | `Mac` instantiated with algorithm other than HmacSHA256. | No arbitrary negotiation; policy rejects. |
| 22 | Mutate signed method/path/query while keeping signature. | HMAC mismatch. |
| 23 | Mutate signed `Content-Type` or raw body bytes. | HMAC mismatch. |
| 24 | Change key ID while keeping signature. | Reject (signature/policy/credential). |
| 25 | Tag computed with secret B, sent with key ID A. | Authentication fails. |
| 26 | Old key revoked after rotation. | Reject even though tag computed with old key matches. |
| 27 | Mutate signed timestamp/nonce while keeping tag. | HMAC mismatch. |
| 28 | Replay identical request within freshness window. | Atomic nonce store rejects replay. |
| 29 | Gateway strips `Authorization` or `X-Signature`. | Fail closed, never bypass authentication. |
| 30 | HTTP/1.1 ↔ HTTP/2 transition, lowercasing header name. | Signature value intact, signing input consistent. |
| 31 | Proxy rewrites host/path/query after client signs. | Signing input mismatch handled safely; never omit URI from signature. |
| 32 | Request has valid signature for principal A accessing resource B. | Authorization denies if A lacks permission. |
| 33 | `Mac` provider failure or secret registry unavailable. | Reject request when unable to verify. |
| 34 | Request exceeds header size limit. | Reject early without unbounded memory allocation. |
| 35 | Valid POST retry with fresh nonce, same idempotency key. | Business logic avoids duplicate side effects; HMAC still verified independently. |

### 14.3. Testing across system layers

Separate tests across levels:

1. **Unit codec:** `encode`, `decode`, canonical re-encode, tag byte length, prefix, malformed inputs.
2. **Known-answer cryptography:** test HMAC-SHA256 independently with RFC 4231, not just two Java functions agreeing.
3. **Canonical signing input:** sign pinned bytes for method/URI/signed headers/body digest, with explicit UTF-8/LF.
4. **HTTP integration:** client builds real request, gateway forwards headers, verifier inspects all occurrences, rejecting duplicates.
5. **Multi-instance replay:** atomic nonce claim and TTL covering the freshness window.
6. **Credential lifecycle:** key ID, active/revoked, rotation, environment, provider support.
7. **End-to-end authorization:** authenticated principal cannot cross tenants/resources.
8. **Cross-language fixtures:** Java, Go, JavaScript... identical raw tag bytes must encode into the **exact same canonical text**.

### 14.4. Investigating an `invalid_signature` error

Never assume the root cause is Base64URL. Compare in the following order using **non-sensitive test fixtures**:

```text
01. Signing protocol version and algorithm policy
02. Credential keyId -> exact secret bytes / key handle
03. Method, authority, raw/canonical URI, and query
04. Signed header names/values (including duplicates)
05. Raw body bytes and SHA-256 body digest
06. UTF-8 bytes of string-to-sign (LF, trailing newline, version prefix)
07. Raw HMAC-SHA256 tag bytes (32 bytes)
08. Hex/base64url of those same tag bytes
09. Actual signature header value sent by client
10. Header after WAF/gateway and as parsed by verifier
11. Freshness timestamp, nonce/replay store
12. Principal/authorization on actual resource
```

If raw tags differ while the codec works properly, look for the bug in the **secret or signing input**, rather than changing encodings "until it matches." If raw tags match while the HTTP signature fails, check **format/version/header parser** and the path through the gateway.

## 15. Anti-patterns to avoid

| Anti-pattern | Why is it wrong? | Replacement |
| --- | --- | --- |
| Sending raw tag bytes directly in a text HTTP header. | Binary bytes may contain control/NUL bytes or be altered by transport. | Encode as hex/Base64URL per grammar. |
| Calling `new String(tagBytes)`. | Tag is not UTF-8 text; bytes can turn into replacement chars. | `Base64.getUrlEncoder()` or `HexFormat`. |
| Calling `String.getBytes()` without specifying charset for signing input. | Depends on default charset/environment. | `getBytes(StandardCharsets.UTF_8)`. |
| Confusing body SHA-256 digest with HMAC signature. | Unkeyed hash does not authenticate the client. | HMAC-SHA256 over canonical signing input with secret. |
| Arbitrarily accepting hex, Base64, and Base64URL in `v1`. | Ambiguous parser, multiple representations, hard to audit. | Single format/version and allowlist. |
| Appending/stripping `=` padding on receipt. | Accepts inputs outside wire contract. | Reject, or mandate padding in contract upfront. |
| Regex only without checking canonical pad bits. | Multiple strings may decode to the same tag. | Decode + verify 32 bytes + exact re-encode. |
| Comparing raw tags with `Arrays.equals` in a timing-sensitive verifier. | Can return early on data differences. | Use `MessageDigest.isEqual` for equal-length tags to reduce timing leaks. |
| Selecting key/algorithm from client headers without policy checks. | Risks credential confusion/downgrade. | Trusted registry, allowed algorithm/version. |
| Reading `getFirst("X-Signature")` and ignoring duplicate headers. | Gateway/verifier/backend may pick different values. | Reject duplicates at ingress. |
| Signing before/while a library mutates method/URI/body. | Client sends a different signing input than what was signed. | Sign after request is finalized; test over real HTTP. |
| Skipping signature verification when gateway drops header. | Becomes anonymous/bypass. | Fail closed, fix gateway config. |
| Treating valid HMAC as sufficient to process POST. | Lacks replay, idempotency, and authorization. | Signed timestamp/nonce, nonce store, idempotency, and access policy. |

## 16. Self-check questions

**Question 1.** How many tag bytes does HMAC-SHA256 produce without truncation? How many characters long is it in unpadded Base64URL?

*Answer:* Full HMAC-SHA256 yields **32 bytes**; unpadded Base64URL of 32 bytes is **43 characters** long.

**Question 2.** Do lowercase hex and Base64URL differ in cryptographic strength?

*Answer:* No. The exact same raw tag bytes are simply **represented** differently. Security depends on HMAC, secret, signed input, and verification flow.

**Question 3.** Why not use `new String(tagBytes, UTF_8)` to place the tag in a header?

*Answer:* Tags are arbitrary bytes that may be invalid under UTF-8 and contain control bytes. A binary-to-text encoding such as Base64URL or hex is required.

**Question 4.** Why must `v1=<43 chars>` still be decoded and re-encoded?

*Answer:* Regex and length alone may not eliminate noncanonical implicit pad bits. Re-encoding ensures only a single canonical text form is accepted for the same raw bytes.

**Question 5.** If a client sends Base64URL with a trailing `=` while the server uses an unpadded contract, should the `=` be stripped?

*Answer:* No. Contract `SIG-B64URL-V1` permits only one form; reject out-of-grammar input or evolve the protocol in a controlled way.

**Question 6.** Should clients be allowed to send `X-Algorithm: none` and have the server skip verification?

*Answer:* No. Algorithm and signing contract are bound by the server per credential and policy; never let callers downgrade or bypass authentication.

**Question 7.** Why is `X-Signature` typically excluded from the canonical request in this custom scheme?

*Answer:* It is the output of the HMAC calculation; signing that value itself creates a circular dependency. Key ID, timestamp, nonce, and version metadata must still be bound into the signing input per contract.

**Question 8.** Does a tag in valid Base64URL format prove the request is valid?

*Answer:* No. Format only ensures bytes can be parsed. The server still must compute HMAC with the right secret and signing input, verify credentials, freshness, nonce, and authorization.

**Question 9.** When rotating from `k2` to `k3`, is it necessary to change `v1` or switch from Base64URL to hex?

*Answer:* No. Key version and signing/encoding contract version are separate things; `v1` can remain while using the secret for the new key ID.

**Question 10.** Does a valid, canonically encoded HMAC prevent replay or grant access to another tenant?

*Answer:* No. Anti-replay requires signed timestamps/nonces and a nonce store; access permissions must be decided by authorization based on the authenticated principal.

---

## References

- [RFC 4648 – The Base16, Base32, and Base64 Data Encodings](https://www.rfc-editor.org/rfc/rfc4648): hex/Base16, Base64, Base64URL, alphabet, padding, and pad bits.
- [RFC 4231 – HMAC-SHA-224/256/384/512 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): known-answer vectors for HMAC-SHA256.
- [RFC 2104 – HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): principles of HMAC.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP field semantics and authentication.
- [RFC 9421 – HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): standard HTTP signatures using `Signature-Input` and `Signature`; not equivalent to custom `X-Signature: v1=...`.
- [Oracle Java SE 17 – `Base64`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Base64.html): standard, URL-safe, and MIME encoders/decoders.
- [Oracle Java SE 17 – `HexFormat`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HexFormat.html): byte representation in hex.
- [Oracle Java SE 17 – `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): computing HMAC over signing input.
- [Oracle Java SE 17 – `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): computing SHA-256 and comparing tag bytes via `isEqual`.

**Key takeaway:** Choosing a signature format is a decision about **wire representation and validation of a 32-byte HMAC tag**, not a way to strengthen HMAC. For custom HMAC-SHA256 APIs, **unpadded Base64URL (43 characters)** is a pragmatic choice, yet **prefix, version, alphabet, length, padding, canonical re-encoding, duplicate headers, and algorithm policy** must all be specified. A signature is meaningful only when the server computes it independently over the **byte-exact canonical request** with the right shared secret, and then verifies **timestamps/nonces, key state, proxies/gateways, and authorization**.

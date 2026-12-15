# Form body in Body Canonicalization for HMAC Request Authentication

## Learning objectives

After this lesson, you will be able to:

- Distinguish the two common ways to send an **HTTP form body**: `application/x-www-form-urlencoded` and `multipart/form-data`, including how each represents empty values, repeated values, and binary data.
- Explain why **a body parsed into fields** does not necessarily share the same bytes as the **original body sent on the wire**; understand the impact of `+`, percent-encoding, field order, charset, newlines, and multipart boundaries.
- Design a byte-for-byte testable **canonical form body** contract, restrict ambiguous representations, and include the **SHA-256 of the raw body** in the HMAC-SHA256-signed canonical request.
- Write Java/JCA code to strictly parse `application/x-www-form-urlencoded`, preserve empty fields, reject non-standard encodings, and compute/verify HMAC tags.
- Separate **body transmission/reading**, **form structure validation**, **HMAC verification**, **replay protection**, **authorization**, and **idempotency**.
- Diagnose errors across proxies/gateways, reverse proxies, HTTP frameworks, body caching wrappers, and compression/decompression or body rewriting.
- Build a test suite covering field changes, multipart boundaries, body encoding, `Content-Type` headers, key rotation, and replay across multiple replicas.

**Context:** This topic belongs to the **Body canonicalization** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module designs HTTP request authentication using a **shared secret** and a **canonical request** covering method, URI, headers, or body per the signing contract; subsequent steps include signature verification, timestamp/nonce replay protection, key rotation, proxies/gateways, and distinguishing authentication from authorization. This lesson focuses on **form bodies**; other aspects are included only where directly relevant.

> In this lesson, the `form-body-v1` contract is an **illustrative profile** we define ourselves. It is not a universal HMAC format for all services. Decisions regarding encoding, fields, methods, and headers must be published and implemented consistently across client, verifier, and backend.

## 1. What is a form body and why does it need canonicalization?

An HTTP request can carry form-structured data in the **request body** instead of JSON. Two common media types are:

1. `application/x-www-form-urlencoded`: the body is a sequence of `name=value` pairs, typically separated by `&`, with character-encoding rules such as `+` representing a space and `%HH` representing a byte.
2. `multipart/form-data`: the body consists of multiple parts, each with its own headers and delimited by a **boundary** specified in `Content-Type`. Suitable for files and binary data.

Example request from a partner service calling a sample transfer API using form-urlencoded:

```http
POST /v1/transfers HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded; charset=UTF-8

to=wallet-17&amount=12500&memo=
```

The fields can be interpreted by the application as follows:

| Field | Decoded data | Illustrative meaning |
|---|---|---|
| `to` | `wallet-17` | Recipient wallet |
| `amount` | `12500` | Minor currency units (integer as string) |
| `memo` | Empty string `""` | Field `memo` is present with empty content |

Although the body appears as ASCII text, HMAC operates on **`byte[]`**, not on an abstract `Map<String,String>` object or business value.

### Same meaning does not mean same bytes

The following three bodies may yield nearly identical field sets, depending on the parser and business logic:

```text
to=wallet-17&amount=12500&memo=
amount=12500&to=wallet-17&memo=
to=wallet-17&amount=12500
```

- Bodies 1 and 2 differ in **pair order**.
- Body 1 has `memo` present-empty; body 3 **omits the `memo` field**.
- One parser may collect fields into a map and lose order; another framework may default a missing `memo` to `""`.
- Because **bytes differ**, signing the digest of the raw body produces different HMAC tags.

**Working definition:** canonicalization must determine the exact signed representation and ensure the backend uses **the same data** that the verifier validated. It does not mean simply parsing and sorting fields is automatically safe.

## 2. Two types of form bodies require different handling

| Aspect | `application/x-www-form-urlencoded` | `multipart/form-data` |
|---|---|---|
| Structure | `name=value` pairs separated by `&` | Parts with boundaries and part headers |
| Typical data | Text forms, short fields | Text, files, binary data |
| Spaces in values | Usually encoded as `+` | Part data per specified encoding/charset |
| Literal `+` | Usually encoded as `%2B` | Just a byte/character within the part |
| `&` in values | Usually encoded as `%26` | `&` is not needed as a field delimiter |
| Field/part order | May be preserved or lost by parsers | Part order may be protocol-significant |
| Duplicate names | May exist; parsers may use first/last/all | Multiple parts may share the same name |
| Causes of body byte drift | Whitespace, percent-encoding, order | Boundary, CRLF, per-part headers, file bytes |
| Practical reliable signing | Hash **raw form body** then HMAC canonical request | Hash **raw multipart body** then HMAC; boundary/headers must be protected |
| Major risks | `+`/space, duplicates, empty values, differing encodings | Rebuilding multipart, random boundaries, parser differences, large files/sizes |

**Never apply form-urlencoded canonicalization to multipart.** Multipart has MIME syntax and per-part headers; extracting files and re-serializing into a new multipart payload can change bytes even when fields and files appear identical.

## 3. Different representations of form-urlencoded

In `application/x-www-form-urlencoded`, several rules are critical:

```text
memo=hello+world      -> memo = "hello world"
memo=hello%20world    -> memo = "hello world" (may decode to same value)
memo=hello%2Bworld    -> memo = "hello+world"
memo=hello%26world    -> memo = "hello&world"
memo=                 -> memo is present, value ""
(no memo)             -> memo is absent
```

These are **distinct wire representations**. If the verifier hashes the raw body, each body produces a different digest even when parsed values match. This is not a bug: if the signing contract selects the original bytes, **the client must sign the exact bytes it will send**.

### 3.1. Empty, absent, bare, and duplicate fields

| Raw form body | Common semantics | Policy in this lesson's `form-body-v1` |
|---|---|---|
| `memo=` | `memo` present-empty | Allowed |
| No `memo` pair | `memo` absent | Allowed, distinct from `memo=` |
| `memo` | Bare field without `=` | Rejected |
| `=value` | Empty field name | Rejected |
| `memo=&` | Trailing empty segment | Rejected |
| `&memo=` | Leading empty segment | Rejected |
| `memo=&&amount=1` | Empty segment between pairs | Rejected |
| `memo=&memo=a` | Duplicate name | Rejected |
| `memo=hi+there` | Space written as `+` | Allowed |
| `memo=hi%20there` | Percent-encoded space | Rejected in narrow canonical profile (use `+`) |
| `memo=%2B` | Literal `+` in value | Allowed |
| `memo=hi%2bthere` | Lowercase hex | Rejected in narrow canonical profile |
| `memo=%41` | Unreserved byte `A` percent-encoded | Rejected in narrow profile (use `A`) |

The "Rejected" decisions in this table **are not mandatory limits for every form-urlencoded parser**. They are chosen to **permit only one canonical serialization per value**. If your protocol must support duplicate names or non-standard bodies, design appropriate parsing, value selection, and signing rather than silently altering inputs.

### 3.2. Charset and single-pass decoding

When a form body contains Unicode:

```text
memo=caf%C3%A9
```

The percent-encoded bytes `C3 A9` are UTF-8 for `é`. If one side decodes as UTF-8 while the other uses a different charset, they can interpret different content. If one side **double-decodes**, `%2526` can turn into `%26` on the first pass and `&` on the second, altering field structure.

The contract must specify:

- A single charset, e.g., **UTF-8**.
- Percent-decoding performed **exactly once**.
- Rejection of **malformed** UTF-8 byte sequences or invalid escapes; never substitute replacement characters and continue processing.
- No automatic Unicode normalization (NFC/NFD) unless explicitly defined by the contract and performed by both sides.
- Consistent canonical escaping rules: e.g., space uses `+`, literal plus uses `%2B`, percent hex is uppercase.

## 4. Two canonicalization strategies—do not mix them

### Strategy A: sign the raw body bytes as-is

```text
bodyDigest = SHA256(exactRawBodyBytes)
canonicalRequest = method + LF + target + LF + signedHeaders
                   + LF + "body-sha256:" + Base64URL(bodyDigest)
tag = HMAC-SHA256(K, UTF8(canonicalRequest))
```

In this model:

1. The client serializes the form **once**, gets `byte[]`, and keeps it intact to send.
2. The client uses that exact `byte[]` to compute SHA-256.
3. The verifier reads the body at the **agreed point in the HTTP pipeline** and recomputes the digest on the same bytes.
4. The body parser may build business objects **after** the verifier validates the input; ambiguous interpretations must be blocked per contract.

Advantage: easy to guarantee byte-for-byte integrity without writing a custom sorting algorithm for every field. Drawback: equivalent business data serialized differently produces different signatures; proxies modifying the body cause mismatches.

### Strategy B: parse then sign a canonical form serialization

Under this alternative, both client and verifier:

1. Parse the form under a strict grammar, resolving duplicates, empties, charset, `+`, and percent escapes.
2. Construct a **new canonical form body string** via a fully specified algorithm—e.g., sorting fields (or preserving order), canonical percent-encoding, and explicit empty names/values.
3. Compute the digest/HMAC over the bytes of that new canonical string.

Strategy B can make sense when a system must treat equivalent representations identically. However, if the **handler re-reads and uses the raw body with a different parser**, an attacker can exploit differences between verified data and executed business data.

**This lesson's profile chooses Strategy A**, paired with a **strict canonical-form validator** that only accepts `application/x-www-form-urlencoded` written in one unique way. Thus, what is signed remains the **raw body bytes**; the parser merely verifies the body conforms to the locked-down grammar and emits fields the backend is permitted to use.

## 5. The `form-body-v1` contract for a `POST` endpoint

Assume the `POST /v1/transfers` API is called **server-to-server** using HMAC-SHA256. The body is form-urlencoded, not an HTML form embedding a secret in browser JavaScript.

### 5.1. Body rules

| Component | Illustrative `form-body-v1` specification |
|---|---|
| Media type | Exactly `application/x-www-form-urlencoded; charset=UTF-8` |
| Body byte limit | Maximum 8192 bytes; reject empty body for this endpoint |
| Field names | ASCII `[A-Za-z][A-Za-z0-9_-]{0,31}`, only `to`, `amount`, `memo` |
| Required fields | `to`, `amount`; `memo` is optional |
| Empty field | `memo=` is accepted, distinct from absent `memo` |
| Duplicate fields | Reject all duplicate names |
| Order | **Preserve wire order**, do not sort |
| Separators | Single `&` between pairs, each pair has exactly one raw `=` |
| Raw value | Only unreserved ASCII characters, `+`, or uppercase `%HH` percent escapes |
| Space and plus | Space written as `+`; literal plus written as `%2B` |
| Unicode encoding | UTF-8 bytes percent-encoded, decoded once via strict UTF-8 |
| Canonical encoding | Decode then re-encode must **equal the raw value**; prevents `%20`, `%41`, lowercase hex |
| `Content-Encoding` | **Not accepted**; body must be sent uncompressed in this profile |
| Multipart | Not accepted in this version; define a separate protocol if needed |
| Business fields | `to`: 1–32 valid ASCII chars; `amount`: 1–9 positive digits with no leading zero; `memo`: 0–64 bytes/chars per checked limit |

The `memo` limit should be explicitly defined as **decoded bytes, Unicode code points, or UI characters**; the Java example below limits to **64 Unicode code points** alongside the 8192-byte body limit. Real financial services must also enforce currency policy, overflow protection, balances, limits, recipient ownership, and transactions; HMAC does not replace those checks.

### 5.2. HTTP signature and critical headers

Signing contract `hmac-form-v1`:

| Line | Canonical value |
|---|---|
| 1 | `POST` |
| 2 | `/v1/transfers` |
| 3 | `host:api.example.test` |
| 4 | `content-type:application/x-www-form-urlencoded; charset=UTF-8` |
| 5 | `x-client-id:<client-id>` |
| 6 | `x-key-id:<key-id>` |
| 7 | `x-timestamp:<unix-seconds>` |
| 8 | `x-nonce:<nonce-base64url>` |
| 9 | `body-sha256:<base64url-of-sha256-of-raw-body>` |

Lines are joined with LF (`\n`), **no trailing LF**, and UTF-8 encoded. Then:

```text
bodyHash     = SHA256(rawFormBodyBytes)
canonical    = UTF8(joinSignedLinesWithLF(..., Base64URL(bodyHash)))
signatureRaw = HMAC-SHA256(secretKeyBytes, canonical)
signature    = Base64URL_NoPadding(signatureRaw)    // 43 ASCII characters
```

- `X-Signature` is sent with the request; **do not recursively sign this header itself**.
- `X-Client-Id` and `X-Key-Id` are signed and used to look up the matching key per client/environment. They are untrusted until HMAC matches.
- Timestamp and nonce are signed, yet a valid signature alone **is not enough to prevent replay**.
- The HTTP parser/ingress must enforce **exactly one value** for each signed header, exact media type, body size, and host/authority selection.
- For `Content-Encoding`, this profile **forbids sending the header** and forbids middleware from auto-decompressing/transforming forms. HTTP/1.1 `Transfer-Encoding` is message framing; the body hash is computed over **body bytes after the HTTP parser strips framing**, excluding chunk size bytes. Ingress must handle framing/`Content-Length` consistently to prevent request smuggling; do not insert non-representation framing bytes into HMAC.
- If the API adds `Idempotency-Key`, `X-Tenant-Id`, or headers changing business execution, **bump the signing contract version or bind via a trusted context**. Never let the backend rely on an unsigned client-modifiable header.

### 5.3. Sample request

```http
POST /v1/transfers HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded; charset=UTF-8
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: <current-unix-seconds>
X-Nonce: <128-bit-random-nonce>
X-Signature: <hmac-sha256-base64url>

to=wallet-17&amount=12500&memo=
```

Values in `<...>` are **placeholders**. The body is assumed to consist of the exact ASCII bytes shown on the last line, **with no trailing newline**. Corresponding canonical string:

```text
POST
/v1/transfers
host:api.example.test
content-type:application/x-www-form-urlencoded; charset=UTF-8
x-client-id:partner-17
x-key-id:k2
x-timestamp:<current-unix-seconds>
x-nonce:<128-bit-random-nonce>
body-sha256:<base64url-sha256-of-exact-raw-form-body>
```

Replacing `memo=` with **no memo**, appending a trailing `&`, reordering fields, or changing `amount` after signing changes the raw-body SHA-256, and therefore changes the canonical request's HMAC.

## 6. Java 17+: canonical form parser, signing, and HMAC-SHA256 verification

The Java example below implements **a complete illustrative byte-level profile**. It validates form-urlencoded encoding, parses fields in order, preserves empty fields, and uses `javax.crypto.Mac` to compute HMAC. No libraries outside the JDK are required.

```java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedFormBodyV1 {
    private static final String HOST = "api.example.test";
    private static final String TARGET = "/v1/transfers";
    private static final String CONTENT_TYPE =
            "application/x-www-form-urlencoded; charset=UTF-8";
    private static final int MAX_BODY_BYTES = 8192;

    private static final Pattern FIELD_NAME =
            Pattern.compile("[A-Za-z][A-Za-z0-9_-]{0,31}");
    private static final Pattern CLIENT_OR_KEY_ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9_-]{0,63}");
    private static final Pattern TIMESTAMP =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern SIGNATURE =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final char[] HEX = "0123456789ABCDEF".toCharArray();

    private SignedFormBodyV1() {}

    public record RequestParts(
            String method, String rawTarget, String publicHost,
            String contentType, String clientId, String keyId,
            String timestamp, String nonce, byte[] rawBody) {}

    private static boolean unreserved(int b) {
        return (b >= 'A' && b <= 'Z') ||
               (b >= 'a' && b <= 'z') ||
               (b >= '0' && b <= '9') ||
               b == '-' || b == '_' || b == '.' || b == '~';
    }

    private static int upperHex(char c) {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        return -1;
    }

    // Accepts only one canonical serialization per decoded value.
    private static String encodeFormValue(String value) {
        StringBuilder encoded = new StringBuilder();
        for (byte b : value.getBytes(StandardCharsets.UTF_8)) {
            int v = b & 0xff;
            if (unreserved(v)) {
                encoded.append((char) v);
            } else if (v == ' ') {
                encoded.append('+');
            } else {
                encoded.append('%')
                       .append(HEX[v >>> 4])
                       .append(HEX[v & 15]);
            }
        }
        return encoded.toString();
    }

    private static String decodeFormValueStrict(String raw) {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            if (c == '+') {
                bytes.write(' ');
            } else if (c == '%') {
                if (i + 2 >= raw.length()) {
                    throw new IllegalArgumentException("Bad percent escape");
                }
                int hi = upperHex(raw.charAt(++i));
                int lo = upperHex(raw.charAt(++i));
                if (hi < 0 || lo < 0) {
                    throw new IllegalArgumentException("Bad percent escape");
                }
                bytes.write((hi << 4) | lo);
            } else if (c < 128 && unreserved(c)) {
                bytes.write(c);
            } else {
                // Reject raw '&', '=', space, non-ASCII, CR/LF, ...
                throw new IllegalArgumentException("Invalid raw form value");
            }
        }

        final String decoded;
        try {
            decoded = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes.toByteArray()))
                    .toString();
        } catch (CharacterCodingException invalidUtf8) {
            throw new IllegalArgumentException("Invalid UTF-8", invalidUtf8);
        }

        // Reject %20 instead of '+', %41 instead of 'A', lowercase %hh, ...
        if (!encodeFormValue(decoded).equals(raw)) {
            throw new IllegalArgumentException("Noncanonical form encoding");
        }
        return decoded;
    }

    /** Strict form body parse, preserving present-empty and field order. */
    public static Map<String, String> parseBody(byte[] rawBody) {
        if (rawBody == null || rawBody.length == 0 ||
                rawBody.length > MAX_BODY_BYTES) {
            throw new IllegalArgumentException("Invalid body length");
        }
        // Canonical form on the wire contains only ASCII; Unicode must be
        // percent-encoded into UTF-8 bytes.
        for (byte b : rawBody) {
            if ((b & 0xff) >= 128) {
                throw new IllegalArgumentException("Non-ASCII wire byte");
            }
        }

        String wire = new String(rawBody, StandardCharsets.US_ASCII);
        String[] pairs = wire.split("&", -1);
        if (pairs.length > 16) {
            throw new IllegalArgumentException("Too many form fields");
        }
        Map<String, String> result = new LinkedHashMap<>();
        for (String pair : pairs) {
            int eq = pair.indexOf('=');
            if (pair.isEmpty() || eq <= 0 ||
                    pair.indexOf('=', eq + 1) >= 0) {
                throw new IllegalArgumentException("Invalid field syntax");
            }
            String name = pair.substring(0, eq);
            String encodedValue = pair.substring(eq + 1);
            if (!FIELD_NAME.matcher(name).matches()) {
                throw new IllegalArgumentException("Invalid field name");
            }
            if (result.containsKey(name)) {
                throw new IllegalArgumentException("Duplicate field");
            }
            result.put(name, decodeFormValueStrict(encodedValue));
        }

        // Business schema for the illustrative endpoint.
        for (String name : result.keySet()) {
            if (!"to".equals(name) && !"amount".equals(name) &&
                    !"memo".equals(name)) {
                throw new IllegalArgumentException("Unknown field");
            }
        }
        String to = result.get("to");
        String amount = result.get("amount");
        if (to == null || !to.matches("[A-Za-z0-9_-]{1,32}") ||
                amount == null ||
                !amount.matches("[1-9][0-9]{0,8}")) {
            throw new IllegalArgumentException("Invalid transfer fields");
        }
        String memo = result.get("memo");
        if (memo != null && memo.codePointCount(0, memo.length()) > 64) {
            throw new IllegalArgumentException("Memo too long");
        }
        return Collections.unmodifiableMap(result);
    }

    private static boolean validNonce(String value) {
        if (value == null || !NONCE.matcher(value).matches()) {
            return false;
        }
        try {
            byte[] bytes = Base64.getUrlDecoder().decode(value);
            return bytes.length == 16 &&
                    B64.encodeToString(bytes).equals(value);
        } catch (IllegalArgumentException badEncoding) {
            return false;
        }
    }

    public static String canonical(RequestParts p)
            throws GeneralSecurityException {

        if (p == null || !"POST".equals(p.method()) ||
                !TARGET.equals(p.rawTarget()) ||
                !HOST.equals(p.publicHost()) ||
                !CONTENT_TYPE.equals(p.contentType()) ||
                p.clientId() == null ||
                !CLIENT_OR_KEY_ID.matcher(p.clientId()).matches() ||
                p.keyId() == null ||
                !CLIENT_OR_KEY_ID.matcher(p.keyId()).matches() ||
                p.timestamp() == null ||
                !TIMESTAMP.matcher(p.timestamp()).matches() ||
                !validNonce(p.nonce())) {
            throw new IllegalArgumentException("Invalid signed request");
        }

        parseBody(p.rawBody()); // Do not re-serialize the form.
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(p.rawBody());

        return String.join("\n",
                "POST",
                TARGET,
                "host:" + HOST,
                "content-type:" + CONTENT_TYPE,
                "x-client-id:" + p.clientId(),
                "x-key-id:" + p.keyId(),
                "x-timestamp:" + p.timestamp(),
                "x-nonce:" + p.nonce(),
                "body-sha256:" + B64.encodeToString(digest));
    }

    private static byte[] tag(byte[] secret, RequestParts p)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(
                canonical(p).getBytes(StandardCharsets.UTF_8));
    }

    public static String sign(byte[] secret, RequestParts p)
            throws GeneralSecurityException {
        return B64.encodeToString(tag(secret, p));
    }

    public static boolean verify(
            byte[] secret, RequestParts received, String signature)
            throws GeneralSecurityException {
        if (signature == null ||
                !SIGNATURE.matcher(signature).matches()) {
            return false;
        }
        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (supplied.length != 32 ||
                !B64.encodeToString(supplied).equals(signature)) {
            return false;
        }
        try {
            return MessageDigest.isEqual(tag(secret, received), supplied);
        } catch (IllegalArgumentException invalidRequest) {
            return false;
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        // Provisioning simulation only; never reuse a printed/logged key
        // or generate a new key at the verifier per HTTP request.
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);
        byte[] nonceBytes = new byte[16];
        new SecureRandom().nextBytes(nonceBytes);

        RequestParts original = new RequestParts(
                "POST", TARGET, HOST, CONTENT_TYPE,
                "partner-17", "k2",
                Long.toString(Instant.now().getEpochSecond()),
                B64.encodeToString(nonceBytes),
                "to=wallet-17&amount=12500&memo="
                        .getBytes(StandardCharsets.US_ASCII));

        String signature = sign(secret, original);
        if (!verify(secret, original, signature)) {
            throw new AssertionError("Valid form rejected");
        }
        Map<String, String> fields = parseBody(original.rawBody());
        if (!fields.containsKey("memo") ||
                !fields.get("memo").isEmpty()) {
            throw new AssertionError("Empty memo was lost");
        }

        RequestParts withoutMemo = new RequestParts(
                original.method(), original.rawTarget(),
                original.publicHost(), original.contentType(),
                original.clientId(), original.keyId(),
                original.timestamp(), original.nonce(),
                "to=wallet-17&amount=12500"
                        .getBytes(StandardCharsets.US_ASCII));
        if (verify(secret, withoutMemo, signature)) {
            throw new AssertionError("Modified body accepted");
        }

        try {
            parseBody("to=wallet-17&amount=12500&memo=%20"
                    .getBytes(StandardCharsets.US_ASCII));
            throw new AssertionError("Noncanonical space accepted");
        } catch (IllegalArgumentException expected) {
            // PASS: canonical space in this profile must use '+'.
        }
        System.out.println("Form-body HMAC checks: PASS");
    }
}
```

### What the code already protects

1. `parseBody()` accepts only **ASCII bodies on the wire**, enforces size limits, rejects bare/empty field names/duplicates/empty segments, and preserves `memo=`.
2. `decodeFormValueStrict()` decodes percent escapes **once**, requires valid UTF-8, and checks that **re-encoding equals the original string**, blocking non-canonical encodings.
3. `memo=` is valid, absent `memo` is also valid, yet they produce different raw bodies; the body hash always preserves that distinction.
4. `canonical()` signs **raw body SHA-256** plus method, request-target, Host, Content-Type, client ID, key ID, timestamp, and nonce in exact order.
5. `verify()` checks that the Base64URL HMAC-SHA256 signature is 43 characters, decodes to 32 bytes, re-encodes canonically, and compares tags via `MessageDigest.isEqual`.
6. `main()` demonstrates that merely dropping empty `memo=` after signing causes a signature mismatch.

### What the code does not do yet

This class is an example of a **strict form parser + canonical bytes + HMAC**, **not a complete HTTP middleware**. The HTTP adapter must:

- Read the **exact agreed body bytes**, never pulling a form object from `getParameterMap()` and re-serializing it.
- Enforce HTTP framing, duplicate header rejection, `Content-Type`, `Content-Encoding`, memory bounds, body size, and authority through proxies.
- Look up the secret by **`(environment, clientId, keyId)`**, checking status and audience; never accept an arbitrary caller-supplied secret in production.
- Check timestamp against the server clock, nonces in an atomic shared store, and key rotation.
- Pass the verified principal over a trusted channel and check authorization on resources, recipients, and limits; ensure the handler uses **the exact parsed and verified fields**.

**One cautious detail:** the example uses `Collections.unmodifiableMap(result)` so the map is not mutated after parsing. That does not by itself create an end-to-end immutable anti-tampering system; keep body/parsed fields bound to the authenticated request context and prevent other middleware from overwriting them after verification.

## 7. Multipart/form-data: why should you not re-serialize before signing?

Multipart typically appears when uploading files or multiple parts. Illustrative example with boundary `formBoundary7`:

```http
POST /v1/documents HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=formBoundary7

--formBoundary7
Content-Disposition: form-data; name="documentName"

report.pdf
--formBoundary7
Content-Disposition: form-data; name="upload"; filename="report.pdf"
Content-Type: application/pdf

<raw-file-bytes>
--formBoundary7--
```

This is only a **text diagram**, not a byte-perfect dump: real multipart requires **CRLF** in exact positions, and `<raw-file-bytes>` can contain arbitrary binary bytes. Avoid copying text examples into tests as valid binary multipart payloads.

### What makes raw multipart bytes differ

- **Boundary** chosen by the client (often random), which must match the value in `Content-Type` with the delimiters in the body.
- **Part order**, CRLF placement, closing `--`, and trailing newline.
- `Content-Disposition` and filename, charset, escaping, field names, part headers, and their order.
- Actual file content; even for the same file, serializers can pick different boundaries and part headers.
- Some buffering/streaming frameworks can alter representation or generate a new boundary.

If the client hashes raw multipart **after serializing**, and then the HTTP library **re-serializes again** with a different boundary, the signature will fail even though the file is identical. Therefore, **the client must finalize multipart body bytes once before signing** or use a streaming mechanism that signs the exact bytes transmitted.

### Safe design for multipart

1. **Specify media type/boundary** and sign `Content-Type` with the actual request's boundary value.
2. Compute SHA-256 over the **raw multipart representation bytes**, including delimiters, part headers, and part payloads per contract.
3. Do not parse and build a new body on the verifier to compute HMAC; if normalization by part structure is required, define a **separate canonical multipart protocol** with very strict semantics.
4. Limit total size, part count, per-part headers, file size, and read/streaming duration; never let the parser exceed limits before signature verification.
5. Validate duplicate fields, malicious filenames, path traversal, MIME sniffing, and upload authorization **independently of HMAC**.

Multipart **is not supported** by `form-body-v1` in section 5. If needed, define a separate `multipart-v1` rather than letting one verifier accept both media types and "guess" body canonicalization.

### Streaming body hashes without holding the entire file in RAM

For large forms/files, update the digest chunk-by-chunk **in exact byte order**:

```java
import java.security.MessageDigest;
import java.io.InputStream;

// Pseudocode inside a method with exception handling and size limits:
MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
byte[] buffer = new byte[8192];
int read;
while ((read = input.read(buffer)) != -1) {
    sha256.update(buffer, 0, read);
}
byte[] bodyHash = sha256.digest();
```

**Note:** this snippet is **pseudocode**: you need `InputStream input`, byte and time limits, mid-stream error handling, a body-replay mechanism if the handler needs to re-read, and a guarantee that the data the verifier hashes **is the exact data the handler uses**. Avoid side effects before both body and signature are fully verified.

## 8. Form body verification flow in a multi-layer system

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant V as HMAC verifier
    participant K as Key Store
    participant N as Shared nonce store
    participant B as Backend
    C->>C: Serialize form body once, lock Content-Type
    C->>C: Hash exact body bytes, build canonical request, sign HMAC
    C->>G: HTTPS POST + form bytes + signed headers + signature
    G->>G: Parse framing, size/header limits, do not rewrite signed body
    G->>V: Request with raw body and trusted authority
    V->>V: Validate media type, strict form grammar, metadata format
    V->>K: Lookup(env, clientId, keyId)
    K-->>V: Key, principal owner, status
    V->>V: Compute body digest, canonical bytes, HMAC + compare tag
    alt Invalid signature or key
        V-->>C: Reject authentication
    else Valid HMAC
        V->>N: Atomic insert-if-absent(clientId, nonce)
        alt Used nonce / store error
            V-->>C: Reject replay / fail closed
        else Fresh nonce
            N-->>V: Inserted
            V->>B: Principal + parsed field values per contract
            B->>B: Authorization, limits, idempotency, transaction
            B-->>C: Business response
        end
    end
```

From the diagram, there are three trust boundaries:

- **Wire → verifier:** body bytes must be captured right after the HTTP parser handles transfer framing, **before middleware alters representation** outside the contract.
- **Verifier → backend:** fields used by the backend must correspond to the **signed and parsed body**, not re-parsed by the framework under different rules that alter `memo=`, duplicates, or charset.
- **Authentication → authorization:** HMAC can prove the client used a secret within scope, yet does not grant permission to send money to every wallet or exceed limits.

## 9. Proxies/gateways, frameworks, and risks of body mutation

Common failures:

| Component/situation | How body or metadata is altered | Consequence |
|---|---|---|
| Browser/form serializer | `"hello world"` encoded as `hello+world` | Signs a string differing from sent bytes if client builds form separately |
| HTTP client builds form from `Map` | Reorders fields or drops empty fields | Digest differs or semantics differ |
| API gateway decodes then re-encodes | `%20` ↔ `+`, `%2B` ↔ `+` mismatch | HMAC mismatch or parser differential |
| Servlet framework `getParameterMap()` | Already decoded/merged fields; raw bytes may be lost | Exact body cannot be reconstructed to verify |
| Logging middleware | Reads entire input stream before verifier | Verifier sees empty body without safe caching/rewind |
| JSON/form converter | Converts form to JSON or vice versa | Bytes and `Content-Type` change |
| Compression middleware | Gzips/ungzips representation or alters `Content-Encoding` | Digest no longer matches client-signed request |
| Multipart serializer | Generates new boundary and different part headers | Body hash differs even for identical file |
| Proxy handles `Content-Length`/`Transfer-Encoding` inconsistently | Two hops see different message boundaries | Request smuggling/parser ambiguity, not a pure HMAC bug |
| Gateway rewrites method/URI/Host | Signed fields change | Signature mismatch or misrouting |
| Duplicate `Content-Type` | Proxy and backend pick different values | Same body interpreted differently |

**Never fix a mismatch by removing the body from the signature.** Instead, identify the **bytes to protect**, the digest computation point, and parse/serialize rules.

### Where to place the verifier

**Verify at the edge before transforms:** the edge sees the form bytes from the public request, checks HMAC, and forwards the principal/parsed fields over a protected internal channel. The backend must reject requests bypassing the edge and must never trust caller-supplied `X-Authenticated-Client` headers.

**Verify behind a proxy:** ingress must guarantee **representation bytes are not modified outside the contract** before the verifier reads them. Metadata like public Host or original target must come from an authorized proxy; never use Internet-supplied `X-Forwarded-*` or `X-Original-URI`.

If the system genuinely needs body compression or MIME conversion, design a **new signing protocol** specifying whether bytes are signed before or after transformation, and test every hop accordingly. Never call `decompress()` before hashing on client/server when the contract does not state it.

### Browser form bodies differ from server-to-server

Never embed **application HMAC shared secrets** in HTML, browser JavaScript, or mobile clients unable to protect keys under the required model. For browser forms using session cookies, apply an appropriate user authentication model and **CSRF protection**; server-to-server HMAC does not replace CSRF, TLS, or authorization.

## 10. Replay protection, key rotation, and authorization

### 10.1. Timestamp and nonce

A valid signature on a form body **does not stop** an old request from being replayed verbatim. The system must:

1. Sign `x-timestamp` and `x-nonce` in the canonical request.
2. Check timestamp within a valid time window, e.g., ±300 seconds with synchronized clocks.
3. **Only after HMAC succeeds**, record `(clientId, nonce)` in a store **shared across all verifier replicas** using atomic insert-if-absent.
4. Retain nonces long enough that any request with a used timestamp is no longer accepted, including requests arriving very early in the window.
5. If the store fails, sensitive transfer endpoints must **fail closed**; never process a transfer when replay policy cannot be enforced.

When a client times out after the server already processed a transfer, retrying with a **fresh nonce** is another valid HMAC request; you need a signed **idempotency key** and result/transaction storage to avoid transferring twice. `form-body-v1` here lacks `Idempotency-Key`: **do not use it directly as a production transfer protocol** without that mechanism.

### 10.2. Key ID and rotation

The verifier looks up the secret by `(environment, clientId, keyId)`, verifying status, validity period, and service/audience. During a transition window, both `k1` and `k2` may be permitted; after revoking `k1`, all replicas must immediately reject tags computed with that secret per policy. `keyId` is included in the signed data to bind the version.

If a secret is compromised, an attacker can forge **new** form bodies, new signatures, and fresh timestamps/nonces. Replay protection does not solve key compromise; revoke, rotate, inspect logs/audits, and restrict key permissions.

### 10.3. Authentication is not authorization

A client with a valid HMAC for the body:

```text
to=wallet-99&amount=999999999&memo=
```

may still **lack permission** to transfer to `wallet-99`, have insufficient balance, or exceed limits. The backend must use the **principal from the verified key record** to decide permissions on recipient, tenant, and amount, while enforcing validation/transaction checks. A signature only shows a valid key signed those specific bytes, not that every business action inside those bytes is authorized.

## 11. Form-body canonicalization test matrix

| Test case | Body or action | Expected result with `form-body-v1` |
|---|---|---|
| Happy path | `to=wallet-17&amount=12500&memo=` | Parses validly, HMAC matches with right key |
| Absent memo | `to=wallet-17&amount=12500` | Parses validly; **HMAC differs** from body with `memo=` |
| Empty memo | `memo=` | Present-empty, field retained in parsed map |
| Bare memo | `memo` | Reject grammar |
| Empty name | `=abc` | Reject grammar |
| Trailing `&` | `to=wallet-17&amount=12500&` | Reject empty segment |
| Duplicate name | `amount=12500&amount=1` | Reject |
| Canonical space | `memo=hello+world` | Parses to `"hello world"`; accepted |
| Percent space | `memo=hello%20world` | Reject non-canonical encoding |
| Literal plus | `memo=A%2BB` | Parses to `"A+B"`; accepted |
| Raw plus meant as literal | `memo=A+B` | Parses to `"A B"`; **not** literal plus |
| Lowercase percent hex | `memo=%2b` | Reject |
| Unreserved escape | `memo=%41` | Reject; canonical is `memo=A` |
| Valid UTF-8 | `memo=caf%C3%A9` | Accepted, decodes to `café` |
| Invalid UTF-8 | `memo=%C3%28` | Reject, do not substitute replacement character |
| Double encoding | `memo=%252B` | Decodes once to `"%2B"`; handler must not decode a second time |
| Missing required field | Missing `to` or `amount` | Reject per business schema |
| Empty/leading-zero amount | `amount=` or `amount=0125` | Reject |
| Body altered after signing | Change `amount` or delete `memo=` while keeping tag | HMAC mismatch |
| Reordered fields | Re-serialize `amount` before `to` | Raw bytes differ; must re-sign |
| Wrong `Content-Type` | JSON, multipart, or missing charset per profile | Reject before verify |
| Disallowed `Content-Encoding` | Gzip body or compression header representation | Reject per contract |
| Changed multipart boundary | Sign multipart body then library re-serializes boundary | HMAC mismatch in corresponding multipart protocol |
| Bad HTTP parser framing | Ambiguous `Content-Length`/`Transfer-Encoding` | Reject at ingress per HTTP framing policy |
| Revoked key | Valid signature yet key DISABLED | Reject |
| Replay across two replicas | Two requests with same nonce/tag | At most one request passes replay gate |
| Valid HMAC yet unauthorized | Out-of-scope recipient/tenant | Authentication pass, authorization deny |
| Gateway transform | `+`/`%20` converted, body or header rewritten | Reject or mismatch per contract, never silently accept |

### Invariants to assert

- **Byte-level:** `SHA256(clientSentRawBody) == SHA256(verifierReceivedRawBody)` at the defined point.
- **Parser-level:** `memo=` must yield `containsKey("memo") == true` and `get("memo").equals("")`; absent memo must yield `containsKey("memo") == false`.
- **Execution-level:** the handler uses the exact `to`, `amount`, and `memo` parsed from the HMAC-verified body; no second parser alters interpretation.
- **Security-level:** a matching signature never bypasses nonces, key lifecycle, recipient permissions, or idempotent business logic.
- **Network-level:** test these invariants through a **real HTTP client, gateway, verifier, and backend**, not only in-process Java calls.

## 12. Common design mistakes

1. **Hashing `Map.toString()` instead of body bytes:** `Map` order, spacing, and formatting are not a wire contract.
2. **Parsing first then rebuilding form via `URLEncoder` without a spec:** pair order, duplicates, Unicode encoding, and `+` can change.
3. **Calling `String.trim()` on the body:** strips meaningful whitespace, especially at the start/end of values.
4. **Equating empty fields with absent fields:** `memo=` and omitting `memo` can have different business semantics.
5. **Signing raw body while letting middleware rewrite the body:** verifier and handler may process two different representations.
6. **Ignoring `Content-Type` or multipart boundary:** the same bytes can be interpreted by a different parser; HMAC no longer binds the intended meaning.
7. **Reading the body stream twice without buffering/replay:** the second read can be empty, causing mismatches or wrong processing.
8. **Decompressing the body before hashing when the client signed compressed bytes:** the two sides no longer sign the same bytes; align on the representation layer.
9. **Trying every key when key ID fails:** risk of cross-tenant key confusion; always look up by owner/environment/service.
10. **Checking only timestamp without storing nonces:** an attacker replays the exact form body and tag within the time window.
11. **Treating a form body as "valid" after HMAC while skipping authorization/transaction checks:** a signed transfer is not an authorized transfer.
12. **Embedding shared secrets in HTML form JavaScript:** secrets do not stay secret in the browser model; use an appropriate auth protocol.

## 13. Practice exercise: signing form bodies through an API gateway

The `partner-payments` system has a `POST /v1/transfers` endpoint accepting form-urlencoded behind a reverse proxy, with three verifier replicas and a secret manager. Partner `clientId=partner-17` is rotating from `keyId=k1` to `k2`.

**Requirements:**

1. Specify exact fields `to`, `amount`, `memo`; distinguish absent from present-empty, length limits, duplicates, and out-of-schema fields.
2. Choose policy `application/x-www-form-urlencoded; charset=UTF-8`; specify `+`, `%20`, `%2B`, uppercase hex, invalid UTF-8, Unicode, and single-pass decoding.
3. Write a Java client that serializes **body bytes once**, generates timestamp/nonce, and signs method/URI/Host/Content-Type/client/key ID and body SHA-256 with HMAC-SHA256.
4. Write a verifier preserving raw body bytes at the trusted point, parsing strict grammar, looking up the exact key, recomputing HMAC, and comparing tag bytes with `MessageDigest.isEqual`.
5. Ensure the backend receives the **authenticated principal + verified form fields**, without decoding a second time or trusting caller-set `X-Authenticated-Client` headers.
6. Create tests for `memo=` vs absent memo, `memo=hello+world` vs `memo=hello%20world`, duplicate `amount`, invalid UTF-8, and gateway-mutated bodies.
7. Test a valid signature with an expired timestamp, a nonce replayed to two replicas, a revoked `k1` key, and a principal exceeding recipient authorization.
8. Extend to `multipart/form-data` with one file part: design rules for boundary, CRLF, part headers, and raw body hash. Prove the client does not alter the boundary after signing and enforce upload limits.
9. Propose a signed `Idempotency-Key`, transactions, and a retry workflow when the server already processed the transfer yet the client lost the response.

**Completion criteria:** You can prove **exact client-signed bytes == verifier-hashed bytes == backend-used representation** per contract. Never lose empty fields, never accept ambiguous encodings, never silently turn multipart into form-urlencoded, and never skip **replay protection, key rotation, idempotency, or authorization**.

---

## Remember

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, a **form body** is data that can be serialized in multiple ways despite identical business values. To authenticate properly, lock down **raw form bytes and `Content-Type` before signing**, explicitly define rules for `+`/space, percent-encoding, Unicode, order, duplicates, and empty values; then place the digest of the **exact raw body** into the HMAC-SHA256-protected canonical request. For multipart, boundary, CRLF, part headers, and file bytes are also part of the representation that must be handled consistently. A valid HMAC must still be paired with **timestamp/nonce replay protection**, **key rotation**, proxy/gateway testing, and **independent authorization**.

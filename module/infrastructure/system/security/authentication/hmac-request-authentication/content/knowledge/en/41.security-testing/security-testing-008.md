# Unicode Testing in HTTP Request HMAC Authentication Security

## 1. The Problem to Test

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client signs an HTTP request using HMAC over a **canonical request** consisting of method, URI, headers, and/or body per contract; the server reconstructs the exact signed data to authenticate. Because HMAC operates on **bytes**, two strings that appear identical yet are encoded differently produce different signatures. With Unicode, differences can arise in UTF-8 encoding, NFC/NFD normalization forms, JSON escaping, URI percent-encoding, header handling, or gateway/proxy transformations.

**Unicode testing** in the **Security testing** chapter verifies two properties simultaneously:

1. **Integrity:** any alteration to the *exact bytes bound by the signing contract* must invalidate the old HMAC signature, even when the application reads the same business meaning.
2. **Compatibility:** if the contract specifies that two input representations normalize to the same canonical bytes, client and server must verify them consistently; invalid or ambiguous representations must be rejected in a controlled manner.

Unicode testing is not just checking how Vietnamese accents render on screen. An attacker can exploit **two components interpreting the same request in two different ways**: the gateway routes on a decoded path while the server signs the raw URI; a JSON parser normalizes strings while the signer hashes raw body bytes; or the application identifies a tenant by one Unicode string while the verifier selects a key by another. A mathematically sound HMAC can still fail to protect the right resource if **the identity/resource used by the application differs from the data bound by the verifier**.

After this lesson, learners can construct byte-level golden vectors; test UTF-8, NFC/NFD, JSON escapes, and URI percent-encoding; reject malformed Unicode; write tests with Java/JUnit 5; and extend testing across Spring Security, WebFlux, and proxies/gateways. Tests must separate signature errors from timestamp/nonce replay protection, key lifecycle, and authorization.

## 2. Unicode Phenomena to Understand Before Testing

### 2.1. Visually Identical Strings with Different Bytes

Unicode allows multiple canonically equivalent ways to represent the same character. Take **é** in `café`:

| Representation | Code point sequence | UTF-8 bytes of `é` or equivalent | Notes |
|---|---|---|---|
| NFC (*composed*) | `c a f U+00E9` | `63 61 66 C3 A9` | `é` is a single code point. |
| NFD (*decomposed*) | `c a f e U+0301` | `63 61 66 65 CC 81` | `e` plus combining acute accent; typically renders nearly identically to NFC. |
| JSON escape | `caf\u00e9` in **JSON bytes** | `63 61 66 5C 75 30 30 65 39` | After JSON parsing, the value is `U+00E9`, yet the transmitted body bytes differ. |

NFC and NFD are **canonically equivalent** in Unicode, yet **not byte-equal**. JSON with literal `é` and JSON with `\u00e9` yield the same code points after parsing, yet their HTTP body bytes differ. If the contract signs the **SHA-256 of raw body bytes**, all three bodies must produce different body hashes.

A common bug occurs when a client signs `JSON.stringify(object)` or `ObjectMapper.writeValueAsBytes(object)` while the HTTP layer sends a differently serialized body. Always sign **the exact byte sequence transmitted**; tests should store byte fixtures in Base64 or hex so editors do not silently re-normalize Unicode.

### 2.2. Unicode in URIs Is a Distinct Problem

Paths containing `café` usually appear on the wire as percent-encoded UTF-8:

```text
NFC: /v1/items/caf%C3%A9?name=caf%C3%A9
NFD: /v1/items/cafe%CC%81?name=cafe%CC%81
```

Even `%C3%A9` and `%c3%a9` are **two different raw request-target strings**, even though their percent-decoded octets match. If the contract signs the *verbatim* raw target, they must yield different HMACs. If an API chooses to canonicalize percent hex to uppercase or normalize Unicode before signing, that rule must be **explicitly written in the contract** and applied identically by client, gateway, and verifier. Never silently add normalization to the HMAC verifier just because a test failed.

Cases such as `%2F` vs `/`, `%252F` (*double encoding*), `%20` vs `+` in queries, and duplicate query parameters are even riskier: routing, parsing, and authorization layers can see different paths or parameters. Verify that **the same request-target** drives authentication, routing, and authorization, or reject ambiguous representations upfront.

### 2.3. Headers Follow Different Rules from Bodies

HTTP header names follow ASCII token syntax and are case-insensitive. `X-Client-Id` and `x-client-id` are the same name; names containing Unicode characters such as `X-İd` (Turkish `İ`, U+0130) are not valid HTTP header names. Moreover, locale-dependent `String.toLowerCase()` in Java can misbehave if accidentally applied to non-ASCII characters. **Validate header names as ASCII tokens before lowercasing with `Locale.ROOT` / ASCII rules.**

Header values must likewise not be treated as arbitrary UTF-8 Unicode strings: HTTP stacks and intermediaries impose octet, charset, and non-ASCII rejection rules. In the sample contract below, **signed header values are ASCII**; to carry Unicode usernames or labels, place them in the signed body or use an explicit contract-defined ASCII encoding (such as Base64 or standardized parameter syntax). Never use runtime `trim()` as a vague normalization step: HTTP OWS is **SP (`0x20`) and HTAB (`0x09`)**, excluding NBSP `U+00A0` and zero-width space `U+200B`.

## 3. Sample HMAC Contract for Reproducible Results

To ground testing, this lesson defines **`HMAC-UNICODE-1`**, an *illustrative* contract for a mock `POST /v1/items/...` API. It is not a universal standard across all HMAC systems.

| Component | `HMAC-UNICODE-1` rule |
|---|---|
| Secret | Base64-decoded bytes of test string `unicode-test-key-2026`; for fixtures only, never production. |
| Method | `POST` in uppercase ASCII. |
| URI | **Exact wire raw path and raw query**, no percent-decoding, no re-encoding, no query sorting, no Unicode normalization. |
| Signed headers | `content-type`, `x-client-id`, `x-nonce`, `x-timestamp`; each required with exactly one value. |
| Header normalization | Lowercase ASCII names sorted in the order above; ASCII values preserved verbatim, stripping only leading/trailing SP/HTAB. Reject CR/LF, invalid header name syntax, and duplicates. |
| Body | SHA-256 over **raw body bytes** (no JSON parsing, no NFC/NFD normalization), lowercase hex output. |
| Canonical request | Lines joined by LF (`\n`), UTF-8 **without BOM**, no trailing LF. |
| Signature | HMAC-SHA256 over canonical UTF-8 bytes, lowercase hex; sent in `X-Signature: v1=<hex>`. |
| Replay | `X-Timestamp` and `X-Nonce` are part of signed data. Freshness and nonce checks are an independent layer requiring a fake clock/store in integration tests. |

Canonical request in exact order:

```text
HMAC-UNICODE-1
POST
<raw-path-and-query>
content-type:application/json; charset=utf-8
x-client-id:tenant-a
x-nonce:nonce-unicode-001
x-timestamp:1735689600
body-sha256:<lowercase-sha256-of-raw-body-bytes>
```

Angle brackets `<...>` are descriptive placeholders, not literal canonical request bytes. The body is sent with `Content-Type: application/json; charset=utf-8`. The example assumes JSON body fields `label` and `amount`; JSON content is consumed by the server after HMAC verification. If the server derives secret or tenant from `x-client-id`, that value must be signature-bound per contract. HMAC does not replace post-authentication checks on tenant access to view/modify items.

## 4. Golden Vectors: 5 Unicode Cases with Exact HMAC Outputs

All vectors below share:

```text
algorithm        = HmacSHA256
secretBase64     = dW5pY29kZS10ZXN0LWtleS0yMDI2
method           = POST
content-type     = application/json; charset=utf-8
x-client-id      = tenant-a
x-nonce          = nonce-unicode-001
x-timestamp      = 1735689600
```

`1735689600` is **2025-01-01 00:00:00 UTC**, held constant for reproducibility. It is in the past relative to wall-clock time; when running through a verifier with anti-replay/freshness enabled, use a **fake clock** and dedicated nonce store rather than expecting a production server to accept an old fixture.

### 4.1. Baseline Vector: NFC in URI and Body

The signed payload is the UTF-8 bytes of `{"label":"café","amount":1}` with `é = U+00E9`. To avoid copy/paste normalization of `é`, the fixture stores raw bytes in Base64:

```json
{
  "id": "unicode-nfc-001",
  "contract": "HMAC-UNICODE-1",
  "algorithm": "HmacSHA256",
  "secretBase64": "dW5pY29kZS10ZXN0LWtleS0yMDI2",
  "method": "POST",
  "rawRequestTarget": "/v1/items/caf%C3%A9?name=caf%C3%A9",
  "signedHeaders": [
    { "name": "Content-Type", "value": "application/json; charset=utf-8" },
    { "name": "X-Client-Id", "value": "tenant-a" },
    { "name": "X-Nonce", "value": "nonce-unicode-001" },
    { "name": "X-Timestamp", "value": "1735689600" }
  ],
  "bodyBase64": "eyJsYWJlbCI6ImNhZsOpIiwiYW1vdW50IjoxfQ==",
  "expected": {
    "bodyByteLength": 28,
    "bodySha256Hex": "1d78e1fc9a2684496013a62efaa81e712c86faa9859074fc30312cdb54d3d84c",
    "canonicalByteLength": 246,
    "canonicalSha256Hex": "4170a77e5d43d359d158a7517e235b56615df146bda3a111ae2c62e3819ee1b4",
    "signatureHex": "aa63d95e8ace2d0104780e920943cd868a4eaadbe5815cc39ee1fe898817b7ff"
  }
}
```

Actual canonical text of the baseline vector (**no trailing newline**):

```text
HMAC-UNICODE-1
POST
/v1/items/caf%C3%A9?name=caf%C3%A9
content-type:application/json; charset=utf-8
x-client-id:tenant-a
x-nonce:nonce-unicode-001
x-timestamp:1735689600
body-sha256:1d78e1fc9a2684496013a62efaa81e712c86faa9859074fc30312cdb54d3d84c
```

Each implementation should verify step-by-step: `Base64Decode(bodyBase64)` → byte count → body SHA-256 → canonical bytes → canonical SHA-256 → HMAC-SHA256. On mismatch, you immediately pinpoint the broken stage rather than seeing only `401` or `signature mismatch`.

### 4.2. Unicode Mutation Vectors

All variants keep headers, method, and secret identical, changing only the component in the second column. **Each variant is a separate request with its own HMAC** for algorithm testing; in tampering tests, **keep the original signature** when sending the mutated request to verify the verifier rejects it.

| ID | Change vs NFC | `bodyBase64` | Body / canonical bytes |
|---|---|---|---|
| `NFC` | Baseline: body `café` (U+00E9), raw URI `%C3%A9`. | `eyJsYWJlbCI6ImNhZsOpIiwiYW1vdW50IjoxfQ==` | 28 / 246 |
| `NFD_BODY` | Body uses `cafe` + U+0301; raw URI remains NFC. | `eyJsYWJlbCI6ImNhZmXMgSIsImFtb3VudCI6MX0=` | 29 / 246 |
| `ESCAPED_BODY` | JSON body uses 6 ASCII bytes `\u00e9` instead of UTF-8 `é`. | `eyJsYWJlbCI6ImNhZlx1MDBlOSIsImFtb3VudCI6MX0=` | 32 / 246 |
| `NFD_URI` | Raw URI `/v1/items/cafe%CC%81?name=cafe%CC%81`; NFC body. | Same as `NFC` | 28 / 248 |
| `LOWER_PCT_URI` | Raw URI `/v1/items/caf%c3%a9?name=caf%c3%a9`; NFC body. | Same as `NFC` | 28 / 246 |

Full SHA-256 and HMAC outputs independently verified via .NET SHA-256/HMAC-SHA256 as **golden outputs** for tests in Java and other languages:

| ID | Body SHA-256 (hex) | Canonical SHA-256 (hex) |
|---|---|---|
| `NFC` | `1d78e1fc9a2684496013a62efaa81e712c86faa9859074fc30312cdb54d3d84c` | `4170a77e5d43d359d158a7517e235b56615df146bda3a111ae2c62e3819ee1b4` |
| `NFD_BODY` | `ed1e0f93b473e6b5a9889bb1d764ae59790b523177bf75fc3808ef53e34c257b` | `e97918a0a70b27bb5b4752318f1e2805a3f0793ec93203666ea38b2f5ebb398d` |
| `ESCAPED_BODY` | `22169a0379ad169587c71648bb10bf4a8d85571506cb100043ce615ebf4d2d07` | `124e34afdfd10eedc384bf6a17ae898b722b232bffa28a1ef8a22fb084ea71fc` |
| `NFD_URI` | `1d78e1fc9a2684496013a62efaa81e712c86faa9859074fc30312cdb54d3d84c` | `e8cb226067e880c3fd67d20f86ce42da1e8f42e76e4509da0d5186827e303631` |
| `LOWER_PCT_URI` | `1d78e1fc9a2684496013a62efaa81e712c86faa9859074fc30312cdb54d3d84c` | `d6cd987476dfbf791e7bfa062e20354c37524135559766d164a5af1a7234244e` |

| ID | Final HMAC-SHA256 (hex) |
|---|---|
| `NFC` | `aa63d95e8ace2d0104780e920943cd868a4eaadbe5815cc39ee1fe898817b7ff` |
| `NFD_BODY` | `a18e5869b759798ee42d853c52eb70383bd215d3c97e0b7afb53ca4125157c04` |
| `ESCAPED_BODY` | `775de26709475a1e011f7328bc0395e51398ce0dd52ea4390b65ae5be912bffd` |
| `NFD_URI` | `561324bb660c115e8977847002bb48d0eeca461c105d0f0a098dbfa40209574e` |
| `LOWER_PCT_URI` | `a06812b7d9332c4dac5510cbe814812153be0efc6c126fc866f36a638b6f39b4` |

Note: canonical length for `NFD_BODY` and `ESCAPED_BODY` stays **246 bytes** because the body-hash line is always 64 hex chars without embedding the body text directly. In `NFD_URI`, the raw URI is two ASCII bytes longer, making canonical length **248 bytes**. That three semantically equivalent bodies yield different signatures is **correct** under a raw-bytes signing contract, not an HMAC bug.

## 5. Java/JUnit 5: Testing Bytes, Normalization, and Signatures

The following tests run on **JDK 17+ and JUnit Jupiter**. They require no HTTP endpoint and verify the cryptographic contract against golden vectors. For reproducibility, body bytes are decoded from Base64 to avoid depending on whether the Java source file uses NFC or NFD. Canonical construction preserves the exact order and LF of `HMAC-UNICODE-1`.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.text.Normalizer;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.*;

class HmacUnicodeSecurityTest {
    static final String NFC_URI = "/v1/items/caf%C3%A9?name=caf%C3%A9";
    static final String NFD_URI = "/v1/items/cafe%CC%81?name=cafe%CC%81";
    static final String LOWER_PCT_URI = "/v1/items/caf%c3%a9?name=caf%c3%a9";
    static final byte[] KEY = Base64.getDecoder().decode(
            "dW5pY29kZS10ZXN0LWtleS0yMDI2");

    record Vector(String id, String uri, String bodyBase64, int bodyLength,
                  int canonicalLength, String expectedBodyHash,
                  String expectedCanonicalHash, String expectedSignature) { }

    static Stream<Vector> vectors() {
        return Stream.of(
            new Vector("NFC", NFC_URI,
                "eyJsYWJlbCI6ImNhZsOpIiwiYW1vdW50IjoxfQ==", 28, 246,
                "1d78e1fc9a2684496013a62efaa81e712c86faa9859074fc30312cdb54d3d84c",
                "4170a77e5d43d359d158a7517e235b56615df146bda3a111ae2c62e3819ee1b4",
                "aa63d95e8ace2d0104780e920943cd868a4eaadbe5815cc39ee1fe898817b7ff"),
            new Vector("NFD_BODY", NFC_URI,
                "eyJsYWJlbCI6ImNhZmXMgSIsImFtb3VudCI6MX0=", 29, 246,
                "ed1e0f93b473e6b5a9889bb1d764ae59790b523177bf75fc3808ef53e34c257b",
                "e97918a0a70b27bb5b4752318f1e2805a3f0793ec93203666ea38b2f5ebb398d",
                "a18e5869b759798ee42d853c52eb70383bd215d3c97e0b7afb53ca4125157c04"),
            new Vector("ESCAPED_BODY", NFC_URI,
                "eyJsYWJlbCI6ImNhZlx1MDBlOSIsImFtb3VudCI6MX0=", 32, 246,
                "22169a0379ad169587c71648bb10bf4a8d85571506cb100043ce615ebf4d2d07",
                "124e34afdfd10eedc384bf6a17ae898b722b232bffa28a1ef8a22fb084ea71fc",
                "775de26709475a1e011f7328bc0395e51398ce0dd52ea4390b65ae5be912bffd"),
            new Vector("NFD_URI", NFD_URI,
                "eyJsYWJlbCI6ImNhZsOpIiwiYW1vdW50IjoxfQ==", 28, 248,
                "1d78e1fc9a2684496013a62efaa81e712c86faa9859074fc30312cdb54d3d84c",
                "e8cb226067e880c3fd67d20f86ce42da1e8f42e76e4509da0d5186827e303631",
                "561324bb660c115e8977847002bb48d0eeca461c105d0f0a098dbfa40209574e"),
            new Vector("LOWER_PCT_URI", LOWER_PCT_URI,
                "eyJsYWJlbCI6ImNhZsOpIiwiYW1vdW50IjoxfQ==", 28, 246,
                "1d78e1fc9a2684496013a62efaa81e712c86faa9859074fc30312cdb54d3d84c",
                "d6cd987476dfbf791e7bfa062e20354c37524135559766d164a5af1a7234244e",
                "a06812b7d9332c4dac5510cbe814812153be0efc6c126fc866f36a638b6f39b4")
        );
    }

    static String hex(byte[] bytes) {
        return HexFormat.of().formatHex(bytes);
    }

    static String sha256(byte[] bytes) throws Exception {
        return hex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    static byte[] canonical(byte[] rawBody, String rawTarget) throws Exception {
        // Sample contract. Production must verify actual headers,
        // never trust values hardcoded in tests.
        String data = String.join("\n",
            "HMAC-UNICODE-1",
            "POST",
            rawTarget,
            "content-type:application/json; charset=utf-8",
            "x-client-id:tenant-a",
            "x-nonce:nonce-unicode-001",
            "x-timestamp:1735689600",
            "body-sha256:" + sha256(rawBody));
        return data.getBytes(StandardCharsets.UTF_8);
    }

    static String hmac(byte[] canonicalBytes) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(KEY, "HmacSHA256"));
        return hex(mac.doFinal(canonicalBytes));
    }

    @ParameterizedTest(name = "Golden vector {0}")
    @MethodSource("vectors")
    void matchesAllUnicodeVectors(Vector vector) throws Exception {
        byte[] rawBody = Base64.getDecoder().decode(vector.bodyBase64());
        byte[] canonicalBytes = canonical(rawBody, vector.uri());

        assertEquals(vector.bodyLength(), rawBody.length);
        assertEquals(vector.expectedBodyHash(), sha256(rawBody));
        assertEquals(vector.canonicalLength(), canonicalBytes.length);
        assertEquals(vector.expectedCanonicalHash(), sha256(canonicalBytes));
        assertEquals(vector.expectedSignature(), hmac(canonicalBytes));
    }

    @Test
    void canonicallyEquivalentUnicodeIsNotEqualByBytes() {
        String nfc = "caf\u00e9";
        String nfd = "cafe\u0301";
        assertEquals(nfc, Normalizer.normalize(nfd, Normalizer.Form.NFC));
        assertFalse(Arrays.equals(nfc.getBytes(StandardCharsets.UTF_8),
                nfd.getBytes(StandardCharsets.UTF_8)));
    }

    @Test
    void rejectMalformedUtf8InsteadOfSilentlyReplacing() {
        byte[] overlongSlash = {(byte) 0xC0, (byte) 0xAF};
        var decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);
        assertThrows(CharacterCodingException.class,
                () -> decoder.decode(ByteBuffer.wrap(overlongSlash)));
    }

    @Test
    void rejectLoneSurrogateWhenEncodingStrings() {
        var encoder = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);
        assertThrows(CharacterCodingException.class,
                () -> encoder.encode(CharBuffer.wrap(new char[] {'\uD800'})));
    }

    @Test
    void signatureFromOriginalNfcMustNotValidateChangedBytes()
            throws Exception {
        byte[] bodyNfc = Base64.getDecoder().decode(
                "eyJsYWJlbCI6ImNhZsOpIiwiYW1vdW50IjoxfQ==");
        byte[] bodyNfd = Base64.getDecoder().decode(
                "eyJsYWJlbCI6ImNhZmXMgSIsImFtb3VudCI6MX0=");
        byte[] originalMac = HexFormat.of().parseHex(
                hmac(canonical(bodyNfc, NFC_URI)));
        byte[] changedBodyMac = HexFormat.of().parseHex(
                hmac(canonical(bodyNfd, NFC_URI)));
        byte[] changedUriMac = HexFormat.of().parseHex(
                hmac(canonical(bodyNfc, NFD_URI)));
        assertFalse(MessageDigest.isEqual(originalMac, changedBodyMac));
        assertFalse(MessageDigest.isEqual(originalMac, changedUriMac));
    }
}
```

In this test, new HMACs are computed for mutated vectors to **prove the expected outputs differ**. In **negative HTTP tests**, the server receives the mutated body/URI while keeping the **`NFC` signature**, and must reject it. Never use default-charset `String.getBytes()` or implicit `Normalizer.normalize(...)` in the signing pipeline; if the contract specifies normalization, version that rule and test it independently.

For client-supplied signatures, the verifier should check version/format, decode hex/Base64 consistently, check length, and compare MAC bytes using a suitable function like `MessageDigest.isEqual(...)` (with bounded inputs). In golden-vector tests, `assertEquals` only compares **public test expectations** for diagnostics—never use it for production signature comparison.

## 6. Security Test Matrix Beyond Golden Vectors

| Group | Input / transformation | Expected outcome and what to verify |
|---|---|---|
| Normalization | Sign NFC body then send NFD body keeping original signature | HMAC mismatch per raw-bytes contract; no item created/modified. |
| JSON escaping | Sign body with UTF-8 `é`, send JSON using `\u00e9` | HMAC mismatch even though JSON parses to the same code points. |
| URI Unicode | Sign NFC path `%C3%A9`, send NFD `%65%CC%81` or `e%CC%81` on raw target | HMAC mismatch; confirm routing does not act on another resource prior to auth. |
| Percent case | Sign `%C3%A9`, send `%c3%a9` | HMAC mismatch if contract signs raw URI verbatim. |
| Query/route ambiguity | `%2F` vs `/`, `%252F`, `+` vs `%20`, repeated query keys | Verify canonical bytes and resource/permissions match the same request; reject ambiguous interpretations. |
| Invalid UTF-8 | Overlong `C0 AF`, lone continuation byte `80`, truncated `E2 82`, `C3 28` | If API requires valid UTF-8, return input error; never substitute `U+FFFD` to sign different bytes from received ones. |
| Unicode BOM | Body prefixed with `EF BB BF` before JSON | Different body hash; or reject per published JSON/UTF-8 policy. Never strip BOM before verifying raw-body signature. |
| Unicode controls | Strings with zero-width `U+200B`, Bidi override `U+202E`, NBSP `U+00A0` | Signed bytes preserved; identity/resource validation and logs enforce anti-confusion policy. |
| Confusable identifiers | `payments` with Latin `a` vs `pаyments` with Cyrillic `а` (`U+0430`) | Distinct bytes yield distinct HMACs; tenant/resource IDs must bind to identity with strict identifier rules. |
| Header name | `X-Client-Id` ↔ `x-client-id` | Preserves canonical bytes and signature; must detect differently cased duplicates. |
| Header Unicode | Name `X-İd`, values with literal Unicode outside ASCII contract | Reject inputs disallowed by contract; never locale-case-fold or silently re-encode. |
| Whitespace | Leading/trailing OWS SP/HTAB; test NBSP/ZWSP instead | SP/HTAB trimmed per contract; NBSP/ZWSP **never** treated as OWS. |
| Proxy/gateway | Reverse proxy percent-decodes, normalizes path, or transforms body | Compare bytes/URI signed by client against what verifier sees; reject transformed signed data or handle per canonical contract. |
| Payload parser | Duplicate JSON keys, invalid surrogate escapes, altered key order/whitespace | Block policy-violating inputs; never let business parser interpret differently from verified bytes. |

**Do not conflate "HMAC mismatch" with "invalid Unicode."** For syntactically invalid UTF-8, the HTTP parser or verifier may return `400 Bad Request` before computing HMAC; for valid Unicode mutated after signing, a system may return `401 Unauthorized` or an equivalent code. In both cases, ensure **the controller never executes business logic**. HTTP status codes are API policy; test evidence should include the internal rejection reason at the verifier/test spy with sensitive data redacted.

## 7. Testing Flows Through Gateway, Authentication, and Authorization

Because Unicode can be handled at multiple layers, HMAC unit tests alone are insufficient:

```mermaid
flowchart LR
    A[Client: raw body bytes + raw URI] --> B[HMAC signer]
    B --> C[HTTP client]
    C --> D[Gateway / proxy]
    D --> E[HMAC verifier]
    E --> F[Authentication]
    F --> G[Authorization]
    G --> H[Controller / resource]
```

**Standard test sequence:** construct a valid UTF-8 request, sign the exact transmitted bytes, grant the test client sufficient permissions, and observe the request **authenticating successfully**. For each negative case, use a fresh nonce and valid timestamp, **sign the original data, mutate exactly one in-transit component, and keep the signature unchanged**. If you send the original request first and reuse its nonce in the mutated request, replay protection may block it and mask the signature error; therefore each case needs its own fixture or controlled nonce-store reset. Never use a real wall clock for fixed-2025 golden vectors.

When testing **Spring Security servlet**, you can use `MockMvc` for filters and `WebTestClient` for **Spring WebFlux**. However, `MockMvc` does not fully simulate wire-level HTTP or reverse-proxy transformations. To test raw URIs, `%2F`, duplicate headers, percent-encoding, and body bytes through a gateway, add real HTTP tests in a deployment-like environment. Know what data actually reached the verifier (raw vs normalized request-target, post-gateway headers, raw body hash) rather than inferring from framework-provided URLs.

In Spring, enforce strict **processing order**: if the body is read/deserialized or the URI normalized *before* verification while routing/authorization uses different data, canonicalization bugs arise. HMAC must bind the exact method, URI, headers, and body the application uses to act on the request; if gateway rewriting is mandatory, the contract must explicitly specify the boundary and verified canonical form. Checks for **tenant, resource owner, and role/scope** must still run independently at the authorization layer.

Failures to distinguish:

| Outcome | Test symptom | Layer under test |
|---|---|---|
| Signed data altered, still valid chars | Canonical/body hash changes, old HMAC mismatches | **Integrity/authentication** |
| Body is invalid UTF-8 or URI invalid per contract | Parser or validator rejects | **Input validation/canonicalization** |
| Timestamp expired despite valid signature | HMAC may be valid yet outside allowed skew | **Freshness** |
| Nonce already used | Signature may be valid yet request is replayed | **Replay protection** |
| Old key version revoked | HMAC matches old secret yet key is no longer trusted | **Key lifecycle** |
| Valid HMAC yet client lacks operation permission | Authentication passes, authorization returns `403` per API | **Authorization** |

During key rotation, run Unicode golden vectors with both the current key and the grace-period key (if policy permits), and ensure **key ID/client ID** are strictly validated and bound. A request validly signed by client A's secret must never authenticate as tenant B merely because two display names look identical after Unicode normalization or confusable mapping.

## 8. Principles for Preventing Unicode Discrepancies

1. **Define a byte-level contract.** Lock down raw target vs canonicalized URI, UTF-8, Unicode normalization (if any), percent-encoding, charset, body hash, header order, LF, and OWS. Version the contract whenever any rule affecting signatures changes.
2. **Never alter content after/before signing inconsistently.** If signing raw body bytes, store and sign the exact bytes transmitted by the HTTP client; never parse/re-serialize or NFC-normalize after signing. If business data must be normalized, normalize and validate **before** building the final payload, then sign those payload bytes.
3. **Parse strictly.** For UTF-8 APIs, configure decoders with `REPORT` instead of silently substituting `U+FFFD`; block malformed UTF-8, invalid URI percent escapes, and invalid headers per published policy.
4. **Standardize identifiers.** If tenant/resource IDs allow Unicode, enforce an explicit identifier policy (normalization, allowlist, and confusable checks where needed), binding the real ID to both signature and authorization. Never compare identifiers visually.
5. **Forbid cross-layer ambiguity.** Gateway, security filter, router, and controller must agree on the signed resource/parameters. Specifically test double decoding, path segment encoding, duplicate queries, duplicate signed headers, and route normalization.
6. **Prevent secret leaks when debugging.** Tests may print hex of synthetic payloads. For real requests, log only error category, contract version, correlation ID, byte length, and approved safe fingerprints; never log shared secrets, full signatures, or bodies containing sensitive data.
7. **Maintain a shared corpus.** Store golden vectors for NFC/NFD, JSON escapes, URI percent-casing, malformed UTF-8, and proxy compatibility as shared test resources across all SDKs. Re-run that corpus on every runtime, JSON serializer, gateway, or Spring stack upgrade.

## 9. Practical Exercises and Passing Criteria

**Exercise A — Golden vectors:** using the same test secret, reproduce all five vectors in Section 4 in Java. Verify `bodyByteLength`, body SHA-256, `canonicalByteLength`, canonical SHA-256, and HMAC individually. Explain why `NFC`, `NFD_BODY`, and `ESCAPED_BODY` carry near-identical user content yet yield different signatures, and why NFC URI and NFD URI differ in canonical byte length.

**Exercise B — Tampering:** create a valid `NFC` HTTP request and then construct new requests with **NFD body yet the old NFC signature**, binding fresh timestamps/nonces into each case's signature prior to mutation. Confirm the verifier rejects due to mismatch without adding items. Repeat with `%c3%a9` URI, JSON escape, and UTF-8 BOM prefix, changing one signed component at a time.

**Exercise C — Security boundaries:** send requests through the API gateway testing raw URI `%2F`, `%252F`, `%C3%A9`/`%c3%a9`, duplicate queries, and differently cased headers. Compare the request-target signed by the client against the resource checked by authorization. Add a case where a client has a valid HMAC yet lacks permissions, ensuring an authorization error rather than a signature error.

A Unicode security testing suite provides strong evidence when **all golden vectors match byte-for-byte**, mutations of signed data **cannot reuse old signatures**, malformed/ambiguous data is rejected cleanly, proxies create no conflicting resource interpretations, and zero business processing occurs when authentication fails. This lays the foundation for reliable, secure HMAC authentication across languages, HTTP stacks, and gateways.

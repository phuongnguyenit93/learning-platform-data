# Unicode Paths in Canonical HTTP Requests Using HMAC

A **Unicode path** is a URL path whose segments contain non-ASCII characters, such as `/v1/profiles/café`, `/v1/khach-hang/Đà-Nẵng`, or document names in Japanese. In **HMAC request authentication**, the challenge goes beyond displaying characters properly: **client and verifier must sign the exact same byte sequence for the path** that the router/backend actually processes.

This lesson belongs to the **URLs and paths** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The module builds HTTP request authentication using a shared secret and a canonical request containing method, URI, headers, and/or body per signing contract. The direct focus here is **Unicode paths**: encoding Unicode to UTF-8 bytes, percent-encoding for HTTP transport, deciding whether to apply NFC normalization, protecting raw paths from proxy/gateway mutation, and tying URI verification to timestamps/nonces, key rotation, and authorization.

**Core message:** Two paths can **look identical**, or even be interpreted by an application as the same name, while having **different bytes**. HMAC has no notion of "Unicode equivalence"; it authenticates only the bytes of the canonical request. Design **one unique valid representation** or reject ambiguous ones, rather than letting signer, verifier, and router guess.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Unicode characters, code points, UTF-8 bytes, URL percent-encoding, raw paths, and decoded paths.
2. Explain the difference between Unicode NFC and NFD, encodings `%C3%A9` vs. `e%CC%81`, as well as `%2F`, `%252F`, and `+`.
3. Design a canonical path contract with explicit Unicode/percent-encoding policies enforced consistently across signer, verifier, and router.
4. Build a Java 17 client signing requests with HMAC-SHA256 over method, raw target, signed headers, and body digest, validating Unicode paths with a strict parser.
5. Test bugs involving reverse proxies, HTTP/1.1 ↔ HTTP/2, gateway rewrites, double decoding, path traversal, Unicode confusables, and replays.
6. Explain why a valid HMAC **does not** replace checking key scope, tenant, resource, and authorization.

## 2. What Is a Path in an HTTP Request?

Consider an API returning profile information for a display name "café":

~~~text
Browser-facing URL (human-readable form):
https://api.example.test/v1/profiles/café?include=orders

UTF-8 percent-encoded request target:
/v1/profiles/caf%C3%A9?include=orders
~~~

HTTP/1.1 example:

~~~http
GET /v1/profiles/caf%C3%A9?include=orders HTTP/1.1
Host: api.example.test
X-Client-Id: partner-42
X-Timestamp: {epoch-seconds}
X-Nonce: {random-nonce}
X-Signature: {hmac-tag}
~~~

In HTTP/2 or HTTP/3, method and request target appear in their corresponding pseudo-headers, for instance:

~~~text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/profiles/caf%C3%A9?include=orders
~~~

Concepts to distinguish:

| Concept | Example | Role in signing |
| --- | --- | --- |
| **Unicode text** | `café` | Application data to display or identify. |
| **UTF-8 bytes** | `63 61 66 C3 A9` | Bytes of `café` under one Unicode representation. |
| **Percent-encoded path segment** | `caf%C3%A9` | ASCII URI representation for bytes outside the unreserved set. |
| **Raw path** | `/v1/profiles/caf%C3%A9` | Input placed directly into the canonical request if the contract uses raw form. |
| **Decoded path** | `/v1/profiles/café` | String after UTF-8 percent-decoding; may have lost the original URI encoding details. |
| **Raw query** | `include=orders` | Portion after `?`, outside the path yet normally still signed. |
| **Authority** | `api.example.test` | Service host/port; protected or audience-bound under a separate policy. |

A full URL can include scheme, authority, path, query, and fragment. The **fragment** (after `#`) is not sent in standard HTTP request targets, so browser URL fragments cannot be treated as HMAC-protected data under a request-target signing contract.

The signed path **is not** an OS filesystem directory name, nor is it guaranteed to match the `getPath()` value returned by a framework after multiple decode/normalize passes. Behind a reverse proxy, explicitly define **at which hop the path is captured** and whether the backend executes on that exact path.

## 3. Unicode, UTF-8, and Percent-Encoding

### 3.1. Turning Characters into Bytes

A visible character can consist of one or more Unicode code points. For precomposed `é`, UTF-8 uses two bytes `C3 A9`. Inside an ASCII URI, those two bytes are percent-encoded as `%C3%A9`:

~~~text
NFC Unicode string: "café"
Code points: U+0063 U+0061 U+0066 U+00E9
UTF-8:       63 61 66 C3 A9
URI segment: caf%C3%A9
~~~

Another string can render nearly identically:

~~~text
Decomposed Unicode string: "cafe" + combining acute accent
Code points: U+0063 U+0061 U+0066 U+0065 U+0301
UTF-8:       63 61 66 65 CC 81
URI segment: cafe%CC%81
~~~

Those two byte sequences **differ**. Looking alike as "café" does not mean two URIs share a representation. A verifier hashing the raw URI produces different HMACs for these two strings even if everything else matches.

### 3.2. NFC and NFD Are Not the Same Byte Sequence

**Unicode normalization** includes forms such as NFC (Normalization Form C) and NFD (Normalization Form D):

- **NFC** prefers precomposed characters where available, e.g., `U+00E9` for `é`.
- **NFD** represents decomposed sequences, e.g., `U+0065 U+0301`.
- Normalization unifies **canonically equivalent Unicode strings**, yet does not resolve **visually similar** characters or business aliases.

An API may choose:

1. **Sign the raw URI verbatim** and treat every byte difference as distinct. Client and verifier must still agree on the capture point, and routing must match the signed URI.
2. **Mandate one canonical representation**, e.g., normalize each path segment's text to NFC **before percent-encoding**, so signers emit the canonical URI and the verifier **rejects** any raw URI deviating from that form.

This lesson uses **approach 2** for a specific identifier segment to practice strict contracts. Do not infer that every HTTP signing protocol must NFC-normalize; many protocols require preserving raw request targets per their own rules.

### 3.3. Percent-Encoding Casing Affects Representation Bytes

Hex digits in percent escapes do not differ in decoded byte value based on case:

~~~text
%C3%A9 and %c3%a9   -> same two bytes C3 A9 after percent-decoding
~~~

However, **the raw URI text differs**. Under a contract signing the raw request target, `%C3%A9` and `%c3%a9` yield **different canonical bytes**. The sample contract here mandates **uppercase hex A–F in percent escapes**, rejecting lowercase escapes rather than silently rewriting representations during verification.

Similarly, percent-encoding an unreserved byte that could be written literally keeps the same meaning after decoding:

~~~text
A     and %41       -> same letter A if decoded once
~     and %7E       -> same byte 7E if decoded
~~~

To eliminate multiple representations, the sample contract **requires unreserved characters to be literal ASCII**, while non-unreserved bytes are percent-encoded using uppercase hex.

## 4. Path Cases More Dangerous Than "Accented Characters"

| URI pair or form | Why stay alert? | Policy to consider |
| --- | --- | --- |
| `caf%C3%A9` / `cafe%CC%81` | NFC/NFD differ in bytes; a router might normalize one-sidedly | Pick fixed NFC and reject noncanonical raw segments. |
| `%C3%A9` / `%c3%a9` | Different escape text decoding to identical bytes | Mandate uppercase A–F; reject noncanonical escapes. |
| `A` / `%41` | Unreserved encoded vs. literal | Forbid percent-encoding unreserved chars in sample contract. |
| `/a/b` / `/a%2Fb` | Encoded slash may be decoded by a hop into a segment delimiter | Reject encoded slashes in segment IDs, or define strict routing protocol. |
| `%5C` | Backslash may be treated as a delimiter by some stacks | Reject in identifier segments unless needed. |
| `%252F` | Double encoding of `%2F`; two decodes yield `/` | Forbid literal percent in segment IDs per sample policy; never double-decode. |
| `/a/./b`, `/a/../b` | Dot segments may be collapsed differently by proxies/URI libraries | Reject dot segments and inconsistently normalized paths. |
| `//` or trailing slash | Some routers collapse slashes or auto-redirect | Choose one route representation; reject or resolve before signing per contract. |
| `+` / `%20` in path | Plus does **not** mean space in paths as in form queries | Percent-encode spaces and pluses per segment rules; avoid form encoders for paths. |
| Invalid UTF-8 bytes | Decoders may substitute `U+FFFD`, collapsing distinct inputs into same text | Use strict decoder; reject invalid/malformed bytes. |
| Unicode bidi controls / confusables | Display characters deceive readers of logs or access controls | Dedicated identifier policy; NFC does not stop homographs; authorize on canonical resource ID. |

**Specifically:** `%2F` is an encoded "/" byte. If the signer intends it as data *inside one segment* while the backend decodes before routing, `/v1/files/a%2Fb` can turn into `/v1/files/a/b`. HMAC can still match the signed raw URI, yet **the server may act on a different resource** if post-decode routing diverges from the contract. Signing and routing must therefore be coordinated, not just hashed.

**Path traversal:** `..` sequences and percent-encoded/double-encoded variants may be interpreted by a layer as moving up a directory. Never concatenate an unvalidated URL path directly onto a filesystem path. HMAC protects the integrity of signed inputs; it **cannot render a dangerous input safe** when a client holding a key sends a validly signed traversal.

## 5. Canonical Unicode Path Contract for an Illustrative API

Our sample API reads/creates profile data using a **Unicode identifier segment** (for learning; in high-security systems, immutable ASCII IDs are generally easier to manage than display names).

The **HMAC-UNICODE-PATH-V1** contract defines:

| Rule | Lesson value |
| --- | --- |
| HTTP method | Exact uppercase `POST`. |
| Path prefix | `/v1/profiles/`, no trailing slash after ID. |
| Unicode identifier | Normalize **NFC** at signer, then strict UTF-8 encode. |
| Percent encoding | Keep unreserved ASCII `A–Z a–z 0–9 - . _ ~` literal; encode remaining bytes as `%HH` **uppercase** hex. |
| Invalid identifiers | Empty segments, `.`, `..`, slashes, backslashes, literal percent signs, `?`, `#`, control/format code points per sample policy. |
| Raw query | Strictly `?include=orders`; never reorder/decode/re-encode. |
| Signed headers | Client ID, key ID, timestamp, nonce, Content-Type. |
| Body | SHA-256 over **transmitted UTF-8 `byte[]`**; 64 lowercase hex chars. |
| Audience | `profiles-api` from verifier config, never from arbitrary forwarded headers. |
| HMAC | `HmacSHA256` with shared secret, full 32-byte tag, padded standard Base64. |
| Canonical format | Lines joined by **LF byte `0A`**, no trailing LF, UTF-8 encoded. |

For instance, a client receiving `cafe` + combining acute accent normalizes to NFC `café` and builds the canonical request target:

~~~text
/v1/profiles/caf%C3%A9?include=orders
~~~

Canonical request:

~~~text
HMAC-UNICODE-PATH-V1
POST
/v1/profiles/caf%C3%A9?include=orders
audience:profiles-api
x-client-id:partner-42
x-key-id:key-2026-11
x-timestamp:<unix-epoch-seconds>
x-nonce:<32-lowercase-hex-characters>
content-type:application/json
x-content-sha256:<64-lowercase-hex-characters>
~~~

Values inside `<...>` are placeholders. When signing a real request, lines hold the **concrete validated values**. Operations:

~~~text
identifierNFC = NormalizeNFC(identifierUnicode)
encodedId     = PercentEncodeUpperHex(UTF8Strict(identifierNFC))
rawTarget     = "/v1/profiles/" + encodedId + "?include=orders"
bodyHash      = lowerHex(SHA256(actualBodyBytes))
canonical     = JoinWithLF(contractVersion, method, rawTarget, signedFields...)
signature     = Base64(HMAC_SHA256(sharedSecret, UTF8(canonical)))
~~~

**The server never "auto-fixes" the raw target before verification.** The verifier must **strictly parse** the raw target, confirm it is already in canonical form, and then use **that exact accepted raw target** to construct the canonical HMAC. The router must process the same validated segment/resource value. If the raw target violates the rules, **reject** rather than computing HMAC on a normalized URI and routing on the original URI.

### 5.1. What If a Contract Wants Raw URI Signing Without NFC Normalization?

That is also a viable design, provided signer and verifier agree that `caf%C3%A9` and `cafe%CC%81` are **two different byte sequences** and the application never routes both representations to conflicting resources in a way that skews authorization. Picking NFC here is a **documented design choice**, not an operation any HMAC verifier may perform unilaterally.

### 5.2. Distinguishing Path and Query

`?` starts the query and does not belong to the path. Example:

~~~text
/v1/profiles/caf%C3%A9?include=orders

raw path  = /v1/profiles/caf%C3%A9
raw query = include=orders
~~~

If the backend uses the query to determine returned data or operations, the query must also be signed. Never sign only the path and let a proxy swap `include=orders` for a higher-privilege parameter. Queries have distinct escaping/duplicate rules; never blindly apply path-segment rules to `application/x-www-form-urlencoded`, especially regarding `+`, `%20`, and repeated parameters.

## 6. Java 17: Unicode Path Encoder and Strict Verifier

The example below lets a client take a Unicode name, NFC-normalize it, produce an **ASCII percent-encoded path segment**, include the raw target in canonical HMAC, and simulate a verifier on the received request. The code uses:

- `Normalizer.Form.NFC` to unify canonically equivalent Unicode forms.
- `CharsetEncoder`/`CharsetDecoder` with `CodingErrorAction.REPORT` to reject malformed Unicode/UTF-8 instead of silently substituting bytes.
- `URI.getRawPath()` and `URI.getRawQuery()` to obtain encoded representations; **never** `getPath()` for raw-URI contracts.
- `MessageDigest` for body SHA-256, `Mac` for HMAC-SHA256, and `MessageDigest.isEqual` for tag comparison.
- `SecureRandom` for 16-byte nonces; `Clock` for fixed-time testing.

The code **makes no network calls** and uses a test secret generated inside the program. A production verifier needs a real HTTP/gateway parser, key store, shared atomic nonce store with TTL, and separate authorization.

~~~java
import java.io.ByteArrayOutputStream;
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.text.Normalizer;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class UnicodePathHmacExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String PREFIX = "/v1/profiles/";
    private static final String QUERY = "include=orders";
    private static final String CLIENT_ID = "partner-42";
    private static final String KEY_ID = "key-2026-11";
    private static final String CONTENT_TYPE = "application/json";
    private static final String HEX = "0123456789ABCDEF";

    record SignedRequest(
        String method, String rawTarget, String clientId, String keyId,
        String timestamp, String nonce, String bodyHash,
        String signature, byte[] body
    ) {}

    // Single-JVM demo: no TTL and not shared across replicas.
    static final class DemoNonceStore {
        private final Set<String> seen = ConcurrentHashMap.newKeySet();

        boolean claim(String clientId, String nonce) {
            return seen.add(clientId + ":" + nonce);
        }
    }

    static boolean unreserved(int b) {
        return (b >= 'A' && b <= 'Z') ||
               (b >= 'a' && b <= 'z') ||
               (b >= '0' && b <= '9') ||
               b == '-' || b == '.' || b == '_' || b == '~';
    }

    static void validateIdentifier(String text) {
        if (text.isEmpty() || text.equals(".") || text.equals("..")) {
            throw new IllegalArgumentException("Empty ID or dot segment");
        }
        // Policy specific to the illustrative endpoint's IDs.
        for (int cp : text.codePoints().toArray()) {
            if (cp == '/' || cp == '\\' || cp == '%' ||
                cp == '?' || cp == '#' ||
                Character.isISOControl(cp) ||
                Character.getType(cp) == Character.FORMAT) {
                throw new IllegalArgumentException(
                    "Disallowed character in profile ID"
                );
            }
        }
    }

    static String encodeSegmentNfc(String input)
            throws CharacterCodingException {
        String normalized = Normalizer.normalize(
            input, Normalizer.Form.NFC
        );
        validateIdentifier(normalized);

        ByteBuffer utf8 = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(CharBuffer.wrap(normalized));
        StringBuilder out = new StringBuilder();
        while (utf8.hasRemaining()) {
            int b = utf8.get() & 0xff;
            if (unreserved(b)) {
                out.append((char) b);
            } else {
                out.append('%')
                   .append(HEX.charAt(b >>> 4))
                   .append(HEX.charAt(b & 15));
            }
        }
        return out.toString();
    }

    static boolean upperHex(char ch) {
        return (ch >= '0' && ch <= '9') ||
               (ch >= 'A' && ch <= 'F');
    }

    static String decodeCanonicalSegment(String raw)
            throws CharacterCodingException {
        if (raw == null || raw.isEmpty() || raw.length() > 256) {
            throw new IllegalArgumentException("Empty or oversized segment");
        }
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        for (int i = 0; i < raw.length(); i++) {
            char ch = raw.charAt(i);
            if (ch == '%') {
                if (i + 2 >= raw.length() ||
                    !upperHex(raw.charAt(i + 1)) ||
                    !upperHex(raw.charAt(i + 2))) {
                    throw new IllegalArgumentException(
                        "Noncanonical percent escape"
                    );
                }
                int hi = Character.digit(raw.charAt(i + 1), 16);
                int lo = Character.digit(raw.charAt(i + 2), 16);
                bytes.write((hi << 4) | lo);
                i += 2;
            } else if (ch <= 127 && unreserved(ch)) {
                bytes.write((byte) ch);
            } else {
                throw new IllegalArgumentException(
                    "Raw segment contains out-of-contract byte/character"
                );
            }
        }

        String decoded = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes.toByteArray()))
            .toString();

        validateIdentifier(decoded);
        if (!Normalizer.isNormalized(decoded, Normalizer.Form.NFC) ||
            !raw.equals(encodeSegmentNfc(decoded))) {
            throw new IllegalArgumentException(
                "Path must be NFC + canonical percent encoding"
            );
        }
        return decoded;
    }

    static boolean canonicalTarget(String rawTarget) {
        String suffix = "?" + QUERY;
        if (rawTarget == null ||
            !rawTarget.startsWith(PREFIX) ||
            !rawTarget.endsWith(suffix)) {
            return false;
        }
        String encoded = rawTarget.substring(
            PREFIX.length(), rawTarget.length() - suffix.length()
        );
        try {
            decodeCanonicalSegment(encoded);
            return true;
        } catch (IllegalArgumentException | CharacterCodingException bad) {
            return false;
        }
    }

    static String sha256Hex(byte[] body)
            throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(body);
        return HexFormat.of().formatHex(digest); // lowercase hex
    }

    static byte[] hmac(byte[] key, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static String canonical(String method, String rawTarget,
            String clientId, String keyId, String timestamp,
            String nonce, String bodyHash) {
        if (!"POST".equals(method) || !canonicalTarget(rawTarget) ||
            !CLIENT_ID.equals(clientId) || !KEY_ID.equals(keyId) ||
            timestamp == null ||
            !timestamp.matches("[1-9][0-9]{0,18}") ||
            nonce == null || !nonce.matches("[0-9a-f]{32}") ||
            bodyHash == null || !bodyHash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Malformed canonical request");
        }
        return String.join("\n",
            "HMAC-UNICODE-PATH-V1",
            method,
            rawTarget,  // Preserve exact validated raw bytes/ASCII form.
            "audience:profiles-api",
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "content-type:" + CONTENT_TYPE,
            "x-content-sha256:" + bodyHash
        );
    }

    static SignedRequest sign(byte[] key, Clock clientClock)
            throws Exception {
        // Input has 'e' and combining acute accent (NFD-like).
        String profileName = "cafe\u0301";
        String encodedId = encodeSegmentNfc(profileName); // caf%C3%A9
        String rawTarget = PREFIX + encodedId + "?" + QUERY;
        byte[] body = "{\"status\":\"active\"}"
            .getBytes(StandardCharsets.UTF_8);

        byte[] nonceBytes = new byte[16];
        RANDOM.nextBytes(nonceBytes);
        String nonce = HexFormat.of().formatHex(nonceBytes);
        String timestamp = Long.toString(
            clientClock.instant().getEpochSecond()
        );
        String bodyHash = sha256Hex(body);
        String requestToSign = canonical(
            "POST", rawTarget, CLIENT_ID, KEY_ID,
            timestamp, nonce, bodyHash
        );
        String signature = Base64.getEncoder().encodeToString(
            hmac(key, requestToSign)
        );
        return new SignedRequest(
            "POST", rawTarget, CLIENT_ID, KEY_ID,
            timestamp, nonce, bodyHash, signature, body
        );
    }

    static boolean verify(SignedRequest request, byte[] key,
            Clock serverClock, DemoNonceStore replayStore)
            throws GeneralSecurityException {
        if (request == null || request.body() == null ||
            request.signature() == null) {
            return false;
        }
        final String expectedCanonical;
        try {
            String computedBodyHash = sha256Hex(request.body());
            if (!computedBodyHash.equals(request.bodyHash())) {
                return false;
            }
            expectedCanonical = canonical(
                request.method(), request.rawTarget(),
                request.clientId(), request.keyId(),
                request.timestamp(), request.nonce(), computedBodyHash
            );
        } catch (IllegalArgumentException badFormat) {
            return false;
        }

        final long timestamp;
        try {
            timestamp = Long.parseLong(request.timestamp());
        } catch (NumberFormatException invalidNumber) {
            return false;
        }
        long now = serverClock.instant().getEpochSecond();
        if (timestamp < now - 300 || timestamp > now + 60) {
            return false;
        }

        final byte[] suppliedTag;
        try {
            suppliedTag = Base64.getDecoder().decode(request.signature());
        } catch (IllegalArgumentException invalidBase64) {
            return false;
        }
        if (suppliedTag.length != 32 ||
            !Base64.getEncoder().encodeToString(suppliedTag)
                .equals(request.signature())) {
            return false;
        }

        byte[] expectedTag = hmac(key, expectedCanonical);
        if (!MessageDigest.isEqual(expectedTag, suppliedTag)) {
            return false;
        }
        // Claim only after HMAC; production uses shared atomic store with TTL.
        return replayStore.claim(request.clientId(), request.nonce());
    }

    public static void main(String[] args) throws Exception {
        byte[] secret = new byte[32];
        RANDOM.nextBytes(secret); // Demo key, do not use in production.
        Clock fixed = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"), ZoneOffset.UTC
        );
        SignedRequest request = sign(secret, fixed);
        String expectedTarget = "/v1/profiles/caf%C3%A9?include=orders";
        if (!expectedTarget.equals(request.rawTarget())) {
            throw new AssertionError("NFC percent-encode mismatch");
        }

        URI uri = URI.create(
            "https://api.example.test" + request.rawTarget()
        );
        String fromUri = uri.getRawPath() + "?" + uri.getRawQuery();
        if (!request.rawTarget().equals(fromUri)) {
            throw new AssertionError("Client raw URI mismatch");
        }
        HttpRequest httpRequest = HttpRequest.newBuilder(uri)
            .header("Content-Type", CONTENT_TYPE)
            .header("X-Client-Id", request.clientId())
            .header("X-Key-Id", request.keyId())
            .header("X-Timestamp", request.timestamp())
            .header("X-Nonce", request.nonce())
            .header("X-Content-SHA256", request.bodyHash())
            .header("X-Signature", request.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(request.body()))
            .build();

        if (!verify(request, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Valid request must verify");
        }
        DemoNonceStore replay = new DemoNonceStore();
        if (!verify(request, secret, fixed, replay) ||
            verify(request, secret, fixed, replay)) {
            throw new AssertionError("Replay must be rejected");
        }

        SignedRequest lowercaseEscapes = new SignedRequest(
            request.method(),
            request.rawTarget().replace("%C3%A9", "%c3%a9"),
            request.clientId(), request.keyId(),
            request.timestamp(), request.nonce(),
            request.bodyHash(), request.signature(), request.body()
        );
        if (verify(lowercaseEscapes, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Lowercase percent escapes must be rejected");
        }
        SignedRequest nfdPath = new SignedRequest(
            request.method(),
            request.rawTarget().replace("caf%C3%A9", "cafe%CC%81"),
            request.clientId(), request.keyId(),
            request.timestamp(), request.nonce(),
            request.bodyHash(), request.signature(), request.body()
        );
        if (verify(nfdPath, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("NFD path must be rejected per contract");
        }

        if (canonicalTarget("/v1/profiles/a%2Fb?include=orders") ||
            canonicalTarget("/v1/profiles/a%252Fb?include=orders")) {
            throw new AssertionError("Encoded/double-encoded slashes must be blocked");
        }
        System.out.println("PASS: " + httpRequest.method()
            + " " + request.rawTarget() + ", HMAC, replay, Unicode");
    }
}
~~~

### 6.1. Why Does the Code Deliberately Separate Encoder and Decoder?

**The client** works with application Unicode text, normalizes to **NFC**, and encodes a URI segment. **The verifier** works with **the actual raw URI** received from the HTTP stack: it decodes UTF-8 in **REPORT** mode, rejects invalid input, checks NFC, and **re-encodes strictly to compare** against the raw segment. If the raw input lacks the single canonical representation, it is rejected.

Crucially, the verifier **never substitutes the re-encoded value for the raw URI and silently accepts it**. It merely validates canonicality, then uses **the exact verified original raw target** to compute HMAC. Thus a proxy altering `%C3%A9` to `%c3%a9` or NFC to NFD triggers contract rejection, even when both representations decode equivalently.

### 6.2. Intentional Limitations of the Example

- `SignedRequest` simulates server-received data; it **is not a secure HTTP parser**. Production systems must obtain method, request target, signed headers, and body from a **trusted** server/gateway component, blocking duplicate headers, request smuggling, and path ambiguity before verifying.
- `canonicalTarget` supports only a single route with **one segment** and a fixed query. A real router needs explicit policies per route/segment; this helper cannot serve as a general URL parser library.
- The demo decoder caps raw segments at **256 characters** prior to allocation and decoding; real applications must also bound **the full URI, headers, and body** at ingress within system resource budgets.
- `validateIdentifier` intentionally forbids control/format code points, encoded slashes, percent signs, and certain reserved characters to protect the sample endpoint's **identifiers**. This is **not** a mandatory character set for all Unicode paths; multilingual applications need policies fitted to real data.
- `DemoNonceStore` is atomic only within a single JVM, lacks TTL, and is unshared across replicas. Production needs a shared atomic nonce store with expiry aligned to the timestamp window.
- `CLIENT_ID`/`KEY_ID` are hardcoded for clarity. Production looks up secrets from a key store by client ID/key ID and validates active status, algorithm, audience, and expiry/rotation.
- The program constructs `HttpRequest` solely for demonstration without sending over the wire. Integration tests are needed to confirm the bytes/request target emitted by the HTTP client match the signed `getRawPath()`.

## 7. Java `URI`: How `getRawPath` Differs from `getPath`

Given a URI built from:

~~~java
URI uri = URI.create(
    "https://api.example.test/v1/profiles/caf%C3%A9?include=orders"
);
System.out.println(uri.getRawPath());  // /v1/profiles/caf%C3%A9
System.out.println(uri.getPath());     // /v1/profiles/café
System.out.println(uri.getRawQuery()); // include=orders
~~~

`getRawPath()` preserves the percent-encoded representation, whereas `getPath()` returns the decoded path. Under a contract **signing the raw request target**, signing `getPath()` produces the wrong byte sequence: `é` has UTF-8 bytes `C3 A9`, while the URI sends `%C3%A9` as ASCII `25 43 33 25 41 39`.

The reverse case is also worth noting:

~~~java
URI uri = URI.create("https://api.example.test/v1/profiles/cafe%CC%81");
System.out.println(uri.getRawPath()); // /v1/profiles/cafe%CC%81
System.out.println(uri.getPath());    // contains combining accent character
~~~

If a server reads the decoded path and NFC-normalizes it, it may obtain a string **identical in appearance** to the first form and lose evidence that NFD appeared on the wire. When a signing contract requires the **raw URL**, capture the raw target before such irreversible transformations.

### 7.1. Common Java URI Handling Mistakes

| Practice | Issue | Proper approach |
| --- | --- | --- |
| `uri.getPath()` to sign raw target | Path is already percent-decoded | Use raw path/query preserved by the HTTP stack per contract. |
| `URLDecoder.decode(path, UTF_8)` | `URLDecoder` is for form-style encoding and can treat `+` as space | Never use it to arbitrarily normalize paths; pick a URI-path percent decoder. |
| Build URI from percent-encoded parts via constructor that re-encodes | Can turn `%` into `%25` (double encoding) | Pick a single encoding point; verify raw target after building. |
| Call `uri.normalize()` without contract alignment | Can alter dot-segment structure | Reject ambiguous inputs or normalize controllably **before signing** matching router mapping. |
| Percent-decode with default charset | Produces inconsistent Unicode across client/server | Use **strict UTF-8**, rejecting invalid bytes. |
| Re-serialize JSON/body before signing alongside URL | Can alter body bytes even when URI is right | Hash the transmitted body bytes and bind the digest in HMAC. |

### 7.2. Choosing Immutable IDs vs. Unicode Names in Paths

When an endpoint makes authorization decisions on a resource, consider using immutable **opaque resource IDs** (e.g., format-validated UUID/ULID) rather than mutable human/document names that may have aliases or lookalike characters. Unicode paths remain valid for many applications, yet **Unicode normalization does not prevent homographs/confusables**: a Latin `a` and a visually similar character from another script can designate two distinct resources.

Therefore, after verifying HMAC and parsing the identifier, look up the exact **internal resource ID** and enforce **authorization**. Never grant permissions solely by comparing visually similar display names.

## 8. Proxies/Gateways and Trust Boundaries for Unicode Paths

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Untrusted proxy
    participant G as Trusted gateway
    participant V as HMAC verifier
    participant R as Router/backend
    C->>P: POST /v1/profiles/caf%C3%A9 + HMAC
    P->>G: Forward; may alter percent-encoding
    G->>V: Raw target faithfully preserved at trust boundary
    V->>V: Validate canonical Unicode path and HMAC
    alt Valid raw target + HMAC, fresh nonce
        V->>R: Route by verified path
        R->>R: Enforce authorization by resource ID
    else Path altered or ambiguous representation
        V-->>C: Reject request
    end
~~~

Transformations that can break consistency:

| Scenario | Consequence | Defensive design |
| --- | --- | --- |
| Proxy turns `%C3%A9` into `%c3%a9` | Raw URI changes despite identical decoded bytes | Contract requires uppercase percent escapes; reject other representations. |
| Proxy turns `caf%C3%A9` into `cafe%CC%81` | NFC becomes NFD; raw path differs | Reject non-NFC-canonical paths per this lesson's contract. |
| Gateway decodes `%2F` to `/` before verify | One segment can split into two | Reject encoded separators upfront; verify at a boundary keeping raw target. |
| Gateway decodes `%252F` repeatedly | Double-encoding can bypass upstream filters | Never double-decode; reject literal percent in identifiers per sample policy. |
| Gateway normalizes dot segments/slashes | Router may hit a different route than signed URI | Define one route representation; verify pre-rewrite or protect original metadata. |
| HTTP/2 `:path` translated to HTTP/1.1 request target | Proxy may decode/re-encode or alter query | Test translation end-to-end; source canonical form at a clear trust boundary. |
| Framework reads decoded path while verifier uses raw path | Router and verifier may disagree on resource | Align routing policy on validated data; reject ambiguous input. |
| Client injects fake `X-Original-URI` or `X-Verified` headers | Backend may mistake spoofed proxy metadata as trusted | Ingress strips external headers; gateway→backend hop is authenticated with no bypass. |

**Note:** HMAC does not encrypt traffic or stop proxies from intercepting requests. A proxy lacking the key cannot **alter a signed URI and produce a valid HMAC**, yet it can still **replay the exact signed request** inside the time window. HTTPS to an appropriate trusted endpoint, timestamps/nonces, rate limiting, and monitoring are required.

If a trusted gateway rewrites paths to fit internal architecture, two clean patterns exist:

1. **Verify signatures at ingress before rewriting**, forwarding verified identity and checked resource semantics to the backend over an authenticated internal channel; block all paths bypassing the verifier.
2. **Verify HMAC at the backend**, with the gateway passing the original raw target via an **authenticated metadata mechanism immune to client spoofing**, while ensuring router/backend operate on the exact signed target. A plain `X-Original-URI` header sent by a client is **not** sufficient proof.

Never resolve signature errors by **dropping the path from the canonical request**, decoding/re-encoding until tags match, or trusting uncontrolled `X-Forwarded-*` values.

## 9. Timestamp, Nonce, Key Rotation, and Authorization

### 9.1. Even a Signed Unicode Path Can Be Replayed

Suppose a client signs:

~~~text
POST /v1/profiles/caf%C3%A9?include=orders
timestamp=T, nonce=N, signature=HMAC(secret, canonical)
~~~

If a proxy resends that exact request, **the raw URI stays canonical** and **the HMAC still matches**. The verifier must:

1. Validate the signed timestamp against a freshness window, e.g., at most 300 seconds old and 60 seconds in the future per policy.
2. Validate the signed nonce's format and client generation entropy (e.g., 16 bytes from `SecureRandom`).
3. After HMAC succeeds, **claim the nonce atomically** in a store shared across replicas, rejecting duplicates; TTL must cover **the full timestamp window** plus operational margin.
4. For requests with side effects, use a **signed idempotency key** to prevent duplicate operations when clients retry with fresh timestamps/nonces.

### 9.2. Key Rotation and Resource Scope

The client includes the key ID in a signed header so the verifier selects the right shared secret. The verifier queries server policy by **(client ID, key ID)**, validating active status, audience, algorithm, expiration, permitted routes, and rotation phase. Never accept a revoked key simply because the timestamp is still fresh. The key ID must be inside the canonical request so proxies cannot alter key selection.

A secret scoped to `profiles-api` must never be accepted at a payments service, even if both services share identical path formatting. Placing **audience** in the canonical request and verifying against service policy mitigates cross-service signature replay.

### 9.3. HMAC Is Not Authorization

A valid signature on `/v1/profiles/caf%C3%A9` authenticates only **the party holding the secret** and **the signed bytes**. It does not prove the client is permitted to modify that profile. The backend must still check whether the identity, scope, tenant, resource ID, and `POST` action are authorized.

With Unicode confusables in particular, two display names can deceive human log reviewers or UIs. Control this in **the data model and authorization**, since NFC and HMAC alone cannot prevent lookalike attacks.

## 10. Unicode Path Test Matrix

Build integration tests through HTTP client, gateway, and verifier; record safe diagnostics such as request ID, inspected raw target, and error code, while **never logging secrets** or sensitive bodies. Each independent case uses a fresh timestamp/nonce; only the replay case reuses a nonce intentionally.

| Test case | Input / Action | Expected outcome |
| --- | --- | --- |
| Valid NFC | `/v1/profiles/caf%C3%A9?include=orders` | HMAC passes if key/body/headers match. |
| Unicode text at client | Name `cafe` + U+0301 | NFC encoder emits `caf%C3%A9` before signing/sending. |
| NFD on raw URI | `/v1/profiles/cafe%CC%81?include=orders` | Rejected under NFC-only contract. |
| Lowercase percent hex | `caf%c3%a9` | Rejected as noncanonical percent encoding. |
| Encoded unreserved | `%63af%C3%A9` instead of `caf%C3%A9` | Rejected as noncanonical representation. |
| Encoded slash | `/v1/profiles/a%2Fb?include=orders` | Reject segment decoding to slash; do not route elsewhere. |
| Double-encoded slash | `/v1/profiles/a%252Fb?include=orders` | Reject under ID policy forbidding `%`. |
| Dot segments | `/v1/profiles/..`, `/v1/profiles/.` | Rejected; no unexpected normalized routing. |
| Trailing / merged slash | `/v1/profiles/caf%C3%A9/` or `//` | Rejected if not matching canonical route. |
| Raw unencoded Unicode | `/v1/profiles/café` | Rejected under ASCII-percent-encoded-only contract. |
| Malformed UTF-8 bytes | Escaped bytes failing strict decode | Rejected; do not substitute U+FFFD. |
| Unicode bidi / confusable | Name with bidi controls or lookalikes | Bidi format rejected by sample ID policy; confusables need data-model controls. |
| Valid path, altered query | `include=orders` swapped for another param | HMAC mismatch or rejected by query policy. |
| HTTP/2 → HTTP/1.1 | `:path` translated by gateway to request target | Raw target or trusted metadata preserves contract. |
| Proxy decodes/normalizes | Proxy changes `%2F`, NFC/NFD, or dot segment | Blocked from passing verifier if data/route changed. |
| Altered body | Keep path, modify JSON after signing | Body SHA-256 / HMAC fails. |
| Duplicate headers | Ambiguous duplicate `Host`/`:authority` or `X-Signature` | Rejected at trusted parser; hops cannot disagree. |
| Sequential/concurrent replay | Resend identical raw path, timestamp, and nonce | Atomic nonce claim allows at most one request. |
| Key rotation | Test active/overlapping/revoked keys | Only keys permitted for audience and active status verify HMAC. |
| Missing permission | Valid HMAC targeting another tenant's resource | Authentication PASS, authorization DENY. |

### Self-Check Questions

1. Why can NFC `café` and `cafe` + combining acute accent look alike yet produce different percent-encoded URIs?
2. How do `URI.getRawPath()` and `URI.getPath()` differ, and which must be used under a raw-request-target contract?
3. Why can `%2F` and `%252F` cause verifier and router to see different resources even when HMAC verifies over the signed byte sequence?
4. If a proxy turns `%C3%A9` into `%c3%a9`, will a system using the sample contract accept or reject it? Why?
5. Does NFC prevent all Unicode homographs/confusables? What must be checked after decoding the path?
6. Once an HMAC over a Unicode path is valid, are timestamps, nonces, and idempotency keys still needed?
7. If a signed request targets a profile outside the authorized tenant, which mechanism determines the outcome?

## 11. Implementation Checklist

- [ ] Clearly define the path source: HTTP/1.1 request target or HTTP/2/3 `:path` at a trusted **trust boundary**.
- [ ] Explicitly pick a **raw-byte contract** or **canonical Unicode contract**; never mix rules or silently normalize during verifier HMAC checks.
- [ ] For canonical Unicode contracts: specify NFC/NFD, strict UTF-8, percent-encoding, hex casing, unreserved chars, route segments, and separate query handling.
- [ ] Reject ambiguous percent encodings, encoded separators, double encoding, dot segments, malformed UTF-8, and paths open to proxy/router disagreement.
- [ ] Signer constructs the URI from once-normalized bytes/text; confirm the actually transmitted raw target matches what was signed.
- [ ] Verifier validates the canonical raw target before using that exact raw target to build the canonical request; never trust external `X-Original-URI` metadata.
- [ ] Sign method, raw path/query, signed headers, body bytes/hash, and audience per contract; include timestamp/nonce inside HMAC protection.
- [ ] Align field order, LF delimiters, UTF-8 encoding, SHA-256 body digest, HMAC-SHA256, and signature encoding.
- [ ] Test HTTP/1.1 ↔ HTTP/2, reverse proxies, gateway rewrites, redirects, percent-decoding, and Unicode normalization across the real stack.
- [ ] Fetch secrets from a key manager by client ID/key ID; enforce key rotation, revocation, audience, and route scope.
- [ ] Server checks freshness, atomic/TTL nonce store, idempotency for side effects, HTTPS, and request limits.
- [ ] After authentication, route to the validated resource ID and enforce **authorization by tenant/action/resource**; never treat Unicode display names as proof of permission.

**Key takeaway:** **Unicode paths are safe in HMAC request authentication only when signer, verifier, and router agree absolutely on bytes and resource semantics.** NFC, UTF-8, and percent-encoding are choices that must be documented in the contract; HMAC itself does not fix normalization bugs, encoded slashes, proxy rewrites, or confusables. A valid signature still requires timestamp/nonce replay protection, key rotation, and independent authorization checks.

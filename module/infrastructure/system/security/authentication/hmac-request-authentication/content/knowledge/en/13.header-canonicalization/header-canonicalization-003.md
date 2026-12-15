# Collapse Whitespace in Header Canonicalization

> **Chapter:** Header canonicalization  
> **Lesson:** Collapse whitespace — normalizing whitespace inside **signed HTTP header values** so that client and server compute the same canonical request before verifying HMAC.  
> **Context:** Authenticating HTTP requests with a shared secret, signing method, URI, headers, or body under a contract. The lesson connects header normalization with Java 17/JCA, proxy/gateway testing, timestamps and nonces for replay protection, key rotation, and distinguishing authentication from authorization.

## 1. Why Does Whitespace in Headers Affect HMAC Signatures?

Suppose a client signs an HTTP request:

```http
POST /v1/invoices?mode=commit HTTP/1.1
Host: invoices.example.test
Content-Type: application/json
X-Client-Id: partner-01
X-Key-Id: partner-2026-11
X-Timestamp: 1795800000
X-Nonce: Bph1bgR7mMYnUnkY_UY6NA
X-Request-Label: monthly   invoices
X-Signature: <base64url-hmac>

{"invoiceId":"INV-101","amount":100000}
```

Another proxy or HTTP client might represent this header value as:

```text
X-Request-Label:   monthly     invoices
x-request-label: monthly<TAB>invoices
X-Request-Label: monthly invoices
```

Here, `<TAB>` illustrates **one HTAB character** (byte `0x09`), not five letter characters. In an API where `X-Request-Label` is simply a label of space-separated words, these three forms can be defined by convention as having the **same meaning**.

If the client signs the raw header value while the server signs a value whose whitespace changed, the HMAC will differ even though the business action has not changed. **Collapse whitespace** is the step of normalizing a header value under an explicit contract before producing the canonical string.

Example from this lesson's contract:

```text
raw:        "  monthly \t  invoices  "
canonical:  "monthly invoices"
```

However, this is **not a safe transformation for every header**. In some headers, spaces inside quoted values or payloads can carry meaning. If the verifier treats two distinct strings as the same value while the backend processes them differently, an attacker can exploit that discrepancy.

**Learning objectives:**

1. Distinguish SP, HTAB, OWS, and disallowed whitespace forms.
2. Know precisely when trimming/collapsing is safe and when values must be preserved or parsed per header grammar.
3. Produce stable canonical header bytes: normalize header names, values, order, and signed-header list.
4. Detect duplicate headers, obs-fold, parser differentials, and proxy/gateway transformations.
5. Use Java 17 to compute and verify HMAC on canonical requests, while not confusing HMAC with replay protection or authorization.

## 2. Correctly Understanding SP, HTAB, OWS, and obs-fold

Not every character loosely called "whitespace" is treated identically in HTTP.

| Concept | Typical bytes | Significance during canonicalization |
| --- | --- | --- |
| **SP** | `0x20` | ASCII space; commonly permitted in some header values |
| **HTAB** | `0x09` | Horizontal tab; typically counted as optional whitespace in grammar-permitted positions |
| **OWS** (*optional whitespace*) | Zero or more SP/HTAB | Appears at certain HTTP syntax boundaries; does not mean deleting all SP/HTAB everywhere |
| **BWS** (*bad whitespace*) | SP/HTAB in discouraged grammar positions | Where a standard rule exists, recipients may have to remove it per grammar; do not apply guessed generic rules |
| **CR** | `0x0D` | Must not be treated as SP in this lesson's collapse algorithm |
| **LF** | `0x0A` | Must not be treated as SP in this lesson's collapse algorithm |
| **obs-fold** | CRLF followed by SP/HTAB in legacy HTTP/1.x syntax | Obsolete line-folding syntax prone to parser differentials; security profiles should reject at observable boundaries |
| **NBSP** | Unicode U+00A0 | Not HTTP SP/HTAB; must not automatically become SP |
| **VT / FF** | `0x0B` / `0x0C` | Control characters, outside this profile's two collapsible characters |

### 2.1 This Lesson's Collapse Rule: Only SP and HTAB

For certain headers **permitted by the contract** (e.g., `X-Request-Label` in this lesson), normalization has two steps:

1. **Remove consecutive SP/HTAB at the start and end of the value**.
2. **Replace each consecutive run of one or more SP/HTAB between two non-SP/HTAB characters with exactly one SP (`0x20`)**.

Illustrative pseudocode:

```text
normalizeSignedValue(raw):
    reject CR, LF, NUL, DEL and other controls except HTAB
    trim only SP/HTAB from both ends
    replace each internal [SP HTAB]+ run with a single SP
```

Do not blindly use the `\s+` regular expression: the meaning of `\s` depends on language/Unicode mode and can include CR, LF, or characters outside SP/HTAB. Do not use `String.trim()` or `strip()` as an HTTP contract definition, as they process a different character set and do not collapse internal runs.

**Important:** *Collapsing* should only be used for headers whose grammar and business semantics permit it. The example header name `X-Request-Label` is a custom field with a controlled format; it is not evidence that all HTTP headers can be collapsed.

### 2.2 Byte-Level Examples

| Raw value (display notation) | Canonical per profile | Decision |
| --- | --- | --- |
| `"monthly invoices"` | `"monthly invoices"` | Keep unchanged |
| `" monthly invoices "` | `"monthly invoices"` | Strip edge SPs |
| `"\tmonthly\tinvoices\t"` | `"monthly invoices"` | HTAB becomes SP, trim both ends |
| `"monthly   invoices"` | `"monthly invoices"` | Collapse SP run |
| `"monthly \t  invoices"` | `"monthly invoices"` | Collapse mixed SP/HTAB |
| `"monthly"` | `"monthly"` | No runs to collapse |
| `"   "` | Empty string | Reject if required header cannot be empty |
| `"monthly\r\n invoices"` | No canonical value | Reject CR/LF, do not accept obs-fold |
| `"monthly\ninvoices"` | No canonical value | Reject LF |
| `"monthly\u00A0invoices"` | No canonical value | Reject NBSP in this lesson's ASCII profile |
| `"month\u0000ly"` | No canonical value | Reject NUL |
| `"\"a  b\""` | Do not collapse per this profile | Quotes and quoted-string semantics require dedicated grammar |

In the table, `\t`, `\r`, and `\n` are merely ways of **displaying** tab, CR, and LF. In Java code, they correspond to actual control characters. The second-to-last NBSP example is a Unicode character distinct from ASCII space and must not be "sanitized" into SP.

## 3. When Does Collapsing Change Semantics?

The security principle is not just "client and server produce the same HMAC", but also that **requests yielding the same canonical bytes must be interpreted by the backend with the exact same semantics for the signed fields**.

### 3.1 Headers Eligible for Collapsing Under a Dedicated Grammar

Suppose we design `X-Request-Label` to accept only:

```text
label = token *(SP token)
token = one or more [A-Za-z0-9._-] characters
```

Clients may use inconsistent SP/HTAB on the wire; after collapsing, the verifier checks whether the canonical value matches the `token *(SP token)` grammar. The backend then uses **that verified canonical value itself**, never re-reading the raw value to interpret it under another rule.

Example:

```text
"  monthly\t invoices  " --> "monthly invoices"
"  payment  batches  "  --> "payment batches"
"\"payment  batches\""   --> REJECT in this profile
```

Double quotes are rejected because the label grammar does not support quoted-strings. If preserving spaces inside quoted strings is needed in the future, a new parser/contract version must be created.

### 3.2 Headers That Must Not Be Arbitrarily Collapsed

| Header or header group | Why can't a single generic rule apply? | Handling approach |
| --- | --- | --- |
| `Authorization` | Has scheme-specific and credential syntax; spaces may be part of grammar | Use parser of the chosen scheme; do not arbitrarily collapse secrets/credentials |
| `Cookie` | Cookie pair syntax and delimiters follow specific rules | Parse per specified cookie grammar/signing strategy |
| `Set-Cookie` | Multi-field semantics and dedicated attributes; typically a response header | Do not merge/collapse arbitrarily; avoid generic request-header logic |
| `Content-Type` | Has media type, parameters, and possibly quoted-strings | In the example only allows exact `application/json` after format check; complex profiles need dedicated parsers |
| `Forwarded` and `X-Forwarded-*` | Involves proxy chains and trust boundaries | Only trust values sanitized/rebuilt by a trusted gateway |
| Structured fields | Has standard syntax, whitespace per corresponding grammar | Use standard field parser/serializer instead of generic regex |
| Headers carrying tokens or secret MACs | Encoding may forbid internal SP/HTAB | Validate exact syntax and reject malformed formats |

Even for headers containing a single token, **internal collapsing is usually unnecessary**. Accepted formats should be tightly constrained. For example, `X-Client-Id: partner-01` is valid, whereas `X-Client-Id: part ner-01` should be rejected at grammar validation; do not let whitespace create a different client ID.

### 3.3 A Serious Bug: Verifier Normalizes While Backend Does Not

Suppose the verifier receives two values:

```text
"tenant-a  admin"
"tenant-a admin"
```

If the verifier collapses them to the same string, but the backend uses the raw string as a distinct authorization identifier, two requests **could** point to two different resources while sharing the same signature. This is a form of *canonicalization collision*: multiple distinct business inputs collapse into one signed representation.

Solution:

- Only collapse headers whose grammar and semantics are well-understood.
- Validate the canonical value **before** using it as an identifier.
- The backend uses the **verified value**, without re-fetching the raw value via a different parser.
- For fields with sensitive semantics or unproven equivalence, sign the exact representation or use a formal grammar/parser.
- Any change to canonicalization must be versioned and have test vectors.

## 4. Complete Header Canonicalization: Name, Value, Order, Signed-Header Set

Collapsing whitespace is **one step** in header canonicalization, not the entire process. A signing contract needs to address four parts.

### 4.1 Header Names: Case-Insensitive, While Values Have Their Own Grammar

HTTP header field names are case-insensitive. For example:

```text
Content-Type
content-type
CONTENT-TYPE
```

are understood as the same field name. A canonical profile can normalize names by converting **ASCII letters** to lowercase:

```text
Content-Type  -> content-type
X-Client-Id   -> x-client-id
X-Key-Id      -> x-key-id
```

Use an HTTP parser that ensures field names have valid syntax. In Java implementations, `toLowerCase(Locale.ROOT)` can be used after restricting header names to ASCII; do not depend on the server locale.

**Do not automatically lowercase header values.** `Partner-01` and `partner-01` may be two different identifiers under the protocol; HMAC must bind the exact value of each field.

### 4.2 Header Values: Validating Rules **Per Field Name**

Suppose this lesson's signing profile specifies:

| Signed header | Value handling | Additional checks |
| --- | --- | --- |
| `content-type` | Trim edge SP/HTAB; allow only agreed value | Must equal `application/json` |
| `x-client-id` | Trim edge SP/HTAB; forbid internal SP | `[A-Za-z0-9._-]{1,64}` |
| `x-key-id` | Trim edge SP/HTAB; forbid internal SP | `[A-Za-z0-9._-]{1,64}` |
| `x-nonce` | Trim edge SP/HTAB; forbid internal SP | Unpadded Base64URL of 16 bytes |
| `x-request-label` | Trim edges and collapse internal SP/HTAB | `token *(SP token)` per illustrative contract |
| `x-timestamp` | Trim edge SP/HTAB; forbid internal SP | Unix seconds, decimal digits without plus sign |

A collapse helper may be shared to produce a **candidate value**, yet validity and business equivalence must be checked **separately per header**. In another profile, edge SP/HTAB itself might be considered invalid input; do not blindly copy this rule to every API.

### 4.3 Header Order: Sort by Canonical Name

Client and server may transmit headers in different orders while the HTTP handler still processes them identically. In this lesson's profile, signed headers are sorted by lowercase ASCII name:

```text
content-type
x-client-id
x-key-id
x-nonce
x-request-label
x-timestamp
```

Each canonical line is `name:value`, joined by LF (`0x0A`), with no spaces around `:`:

```text
content-type:application/json
x-client-id:partner-01
x-key-id:partner-2026-11
x-nonce:Bph1bgR7mMYnUnkY_UY6NA
x-request-label:monthly invoices
x-timestamp:1795800000
```

Alongside the values, the profile should sign the **list of selected field names**, for example:

```text
content-type;x-client-id;x-key-id;x-nonce;x-request-label;x-timestamp
```

This binds the structure of "which headers were signed". Do not allow the client to silently drop `x-client-id` or `x-timestamp` from the signed-header list so that HMAC stops protecting critical fields.

### 4.4 Duplicate Header Names: Reject, Do Not Pick One Arbitrarily

In many HTTP stacks, these lines:

```http
X-Client-Id: partner-01
x-client-id: attacker
```

can become a list of values, be comma-joined, or retain only the first/last value depending on the proxy and framework. For headers in this lesson's signing profile, **duplicates are not permitted**. They must be detected after normalizing **names** (case-insensitively) and rejected before verifying the MAC.

Do not handle this via:

```java
String clientId = headers.getFirst("X-Client-Id");
// Ignores remaining duplicate headers: unsafe if parser/gateway differs.
```

If a proxy already merged headers and lost duplicate info before reaching the verifier, the application may no longer be able to distinguish the original request. Place the check where original structure is still observable, or configure the proxy to reject/merge under a verified policy.

**Do not mechanically merge** list-syntax headers and non-list headers. `Set-Cookie` is a classic example that cannot be handled by generic comma-joining; a request signature profile should strictly limit which fields can be signed and how multi-value fields are handled.

## 5. Canonical HTTP Request Containing Collapsed Headers

Suppose an invoicing API signs method, path/query, signed headers, and body hash using HMAC-SHA256. The illustrative canonical string is defined as:

```text
request-hmac-header-ws-v1
invoices-api-prod
POST
/v1/invoices?mode=commit
content-type;x-client-id;x-key-id;x-nonce;x-request-label;x-timestamp
content-type:application/json
x-client-id:partner-01
x-key-id:partner-2026-11
x-nonce:Bph1bgR7mMYnUnkY_UY6NA
x-request-label:monthly invoices
x-timestamp:1795800000
<sha256-hex-of-raw-body-bytes>
```

Byte-level rules:

1. Encode the entire string as UTF-8.
2. Lines are joined by **one LF byte `0x0A`**, with no trailing LF.
3. First line `request-hmac-header-ws-v1` distinguishes the signing profile; audience line `invoices-api-prod` binds the target/environment.
4. Method and request-target come from the real HTTP request at the agreed trust boundary, not from an arbitrary client-supplied header.
5. Signed-header names are determined by **server policy**; lowercased and sorted; each field line has the form `name:normalized-value`.
6. Body hash is SHA-256 of the **raw body bytes** defined by the contract, not parsed and re-serialized JSON.
7. Compute `HMAC_SHA256(secret, canonicalBytes)`; encode tag as unpadded Base64URL.

```text
canonicalBytes = UTF8(canonicalRequest)
tagBytes = HMAC_SHA256(sharedSecret, canonicalBytes)
signature = BASE64URL_NO_PADDING(tagBytes)
```

In this example, the full HMAC-SHA256 tag is 32 bytes long, represented in unpadded Base64URL as 43 characters. The signature is **not** placed inside the canonical string itself; the header carrying the signature must be parsed/validated separately.

**This is a self-designed contract for learning, not a universal HTTP signature standard.** For a real API, review all data affecting action, routing, tenant, and permissions. If Host/authority, Content-Encoding, or other headers govern processing without being signed, expand the signing scope or bind them via a trusted source.

## 6. Java 17: Collapsing Header Whitespace and Verifying HMAC

The example below uses only JDK 17. Key safety highlights of the program:

- Accepts only signed headers with valid ASCII names; header names are lowercased.
- Rejects values containing CR/LF, control characters other than HTAB, DEL, or non-ASCII characters **per the illustrative profile**.
- Trims leading/trailing SP/HTAB and collapses internal SP/HTAB runs into a single SP.
- Validates each header individually per profile grammar; duplicate signed headers are rejected.
- Sorts and binds the signed header list; signs method, URI, and SHA-256 of raw body.
- Uses `Mac.getInstance("HmacSHA256")`, `Mac.init(key)`; compares tag bytes with `MessageDigest.isEqual`.
- The demo does **not** implement a replay store, production key resolver, HTTP adapter, or authorization. Those must be added outside the HMAC core.

Save as `HeaderWhitespaceHmacDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HeaderWhitespaceHmacDemo {
    private static final String MAC_ALGO = "HmacSHA256";
    private static final String AUDIENCE = "invoices-api-prod";

    // Fixed/ordered by server policy, not chosen by client.
    private static final List<String> SIGNED_NAMES = List.of(
            "content-type",
            "x-client-id",
            "x-key-id",
            "x-nonce",
            "x-request-label",
            "x-timestamp");

    private HeaderWhitespaceHmacDemo() {}

    public record Header(String name, String value) {}

    public record Request(
            String method,
            String rawTarget,
            List<Header> headers,
            byte[] rawBody) {

        public Request {
            if (headers == null || rawBody == null) {
                throw new IllegalArgumentException("Missing request data");
            }
            headers = List.copyOf(headers);
            rawBody = rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    // Demo only supports ASCII alphanumeric header names and '-'.
    private static boolean validHeaderName(String name) {
        return name != null
                && name.matches("[A-Za-z0-9-]{1,64}");
    }

    // Only SP and HTAB: do not use \s regex or trim/strip.
    // Reject CR/LF to neither create nor accept obs-fold.
    private static String collapseOws(String raw) {
        if (raw == null || raw.length() > 1024) {
            throw new IllegalArgumentException("Invalid header value");
        }

        StringBuilder out = new StringBuilder();
        boolean pendingSpace = false;

        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);

            if (c == ' ' || c == '\t') {
                if (out.length() > 0) pendingSpace = true;
                continue;
            }
            // Simple ASCII profile; reject all control/non-ASCII.
            if (c < 0x21 || c > 0x7e) {
                throw new IllegalArgumentException(
                        "Control or non-ASCII header value");
            }

            if (pendingSpace) out.append(' ');
            out.append(c);
            pendingSpace = false;
        }
        // Do not append trailing pendingSpace => trims SP/HTAB.
        return out.toString();
    }

    private static boolean validNonce(String nonce) {
        if (nonce == null
                || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }
        try {
            byte[] data = Base64.getUrlDecoder().decode(nonce);
            return data.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(data).equals(nonce);
        } catch (IllegalArgumentException invalidBase64) {
            return false;
        }
    }

    private static Map<String, String> signedHeaders(Request req) {
        Map<String, String> result = new HashMap<>();

        for (Header h : req.headers()) {
            if (!validHeaderName(h.name())) {
                throw new IllegalArgumentException("Invalid header name");
            }
            String name = h.name().toLowerCase(Locale.ROOT);
            if (!SIGNED_NAMES.contains(name)) {
                // Unsigned headers must still pass through HTTP adapter/policy.
                continue;
            }
            if (result.containsKey(name)) {
                throw new IllegalArgumentException(
                        "Duplicate signed header");
            }
            result.put(name, collapseOws(h.value()));
        }

        if (result.size() != SIGNED_NAMES.size()) {
            throw new IllegalArgumentException("Missing signed header");
        }

        if (!"application/json".equals(result.get("content-type"))) {
            throw new IllegalArgumentException("Invalid content-type");
        }
        if (!result.get("x-client-id")
                .matches("[A-Za-z0-9._-]{1,64}")
                || !result.get("x-key-id")
                .matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid client/key ID");
        }
        if (!result.get("x-timestamp")
                .matches("[1-9][0-9]{9,11}")
                || !validNonce(result.get("x-nonce"))) {
            throw new IllegalArgumentException(
                    "Invalid timestamp or nonce format");
        }
        if (!result.get("x-request-label")
                .matches("[A-Za-z0-9._-]+(?: [A-Za-z0-9._-]+)*")) {
            throw new IllegalArgumentException("Invalid request label");
        }
        return result;
    }

    static byte[] canonicalBytes(Request req)
            throws GeneralSecurityException {
        // Fixed endpoint in demo to avoid guessing method/URI.
        if (!"POST".equals(req.method())
                || !"/v1/invoices?mode=commit".equals(req.rawTarget())
                || req.rawBody().length > 1_048_576) {
            throw new IllegalArgumentException(
                    "Unexpected method, target or body size");
        }

        Map<String, String> headers = signedHeaders(req);
        byte[] body = req.rawBody();
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));

        List<String> lines = new ArrayList<>();
        lines.add("request-hmac-header-ws-v1");
        lines.add(AUDIENCE);
        lines.add(req.method());
        lines.add(req.rawTarget());
        lines.add(String.join(";", SIGNED_NAMES));
        for (String name : SIGNED_NAMES) {
            lines.add(name + ":" + headers.get(name));
        }
        lines.add(bodyHash);

        return String.join("\n", lines)
                .getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] data)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(MAC_ALGO);
        mac.init(new SecretKeySpec(secret, MAC_ALGO));
        return mac.doFinal(data);
    }

    static String signForDemo(byte[] secret, Request req)
            throws GeneralSecurityException {
        byte[] tag = hmac(secret, canonicalBytes(req));
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(tag);
    }

    static boolean verify(
            byte[] secret, Request actual, String encodedTag)
            throws GeneralSecurityException {
        if (secret == null || secret.length == 0
                || encodedTag == null
                || !encodedTag.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        final byte[] provided;
        try {
            provided = Base64.getUrlDecoder().decode(encodedTag);
        } catch (IllegalArgumentException malformedTag) {
            return false;
        }

        if (provided.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(provided).equals(encodedTag)) {
            return false;
        }

        try {
            byte[] expected = hmac(secret, canonicalBytes(actual));
            return MessageDigest.isEqual(expected, provided);
        } catch (IllegalArgumentException invalidRequest) {
            return false;
        }
    }

    private static String newNonce(SecureRandom rng) {
        byte[] bytes = new byte[16];
        rng.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    private static Request request(
            String timestamp, String nonce, String label) {

        List<Header> headers = List.of(
                new Header("Content-Type", "  application/json  "),
                new Header("X-Client-Id", "partner-01"),
                new Header("x-Key-Id", "partner-2026-11"),
                new Header("X-Timestamp", timestamp),
                new Header("X-Nonce", nonce),
                new Header("X-Request-Label", label));

        byte[] body = (
                "{\"invoiceId\":\"INV-101\",\"amount\":100000}"
        ).getBytes(StandardCharsets.UTF_8);

        return new Request(
                "POST", "/v1/invoices?mode=commit", headers, body);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        SecureRandom rng = new SecureRandom();
        byte[] secret = new byte[32];
        rng.nextBytes(secret);
        String timestamp = Long.toString(
                Instant.now().getEpochSecond());
        String nonce = newNonce(rng);

        Request original = request(
                timestamp, nonce, "  monthly \t  invoices  ");
        Request sameMeaning = request(
                timestamp, nonce, "monthly invoices");
        Request changed = request(
                timestamp, nonce, "monthly refunds");
        Request injected = request(
                timestamp, nonce, "monthly\r\ninvoices");

        String tag = signForDemo(secret, original);

        System.out.println("Collapsed header: "
                + collapseOws("  monthly \t  invoices  "));
        System.out.println("Canonical bytes equal: "
                + MessageDigest.isEqual(
                        canonicalBytes(original),
                        canonicalBytes(sameMeaning)));

        System.out.println("Original valid: "
                + verify(secret, original, tag));
        System.out.println("Changed whitespace valid: "
                + verify(secret, sameMeaning, tag));
        System.out.println("Changed label valid: "
                + verify(secret, changed, tag));
        System.out.println("CRLF injected valid: "
                + verify(secret, injected, tag));
        System.out.println("Exact replay MAC valid: "
                + verify(secret, original, tag));

        List<Header> duplicate =
                new ArrayList<>(original.headers());
        duplicate.add(new Header("x-nonce", nonce));
        Request duplicateNonce = new Request(
                original.method(), original.rawTarget(),
                duplicate, original.rawBody());

        System.out.println("Duplicate nonce header valid: "
                + verify(secret, duplicateNonce, tag));
    }
}
```

Run with JDK 17 (no external libraries required):

```bash
javac HeaderWhitespaceHmacDemo.java
java HeaderWhitespaceHmacDemo
```

Expected output:

```text
Collapsed header: monthly invoices
Canonical bytes equal: true
Original valid: true
Changed whitespace valid: true
Changed label valid: false
CRLF injected valid: false
Exact replay MAC valid: true
Duplicate nonce header valid: false
```

**How to interpret the output:**

- Two values differing only in contract-permitted SP/HTAB sequences yield the same canonical value, so HMAC matches.
- Changing `monthly invoices` to `monthly refunds` changes content; the old MAC cannot be used.
- CRLF is not converted to SP; the parser rejects it immediately during canonical construction.
- Duplicate headers `X-Nonce` and `x-nonce` are the **same name** per HTTP rules, so they are rejected.
- Replaying the exact request still yields a valid HMAC: the example lacks a nonce store, so it must not be treated as a complete replay-protection system.
- The randomly generated shared secret in the demo is **for testing only**. Production needs a key resolver keyed by client ID, key ID, audience, and validity window.

### 6.1 Limitations and HTTP Adapter Responsibilities

The sample code accepts a `List<Header>` already extracted by an HTTP adapter with headers preserved intact. In practice, some frameworks **already trim, unfold, or merge headers** before the application layer sees them. If original duplicates or obs-fold must be detected, configure the parser/gateway to reject them at a boundary where that information still exists. Java code in the business layer cannot recover lost bytes.

The example is also **not a full grammar parser for every HTTP field**: it deliberately accepts only ASCII headers within a simple signing profile. When an application needs multi-valued headers, quoted-strings, structured fields, or Unicode, design a specific parser/profile rather than intuitively loosening `collapseOws`.

### 6.2 Why Not Use Regex to Replace All Whitespace?

Here is a common mistake:

```java
// DO NOT use for arbitrary signed HTTP headers:
String canonical = raw.replaceAll("\\s+", " ").trim();
```

It can process CR, LF, form feed, vertical tab, or Unicode whitespace in ways inconsistent with the profile, and can still corrupt quoted values. In our example, manual processing accepts only **SP/HTAB** and rejects characters outside the contract.

If regex is genuinely used, a strict regex and input validation steps **before** normalization are needed, alongside clear understanding of differences between regular expressions, Java string escaping, and HTTP parser behavior. Manual code is easier to audit for this lesson.

## 7. Proxy/Gateway: Where Can Whitespace Change?

An HTTP request typically passes through a client library, CDN, load balancer, API gateway, reverse proxy, and finally a Java service. Each layer may normalize or reject certain header syntaxes.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant G as Gateway
    participant V as HMAC verifier
    participant B as Business API
    C->>G: Headers with SP/HTAB + HMAC
    G->>G: HTTP parsing, may trim/unfold/merge
    G->>V: Headers observed at trust boundary
    V->>V: Reject ambiguous headers
    V->>V: Collapse only per signing profile
    V->>V: Build canonical request, check MAC
    alt Invalid MAC / unsafe structure
        V-->>C: Reject
    else Valid MAC and anti-replay
        V->>B: Identity + verified values
        B->>B: Check authorization and process business logic
    end
```

### 7.1 HTTP/1.1, HTTP/2, and Variants

- HTTP/1.1 has a request line and field lines. Some legacy implementations may handle obs-fold differently. For signed endpoints, reject field values containing CR/LF and require the gateway not to automatically "repair" ambiguous input.
- HTTP/2 and HTTP/3 represent method/path/authority via pseudo-headers and field blocks through a different mechanism. HTTP/2 header field names are lowercased; malformed message and whitespace constraints must still be enforced by the HTTP stack. The signing contract should rely on **valid values at the trust boundary**, not treating HTTP/1.1 and HTTP/2 wire formats as identical byte sequences.
- When a gateway translates HTTP/2 → HTTP/1.1, header names and representations may change. If client and verifier use the same collapse rule on **validated equivalent values**, MAC remains stable; however, this **cannot rescue** cases where the proxy loses duplicate info, alters content, or introduces parser differentials.

### 7.2 Headers Where Proxies Can Alter Trust Boundaries

| Component | Risk | Measure |
| --- | --- | --- |
| `Host` / HTTP/2 `:authority` | Host routing and audience may diverge | Bind audience/authority per contract, never accept blindly from client headers |
| `X-Forwarded-For` and `Forwarded` | Client can spoof proxy chain | Gateway strips and rebuilds on trusted channel; trust only allowed hops |
| `X-Original-URI` / `X-Rewrite-URL` | Can be used to spoof pre-rewrite target | Distrust unless generated by trusted gateway; pick clear verification point |
| `Content-Length` and `Transfer-Encoding` | Framing mismatch between proxy/backend causes request smuggling | Handle at HTTP parser/gateway per standard; reject ambiguous framing, never rely on whitespace collapse |
| Multi-value headers | Proxy may merge/pick one value | Define duplicate/list semantics; reject duplicate sensitive fields |
| `Content-Encoding` | Body may be decompressed or transformed | Sign raw body bytes per contract at verification point and ensure backend processes matching payload |

You cannot solve request smuggling or trust-boundary confusion simply by replacing whitespace before HMAC. If proxy and backend disagree on which request is being processed, **a valid signature over one representation may still fail to protect the real operation**.

### 7.3 The Signing Contract Must Specify Where Trim/Collapse Occurs

One option is placing the verifier at the API gateway before URI/header rewrites. Another option is verifying at the backend on the **post-transform** request, but client and gateway must share a contract regarding the representation to be signed/verified.

Do not let two layers canonicalize independently:

```text
Client: collapse HTAB -> SP
Gateway: merge duplicate fields with comma
Verifier: take first value
Backend: take last value
```

This situation can cause the verifier and backend to use different data. Design the steps **validation → canonicalization → verification → authorization/processing** over the exact same verified data, without re-parsing headers using another parser in the business layer.

## 8. Collapse Whitespace, Replay Protection, and Key Rotation

### 8.1 Collapsing Does Not Replace Timestamp and Nonce

A request keeping the same HMAC, headers, method, URI, and body can still be replayed. Even with whitespace properly normalized, the tag still matches.

To prevent replay:

1. Timestamp and nonce must appear in signed headers/canonical request.
2. The server checks the signed timestamp within an acceptance window, e.g., ±300 seconds.
3. The nonce must be generated from a CSPRNG; the server claims it once in a shared replay store via an atomic operation.
4. Nonce TTL must cover the entire time the request could remain valid; with a ±300-second window, earliest-arrival cases can yield a validity span near 600 seconds, plus an appropriate margin.
5. If the replay store times out, fails over, or returns an unclear result, **fail closed** and do not run business logic.

All timestamp/nonce values must be verified via HMAC before use. Never claim a nonce based on an unauthenticated header.

### 8.2 Key Rotation and Contract Versioning

A production key resolver must map:

```text
(clientId, keyId, audience, signingProfile)
    -> active shared secret + validity/rotation policy
```

After selecting the right secret, compute HMAC on canonical bytes using the exact whitespace profile the client is allowed to use. Never try all keys or all collapse variants until a MAC matches.

**Changing whitespace rules** is also a signing contract change. If profile v1 preserves internal SPs while v2 collapses SP/HTAB, it must be versioned and provided with new test vectors. Do not silently fall back to a less strict method when v2 fails verification, as this can create a downgrade path.

Key rotation can change `X-Key-Id` without changing the collapse policy if the signing contract remains unchanged. The nonce replay store must still block replaying old requests within the client/audience scope across the key transition period.

### 8.3 Valid HMAC Does Not Equal Authorization

A validly signed `X-Client-Id: partner-01` header means the verifier can authenticate the request with the shared secret bound to that client; it **does not** mean the client is permitted to create invoices in every tenant.

Authorization must check action, resource, tenant, and business limits. If a client retries with a new nonce but the same idempotency key, the backend must ensure it does not create two identical invoices or transactions. Nonces prevent replaying **one signed request**, not automatically guaranteeing business exactly-once semantics.

## 9. Collapse Whitespace Test Matrix

Tests must progress from unit tests to integration tests with proxies/gateways. Testing only "Java signs and Java verifies itself" with the same collapse function can conceal discrepancies with clients in other languages or real HTTP stacks.

| Test case | Change | Expected |
| --- | --- | --- |
| Baseline | Header matches grammar, valid key/MAC | Passes HMAC step |
| Edge SP | Add/remove SP at both ends of allowed label | Same canonical value |
| HTAB in label | Replace an SP run with HTAB | Same canonical value per profile |
| Mixed SP/HTAB | Multiple consecutive spaces and tabs | Collapse to single SP |
| Change word in label | `monthly invoices` → `monthly refunds` | Old MAC invalid |
| Header name casing | `X-Client-Id` → `x-client-id` | Same canonical name |
| Header value casing | `partner-01` → `Partner-01` | Do not auto-lowercase; reject/different MAC |
| Field name with invalid char | Space or control in name | Reject at parser/verifier |
| Value contains CRLF | Obs-fold/line injection | Reject before verification |
| Value contains LF | Newline injection | Reject |
| Value contains NUL/DEL | Control character | Reject |
| Value contains NBSP | Unicode whitespace outside ASCII profile | Reject |
| Quoted-string with SP | `"a  b"` when field does not support quoted-string | Reject, do not blindly collapse |
| Label all SP/HTAB | Collapses to empty | Reject because field is required |
| ID header with internal SP | `partner 01` | Reject per ID grammar |
| Duplicate header differing in casing | `X-Nonce` and `x-nonce` | Reject |
| Duplicate headers merged by proxy | Single comma-containing value | Reject if field does not support lists; test at gateway |
| Reorder headers | Same field set but different wire order | Same canonical header lines |
| Drop signed header | Missing `x-timestamp` or `x-client-id` | Reject |
| Client chooses signed-header list | Drops critical field from declared list | Reject per server policy |
| Change method/URI | Modify `POST`/query while keeping tag | MAC invalid |
| Change raw JSON body bytes | Alter amount or raw JSON spacing | Body digest and MAC differ |
| Gateway normalizes OWS | Changes SP/HTAB per signed grammar | Same canonical when truly equivalent |
| Gateway unfolds obs-fold | First layer accepted obsolete input | Tests must block before info is lost |
| HTTP/2 → HTTP/1.1 | Field names translated | Same canonical semantics or explicit rejection |
| Revoked key | Prefix/headers valid but inactive key | Reject authentication |
| Replay exact request | Valid MAC and already-used nonce | Replay store rejects |
| Replay store timeout | Uncertain whether nonce is fresh | Fail closed |
| Valid HMAC but unauthorized | Client accesses unauthorized resource/tenant | Authorization rejects |

### 9.1 Golden Test Vectors

Create a fixed vector set using a **test secret**:

```text
profile: request-hmac-header-ws-v1
mac: HmacSHA256
method: POST
raw_target: /v1/invoices?mode=commit
raw_body_bytes_hex: <test-body-hex>
received_signed_headers:
  Content-Type: "  application/json  "
  X-Client-Id: "partner-01"
  X-Key-Id: "partner-2026-11"
  X-Nonce: <test-nonce>
  X-Request-Label: "  monthly\t  invoices  "
  X-Timestamp: <test-timestamp>
expected_normalized_label: "monthly invoices"
expected_signed_header_names: content-type;x-client-id;x-key-id;x-nonce;x-request-label;x-timestamp
expected_canonical_utf8_hex: <exact-byte-sequence>
expected_hmac_hex: <32-byte-tag-in-hex>
expected_signature_base64url: <43-character-tag>
```

When running actual test vectors, placeholders must be replaced with **independently computed** bytes/tags. Tests for CRLF, duplicates, quoted-strings, and bad Unicode should be marked **expect rejection**, rather than fabricating fake "canonical values" just to compare HMAC.

### 9.2 Code Review Checklist

1. Does it recognize **exact SP/HTAB** instead of replacing all Unicode whitespace or `\s`?
2. Does it reject CR/LF, obs-fold, and control characters **before normalizing**?
3. Does it normalize **header names** to lowercase while preserving values under their own grammars?
4. Does it detect duplicate signed headers even when names differ in casing?
5. Does it clearly define which fields allow collapsing and which must be preserved/parser-specific?
6. Does the backend use the **exact verified value** instead of re-fetching the raw header?
7. Are signed-header names fixed/controlled by server policy and included in canonical bytes?
8. Does it sign method, path/query, body hash, client/key ID, audience, and timestamp/nonce per contract?
9. Does HMAC use a currently valid key, compare tag bytes safely, and block replay atomically?
10. Does the proxy/gateway preserve or reject duplicates/obs-fold before info is merged?
11. Does changing a canonical profile have a new version and migration plan?
12. After HMAC and nonce checks, are authorization and business idempotency still enforced?

## 10. Practice Exercises

**Exercise 1 — Implement collapse yourself:** Write a function accepting strings containing only graphic ASCII, SP, and HTAB, returning a string with edge-trimmed and collapsed SP/HTAB runs. Use tests: `"  a\t b  "`, `"\ta\t\tb\t"`, `"a"`, `"  "`. Explain why empty input is rejected by the API's header grammar even though the collapse function can return an empty string.

**Exercise 2 — Unsafe regex:** Test `replaceAll("\\s+", " ")` with CRLF, VT, and NBSP under different Java modes. Why should it not be used as a general definition for HTTP header canonicalization? Propose validation steps before normalization.

**Exercise 3 — Header semantics:** Given a header containing a quoted-string with two consecutive SPs, explain why collapsing can alter semantics. Design a grammar for a custom header such that collapsing is allowed and prove verifier/backend use the same result.

**Exercise 4 — Duplicate headers:** Send `X-Client-Id: partner-01` and `x-client-id: attacker` through a gateway. Test scenarios where the gateway keeps a list, comma-joins, or keeps only the last value. State where rejection must occur to avoid discrepancy between verifier and backend.

**Exercise 5 — HMAC:** Use `HeaderWhitespaceHmacDemo` to sign a request with a label containing tabs/spaces, verifying against a collapsed label. Then change one word in the label while keeping the old signature. Why is the first case still valid while the second is rejected?

**Exercise 6 — Gateway and replay:** Send an HTTP/2 request through a proxy to HTTP/1.1, comparing canonical header bytes with a test secret. Replay the exact request with a valid signature: prove collapse/HMAC alone does not detect replay, requiring a shared timestamp/nonce store.

**Exercise 7 — Version migration:** Suppose profile v1 signs raw field values and v2 collapses SP/HTAB in labels. Design a new version, test vectors, and verification policy so clients cannot optionally fall back to the old profile to bypass required fields.

## 11. Self-Check Questions

1. Which characters does this lesson's header collapse whitespace process? Does it process CR/LF or NBSP?
2. Why can't `trim()` or `\s+` regex be applied as a universal rule for all HTTP headers?
3. What is the difference between canonicalizing a header name and canonicalizing a header value?
4. Why do headers like `Authorization`, `Cookie`, or headers containing quoted-strings require dedicated grammars?
5. How must a request with two `X-Nonce` headers differing in field name casing be handled?
6. If a gateway already merged duplicate headers, can the verifier always reconstruct the original structure?
7. Why should the signed-header names list be signed and clients prevented from dropping required fields?
8. If the verifier collapses values while the backend processes raw values differently, what security flaw can arise?
9. Does collapsing whitespace help block an intact replayed request?
10. When rotating keys or changing canonical profiles, why must policy and version be checked?
11. Are a valid HMAC and nonce enough to prove the client has permission to execute the transaction?

**Remember:** *Collapse whitespace* is only **a conditional normalization** within header canonicalization. Under a controlled signing profile, edge SP/HTAB can be trimmed and internal SP/HTAB runs replaced by one SP, but **control characters/obs-fold must be rejected and per-header grammars validated**. Verifier, gateway, and backend must agree on header semantics, the signed field set, and canonical bytes. After HMAC verification, timestamp/nonce replay protection, key management, authorization, and business idempotency are still required.

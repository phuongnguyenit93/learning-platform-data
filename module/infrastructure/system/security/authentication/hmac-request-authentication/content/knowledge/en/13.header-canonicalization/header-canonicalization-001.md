# Header Name Lowercase: Normalizing Header Names When Signing HTTP Requests with HMAC

In HTTP, **header field names are case-insensitive**. Therefore, `X-Key-Id`, `x-key-id`, and `X-KEY-ID` are ways of writing **the same field name** in HTTP semantics. However, an HMAC function only accepts a **byte sequence**: if the client concatenates `X-Key-Id:...` into the canonical request while the server concatenates `x-key-id:...`, both sides will compute different MACs despite having the same shared secret, HTTP method, URI, and body.

**Header name lowercase** is a canonicalization rule that eliminates meaningless differences in **header names**: converting the name to ASCII lowercase before building the string to sign. This rule **does not mean** automatically changing uppercase/lowercase, stripping whitespace, or reordering **header values**. More importantly, it must be accompanied by policies on the **list of signed headers, duplicate headers, ordering, and trusted data sources**.

This lesson belongs to the **Header canonicalization** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. In this module, learners design HTTP authentication using **HMAC with a shared secret**, where the canonical request contains the method, URI, headers, or body according to a signing contract; verify signatures, prevent replay using timestamps/nonces, manage key rotation, test proxies/gateways, and distinguish authentication from authorization. Here, the primary focus is **header names in lowercase form** and the conditions required for that rule to genuinely protect the request.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the **case-insensitive** nature of HTTP header field names, distinguishing it from the **case-sensitive** nature of bytes in HMAC and many **header values**.
2. Normalize header names to **lowercase ASCII**, independent of locale and without modifying values outside the contract.
3. Construct the set of signed headers in a deterministic order; detect **duplicate header names after lowercasing** and reject ambiguous forms.
4. Analyze HTTP/1.1 versus HTTP/2/HTTP/3, pseudo-headers, `Host`/`:authority`, OWS, and transformations caused by proxies/gateways.
5. Write a Java 17 example using `javax.crypto.Mac`, handling multiple capitalization variants of header names and verifying the full HMAC-SHA256.
6. Place header canonicalization within the workflow of timestamp/nonce checks, key rotation, authorization, and end-to-end testing.

## 2. What Is a Header Field Name?

Example of an HTTP request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ

{"sku":"BK-42","quantity":2}
```

In the line `X-Key-Id: partner-a-202611`:

- `X-Key-Id` is the **header field name**.
- The `:` character separates the name and value in HTTP/1.1 syntax.
- `partner-a-202611` is the **value** of that field. This value can be a credential identifier that must match the registry exactly.
- Whitespace after the `:` belongs to HTTP representation syntax; how it is handled during canonicalization **must have its own rule**.

According to HTTP semantics, **field names are case-insensitive**. The following spellings have the same field name:

```http
X-Key-Id: partner-a-202611
x-key-id: partner-a-202611
X-KEY-ID: partner-a-202611
```

The three lines above are **not an example of sending all three in one request**. If they appear together, they are **multiple occurrences of the same field name**; for security fields like `x-key-id`, this lesson will **reject duplicates**, even when the values are identical.

### Comparing Names vs. Values

| Data | Can be lowercased for canonicalization? | Explanation |
| --- | --- | --- |
| `Content-Type` → `content-type` | **Yes**, in the **field name** part. | Header names are case-insensitive. |
| `X-Key-ID` → `x-key-id` | **Yes**, in the **field name** part. | `ID` in the **name** is just characters of the field name. |
| `partner-A-202611` → `partner-a-202611` | **No**, unless the credential contract specifies so. | This is a **key ID value**; changing case may select a different credential. |
| `X-Nonce` → `x-nonce` | **Yes**, in the **field name** part. | Preserve the nonce in the value part. |
| `AbCd_9+/==` (signature/Base64 value) | **No**. | Base64 is case-sensitive; changing case produces different bytes. |
| `"order-42-v7"` (`If-Match` value) | **No**. | ETag is an opaque token; must not be arbitrarily transformed. |
| `Content-Type: Application/JSON` | **Do not automatically lowercase the entire value**. | Some value syntaxes have their own case-insensitive rules, but canonical contract V1 may require exact `application/json` and reject other forms. |

**Principle:** Distinguish between **normalizing header names according to HTTP syntax** and **normalizing values according to each specific header**. You cannot apply the same lowercase function to both.

## 3. Why Does Lowercasing Header Names Make HMAC Stable?

Suppose the client and server share the same secret and the message has one header line:

```text
X-Key-Id:partner-a-202611
```

```text
x-key-id:partner-a-202611
```

The two strings have different bytes (`X` and `x` have different byte codes); HMAC-SHA256 will produce two different tags. However, according to HTTP, they represent the same field name, so being rejected solely because of name capitalization is an unnecessary compatibility failure.

With the ASCII lowercase rule, both sides produce the same form:

```text
x-key-id:partner-a-202611
```

This rule must be applied **before concatenating headers into the canonical request**. Basic steps:

1. A trusted HTTP parser provides each **field name** and **field value** already parsed according to syntax.
2. Validate that the field name is valid according to HTTP token grammar; the name must not contain whitespace, `:`, or control characters.
3. Convert **only the name** to lowercase ASCII; this canonical name is used as the field lookup key.
4. Detect required fields that are missing or appear **multiple times under any capitalization**.
5. Validate the **value** against its specific contract (length, character set, format, OWS, CR/LF).
6. Concatenate the `lowercase-name:value` pairs into the canonical request in the **published fixed order**, then UTF-8 encode and compute the HMAC.

### Choosing a Safe Way to Lowercase

HTTP field names are defined using the ASCII token character set; arbitrary Unicode transformations should not be used to accept invalid names. You can do one of two things:

- Validate that the name contains only HTTP `tchar` characters, then apply `name.toLowerCase(Locale.ROOT)`.
- Or directly convert each ASCII character `A`–`Z` to `a`–`z`; preserve other ASCII token characters and **reject** input outside the token grammar.

Why not use `toLowerCase()` with no arguments? It depends on the JVM's **default locale**. With a locale that has special casing rules, such as Turkish, the character `I` can turn into a non-ASCII Unicode character, causing canonical bytes to differ across environments. Use `Locale.ROOT` after ASCII validation, or use explicit ASCII lowercasing, to avoid this bug.

## 4. How Do HTTP/1.1, HTTP/2, and HTTP/3 Differ?

| Protocol | Header name rule | Impact on canonical request |
| --- | --- | --- |
| **HTTP/1.1** | Field names are case-insensitive; on the wire they can be written `X-Key-Id` or `x-key-id`. | The canonicalizer lowercases the name after the parser reads it, not treating case differences as different names. |
| **HTTP/2** | Field names **must use lowercase** when encoded in HTTP/2; uppercase names make the message malformed. Has pseudo-headers like `:method`, `:path`, `:authority`. | The gateway must reject invalid messages at the HTTP/2 layer; the HMAC contract uses valid field values and pseudo-headers per clear rules. |
| **HTTP/3** | Field names on HTTP/3 also use lowercase and have related pseudo-headers. | Semantics must be preserved when the gateway translates between HTTP/3 and HTTP/1.1. |

The mandatory lowercase header names in HTTP/2/3 **do not replace** the HMAC contract. An HTTP/1.1 request can still reach the gateway, and the server still needs to build stable canonical bytes. Conversely, the server must not "repair" a malformed HTTP/2 message with uppercase names and bypass protocol validation.

### Regular Headers vs. Pseudo-Headers

`:method` and `:path` are **pseudo-headers** in HTTP/2/3, not ordinary field names that a client can fabricate under the name `:method` in HTTP/1.1. The HMAC contract must specify that the method and request target are obtained from **trusted HTTP components**, not from an arbitrary header with a similar name.

`Host` in HTTP/1.1 and `:authority` in HTTP/2/3 can relate to host/virtual routing. If the host determines the tenant or resource, a signing protocol must bind the **trusted authority** or appropriate audience using explicit rules. Lowercasing only the **name** `host` does not determine how to normalize the **host value**, port, IDN, or TLS termination.

In the V1 example in this lesson, the canonical request contains a fixed audience `orders-api-prod` and the gateway verifies that host/authority is routed to the correct service before authentication. If a single secret is used across multiple hosts with different semantics, the signing contract must be extended to protect the meaningful host/authority, rather than relying on name lowercasing to prevent cross-service replay.

## 5. Signed Header List and Canonical Order

To prevent security-impacting header modifications from keeping a signature valid, the protocol should **explicitly list the signed headers**. The illustrative **HMAC-SHA256-V1** contract for the `POST /v1/orders` endpoint uses:

| Canonical lowercase name | Expected value in example | Why sign it? |
| --- | --- | --- |
| `content-type` | `application/json` | Binds the signature to how the request body is interpreted. |
| `x-key-id` | `partner-a-202611` | Binds the request to the credential version used to look up the secret. |
| `x-timestamp` | `2026-11-28T02:00:00Z` | Prevents attackers from altering the timestamp while keeping the tag. |
| `x-nonce` | `Zq8DxKtUokcwPGNj3d_yvQ` | Prevents attackers from altering the nonce while keeping the tag; supports replay protection. |

This lesson chooses a **fixed order** for the signed fields:

```text
content-type
x-key-id
x-timestamp
x-nonce
```

This is a decision of protocol V1; lexicographic order could also be chosen if specified by the contract, but **each client must not choose its own order**. The appearance order on the HTTP wire **does not determine** the order in the V1 canonical request.

The **signature header** `X-Signature` is validated for format and uniqueness, but does not itself appear in the signed data: signing it would create a circular dependency. Therefore, the signed header set and the headers requiring validation do not have to be identical sets.

### Case and Order Example

Two requests (assuming all other parts are completely identical) must produce the **same canonical header block**:

```http
Content-Type: application/json
X-Key-ID: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
```

```http
x-NONCE: Zq8DxKtUokcwPGNj3d_yvQ
x-timestamp: 2026-11-28T02:00:00Z
content-TYPE: application/json
x-key-id: partner-a-202611
```

Both produce the same block:

```text
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
```

**Note:** Lowercasing header names and fixed ordering are two **separate** rules. If the value of `x-key-id` or `x-nonce` changes, the MAC must change even though the name remains the same.

## 6. Duplicate Headers, OWS, and Ambiguous Values

A security contract cannot simply run `toLowerCase()` and call it done. Consider this request:

```http
X-Key-Id: partner-a-202611
x-key-id: partner-b-202611
```

These two lines are a **duplicate of the same header name**, not two independent credentials. If the gateway picks the first value while the backend takes the last value, the system could authenticate one client but execute under another identity.

### Why Can a Standard Map Hide Duplicates?

The following Java snippet is **unsuitable** as evidence that a header is not duplicated:

```java
// WRONG if the source has already been converted to a map before checking duplicates:
Map<String, String> receivedHeaders = requestAsMap;
// "X-Key-Id" and "x-key-id" may become two different keys
// or one key overwrites the other, depending on how the map is built.
```

Even `TreeMap<>(String.CASE_INSENSITIVE_ORDER)` can **overwrite** a value when two names differ only in case, losing evidence that the client sent a duplicate. You should use a list of **individual field occurrences** or an HTTP API that allows detecting multiple values **before** converting into a canonical map.

Some headers are permitted by HTTP to be represented as multiple field lines or a comma-separated list. However, **not all headers share the same combination rules**. For V1 security fields such as `x-key-id`, `x-timestamp`, `x-nonce`, and `x-signature`, the simple policy is **requiring exactly one occurrence**, without comma-joining or "taking first/last". If the HTTP framework already merged duplicates into a single string without allowing origin detection, duplicates must be detected and rejected earlier at the gateway/parser.

### OWS (Optional Whitespace)

In HTTP/1.1, OWS is typically a horizontal space or tab at grammar-permitted positions. For example:

```http
X-Key-Id: partner-a-202611
X-Key-Id:    partner-a-202611
```

If layer A strips OWS while layer B keeps different strings, verification may fail. The contract must clearly state how to handle it: **trim OWS once as defined** before signing, or **reject** representations not matching the allowed form. The V1 example in this lesson chooses **canonical values with no leading/trailing whitespace**, and the adapter must make that check meaningful at ingress. Do not silently `trim()` all values, especially values where whitespace is significant.

### Header Names with Whitespace, CR/LF, or obs-fold

Strings like `X-Key-Id : value` (space before the colon) or newlines inside names/values must not be "fixed" with a lowercase function. **Header injection, HTTP request smuggling, and obsolete line folding (obs-fold)** issues must be properly handled by the HTTP parser/gateway, typically by rejecting non-conforming forms. An application-layer canonicalizer **does not replace** safe HTTP parsing/framing.

### Which Values Can Be Canonicalized?

Handling depends on the specific field. For instance, a media type has some components defined as case-insensitive, whereas key ID, nonce, ETag, and Base64 can be case-sensitive. For simplicity, V1 requires exact `Content-Type: application/json` for the **value after the adapter handles HTTP syntax**. If you want to accept `Application/JSON`, you must specify how to normalize **media type values** separately and test it; do not lowercase all values.

## 7. Canonical Request V1 with Lowercase Header Names

Sample HTTP request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-ID: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_HMAC>

{"sku":"BK-42","quantity":2}
```

The canonical request built per the V1 contract, with lowercase header names:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<LOWERCASE_HEX_SHA256_OF_RAW_BODY>
```

The body digest line is the **SHA-256 of the raw body bytes**, not an HMAC; it is included in the canonical request to be signed. The `<...>` strings are placeholders that must be replaced with the actual digest; `X-Signature` is also a placeholder rather than a valid signature.

Byte rules:

1. The first two lines are exactly `HMAC-SHA256-V1` and audience `orders-api-prod`.
2. Method is exactly `POST`; request target is exactly `/v1/orders` at the trusted verification point.
3. Signed headers appear **once per field**, formatted as `lowercase-name:value` **with no space after `:`**, in the published order.
4. Header values must satisfy their respective contracts, without applying `toLowerCase` to values.
5. Body digest is written in lowercase hex, from the **actual received body bytes**; do not parse/re-serialize JSON.
6. Use `\n` (LF) to join lines, **with no trailing LF**, then UTF-8 encode the canonical string.
7. The client computes `HMAC-SHA256(secret, canonicalBytes)`, takes the **full 32 bytes**, and encodes them in standard padded Base64 with the prefix `v1=`.

If the client chooses `x-key-id` while the server sees `X-Key-Id`, both sides still produce the line `x-key-id:...`. If a value changes, even `partner-a` → `partner-A`, the old signature is no longer valid.

## 8. Java 17: Canonical Lowercase, Blocking Duplicates, Computing HMAC

The example below uses Java 17 and JCA. To focus on header names, it applies to **a single illustrative endpoint**: `POST /v1/orders`, `Content-Type` must be exact `application/json`, and security fields must appear exactly once. Fields outside the signed list are allowed to exist if the HTTP adapter parsed them properly, but have no effect on the V1 canonical string.

**Important:** `List<Header>` in the example represents **field occurrences after a trusted HTTP parser has parsed them**, before being mapped or merged in a way that loses duplicates. In production, they must be obtained from an API/adapter capable of distinguishing duplicates or blocked at ingress. If the framework has already erased duplicate evidence, this Java class cannot recover it on its own.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.HashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HeaderNameLowercaseHmacV1 {
    private static final String ALG = "HmacSHA256";
    private static final String PREFIX = "v1=";
    private static final Set<String> TRACKED = Set.of(
            "content-type", "x-key-id", "x-timestamp",
            "x-nonce", "x-signature");

    private HeaderNameLowercaseHmacV1() {}

    public record Header(String name, String value) {}
    public record Request(
            String method, String rawTarget,
            List<Header> headers, byte[] rawBody) {}

    private static boolean tokenChar(char c) {
        return (c >= 'A' && c <= 'Z')
                || (c >= 'a' && c <= 'z')
                || (c >= '0' && c <= '9')
                || "!#$%&'*+-.^_\u0060|~".indexOf(c) >= 0;
    }

    /** Lowercase ONLY the ASCII field name, DO NOT modify the field value. */
    public static String lowerName(String name) {
        if (name == null || name.isEmpty()) {
            throw new IllegalArgumentException("Missing header field name");
        }
        StringBuilder result = new StringBuilder(name.length());
        for (int i = 0; i < name.length(); i++) {
            char c = name.charAt(i);
            if (!tokenChar(c)) {
                throw new IllegalArgumentException("Invalid field name");
            }
            result.append((c >= 'A' && c <= 'Z')
                    ? (char) (c + ('a' - 'A')) : c);
        }
        return result.toString();
    }

    /** Detect duplicates even when the same header has different capitalization. */
    private static Map<String, String> trackedValues(List<Header> headers) {
        if (headers == null) {
            throw new IllegalArgumentException("Missing headers");
        }
        Map<String, String> result = new HashMap<>();
        for (Header header : headers) {
            if (header == null || header.value() == null) {
                throw new IllegalArgumentException("Invalid header");
            }
            String lower = lowerName(header.name());

            // The HTTP parser must still block obs-fold/request smuggling earlier.
            if (header.value().indexOf('\r') >= 0
                    || header.value().indexOf('\n') >= 0) {
                throw new IllegalArgumentException("Unsafe header value");
            }

            if (TRACKED.contains(lower)) {
                // V1 requires ASCII without OWS for selected values.
                for (int i = 0; i < header.value().length(); i++) {
                    char c = header.value().charAt(i);
                    if (c < 0x21 || c > 0x7e) {
                        throw new IllegalArgumentException(
                                "Noncanonical signed header value");
                    }
                }
                if (result.putIfAbsent(lower, header.value()) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate signed/security header");
                }
            }
        }
        return result;
    }

    private static String required(Map<String, String> headers, String name) {
        String value = headers.get(name);
        if (value == null || value.isEmpty()) {
            throw new IllegalArgumentException("Missing signed header: " + name);
        }
        return value;
    }

    public static byte[] canonicalBytes(Request request)
            throws GeneralSecurityException {
        if (request == null || !"POST".equals(request.method())
                || !"/v1/orders".equals(request.rawTarget())
                || request.rawBody() == null || request.rawBody().length > 65536) {
            throw new IllegalArgumentException("Unsupported request");
        }

        Map<String, String> fields = trackedValues(request.headers());
        String type = required(fields, "content-type");
        String keyId = required(fields, "x-key-id");
        String timestamp = required(fields, "x-timestamp");
        String nonceText = required(fields, "x-nonce");

        if (!"application/json".equals(type)
                || !keyId.matches("[A-Za-z0-9_-]{1,80}")
                || !timestamp.matches(
                    "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                    + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Invalid signed header value");
        }
        try {
            Instant.parse(timestamp); // Parse only, clock skew not checked yet.
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("Invalid timestamp", ex);
        }

        // 128-bit nonce encoded in Base64URL without padding.
        try {
            byte[] nonce = Base64.getUrlDecoder().decode(nonceText);
            if (nonce.length != 16
                    || !Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(nonce).equals(nonceText)) {
                throw new IllegalArgumentException("Invalid nonce");
            }
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid nonce", ex);
        }

        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(request.rawBody()));
        String canonical = String.join("\n",
                "HMAC-SHA256-V1",
                "orders-api-prod",
                request.method(),
                request.rawTarget(),
                "content-type:" + type,
                "x-key-id:" + keyId,
                "x-timestamp:" + timestamp,
                "x-nonce:" + nonceText,
                "sha256:" + bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        // Provisioning rule of the example API, not a mandatory JCA length.
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException("Invalid HMAC credential");
        }
        Mac mac = Mac.getInstance(ALG);
        mac.init(new SecretKeySpec(secret, ALG));
        return mac.doFinal(canonical);
    }

    public static String sign(byte[] secret, Request unsigned)
            throws GeneralSecurityException {
        return PREFIX + Base64.getEncoder().encodeToString(
                hmac(secret, canonicalBytes(unsigned)));
    }

    public static boolean verify(byte[] activeSecret, Request received)
            throws GeneralSecurityException {
        if (received == null) {
            return false;
        }
        // Retrieve signature through the same lowercasing and duplicate check.
        Map<String, String> values = trackedValues(received.headers());
        String header = values.get("x-signature");
        if (header == null || !header.startsWith(PREFIX)) {
            return false;
        }
        String encoded = header.substring(PREFIX.length());
        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(encoded);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (supplied.length != 32
                || !Base64.getEncoder().encodeToString(supplied)
                        .equals(encoded)) {
            return false;
        }

        byte[] expected = hmac(activeSecret, canonicalBytes(received));
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args) throws Exception {
        byte[] testKey = new byte[32]; // Used only as test data.
        Arrays.fill(testKey, (byte) 0x5a);
        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);

        List<Header> mixed = List.of(
                new Header("Content-Type", "application/json"),
                new Header("X-Key-ID", "partner-a-202611"),
                new Header("X-Timestamp", "2026-11-28T02:00:00Z"),
                new Header("X-Nonce", "Zq8DxKtUokcwPGNj3d_yvQ"));
        Request unsigned = new Request("POST", "/v1/orders", mixed, body);
        String signature = sign(testKey, unsigned);

        List<Header> receivedHeaders = new ArrayList<>(mixed);
        receivedHeaders.add(new Header("x-signature", signature));
        Request received = new Request(
                "POST", "/v1/orders", receivedHeaders, body);
        if (!verify(testKey, received)) {
            throw new AssertionError("Valid request rejected");
        }

        // Same HTTP fields, reversed order and changed name capitalization:
        Request differentlyCased = new Request(
                "POST", "/v1/orders", List.of(
                    new Header("X-NONCE", "Zq8DxKtUokcwPGNj3d_yvQ"),
                    new Header("x-tIMESTAMP", "2026-11-28T02:00:00Z"),
                    new Header("content-TYPE", "application/json"),
                    new Header("x-key-id", "partner-a-202611"),
                    new Header("X-Signature", signature)), body);
        if (!verify(testKey, differentlyCased)) {
            throw new AssertionError("Header name case changed the MAC");
        }

        // Changed VALUE: must not lowercase/normalize values to match.
        Request changedValue = new Request(
                "POST", "/v1/orders", List.of(
                    new Header("content-type", "application/json"),
                    new Header("x-key-id", "partner-B-202611"),
                    new Header("x-timestamp", "2026-11-28T02:00:00Z"),
                    new Header("x-nonce", "Zq8DxKtUokcwPGNj3d_yvQ"),
                    new Header("x-signature", signature)), body);
        if (verify(testKey, changedValue)) {
            throw new AssertionError("Tampered header value accepted");
        }

        // Case-insensitive duplicate must be rejected, not taking first/last.
        List<Header> dup = new ArrayList<>(receivedHeaders);
        dup.add(new Header("x-key-id", "partner-a-202611"));
        try {
            verify(testKey, new Request("POST", "/v1/orders", dup, body));
            throw new AssertionError("Duplicate security header accepted");
        } catch (IllegalArgumentException expected) {
            // Correct policy: duplicate despite different case.
        }
        System.out.println("Header canonicalization checks passed");
    }
}
```

### Meaning of the Steps in the Code

- `lowerName` only converts `A`–`Z` to `a`–`z`, rejecting characters not belonging to HTTP field-name tokens. It is locale-independent.
- `trackedValues` processes **each field occurrence** from the adapter, checking for duplicates **after lowercasing**; values are not forced to lowercase.
- Canonical headers are concatenated in a **fixed order**, not the order received on the network. Thus `X-Key-ID` and `x-key-id` when appearing **individually** produce the same MAC, regardless of header positions on the wire.
- The `x-signature` header is checked for uniqueness but is not included in `canonicalBytes`. Adding a second signature with different casing is rejected.
- `MessageDigest.isEqual` compares raw HMAC bytes after Base64 decoding; the full tag must be **32 bytes** long.
- The example requires production secrets ≥32 bytes due to **provisioning policy**, not because every JCA provider requires HMAC keys of this length.

**Boundaries of the code:** this is the core part for learning header canonicalization, **not full production middleware**. It assumes the HTTP adapter has validated request-line/framing structure, preserved the occurrence count of controlled headers, and that the provided values carry wire semantics. An HTTP API might strip OWS or merge headers automatically; if so, the gateway must block ambiguity before data reaches the Java class. The code does not yet prove the nonce is truly random, check freshness against a clock, record the nonce in a store, look up a credential registry, or perform business authorization checks.

## 9. Integrating with Java Servlets, Frameworks, and Gateways

In Java web applications, APIs like `HttpServletRequest.getHeader("X-Key-Id")` typically support case-insensitive name lookup. However, that **does not guarantee** duplicates are handled according to the security contract.

Incorrect example:

```java
// Fetching a single value to sign: may miss duplicates with different casing
// or field lines already combined by the container.
String keyId = request.getHeader("X-Key-Id");
```

You must verify the exact behavior of the HTTP container regarding:

1. How the parser handles field names with different casings.
2. `getHeaders(name)`, the list of field values, and its ability to preserve **each individual occurrence**.
3. Whether duplicate headers are comma-joined or if the first/last value is chosen.
4. Whether OWS normalization/trimming or CRLF/obs-fold removal occurs before the security filter runs.
5. How HTTP/2/3 pseudo-headers and HTTP/1.1 `Host` are mapped across the gateway.
6. Filter/middleware ordering: verification must rely on the exact same values that routing and business logic will use.

If the container does not allow reliable duplicate detection, **place the check earlier at the gateway/ingress**. Do not use a merged header map as evidence that a request is safe. Also do not trust a header like `X-Authenticated-Client` sent by an external client: the gateway must strip it and only pass the verified principal over a trusted internal channel.

### Protocol Translation Cases

Suppose an HTTP/1.1 client sends `X-Key-ID`, and an HTTP/2 proxy converts it to `x-key-id`. This is a change in **name spelling** consistent with HTTP semantics; V1 name lowercasing keeps the signature unchanged, provided the **value is unchanged**, field occurrences adhere to policy, and canonical method/URI/body also remain unchanged.

Conversely, if the proxy merges two `x-key-id` headers into one, reorders values of a list-like header, trims/normalizes values outside the contract, or alters the raw URI, lowercasing the name alone cannot rescue verification. Integration tests through the exact proxy and HTTP versions used in deployment are necessary.

## 10. Replay Protection: Timestamp and Nonce Are Signed Headers

The two fields `x-timestamp` and `x-nonce` are ideal examples showing that **lowercasing names does not reduce the requirement to protect values**.

- `X-Timestamp` or `x-timestamp` both canonicalize to the name `x-timestamp`.
- The value `2026-11-28T02:00:00Z` is preserved, parsed in an agreed UTC format, and checked against a window (e.g., ±300 seconds).
- `X-Nonce` or `x-nonce` both canonicalize to `x-nonce`.
- The nonce value must be generated by a cryptographically secure random number generator (e.g., 128 bits, unpadded Base64URL), signed over its **exact bytes**, and used only once for the corresponding credential.

After verifying the MAC, the server claims `(keyId, nonce)` using an **atomic** operation in a nonce store shared across instances before executing business logic. With a ±5-minute window, a timestamp 5 minutes ahead of the server can remain valid for up to roughly **10 minutes from the earliest receipt time**. Therefore, the nonce must be retained until `timestamp + window` is no longer valid, plus a safety margin; a fixed 5-minute TTL from receipt time may be insufficient.

If the nonce store fails and the endpoint requires replay protection, the system must **fail closed**. Having a valid HMAC does not automatically prevent replaying the same request; lowercasing header names is unrelated to nonce freshness.

When a client retries an order-creation operation, it needs a fresh timestamp/nonce and must recompute the signature. To prevent duplicate business side effects, also use an **idempotency key** or deduplication policy; if the idempotency header affects processing decisions, it must also belong to the signed header set in the corresponding contract version.

## 11. Key Rotation and Distinguishing Authentication from Authorization

The header `X-Key-Id` can be written as `x-key-id` on the wire without changing name meaning; however, the **`keyId` value must select the right secret**.

| Key ID | Credential | Secret | Status |
| --- | --- | --- | --- |
| `partner-a-202611` | Client `partner-a` | Secret A | ACTIVE during overlap period. |
| `partner-a-202702` | Client `partner-a` | Secret B | New ACTIVE. |
| `partner-a-202608` | Client `partner-a` | Revoked | REVOKED; reject. |

The server uses **one** secret per `keyId`, without trying all keys when the MAC fails. When a key is revoked, gateways/caches must update status promptly. Lowercasing the **name** `X-Key-ID` does not permit lowercasing or altering the key ID **value**. If a new key ID differs by only one uppercase character, registry policy must define whether it is a different credential; do not guess from header name spelling.

### Authentication vs. Authorization

- **Authentication:** a request with a validly looked-up `x-key-id`, an HMAC signature verified over method, raw target, signed headers, and raw body digest, plus valid timestamp/nonce.
- **Authorization:** whether the authenticated principal `clientId` has permission to invoke the corresponding method, resource, tenant, and business operation.

For example, `partner-a` validly signs `POST /v1/orders` but lacks the `orders:create` permission: authentication may succeed, **authorization must deny**. Do not use an unverified `X-Key-Id` to grant permissions; and do not treat any `X-Authenticated-Client` field from an external network as a trusted principal.

## 12. Header Name Lowercase Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| `X-Key-Id`, `x-key-id`, and `X-KEY-ID` sent **individually** with the same value. | Produces the same canonical name `x-key-id`, same signature if other parts match. |
| Headers appear in a different order on the wire. | Canonical signed-header order stays fixed, MAC unchanged. |
| Changing capitalization of **value** `partner-a-202611` to `partner-A-202611`. | Old MAC mismatches or registry rejects credential per contract. |
| `Content-Type` and `content-type` appear together. | Reject duplicate per V1 policy. |
| `X-Key-ID` and `x-key-id` appear together with **different values**. | Reject before using value to bind principal. |
| Two `X-Signature` headers or `X-Signature` + `x-signature`. | Reject duplicate; do not pick first/last. |
| Header name contains whitespace, `:`, or Unicode characters outside token grammar. | HTTP parser/canonicalizer rejects; do not lowercase and repair. |
| Value has CR, LF, or obs-fold, or OWS violating policy. | Reject at parser/ingress; do not accept header injection. |
| `content-type:Application/JSON` instead of `application/json`. | V1 rejects because value policy requires exact form. |
| `X-Nonce` renamed to `x-nonce` keeping the value. | MAC unchanged; still must check freshness and nonce store. |
| Nonce value changed while keeping signature. | MAC mismatch. |
| Timestamp too old/too far in future despite valid MAC. | Reject per freshness window. |
| Replaying the same nonce to two gateways concurrently. | Atomic claim allows at most one request to proceed. |
| Key ID is REVOKED or belongs to a different audience. | Reject, do not try another secret. |
| HTTP/2 client sends header name with uppercase letters. | HTTP/2 layer rejects malformed message. |
| Gateway HTTP/1.1 → HTTP/2 converts name to lowercase while preserving value. | V1 verifies if other parts are unchanged and duplicates are controlled. |
| Proxy merges/combines duplicate fields before verifier receives them. | Tests must detect and block at ingress; do not rely on a map that lost original data. |
| Valid HMAC but client lacks permission to create orders. | Authentication may succeed, authorization denies. |

For cross-language testing, maintain a **test vector** containing test secret bytes, HTTP method, raw target, list of field occurrences, canonical lowercase name/value, signed-header order, raw body bytes, body digest, canonical UTF-8 string, hex MAC output, and Base64 signature. Do not use production secrets in test vectors or logs.

## 13. Practice Exercises

### Exercise 1 — Same Name or Two Names?

In the same request, there are:

```http
X-Key-Id: partner-a-202611
x-key-id: partner-a-202611
```

Should they be collapsed into one entry in a `Map` and verified normally?

**Answer hint:** No. These are **two occurrences of the same field name** according to HTTP. V1 policy requires exactly one occurrence for security fields, so it must be rejected. Merging into a map before checking erases duplicate evidence.

### Exercise 2 — Why Is Lowercasing Values a Bug?

A client sends `X-Key-Id: Partner-A` but the server converts the entire line to `x-key-id:partner-a` to canonicalize. What is the risk?

**Answer hint:** The server altered the key ID **value**, which could select a different secret/credential. Lowercasing may only be applied to the **header name**; values must follow their own contract and may be case-sensitive.

### Exercise 3 — Does HTTP/2 Still Need Canonical Header Names?

A gateway receives an HTTP/2 request with header names already lowercased, then translates to HTTP/1.1 and the backend builds the HMAC from `Content-Type`. The client signed `content-type`. Can a mismatch occur?

**Answer hint:** Yes, if the backend puts the raw name `Content-Type` instead of canonical lowercase into the string to sign. HTTP/2 mandates lowercase on the wire, but all parties must still use the same canonicalization contract when signing/verifying.

### Exercise 4 — Signed Header Order vs. Wire Order

The client sends `X-Nonce` before `Content-Type`. The server receives `Content-Type` before `X-Nonce` because a proxy reordered them. Should wire order be used to build the canonical request?

**Answer hint:** No under V1. The contract mandates the fixed canonical order `content-type`, `x-key-id`, `x-timestamp`, `x-nonce`. Wire order does not alter the signature if each value remains intact and there are no duplicates.

### Exercise 5 — Is Different Header Casing Enough to Prevent Replay?

An attacker captures a validly signed request containing `X-Nonce: ...`, then replays it with the name `x-nonce` and the same value. If the HMAC is valid, should the system execute the business operation a second time?

**Answer hint:** No. Both names canonicalize to the same `x-nonce`, and the **nonce value has not changed**. The atomic nonce store must detect reuse and reject the request, even though the HMAC is valid.

## 14. Implementation Checklist and Summary

Before deploying HMAC header canonicalization to production:

- [ ] Clearly defined the list of **signed headers** and canonical order per **protocol version**.
- [ ] Field names are validated as HTTP tokens and deterministically **ASCII** lowercased, independent of locale.
- [ ] Lowercase **only names**, never auto-modify **values**; each value has an explicit policy.
- [ ] Detect duplicates **case-insensitively** before data is merged into a map, especially `keyId`, timestamp, nonce, and signature.
- [ ] Signed header values have OWS, CR/LF, obs-fold, and invalid forms handled according to the contract at ingress.
- [ ] Method, raw URI/path/query, body bytes, authority/audience, and header values share the same meaning at the verifier and backend.
- [ ] HTTP/1.1, HTTP/2/3, and proxies/gateways translate header names per rules without dropping duplicates or altering values outside the contract.
- [ ] HMAC uses the secret of an ACTIVE key ID, full tags are compared safely; credentials are never written to logs.
- [ ] Timestamp/nonce are signed and checked for replay via a shared store; key rotation has a revocation policy.
- [ ] Identity is established only after authentication; resource/tenant/scope still require separate authorization.
- [ ] Unit tests with test vectors and **integration tests through the real HTTP stack** are present, not just calling `toLowerCase` on a sample string.

**Key takeaway:** *Header name lowercase* is an **HTTP field name** normalization step that ensures variants like `X-Key-Id`, `x-key-id`, and `X-KEY-ID` yield the same `x-key-id` name in the canonical request. Lowercasing alone does not solve **duplicate headers**, **OWS**, **header values**, **proxy rewrites**, **replay**, or **authorization**. A secure contract must specify **which fields are signed, signing order, value validation, and the boundary where the request is interpreted**.

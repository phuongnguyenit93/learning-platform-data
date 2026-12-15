# Canonicalization contract: testing the HMAC request canonicalization contract

## 1. Why is canonicalization a contract that requires testing?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the HTTP client signs requests using **HMAC with a shared secret**, while the verifier uses the same secret to recompute the MAC. HMAC only verifies the integrity of the **exact byte sequence fed into the MAC**; if client and server construct that sequence differently by even a single byte, a valid client signature will be rejected.

A request passing through an SDK, CDN, WAF, gateway, reverse proxy, Servlet container, or Reactor Netty can be transformed before reaching the verifier. For example, a gateway may rewrite paths, sort queries, translate HTTP/2 to HTTP/1.1, merge headers, or decompress the body. Every transformation can cause client and server to construct two different canonical requests.

A **canonicalization contract** is a versioned rule set defining **exactly which bytes are signed and how to construct those bytes**. **Contract testing** independently verifies that every producer (SDK/client) and consumer (gateway/verifier/backend) implements those rules identically, even across changes in programming language, framework, network infrastructure, or version.

This lesson belongs to the **Contract testing** chapter; its contents tie together all module objectives: method, URI, signed headers/body; shared secret/key ID; timestamp/nonce anti-replay; key rotation; proxy/gateway; and separating **authentication** from **authorization**.

### Issues to catch

- Client and server handle `%2F`, `%2f`, or `/` differently.
- Proxy reorders query `a=1&b=2` to `b=2&a=1` when the contract forbids it.
- A JSON library re-serializes the body, altering the signed bytes.
- A header has two values or whitespace, and each side selects a different value.
- HTTP/2 `:path` and Servlet `getRequestURI()` do not share the same representation.
- Gateway verifies before rewriting, while backend verifies against the internal target.
- Version V2 changes the canonicalization algorithm without an explicit migration contract.
- Positive tests share the same buggy helper in both signer and verifier, so tests still PASS.

**Principle:** interoperability failures cannot be fixed by "trying a few canonicalizations" until a signature matches. A verifier must select **exactly one published contract for the request** and enforce that contract's rules strictly.

## 2. Distinguishing HTTP semantic equivalence from byte equality

Two HTTP requests may carry identical meaning at the application layer yet still differ in their HMAC over canonical bytes.

| Variant A | Variant B | Possibly semantically equivalent in business logic? | Outcome under raw-byte contract |
| --- | --- | --- | --- |
| `/orders?a=1&b=2` | `/orders?b=2&a=1` | Yes, depending on the application | Different bytes |
| `%2F` | `%2f` | May decode to the same character | Different bytes |
| `x=a+b` | `x=a%20b` | May share form interpretation | Different bytes |
| `{"a":1,"b":2}` | `{"b":2,"a":1}` | Usually yes | Different body hash |
| Empty body | Body `{}` | May represent same default object | Different digest |
| `LF` | `CRLF` | May represent same text | Different digest |
| Header name `Content-Type` | `content-type` | Equivalent per HTTP | Canonicalizes identically if contract lowercases names |
| Header value with leading/trailing OWS | Value without OWS | Equivalent per HTTP rules | Depends on whether contract trims OWS |
| `application/json` | `application/json; charset=utf-8` | May share media type | Different under illustrative V1 contract |

Do not blindly apply `URLDecoder` to a raw query: it can turn `+` into a space or alter percent-encoding. Similarly, `URI.normalize()` or parse-and-reserialize URL helpers can discard information that needs to be signed.

There are two valid protocol families:

1. **Raw representation signing:** sign the raw request-target and raw body at a fixed trust boundary, alongside specifically normalized headers.
2. **Semantic canonicalization:** define an algorithm converting semantically equivalent representations into a single canonical representation (e.g., sorted queries, Unicode/JSON canonicalization).

This lesson uses a **raw-byte-oriented V1 contract** so boundaries remain clear. You can design the second family, but you must rigorously specify duplicate queries, JSON numbers, Unicode, percent-encoding, and all edge cases; never rely on "default library behavior".

## 3. Trust boundaries: at what point is a request signed?

~~~mermaid
flowchart TD
    C["Client SDK signs HTTP request"] --> G["Public Gateway / Proxy"]
    G --> R["Routing / URI rewrite / body transformation"]
    R --> S["Spring MVC or WebFlux verifier"]
    G -. "May verify HMAC at edge" .-> E["Gateway authentication decision"]
    E --> A["mTLS + signed internal assertion"]
    A --> S
    S --> P["Principal + Authorization"]
    P --> B["Business handler"]
~~~

Lock down **one** of two models:

**A. Verifier at backend.** The contract specifies which raw target the backend receives; the gateway must preserve the signed information or pass original metadata over an **authenticated channel**, after stripping forged client-sent headers. The backend must never read a client-supplied `X-Original-URI` from the Internet as a trusted target.

**B. Verifier at gateway.** The gateway verifies the canonical request **before or at the designated transformation point**, then issues internal proof to the backend. The backend must verify gateway identity (e.g., mTLS), issuer, audience, expiration, method/route/body binding, and authorization; never trust plaintext `X-Authenticated-Client` alone.

Test suites must specify the **measurement/verification authority**. Do not call a backend 403 due to missing permissions a "canonicalization mismatch"; authentication and authorization have distinct outcomes.

## 4. Illustrative HMAC-REQUEST-V1 contract specification

To provide consistent test data, we define an **illustrative contract, not a universal HMAC standard**:

| Property | V1 rule |
| --- | --- |
| Contract ID | `HMAC-REQUEST-V1` |
| HMAC algorithm | `HmacSHA256` over canonical UTF-8 bytes |
| Signature wire encoding | Standard RFC 4648 Base64 with `=` padding (illustrative) |
| Contract selection | `X-Signature-Version: HMAC-REQUEST-V1` header, single value only |
| Domain separation | First canonical line is the contract ID itself |
| HTTP method | Uppercase ASCII; `POST` in examples |
| Target | Origin-form `rawPath[?rawQuery]` at the **agreed verification point**, preserving exact ordering and percent bytes |
| Query | No sorting, no decode/re-encode; preserve duplicates and verbatim order |
| Signed headers | `Content-Type`, `X-Client-Id`, `X-Key-Id`, `X-Tenant-Id`, `X-Timestamp`, `X-Nonce` |
| Header names in canonical form | Lowercase ASCII, in the fixed order listed in the table |
| Header values | Exactly one value per name, trim leading/trailing ASCII SP/HTAB; do not alter internal whitespace |
| Test fixture media type | Requires exact `application/json` after trimming; other values rejected under this V1 profile |
| Timestamp | UTC format `yyyy-MM-dd'T'HH:mm:ss'Z'`, no fractional seconds |
| Nonce | Canonical lowercase UUIDv4, signed as text |
| Body | SHA-256 of **raw body bytes after HTTP transfer decoding, before any application transformation not permitted by contract** |
| Body digest | 64 lowercase hex characters |
| Canonical charset | UTF-8; method/target/ID/header values in the example profile use ASCII |
| Line separator | Byte `0x0A` (LF) |
| Trailing separator | **No trailing LF** |
| Missing signed field | Reject; never silently substitute an empty string |
| Duplicate signed headers | Reject, even when differing only in case |
| Signature header | `X-Signature` is omitted from the signed string because including it creates a circular dependency |
| Empty body | SHA-256 of an empty byte array; the digest line is still included |

The header version selects a canonicalizer from an **allowlist**, while the first canonical line **binds the version into the MAC**. A request whose version header is changed while keeping the old signature must be rejected, with no automatic fallback to another version.

**Demo scope:** this example illustrates `POST application/json` only. Real products need separate profiles for GET/empty bodies, form/multipart, other HTTP methods, or signed `Host` if needed. Never treat demo restrictions as universal HTTP rules.

### Required canonical line order

~~~text
HMAC-REQUEST-V1
<UPPERCASE_METHOD>
<RAW_TARGET>
content-type:<normalized-content-type>
x-client-id:<normalized-client-id>
x-key-id:<normalized-key-id>
x-tenant-id:<normalized-tenant-id>
x-timestamp:<normalized-timestamp>
x-nonce:<normalized-nonce>
<lowercase-sha256-hex-of-raw-body>
~~~

`<...>` in the block above are placeholders; when constructing real requests, substitute the corresponding bytes/values. **Do not append a trailing LF** after the digest line. Headers have a fixed order; never iterate a `HashMap` and rely on arbitrary iteration order.

## 5. Golden vector #1: POST with empty body

Using the illustrative request:

~~~http
POST /api/orders?tag=a&tag=b HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Signature-Version: HMAC-REQUEST-V1
X-Client-Id: client-a
X-Key-Id: client-a-k4
X-Tenant-Id: tenant-a
X-Timestamp: 2026-11-28T03:00:00Z
X-Nonce: 34cfb0e7-2d64-4f43-b45c-7f630f7a1e31
X-Signature: <base64-signature>

~~~

The body is **0 bytes**, not `{}`, `null`, or a single newline.

SHA-256 of an empty byte array is a well-known constant:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

The final canonical text must be exactly:

~~~text
HMAC-REQUEST-V1
POST
/api/orders?tag=a&tag=b
content-type:application/json
x-client-id:client-a
x-key-id:client-a-k4
x-tenant-id:tenant-a
x-timestamp:2026-11-28T03:00:00Z
x-nonce:34cfb0e7-2d64-4f43-b45c-7f630f7a1e31
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

In the test suite, `expectedCanonicalUtf8` must be an **independent** literal in the fixture; never invoke the canonicalizer under test to compute expected output. Compare **`byte[]`**, not merely a normalized `String`.

The signature in the HTTP sample is a placeholder because no test secret and independently computed MAC are provided yet. Never turn placeholders into fake "golden HMAC vectors". You can use the literal canonical text above as a **golden canonical-byte vector**, then add `expectedSignatureBase64` computed by an independent reference implementation.

## 6. Which layers must golden vectors test?

A conformance suite includes at least three layers:

| Layer | Inputs | Expected artifact | What it catches |
| --- | --- | --- | --- |
| Canonicalization | Method, raw target, signed headers, body bytes | Exact canonical UTF-8 bytes | Normalization/encoding/ordering bugs |
| Cryptographic signing | Secret bytes + golden canonical bytes | Exact 32-byte HMAC-SHA256 + Base64 | Algorithm or secret/encoding bugs |
| HTTP verification | HTTP request + registry + Clock/nonce fixture | Accepted/rejected, internal reason, side effects | Filter, parser, lookup, gateway, or replay bugs |

These checks can pass or fail independently. For instance, the MAC primitive may be right while canonical queries are sorted wrongly; conversely, canonical bytes may be exact while the signer computes `SHA256(secret || message)` instead of HMAC, producing a wrong signature.

### MAC primitive test with a public vector

Use the widely published HMAC-SHA256 vector: key of 20 `0x0b` bytes, ASCII message `Hi There`, and expected digest:

~~~text
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
~~~

This is an **HMAC-SHA256 primitive** vector, not a signature for an `HMAC-REQUEST-V1` request. Never conflate the two: the primitive vector validates the `Mac` implementation, whereas golden canonical vectors validate the request contract.

### Proposed fixture format

A team-managed JSON/YAML fixture can look like:

~~~json
{
  "id": "v1-empty-post-001",
  "contract": "HMAC-REQUEST-V1",
  "request": {
    "method": "POST",
    "rawTarget": "/api/orders?tag=a&tag=b",
    "headers": [
      ["Content-Type", "application/json"],
      ["X-Client-Id", "client-a"],
      ["X-Key-Id", "client-a-k4"],
      ["X-Tenant-Id", "tenant-a"],
      ["X-Timestamp", "2026-11-28T03:00:00Z"],
      ["X-Nonce", "34cfb0e7-2d64-4f43-b45c-7f630f7a1e31"]
    ],
    "bodyBase64": ""
  },
  "expectedCanonicalSha256": "<digest-of-canonical-bytes>",
  "expectedCanonicalText": "<exact-text-in-golden-vector>",
  "expectedHmacBase64": "<independently-computed-value>"
}
~~~

Expected fields are placeholders **until computed, cross-checked, and frozen**. Never commit a fake fixture with placeholder expectations and treat the test as PASS. For binary bodies, always use `bodyBase64` so editors/newlines/charsets cannot alter bytes.

## 7. Building a pure-function Java 17 canonicalizer with input bounds

Below is an illustrative implementation **for building canonical bytes**, decoupled from HTTP adapters. `headers` is a structure extracted from the request preserving multiple values per header name. The adapter must ensure it captures the **raw target from the trust boundary**, never from an arbitrary client-selected header.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Objects;

final class HmacCanonicalV1 {
    static final String VERSION = "HMAC-REQUEST-V1";

    private static final List<String> SIGNED_HEADERS = List.of(
        "content-type",
        "x-client-id",
        "x-key-id",
        "x-tenant-id",
        "x-timestamp",
        "x-nonce"
    );

    private HmacCanonicalV1() {}

    static byte[] build(
            String method,
            String rawTarget,
            Map<String, List<String>> headers,
            byte[] rawBody) {

        Objects.requireNonNull(headers);
        Objects.requireNonNull(rawBody);

        // Illustrative POST/JSON profile only;
        // extend methods via new version/profile.
        if (!"POST".equals(method)) {
            throw new IllegalArgumentException("method_invalid");
        }
        if (rawTarget == null
                || !rawTarget.startsWith("/")
                || rawTarget.indexOf('#') >= 0
                || hasControl(rawTarget)) {
            throw new IllegalArgumentException("target_invalid");
        }

        String version = singleHeader(
            headers, "x-signature-version");
        if (!VERSION.equals(version)) {
            throw new IllegalArgumentException("version_invalid");
        }

        List<String> lines = new ArrayList<>();
        lines.add(VERSION);
        lines.add(method);
        lines.add(rawTarget);

        for (String name : SIGNED_HEADERS) {
            String value = singleHeader(headers, name);
            if ("content-type".equals(name)
                    && !"application/json".equals(value)) {
                throw new IllegalArgumentException(
                    "content_type_invalid");
            }
            lines.add(name + ":" + value);
        }
        lines.add(sha256Hex(rawBody));

        return String.join("\n", lines)
            .getBytes(StandardCharsets.UTF_8);
    }

    private static String singleHeader(
            Map<String, List<String>> headers,
            String wanted) {
        List<String> found = new ArrayList<>();

        // HTTP header names are case-insensitive; prevent
        // two keys differing only in case from creating ambiguity.
        headers.forEach((name, values) -> {
            if (name.equalsIgnoreCase(wanted)
                    && values != null) {
                found.addAll(values);
            }
        });

        if (found.size() != 1 || found.get(0) == null) {
            throw new IllegalArgumentException(
                "signed_header_missing_or_duplicate");
        }

        String value = trimOws(found.get(0));
        if (value.isEmpty() || hasControl(value)) {
            throw new IllegalArgumentException(
                "signed_header_invalid");
        }
        return value;
    }

    // Trim ASCII OWS only: SP and HTAB; do not use
    // strip()/trim() arbitrarily to normalize Unicode.
    private static String trimOws(String s) {
        int start = 0;
        int end = s.length();
        while (start < end
                && (s.charAt(start) == ' '
                || s.charAt(start) == '\t')) {
            start++;
        }
        while (end > start
                && (s.charAt(end - 1) == ' '
                || s.charAt(end - 1) == '\t')) {
            end--;
        }
        return s.substring(start, end);
    }

    private static boolean hasControl(String s) {
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c < 0x20 || c == 0x7F) return true;
        }
        return false;
    }

    private static String sha256Hex(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                    .digest(bytes));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                "SHA-256 unavailable", ex);
        }
    }
}
~~~

**Important limitations of this sample:** this is an illustrative canonicalizer, **not a complete HTTP security parser**. Production adapters must also validate raw-target grammar/percent escapes and URI authority, enforce ASCII/UTF-8/ID/timestamp/nonce character formats, enforce header length/count limits, detect signed header duplication at the proxy layer, enforce route allowlists, bound body sizes, and check how frameworks handle comma-joined headers. In HTTP APIs, some libraries may fold duplicate values **before Java code ever sees them**: ambiguity must be rejected at a layer where raw headers are still observable.

`hasControl` here intentionally forbids HTAB **inside** signed header values (after trimming OWS) to avoid dual interpretations. The contract must state this clearly; if real HTTP clients send internal tabs, they are rejected under this profile. Identity and timestamp headers must be validated with strict grammars at the adapter rather than relying solely on `hasControl`.

## 8. Signer-independent JUnit 5 golden-byte tests

The following test keeps `expectedCanonical` as a literal **written independently** of the implementation, using an empty body to leverage the known SHA-256 vector:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class HmacCanonicalV1Test {

    private Map<String, List<String>> headers() {
        Map<String, List<String>> h = new LinkedHashMap<>();
        h.put("Content-Type", List.of(" application/json "));
        h.put("X-Signature-Version",
            List.of("HMAC-REQUEST-V1"));
        h.put("X-Client-Id", List.of("client-a"));
        h.put("X-Key-Id", List.of("client-a-k4"));
        h.put("X-Tenant-Id", List.of("tenant-a"));
        h.put("X-Timestamp",
            List.of("2026-11-28T03:00:00Z"));
        h.put("X-Nonce", List.of(
            "34cfb0e7-2d64-4f43-b45c-7f630f7a1e31"));
        return h;
    }

    @Test
    void producesExactGoldenUtf8Bytes() {
        String expected = String.join("\n",
            "HMAC-REQUEST-V1",
            "POST",
            "/api/orders?tag=a&tag=b",
            "content-type:application/json",
            "x-client-id:client-a",
            "x-key-id:client-a-k4",
            "x-tenant-id:tenant-a",
            "x-timestamp:2026-11-28T03:00:00Z",
            "x-nonce:34cfb0e7-2d64-4f43-b45c-7f630f7a1e31",
            "e3b0c44298fc1c149afbf4c8996fb92427"
                + "ae41e4649b934ca495991b7852b855"
        );

        byte[] actual = HmacCanonicalV1.build(
            "POST", "/api/orders?tag=a&tag=b",
            headers(), new byte[0]);

        assertArrayEquals(
            expected.getBytes(StandardCharsets.UTF_8),
            actual);
    }

    @Test
    void rawQueryOrderingIsPartOfSignatureContract() {
        byte[] a = HmacCanonicalV1.build(
            "POST", "/api/orders?a=1&b=2",
            headers(), new byte[0]);
        byte[] b = HmacCanonicalV1.build(
            "POST", "/api/orders?b=2&a=1",
            headers(), new byte[0]);

        assertFalse(java.util.Arrays.equals(a, b));
    }

    @Test
    void rejectsDuplicateSignedHeaderEvenWithDifferentCase() {
        Map<String, List<String>> h = headers();
        h.put("x-key-id", List.of("client-a-k4"));

        assertThrows(IllegalArgumentException.class,
            () -> HmacCanonicalV1.build(
                "POST", "/api/orders", h, new byte[0]));
    }

    @Test
    void rejectsDifferentVersionWithoutFallback() {
        Map<String, List<String>> h = headers();
        h.put("X-Signature-Version",
            List.of("HMAC-REQUEST-V2"));

        assertThrows(IllegalArgumentException.class,
            () -> HmacCanonicalV1.build(
                "POST", "/api/orders", h, new byte[0]));
    }
}
~~~

A complete test suite must also verify **missing signed headers**, single headers with two values, non-empty bodies, binary bodies, timestamp grammars, nonce grammars, JSON whitespace, percent-encoded targets, and whether the HTTP adapter extracts the right raw target.

Do not conflate "the canonicalizer rejected invalid input" with "MAC mismatch". Tests should distinguish typed internal reasons, even though public responses may return a uniform `AUTHENTICATION_FAILED` to prevent enumeration.

## 9. Unit testing the HMAC-SHA256 primitive independently of HTTP

To isolate root causes, use test vectors whose expected MAC **is not computed from the same helper** inside the assertion:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class HmacSha256PrimitiveTest {

    @Test
    void matchesPublishedHmacSha256Vector() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        byte[] message = "Hi There"
            .getBytes(StandardCharsets.US_ASCII);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        byte[] actual = mac.doFinal(message);

        assertEquals(
            "b0344c61d8db38535ca8afceaf0bf12"
                + "b881dc200c9833da726e9376c2e32cff7",
            HexFormat.of().formatHex(actual)
        );
    }
}
~~~

At the request layer, sample signing code:

~~~java
byte[] canonical = HmacCanonicalV1.build(
    "POST", rawTarget, signedHeaders, rawBody);

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(testSecret, "HmacSHA256"));
byte[] signature = mac.doFinal(canonical);
String wireValue =
    java.util.Base64.getEncoder().encodeToString(signature);
~~~

`testSecret` must be explicit test data, never production credentials. The server must decode the signature strictly under the **published Base64 profile**, enforce a 32-byte MAC length, and compare via `MessageDigest.isEqual(expected, received)` or an equivalent API. Never try multiple encodings, algorithms, or versions simultaneously to "rescue" a failing request.

## 10. Header contract: names, values, whitespace, and duplicates

HTTP header names are case-insensitive, yet signed header **values** can be sensitive to characters and normalization rules. Header tests must therefore be explicit:

| Input | Outcome under illustrative V1 | Reason |
| --- | --- | --- |
| `Content-Type: application/json` | Valid | Matches profile |
| `content-type: application/json` | Valid | Name is lowercased |
| `Content-Type:  application/json ` | Valid | Leading/trailing ASCII OWS trimmed |
| `Content-Type: application/json; charset=utf-8` | Rejected | Differs from published profile |
| Two `X-Key-Id` headers | Rejected | Do not pick first/last depending on layer |
| `X-Key-Id` and `x-key-id` both present | Rejected | Duplicate despite differing case |
| `X-Key-Id: K4, K3` | Must not be interpreted as a single valid ID | Header list ambiguity |
| `X-Nonce` with internal tab | Rejected | Disallowed by nonce grammar |
| Header containing CR/LF | Rejected at ingress/adapter | Prevents injection and parser disagreement |
| Missing `X-Timestamp` | Rejected | Never substitute an empty string |
| `X-Signature` with two values | Rejected at signature parser | Never try multiple signatures |

For identity, key ID, nonce, or signature fields, validate **strictly single field/value**, length bounds, charset, and explicit grammar. Never call `headers.getFirst()` without checking for duplicates; two layers may pick first vs. last differently.

**HTTP API nuance:** some frameworks/proxies automatically join multiple header occurrences into a single comma-separated string. If the contract forbids list-valued inputs, check at a layer where multiple raw lines are still visible, or reject comma-separated/ambiguous values. You cannot recover the distinction between two original headers once a proxy has folded them unless trustworthy metadata is provided.

## 11. URI and query: where most compatibility bugs happen

**Raw target** in V1 is the origin-form string `/path?query` observed at the verification point. Tests must treat it as ordered bytes rather than converting it into a parameter map.

| Target A | Target B | Expected V1 test outcome |
| --- | --- | --- |
| `/orders?a=1&b=2` | `/orders?b=2&a=1` | Different canonical bytes |
| `/orders?a=1&a=2` | `/orders?a=2&a=1` | Different |
| `/orders?x=%2F` | `/orders?x=%2f` | Different |
| `/orders?x=a+b` | `/orders?x=a%20b` | Different |
| `/orders?x=` | `/orders?x` | Different |
| `/orders` | `/orders?` | Under raw-target contracts, specify whether distinct or identical; illustrative V1 keeps exact raw string |
| `/a/%2E%2E/b` | `/b` | Do not auto-normalize |
| `/orders?tag=a&tag=b` | `/orders?tag=a` | Different; do not drop duplicates |

Separately verify that the **route dispatched to the handler** matches the semantics of the **signed route**. If a gateway/router decodes `%2F` into a slash after HMAC verification while authorization evaluates a different URL form, an attacker can exploit a **canonicalization gap** even with a valid MAC.

In Servlet, `getRequestURI()` and `getQueryString()` can be useful, yet they do not guarantee every raw octet prior to a proxy was preserved verbatim. In WebFlux, `ServerHttpRequest.getURI().getRawPath()/getRawQuery()` can help reconstruct the raw target **after transformations** already seen by the adapter. The contract must define the observation point and test through a real HTTP proxy.

### Do not normalize "to make tests pass"

Dangerous quick fixes:

~~~java
// Dangerous when the contract signs the raw target:
String normalized = URLDecoder.decode(
    request.getQueryString(), StandardCharsets.UTF_8);

// Dangerous when silently reordering or dropping duplicates:
Map<String, String> query = parseQuery(rawQuery);
String rebuilt = serializeSorted(query);
~~~

If query sorting is genuinely desired, introduce a **new version**, explicit duplicate-handling rules, and dedicated test vectors. Never silently switch algorithms upon hitting a mismatch.

## 12. Body contract: exact bytes, content encoding, and empty payloads

HMAC uses the digest of raw body bytes in the V1 profile. Cases to include in the golden fixture suite:

1. Empty body `byte[0]`.
2. Compact UTF-8 JSON body.
3. Same JSON with added whitespace or reordered fields.
4. Body ending with `LF` versus no trailing newline.
5. JSON with non-ASCII bytes and combining Unicode characters.
6. Body containing `0x00` or non-UTF-8 bytes (to test parsing policy).
7. Fixed binary body, if permitted by the route profile.
8. Body at exact size limit, and one byte over the limit.
9. Multipart body with fixed boundary/metadata, if multipart routes exist.
10. Gzip payload versus decompressed payload to prove **the two representations are not conflated**.

An empty body has its own SHA-256; `{}` and `null` have different digests. Wrong approach:

~~~java
String json = objectMapper.readTree(body)
    .toString();
byte[] reconstructed =
    json.getBytes(StandardCharsets.UTF_8);
// Hashing reconstructed bytes instead of client-signed bytes.
~~~

Correct approach under a raw-body profile:

~~~java
byte[] exactBytes = boundedRequestBodyCapture(request);
byte[] bodyDigest =
    MessageDigest.getInstance("SHA-256")
        .digest(exactBytes);
~~~

**Never trust a client-supplied `X-Body-SHA256` header alone.** Even when the client signs a digest header, the verifier must still hash the actual received raw body to confirm it matches before placing that digest into the canonical request. Otherwise, the body can be swapped while keeping a valid header signature.

### Compression and proxies

HTTP `Content-Encoding: gzip` is a byte-level transformation. Explicitly specify in the contract whether signing covers the **compressed payload** or **decompressed representation** and at which step, while bounding both compressed and decompressed sizes. In the illustrative `application/json` profile, you may **reject any `Content-Encoding` other than `identity`** rather than allowing proxies to decompress implicitly, reducing ambiguity.

HTTP transfer-encoding/chunk framing does not constitute application body bytes. HTTP/1.1 chunked and HTTP/2 tests must verify that identical **payload bytes after transfer decoding** produce identical digests; never assume raw TCP bytes equal the body.

## 13. Do clock, timestamp, and nonce belong in the canonical contract?

**Yes, when the module's anti-replay mechanism relies on timestamp/nonce.** An attacker must not be able to alter the nonce or timestamp while keeping a valid MAC.

For instance, V1 timestamps require the exact format `2026-11-28T03:00:00Z`. Do not implicitly accept `2026-11-28T10:00:00+07:00` as identical canonical text unless the contract explicitly defines parsing/normalization before signing. A client can express the same instant using two different strings; raw signed header values yield **two distinct HMAC proofs**.

Tests should cover:

| Case | Expectation |
| --- | --- |
| Valid timestamp, fixed Clock | Valid signature and freshness passes |
| Expired timestamp | Authentication rejected |
| Future timestamp exceeding skew | Authentication rejected |
| ISO instant at same moment in different format | Under V1 grammar, typically rejected |
| Timestamp modified after signing | Signature mismatch |
| Nonce modified after signing | Signature mismatch |
| Fresh nonce and valid MAC | Atomic first claim succeeds |
| Resending same nonce/signature | Replay rejected |
| Sending same nonce to two instances | At most one first claim succeeds if store guarantees scope |
| Nonce store timeout/unknown state | Fail closed; never treat as first use |

Note: the **canonicalization contract** tests text/byte consistency; **timestamp acceptance windows** and **nonce retention** are authentication policies executed afterward or in a controlled sequence. Contract tests do not replace stateful security tests.

With a symmetric window `±W`, a fixed nonce TTL must cover the entire interval during which a signature can still be accepted—typically at least `2W + margin` for claims near the future timestamp boundary. Test boundaries using `Clock.fixed`.

## 14. Key ID, secret version, and key rotation

During key rotation, K3 and K4 may both be ACTIVE within an overlap window. The signing contract must identify the **key ID** transmitted and included in canonical bytes. The verifier looks up **that exact key ID**; never try every secret upon a signature mismatch.

| Case | Credential registry | Signed using | Expectation |
| --- | --- | --- | --- |
| K4 ACTIVE, key ID K4 | K4 → secret4 | secret4 | Pass if timestamp/nonce are valid |
| Key ID K4 but signed with K3 | K4 → secret4 | secret3 | Fail |
| K3 ACTIVE, key ID K3 | K3 → secret3 | secret3 | Pass during overlap |
| K3 REVOKED, key ID K3 | K3 → revoked | secret3 | Fail even though MAC is mathematically valid |
| Key ID K4 but signed with default secret | K4 → secret4 | default | Fail |
| Key ID K4, server caches K3 | Registry/caching bug | secret4 | Positive control must catch this |
| Missing/duplicate Key ID | Any | Any | Reject at parse step |
| Client ID changed while keeping MAC | Any | Old signature | Fail or rejected by registry binding |

**Never test a wrong secret by switching to a non-existent key ID**: that tests a missing key. Keep the key ID and canonical bytes identical, changing only the secret to test a cryptographic mismatch.

Canonical contract compatibility does not guarantee key revocation works. If the registry caches ACTIVE status past its freshness limit, K3 requests may still be accepted against policy; test revocation freshness independently of canonical-byte tests.

## 15. Java 17: verifying bytes against signature and credentials

A logically sound HMAC verifier clearly separates each step:

~~~java
// Architectural skeleton for verifier; types belong to the project.
Credential credential =
    registry.findExact(requestKeyId);

if (credential == null || !credential.isActive()) {
    throw new BadCredentialsException("authentication_failed");
}

byte[] canonical = HmacCanonicalV1.build(
    requestMethod, trustedRawTarget,
    signedHeaders, rawBody);

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(
    credential.secretBytes(), "HmacSHA256"));
byte[] expected = mac.doFinal(canonical);

byte[] actual = strictBase64Decode(
    signatureHeader, 32 /* expected MAC length */);

if (!MessageDigest.isEqual(expected, actual)) {
    throw new BadCredentialsException("authentication_failed");
}

// Claim the nonce atomically ONLY after the MAC is valid.
// Never let business logic run when the store is unavailable.
replayStore.checkAndClaim(
    credential.id(), nonce, signedTimestamp);

// Only now create the principal and run authorization separately.
return authenticatedPrincipalFromRegistry(credential);
~~~

This is an **architectural skeleton**, omitting complete timestamp checks, size limits, exception handling, and integration wiring. Steps must obey the designed authentication ordering contract: malformed/timed-out inputs may fail early, but **never claim a nonce before the MAC passes**.

In systems supporting multiple versions, select the canonicalizer from an **explicit allowlist**, sign the version inside canonical bytes, and never fall back between V1/V2 when a MAC mismatches. Version mismatches must never be "auto-repaired" by retrying with another algorithm.

## 16. Consumer-driven contract testing between client SDK and verifier

A system may involve:

- A Java client SDK.
- Partner integrations in Python/Go/Node.js.
- Gateway/Envoy/NGINX with an HMAC plugin.
- A Spring MVC service.
- A Spring WebFlux service.

When each party implements canonicalization independently, a **single versioned, independent fixture suite** is needed for all parties to run.

~~~mermaid
flowchart TD
    F["Versioned golden fixtures"] --> J["Java client signer conformance"]
    F --> P["Python/Go/Node signer conformance"]
    F --> G["Gateway HMAC verifier conformance"]
    F --> M["Spring MVC verifier conformance"]
    F --> W["Spring WebFlux verifier conformance"]
    J --> C["Cross-implementation parity gate"]
    P --> C
    G --> C
    M --> C
    W --> C
    C --> D{"All exact byte vectors PASS?"}
    D -->|No| X["Block release / investigate drift"]
    D -->|Yes| E["Integration + E2E proxy tests"]
~~~

### Who owns the contract?

A designated team/system owns the **specification and versioned fixtures**; never treat the latest output of SDK A as "ground truth" and force every other verifier to match it. A reviewed reference implementation may help generate initial fixtures, provided that:

1. Expected bytes/signatures are **cross-checked by an independent implementation**.
2. Published fixtures never mutate silently during code refactors.
3. Any breaking change requires a new version and a migration plan.
4. Client/server implementations explicitly advertise supported contract versions.

In consumer-driven testing, partners can submit tricky edge cases from their libraries (URI encoding, Unicode, duplicate queries). The producer/server does not have to accept every possible representation; it must **accept or reject consistently with the spec**.

### Shared implementations do not replace independent tests

If both the Java client and Spring server import the exact same canonicalizer library, both sides can fail together in the exact same way. Positive round-trip tests still PASS while SDKs in other languages break. Therefore, beyond round-trip tests, always maintain **golden byte literals** and at least one independent implementation in contract tests.

## 17. Contract tests in Spring MVC (Servlet)

An HMAC authentication filter typically executes **before `DispatcherServlet`**, consumes the request body to hash it, and must replay the body to the controller. The contract suite must verify:

- Single-read `getInputStream()`: the filter does not leave `@RequestBody` empty in the controller.
- Raw request-target from the Servlet/container matches the contract.
- Multi-valued headers, casing, and OWS are handled deterministically.
- `Content-Type` and body bytes remain intact behind a proxy.
- Body size limits exist in both filter and ingress; never call unbounded `readAllBytes()`.
- When HMAC fails, the controller never runs and the nonce is not claimed.
- When HMAC passes, the controller receives the exact verified bytes.

Example `MockMvc` skeleton exercising the real security chain:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class HmacCanonicalContractMvcIT {

    @Autowired MockMvc mvc;
    @Autowired IndependentHmacSigner testSigner;

    @Test
    void rejectsChangedRawQueryWithOriginalSignature()
            throws Exception {
        byte[] body = "{\"orderId\":\"o-1\"}"
            .getBytes(StandardCharsets.UTF_8);

        // Fixture constructs valid timestamp/nonce from test Clock;
        // signer builds canonical bytes per reference contract.
        String timestamp = "2026-11-28T03:00:00Z";
        String nonce = "34cfb0e7-2d64-4f43-b45c-7f630f7a1e31";
        String sig = testSigner.sign(
            "POST", "/api/orders?a=1&b=2",
            timestamp, nonce, body);

        mvc.perform(post("/api/orders?b=2&a=1")
                .contentType("application/json")
                .header("X-Signature-Version", "HMAC-REQUEST-V1")
                .header("X-Client-Id", "client-a")
                .header("X-Key-Id", "client-a-k4")
                .header("X-Tenant-Id", "tenant-a")
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", sig)
                .content(body))
            .andExpect(status().isUnauthorized());
    }
}
~~~

This is a **test skeleton**: JUnit/Spring imports and `IndependentHmacSigner` belong to the project's test fixtures, not built-in classes. A fixed timestamp in November 2026 is valid only when the verifier uses a **matching fixed `Clock`**. If executed against wall-clock time outside the window, the test may return 401 due to an expired timestamp and **fail to prove a query mismatch**. Add a positive control over the **same route, secret, headers, and clean nonce store**.

`MockMvc` does not fully simulate Netty, proxies, HTTP/2, or encoding transformations. Real URI percent-encoding edge cases must be tested through an actual server container and gateway, not solely with `MockMvcRequestBuilders`.

## 18. Contract tests in Spring WebFlux

In WebFlux, `ServerHttpRequest.getBody()` emits a `Flux<DataBuffer>`. A body-authenticating `WebFilter` can collect bounded buffers, hash them, and replay them via `ServerHttpRequestDecorator`. Never subscribe to the source body arbitrarily.

Tests using `WebTestClient`/`StepVerifier` must cover:

1. A body split across one or multiple different `DataBuffer` chunks → **identical SHA-256**, since chunk boundaries are not signed bytes.
2. Empty body → digest `e3b0...b855`.
3. Oversized body → 413/controller never runs; never hash a truncated body.
4. Source error/cancel → release pooled buffers; never establish an authenticated principal.
5. `DataBufferUtils.join(body, maxBytes)` errors when exceeding the limit; the success path releases the joined buffer exactly once.
6. Downstream reads the body after MAC passes → receives exact raw bytes, neither duplicated nor missing.
7. `ReactiveSecurityContextHolder` holds the right principal on valid paths, with zero context leakage across requests.
8. Authentication dependency timeout → fails closed, without calling `block()` on the event loop.

A focused test for chunk invariance:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class HmacBodyChunkContractTest {
    private final DefaultDataBufferFactory buffers =
        new DefaultDataBufferFactory();

    @Test
    void bodyDigestDoesNotDependOnDataBufferBoundaries() {
        byte[] expected = "abc123"
            .getBytes(StandardCharsets.UTF_8);

        Flux<DataBuffer> chunks = Flux.just(
            buffers.wrap("ab".getBytes(StandardCharsets.UTF_8)),
            buffers.wrap("c123".getBytes(StandardCharsets.UTF_8)));

        StepVerifier.create(
            DataBufferUtils.join(chunks, 1024)
                .map(joined -> {
                    try {
                        byte[] bytes =
                            new byte[joined.readableByteCount()];
                        joined.read(bytes);
                        return bytes;
                    } finally {
                        DataBufferUtils.release(joined);
                    }
                })
        ).assertNext(actual ->
            assertArrayEquals(expected, actual)
        ).verifyComplete();
    }
}
~~~

This sample proves **capture preserves bytes** across different chunk splits; it does not yet compute SHA-256 or HMAC. The integration suite must wire `MessageDigest` onto the captured bytes, compare against an independent fixture digest, and test `WebTestClient` through the security chain. Never claim "WebFlux HMAC is tested" based solely on a buffer helper `StepVerifier`.

## 19. End-to-end across gateway/proxy: where unit tests miss bugs

A conformance suite should cover at least two paths:

~~~text
Client SDK → gateway → backend verifier
Client SDK → gateway verifier → mTLS/assertion → backend
~~~

### With a backend verifier

Test vectors are signed for the **target at the designated verification point**. The gateway must preserve or forward trusted original metadata if it performs rewrites. Never use a client-supplied `X-Original-URI` to "fix" signatures.

### With a gateway verifier

The gateway verifies the canonical contract at the edge. After rewriting, the backend does not need to re-verify the client secret, yet must verify a signed internal assertion or appropriate trusted channel. The assertion must bind identity, method, internal target, body digest, audience, and expiration, and the backend enforces authorization independently.

### Proxy matrix

| Transformation | Test question |
| --- | --- |
| `/public/orders` → `/internal/orders` | Against which target is the MAC verified? |
| HTTP/1.1 → HTTP/2 | How are `:path` and header names interpreted? |
| TLS termination | Which scheme/Host values are or are not in the contract? |
| Query reorder | Is the raw target preserved verbatim? |
| Percent-encoding case | How are `%2F` versus `%2f` preserved? |
| Header normalization | Do OWS and header casing follow the profile? |
| Duplicate signed headers | Does the gateway reject before merging? |
| Gzip decompression | Are compressed or decompressed bytes signed? |
| JSON transformation | Does the raw body hash change? |
| Chunked framing | Are payload bytes identical after transfer decoding? |
| Header spoofing | Are client-sent `X-Authenticated-Client`/`X-Original-URI` stripped? |
| Direct backend route | Can the gateway verifier be bypassed? |

Contract tests must assert **zero side effects** when signatures become invalid, rather than checking HTTP 401/403 alone. For payment/order endpoints, use sandbox fixtures; never run destructive probes in production.

## 20. Versioning, migration, and backward compatibility

Canonicalization is a **wire protocol**. If V1 signs raw queries in received order while V2 sorts queries, that change breaks old signatures. Never edit V1 behavior in place assuming every SDK will update automatically.

Safe strategy:

1. Publish `HMAC-REQUEST-V2` with independent docs and fixtures.
2. Use domain separation in canonical bytes: V2's first line differs from V1's.
3. Check the version header strictly against an **allowlist**.
4. Support V1/V2 signers and verifiers concurrently during a controlled overlap window.
5. Verify **V1 still passes legacy golden fixtures** after adding V2.
6. Clients choose a single version per agreed capability; never downgrade automatically upon MAC failure.
7. Track V1/V2 traffic via metrics with bounded version labels, never raw untrusted version text.
8. When retiring V1, reject the old version per policy and publish deprecation notices.
9. Key rotation and canonical contract migration are **two independent axes**; avoid changing keys and algorithms simultaneously unless required.
10. Keep enforcing credential state, nonce, and authorization checks across both versions.

### Do not "try all versions"

~~~java
// WRONG unless explicitly designed by contract:
for (Canonicalizer v : allSupportedVersions) {
    if (verifyHmac(v.canonicalize(request), secret, signature)) {
        return authenticatedPrincipal;
    }
}
~~~

Trying multiple algorithms introduces ambiguity and downgrade risks, leaving telemetry and troubleshooting unable to tell which version the client actually signed. When supporting multiple versions, select **one canonicalizer** from the parsed version and verify that version as part of the canonical bytes.

### Cross-version replay

If the same key ID/nonce is accepted across V1 and V2, design the replay namespace explicitly. Never split nonce stores by version arbitrarily, or the same client could create a second replay domain. With scope `(credentialId, nonce)`, a nonce can be claimed only once across versions for that credential; choosing any different scope requires an explicit threat model and targeted tests.

## 21. Security semantics must not be confused with canonical equivalence

A valid HMAC request does not automatically grant access to every resource. Test separately:

| Authentication | Authorization | Expected HTTP/side effect |
| --- | --- | --- |
| Valid MAC, ACTIVE key, fresh nonce | Has tenant/resource permission | Proceed and execute business logic |
| Valid MAC, ACTIVE key, fresh nonce | Lacks permission for tenant B | 403/404 per policy; do not read/write B |
| Invalid MAC due to tampered target/body | Does not reach authz | Generic 401; no business execution |
| Valid MAC with REVOKED key | Not authenticated | Generic 401 |
| Valid MAC with already-used nonce | Replay rejected | Generic 401 |
| Credential store unavailable | Insufficient proof | 503/fail closed per policy |
| Request body too large | Not evaluated further | 413 |
| Gateway assertion has wrong audience/body binding | Principal untrusted | Rejected at backend |

Signing `X-Tenant-Id` protects **the integrity of the tenant claim**, not permission. The effective tenant must come from an authorization decision grounded in the principal/credential owner/grants and resource owner.

A canonical contract may exclude HTTP `Host` from signed bytes, yet the service must still ensure principals/keys are usable only within permitted authorities/service audiences. If the same secret is accepted across multiple sensitive hostnames or routes, enforce **signed audience/host or backend key scoping** to prevent cross-service replay. This belongs to the threat model beyond raw-target equality.

## 22. Negative tests: the smallest change must yield the right conclusion

Contract tests go beyond happy paths. They must distinguish:

- **Signature mismatch:** modify exactly one byte inside the signed scope while keeping key/timestamp/nonce valid.
- **Malformed input:** duplicate header, broken Base64, invalid raw-target grammar.
- **State/replay failure:** revoked key, out-of-window timestamp, reused nonce.
- **Authorization failure:** valid MAC but lacking tenant/resource permissions.
- **Infrastructure failure:** registry/secret/replay store unavailable.

When testing target changes, pair with a **positive control** on the same route using the same signer/secret that succeeds; if both positive and negative tests return 401 due to an expired timestamp, the test proves nothing about canonicalization.

### A metamorphic test example

For V1, altering query order changes canonical bytes:

~~~java
byte[] a = HmacCanonicalV1.build(
    "POST", "/api/orders?a=1&b=2", headers, body);

byte[] b = HmacCanonicalV1.build(
    "POST", "/api/orders?b=2&a=1", headers, body);

assertFalse(Arrays.equals(a, b));
~~~

Conversely, altering **header name casing** while keeping the same value is a *normalized* transformation:

~~~java
Map<String, List<String>> h1 = headersWith("Content-Type");
Map<String, List<String>> h2 = headersWith("content-type");

assertArrayEquals(
    HmacCanonicalV1.build("POST", target, h1, body),
    HmacCanonicalV1.build("POST", target, h2, body));
~~~

The helpers `headersWith`, `target`, and `body` above are test fixtures, not built-in APIs. For `Content-Type`, changing leading/trailing OWS is permitted by the profile, whereas altering internal whitespace, media-type parameters, or body bytes must reject or change the MAC.

### Mutation testing

Deliberately introduce bugs into the canonicalizer inside a test sandbox:

- Drop the timestamp/nonce line.
- Sort queries even though the contract forbids it.
- Lowercase all header **values**.
- Append a trailing newline to the canonical string.
- Hash a decoded `String` instead of raw bytes.
- Ignore duplicate signed headers.
- Fall back to a default secret when key ID is missing.
- Claim the nonce before HMAC verification succeeds.
- Accept requests when the replay store fails.

A strong conformance suite must **FAIL** against every one of these mutations. If tests still PASS, expected outputs may be derived from the same buggy code, or assertions may be checking overly broad status codes.

## 23. Conformance matrix assignable to each SDK

| ID | Scenario | Expected result |
| --- | --- | --- |
| CAN-01 | POST empty body | Canonical bytes match golden vector |
| CAN-02 | Compact UTF-8 JSON body | SHA-256 matches raw bytes |
| CAN-03 | JSON body with extra whitespace | Different digest/MAC |
| CAN-04 | Body with reordered fields | Different digest/MAC |
| CAN-05 | Body with trailing LF | Differs from body without LF |
| CAN-06 | Binary body if permitted by route | Digest matches bytes, never via `String` |
| CAN-07 | Non-ASCII Unicode in body | Hash actual bytes, no normalization |
| CAN-08 | Body at max + 1 byte | 413; never hash truncated body |
| CAN-09 | Reordered query | Different canonical bytes |
| CAN-10 | Query with duplicate keys | Preserve order; no map overwrite |
| CAN-11 | `%2F` changed to `%2f` | Different canonical raw target |
| CAN-12 | `+` changed to `%20` | No automatic decode/normalization |
| CAN-13 | Path dot segments and encoded slash | No automatic route/authorization alteration |
| CAN-14 | Header name case changed | Canonical equivalence per V1 |
| CAN-15 | Header value with outer ASCII OWS | Trimmed per contract |
| CAN-16 | Header value with altered internal whitespace | Rejected or differs per grammar |
| CAN-17 | Two `X-Key-Id` headers | Ambiguity rejected |
| CAN-18 | Duplicate headers differing in case | Rejected |
| CAN-19 | Missing `X-Timestamp` | Rejected |
| CAN-20 | Unknown `X-Signature-Version` | Rejected, no fallback |
| CAN-21 | Version altered while keeping signature | Not accepted |
| CAN-22 | HMAC primitive public vector | Exact expected 32 bytes |
| CAN-23 | K4 signed with secret K4 | Positive HMAC, fresh nonce |
| CAN-24 | Key ID K4 signed with secret K3 | MAC mismatch, no fallback |
| CAN-25 | Revoked K3 validly signed with K3 | Authentication rejected |
| CAN-26 | Expired/future timestamp | Rejected per window |
| CAN-27 | Nonce modified after signing | MAC mismatch |
| CAN-28 | Replay with same nonce | First claim accepted, subsequent fails |
| CAN-29 | Concurrent nonce across two instances | At most one atomic claim succeeds |
| CAN-30 | Secret/replay store timeout | Fail closed, never 2xx |
| CAN-31 | HTTP/1.1 ↔ HTTP/2 | Consistent payload/target contract |
| CAN-32 | Gateway rewrites external/internal path | Verified at right trust boundary |
| CAN-33 | Gateway normalizes/reorders query against contract | No false-positive acceptance |
| CAN-34 | Gzip decompress/recompress | Body digest/contract preserved or rejected |
| CAN-35 | Client spoofs forwarded/original URI | Cannot alter trusted canonical target |
| CAN-36 | Backend receives gateway assertion with wrong audience | Rejected |
| CAN-37 | Valid MAC targeting another tenant | Authorization denied, no data leak |
| CAN-38 | MVC body replay | Controller receives exact signed bytes |
| CAN-39 | WebFlux body split into different chunks | Digest invariant |
| CAN-40 | WebFlux cancel/error | Cleanup buffers, no auth success |
| CAN-41 | V1 signer with V1 verifier | Cross-language parity PASS |
| CAN-42 | V1 signer with V2-only verifier | Rejected per version policy |
| CAN-43 | Golden fixtures across Java/Python/Go | Exact canonical byte parity |
| CAN-44 | Auth filter bypassed | Synthetic negative probe catches it |
| CAN-45 | Double filter registration | Nonce not claimed twice |
| CAN-46 | K3/K4 key rotation overlap | Exact secret per ID, no cross-version fallback |
| CAN-47 | Signed body transformed by proxy | Rejected unless contract allows transformation |
| CAN-48 | Fresh nonce, valid HMAC, business 500 | Auth metric valid yet HTTP 500; nonce claimed |

Not every test needs to run at every tier. You can place CAN-01–22 in **unit/contract**, CAN-23–30 and CAN-37–40 in **integration**, CAN-31–36 and CAN-41–47 in **gateway/E2E**, while running a minimal smoke suite on every release.

## 24. CI/CD and publishing golden fixtures

Golden fixtures are part of the **API contract** and require review and version control. A pipeline may include:

~~~mermaid
flowchart TD
    A["Change to canonical spec/SDK/verifier/gateway"] --> B["Lint schema + validate fixture grammar"]
    B --> C["Golden canonical byte tests"]
    C --> D["Primitive HMAC + exact signature tests"]
    D --> E["Cross-language producer/consumer tests"]
    E --> F["Spring MVC/WebFlux integration"]
    F --> G["Gateway real-proxy contract tests"]
    G --> H["Timestamp/nonce/rotation/authorization regressions"]
    H --> I{"All assertions PASS?"}
    I -->|No| X["Block release, analyze byte diff"]
    I -->|Yes| J["Publish versioned contract artifacts"]
~~~

**Release principles:**

- Any change to byte canonicalization must be marked **breaking** unless proven compatible.
- Review expected canonical bytes/signatures as protocol data; never run blind snapshot updates.
- Test producers/consumers from both **currently running versions** and versions pending deployment.
- Each golden fixture carries an ID, contract version, provenance, expected byte length/digest, and scenario.
- Keep V1 fixtures intact when adding V2.
- When upgrading Spring, Netty, gateways, or HTTP SDKs, re-run the **raw URI/header/body conformance** suite.
- Gateway config/ingress rewrite changes must also trigger contract tests, not just Java app changes.
- Internal tests must not use production shared secrets; fixture secrets must stay isolated and never be logged in full.
- Third parties receive only public fixtures or dedicated test secrets, never access to the production registry.

### Reading byte diffs instead of only seeing "signature mismatch"

When client and server MACs diverge, inspect in order:

1. Contract version and domain string.
2. Canonical byte length and trailing newline.
3. Method/raw target byte sequence.
4. Signed header names, order, normalization, and value multiplicity.
5. Timestamp/nonce text.
6. Raw body length and digest.
7. Encoding (UTF-8) and `0x0A` newline.
8. MAC bytes and Base64 encoding.
9. Key ID mapped to the right secret version/status.
10. Gateway transformations at the right trust boundary.

In non-sensitive test environments, you can save **hex dumps of canonical bytes** for diffing. In production, never dump full canonical requests containing tokens, sensitive queries, or bodies; log only contract version, route group, payload length, correlation ID, and safe reason enums.

## 25. Monitoring and detecting canonicalization drift

Suggested metrics with **bounded** labels:

~~~text
hmac_authentication_attempts_total{
  route="orders", contract="v1",
  result="invalid", reason="signature"
}

hmac_contract_mismatch_total{
  route="orders", contract="v1",
  gateway_group="edge-a", component="raw_target"
}
~~~

Names above are **illustrative**; validate against your actual Micrometer/Prometheus exporter. A normal verifier knows a signature mismatched, **not for certain** whether the cause was the raw target or body. Do not increment `component="raw_target"` just because a MAC failed. Component labels are valid only with **diagnostics from golden probes having ground truth** or trusted comparisons in test environments.

Monitor:

- HMAC signature mismatch rates after deploying new proxies or SDKs.
- Mismatches grouped by bounded version, route, and gateway group.
- Timestamp rejections, nonce replays, credential rejections, and dependency unavailability separately.
- V1/V2 traffic share during migration, with allowlisted labels.
- Key revocation acceptance probes.
- Synthetic bad-signature/duplicate-header/body-tamper probes in permitted environments.
- E2E test failures following gateway configuration changes.

Never put `clientId`, `keyId`, `tenantId`, nonces, full paths, or raw signatures in Prometheus labels: that explodes cardinality and leaks information. Detailed security audit logs belong in access-controlled storage, never mixed into public HTTP responses.

### Status semantics

| Outcome | Suggested public status | Internal reason |
| --- | --- | --- |
| Signature mismatches canonical request | 401 | `SIGNATURE_MISMATCH` |
| Unsupported contract version | 400/401 per contract | `UNSUPPORTED_VERSION` |
| Duplicate/malformed headers | 400/401 per contract | `MALFORMED_SIGNED_INPUT` |
| Timestamp outside window | 401 | `TIMESTAMP_OUT_OF_WINDOW` |
| Nonce already used | 401 | `REPLAY_DETECTED` |
| Secret manager/nonce store unavailable | 503 | `AUTHENTICATION_UNAVAILABLE` |
| Valid HMAC but missing tenant permission | 403/404 per policy | `ACCESS_DENIED` |
| Body exceeds limit | 413 | `BODY_LIMIT_EXCEEDED` |

Public responses may consolidate multiple authentication failures into `AUTHENTICATION_FAILED` to avoid becoming a key/nonce **oracle**. Never expose expected MACs, secrets, or canonical bytes in responses.

## 26. Exercise: two SDKs sign the same request with different signatures

A partner uses a Java SDK and a Go SDK to call:

~~~http
POST /api/orders?tag=b&tag=a HTTP/1.1
Content-Type: application/json
X-Client-Id: client-a
X-Key-Id: client-a-k4
X-Tenant-Id: tenant-a
X-Timestamp: 2026-11-28T03:00:00Z
X-Nonce: 34cfb0e7-2d64-4f43-b45c-7f630f7a1e31
X-Signature-Version: HMAC-REQUEST-V1
X-Signature: <signature>
Content-Length: 17

{"orderId":"o-1"}
~~~

The Java SDK signs the **raw target in original order** `tag=b&tag=a` and the original body bytes. The Go SDK parses the query into a map and sorts it into `tag=a&tag=b`; the gateway normalizes the path, and the backend inspects `Content-Type` after appending `charset=utf-8`. Both Java and Go use the **same secret K4**, yet their signatures differ. A developer suggests making the backend "try both query sort orders until one matches".

Analyze:

1. Does V1 sign the `raw target` or a sorted query?
2. Why does the same secret produce two different signatures?
3. Did both SDKs preserve exact raw body bytes?
4. Does adding a parameter to `Content-Type` violate the illustrative V1 profile?
5. May the gateway alter URIs or signed headers after client signing without a contract transformation?
6. Why must you not "try both versions/normalizations until MAC matches"?
7. Which golden vector catches the Go SDK's discrepancy before integration?
8. Which test proves the backend rejects duplicate `X-Key-Id` headers?
9. If the tenant header is signed, does that automatically grant tenant permissions?
10. When adding V2 with query sorting, how do you preserve V1 compatibility and prevent downgrades?
11. In a multi-node system, how do the timestamp/nonce contract and replay store interact?
12. What telemetry should be logged without leaking request bodies or secrets?

**Solution direction:** lock down the V1 raw query representation, body digest from exact bytes, and signed headers per versioned rules; fix the Go SDK to build identical canonical bytes. The gateway must either preserve them or verify at the edge and pass a request-bound internal assertion. V2 is a separate version; each request uses one selected canonicalizer. Nonce, key state, and authorization remain independent checks after signature verification.

## 27. Pre-production canonicalization contract testing checklist

- [ ] Contract has an **ID/version**, domain separation, and reviewed byte-level specification.
- [ ] Method, raw URI/query, signed headers, body digest, timestamp, nonce, and key ID in the signed string are explicitly defined.
- [ ] Rules for UTF-8, LF, trailing newline, hex/Base64, header name ordering, and OWS are pinned down precisely.
- [ ] Duplicate/ordered queries, percent-encoding, `+`, and `%20` are defined; no silent parse-reserialize steps.
- [ ] Duplicate/case/whitespace header behavior has clear reject/normalize rules; no layer-dependent first/last picking.
- [ ] Bodies are signed over raw bytes at a single agreed trust boundary; never deserialize and re-serialize JSON.
- [ ] Empty bodies, JSON with differing whitespace, Unicode, binary, gzip, and multipart are covered per route contract.
- [ ] Independent **golden canonical bytes** exist; golden HMAC signatures are independently computed and cross-checked.
- [ ] `HmacSHA256` primitive has public test vector checks; do not rely solely on positive round-trips.
- [ ] Every SDK/language, gateway, and Spring verifier PASSES the **same versioned fixtures**.
- [ ] Negative tests cover target, signed header, body, timestamp, nonce, and version tampering.
- [ ] Positive controls run on the same route to prevent Clock/route errors from masking 401 causes.
- [ ] HMAC verifier uses the **exact secret for the key ID**; never falls back to other keys on MAC mismatch.
- [ ] Key rotation/revocation and client/tenant status have dedicated tests immune to stale cache bypasses.
- [ ] Atomic nonce claims occur after valid MACs, timestamp window/retention suffices, and multi-node replay is tested.
- [ ] Backend and gateway lock down **one verification point** and external/internal raw-target rules across rewrites.
- [ ] Client-sent forwarded/original URI and gateway identity headers are stripped/rejected; internal assertions are verified.
- [ ] MVC performs bounded capture and exact body replay; WebFlux manages `DataBuffer` release, cancellation, and backpressure.
- [ ] HTTP transfer chunking or compression never introduces representation ambiguity.
- [ ] Effective tenant, action, and resource always pass through authorization after HMAC passes.
- [ ] When adding V2, legacy V1 golden vectors remain unchanged, allowlists exist, and no version fallback occurs on invalid signatures.
- [ ] CI runs schema/golden-byte/HMAC-primitive/cross-language/integration/E2E suites upon app, SDK, and proxy changes.
- [ ] Logs and metrics never expose shared secrets, full signatures, raw bodies, or sensitive canonical requests.
- [ ] Dashboards track bounded contract version, route, and reason labels; drift is validated against ground-truth fixtures.
- [ ] Negative tests prove **zero side effects** occur before authentication and authorization succeed.

**A canonicalization contract is a byte-level protocol, not a private implementation detail of Java, Go, or a proxy.** Sound testing requires independent golden fixtures, exact canonical byte and HMAC comparisons, verification of real HTTP transformations, version compatibility, and rejection of ambiguous fallbacks. Only after proving both ends sign the **exact same byte sequence** can you reliably evaluate shared secrets, timestamp/nonce anti-replay, key rotation, and authorization atop trustworthy HMAC proof.

# Header Order: Header Ordering in Canonical Requests Using HMAC

HTTP allows senders, proxies, and HTTP libraries to represent multiple **header fields** in different orders. However, **HMAC-SHA256** authenticates **a specific byte sequence**: swapping the position of two lines in the canonical request alters the input bytes and usually alters the signature accordingly. Therefore, when designing HMAC request authentication, you must clearly distinguish between **header order on the wire (wire order)** and **header order chosen for signing (canonical order)**.

The **Header order** lesson belongs to the **Header canonicalization** chapter in the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The module builds HTTP request authentication using a shared secret and a canonical request containing method, URI, headers, or body under a signing contract. Choosing header order directly affects the ability of the client and verifier to compute the same signature, especially when traversing proxies/gateways, translating HTTP/1.1 ↔ HTTP/2, handling duplicate headers, timestamps/nonces, and during key rotation.

**Guiding conclusion:** For single-valued allowlisted headers, specify **one fixed canonical order**, independent of the order header lines arrive. Never arbitrarily **sort values of repeated headers** if value order carries meaning; ambiguous cases should be rejected or have their own signing contract. A valid header signature also does not replace authorization checks.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why the order of **differently named headers** usually does not determine HTTP semantics, yet canonical bytes used for HMAC depend on order.
2. Distinguish field name order from the order of **multiple field lines with the same name**, and explain why arbitrarily merging/sorting duplicates can distort meaning.
3. Design a fixed signed header list, normalize **names** to ASCII lowercase, and build canonical strings in the **published order**.
4. Reject duplicate/ambiguous signed headers, headers merged outside the contract, values containing CR/LF, and proxy-rewritten data.
5. Practice Java 17 using `Mac`, `MessageDigest`, and `HttpRequest` to sign and verify even when independent headers are reordered.
6. Combine header order with timestamp/nonce, body digest, key rotation, trust boundaries, and authorization.

## 2. Two Types of "Order" to Keep Separate

### 2.1. Header Field Line Order on an HTTP Request

The following two requests can carry the exact same application information:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Timestamp: 1795831200
X-Nonce: 00112233445566778899aabbccddeeff
Content-Length: 33

{"orderId":"ord-1","amount":1000}
~~~

~~~http
POST /v1/payments?currency=VND HTTP/1.1
X-Nonce: 00112233445566778899aabbccddeeff
X-Timestamp: 1795831200
X-Client-Id: partner-42
Content-Length: 33
Host: api.example.test
Content-Type: application/json

{"orderId":"ord-1","amount":1000}
~~~

In the example, **differently named headers** change order. `Content-Length` is merely to illustrate framing; it is not an input to the signing contract presented below. For differently named fields, systems should not rely on positional order as they pass through multiple HTTP hops.

This **does not mean all header ordering is meaningless**. In the HTTP field model, **the order of values across multiple field lines with the same name can matter**; when merging them into a list is allowed, merging must preserve value order. Some fields, especially `Set-Cookie` in responses, also have special rules and should not use a generic merge. You cannot infer from "header order doesn't matter" that "all headers and values can be sorted arbitrarily".

### 2.2. Order in the Canonical HMAC String

If two sides construct these two strings:

~~~text
content-type:application/json
x-client-id:partner-42
x-timestamp:1795831200
~~~

~~~text
x-timestamp:1795831200
content-type:application/json
x-client-id:partner-42
~~~

then their UTF-8 bytes are **different**, despite identical name/value pairs. Hence:

~~~text
HMAC_SHA256(secret, canonicalA) != HMAC_SHA256(secret, canonicalB)
~~~

in the general case. HMAC is not broken; **the two sides signed two different messages**.

| Concept | Essence | Implementation rule |
| --- | --- | --- |
| Wire header order | Position of field lines in the HTTP message | Do not use as HMAC order for independent headers. |
| Header name canonicalization | E.g., `X-Timestamp` → `x-timestamp` | Define name normalization, validate valid ASCII names. |
| Signed header set | List of required header names included in the signature | Taken from **contract and server policy**, never let clients reduce signing scope arbitrarily. |
| Canonical header order | Position of `name:value` lines in the canonical string | Fixed in contract or sorted by an agreed exact rule. |
| Header value order | Order of elements in multi-valued headers | Preserve original semantics; do not auto-sort, mix, or improperly merge fields. |
| Pseudo-header order | HTTP/2, HTTP/3 metadata such as `:method`, `:path` | Follow protocol requirements; do not treat as arbitrary application headers. |

## 3. Why Is Canonical Order Needed?

Imagine a client sends a request with:

~~~text
X-Key-Id: key-2026-11
Content-Type: application/json
X-Client-Id: partner-42
~~~

The client iterates its header map in insertion order and signs. The verifier uses another map iterating in a different order:

~~~text
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-11
~~~

When both sides join lines **without specifying an order**, signatures can differ even without an attack. Worse, a proxy allowed to reorder field lines causes random verification failures. Defining a canonical order eliminates this non-determinism.

There are two valid approaches when applied consistently:

1. **Fixed order**: a V1 contract explicitly specifies the order of each signed header, e.g., `content-type` then `x-client-id` then `x-content-sha256`, etc.
2. **Deterministic sorting**: normalize header names to ASCII lowercase, sort names lexicographically by **ASCII bytes**, then build canonical lines in sorted name order.

For a fixed set of headers, the two approaches might yield the same output, yet **must not be assumed always equivalent**: a predefined list order may differ from lexicographic order. Publish a single rule and provide test vectors so two implementations do not interpret differently.

### 3.1. Why Avoid Arbitrary Field Subsets?

Some protocols use a signed-header-list such as:

~~~text
signed-headers:content-type;x-client-id;x-content-sha256;x-key-id;x-nonce;x-timestamp
~~~

This list must be defined by the **contract** or checked by the server against a **mandatory allowlist**, including order. If the client were allowed to send:

~~~text
signed-headers:x-timestamp
~~~

and the verifier for "compatibility" only verified timestamp, a client/proxy could alter the unsigned method, URI, or body. The **signing scope** problem is more dangerous than reordering headers.

**This lesson's convention:** signed headers form a **fixed** set, with ASCII lowercase names in ascending lexical order. There is no free negotiation from the client; the server builds and enforces that exact set.

## 4. Signing Contract `HMAC-HEADER-ORDER-V1`

For a payment creation endpoint, define an example:

| Component | Rule |
| --- | --- |
| Version | `HMAC-HEADER-ORDER-V1`, single literal |
| Method | Exact `POST`, case-sensitive |
| Request target | Raw path + raw query matching the processed request |
| Audience | `payments-api` from verifier policy |
| Signed header set | Exactly the **6 headers** in the table below, none missing/duplicated |
| Signed name | ASCII lowercase from field name |
| Header value | **One** validated value; no CR/LF/HTAB or leading/trailing SP in illustrative contract |
| Canonical header line | `name:value`, no SP after `:` |
| Order | Sort **ASCII lexicographic ascending** on lowercase names |
| Delimiter | LF (byte `0A`), **no** trailing LF |
| Body | SHA-256 of exact body bytes, lowercase hex |
| Signature | HMAC-SHA256, full 32-byte tag, standard padded Base64 |

### 4.1. Signed Header List and Canonical Order

| Position | Canonical name | Example value | Why sign? |
| ---: | --- | --- | --- |
| 1 | `content-type` | `application/json` | Protects body interpretation. |
| 2 | `x-client-id` | `partner-42` | Binds client identity/key lookup. |
| 3 | `x-content-sha256` | `<64-hex-lowercase>` | Binds body bytes. |
| 4 | `x-key-id` | `key-2026-11` | Selects the exact shared secret version. |
| 5 | `x-nonce` | `<32-hex-lowercase>` | Prevents replay when server claims nonce. |
| 6 | `x-timestamp` | `<unix-epoch-seconds>` | Validates time window. |

`content-type` comes before `x-*`; within the `x-*` group, `x-client-id` precedes `x-content-sha256` because `l` in `client` precedes `o` in `content`. Sort by **canonical name**, not by value and not by wire header position.

### 4.2. Complete Canonical Data

~~~text
HMAC-HEADER-ORDER-V1
POST
/v1/payments?currency=VND
audience:payments-api
signed-headers:content-type;x-client-id;x-content-sha256;x-key-id;x-nonce;x-timestamp
content-type:application/json
x-client-id:partner-42
x-content-sha256:<64-hex-lowercase>
x-key-id:key-2026-11
x-nonce:<32-hex-lowercase>
x-timestamp:<unix-epoch-seconds>
~~~

The `<...>` strings are placeholders, not signed literally. The client fills in real values, joins in exact order, and computes:

~~~text
bodyHash       = lowerHex(SHA256(actualBodyBytes))
canonicalBytes = UTF8(joinWithLF(canonicalLines))
tagBytes       = HMAC_SHA256(sharedSecretBytes, canonicalBytes)
signatureB64   = Base64_standard_padded(tagBytes)
~~~

This contract **does not** include `X-Signature` in the signed headers list (avoiding a self-signing loop). Headers automatically added by the HTTP stack such as `Content-Length`, `User-Agent`, or `Connection` are not included in the signature unless specified by the contract. However, **not signing** a security-impacting field can create a vulnerability: any header governing routing, permissions, content decoding, tenant, or method override must be signed or independently rejected/controlled by the system.

### 4.3. Signature Line Order and HTTP Wire Order Need Not Match

A client may place `X-Timestamp` at the start of the HTTP message and `Content-Type` near the end. The verifier still uses the **fixed 6-line order shown in the table**. This is the benefit of canonical order: independence from field line display order across hops.

HMAC only protects signed fields with the **values the verifier actually uses**. If a gateway adds `Content-Encoding: gzip`, modifies `Host`, or alters the raw URI before verify, header-order stability alone will not resolve representation differences. Trust boundaries must be designed and method, URI/body/audience bound as well.

## 5. Duplicate Header Names: Do Not Auto-Merge or Sort Values

### 5.1. Differently Named Headers vs. Same-Name Headers Are Not Alike

Example of two field lines sharing the same name:

~~~http
X-Client-Id: partner-42
x-client-id: partner-99
~~~

HTTP field names are **case-insensitive**, so these are **two occurrences of the same header name**. Some libraries keep a list of two values; others may merge them or take the first/last value. If signer and verifier choose differently, **header ambiguity** and identity/authorization mismatches can happen.

**This lesson's policy:** for each signed header in the 6 required names, accept **exactly one field line and one value**. Do not accept repeated fields, even with identical values:

~~~http
X-Timestamp: 1795831200
x-timestamp: 1795831200
~~~

On some HTTP stacks, two field lines may be merged before the application receives them. In that case, application code seeing a single string does not mean the original input was truly single-valued. Strict validation must be placed **at a parser/ingress able to observe** field line counts, or a parser configured to reject duplicate security-sensitive fields upfront must be used.

### 5.2. Forbid "Sort All Values" as a Generic Normalization Algorithm

Consider a multi-valued field where order carries meaning:

~~~http
Accept: application/json
Accept: text/plain
~~~

In list-structured fields, multiple field lines with the same name may sometimes be merged into a list, yet **do not arbitrarily swap value order**; order can affect preference or field-defined semantics. A strategy for signing list-valued headers must specify **list syntax, merging method, quoted-string handling, whitespace, and ordering**. Sorting field **names** alone does not grant license to sort field **values**.

Fields like `Set-Cookie` (response) or `Cookie` (request) especially follow their own rules and cannot share a generic `String.join(",")` across all headers. Unless signing them is truly required, designing a clear single-valued signed set is preferable to avoid ambiguity.

### 5.3. CR/LF, Whitespace, and Parser Differentials

Small differences can break canonicalization:

| Situation | Risk | Illustrative policy |
| --- | --- | --- |
| `Content-Type` / `content-type` | Same field name but different case on wire | Lowercase **name** to `content-type`. |
| `Content-Type: application/json` / `Content-Type:application/json` | Syntactic whitespace may be handled differently by parsers | Accept parsed value without outer SP, construct `content-type:application/json`. |
| Value `application/json ` with trailing SP | Client/server may trim differently | Reject if SP is actually observed as part of value per contract. |
| Two `x-nonce` or `x-timestamp` | One hop takes first value, another takes last | Reject duplicates at trust boundary. |
| CR/LF in value | Header injection, line ambiguity | Reject, do not concatenate into canonical string. |
| HTAB or obs-fold | Parser differences, prone to request smuggling | Reject for signed fields in contract. |
| Header value `a,b` vs. two fields `a`, `b` | May carry different semantics per field | Disallow multi-value forms for signed headers in this lesson. |
| Unsigned header controlling business logic | Proxy can alter while HMAC stays valid | Sign, forbid, or control independently. |

HTTP header values have many field-specific syntax rules. The **single ASCII value with no extra SP/HTAB** contract here applies only to the **6 selected headers** and must not be generalized to imply every HTTP header value must be handled that way.

## 6. HTTP/1.1, HTTP/2/3, and Proxies: Where Can Order Change?

~~~mermaid
flowchart LR
    A["Client: headers in order A"] --> B["HTTP/2 proxy or gateway"]
    B --> C["Backend: headers in order B"]
    C --> D["Parse and validate signed headers"]
    D --> E["Sort fixed canonical names"]
    E --> F["HMAC verify and replay checks"]
~~~

For HTTP/2/HTTP/3, `:method`, `:path`, `:authority` are **pseudo-headers** with protocol-specific positioning and syntax, and must not be treated as ordinary application headers. When translating to HTTP/1.1, the gateway can build the request line and `Host` from pseudo-headers. The fact that HTTP/2 header names are transmitted in lowercase **does not** mean the method value `POST` should also be lowercased.

However, for single-valued signed headers, the verifier must still produce the **same canonical order** regardless of the order provided by an HTTP/1.1 request line, HTTP/2 header block, or framework map.

| Situation | What can happen? | Measure |
| --- | --- | --- |
| Reverse proxy reorders differently named field lines | HMAC fails if wire order is used | Sort/fixed order on signed names. |
| Proxy lowercases header names | `X-Nonce` becomes `x-nonce` | Mandate lowercase **header name**, do not alter value. |
| Proxy merges duplicate field lines | Loses occurrence count and value order | Reject security-sensitive duplicates at trusted ingress before merging. |
| HTTP/2 → HTTP/1.1 translates `:authority`/`:path` | Host/route/raw URI may be rewritten | Clearly determine method/raw URI/audience at trust boundary. |
| Gateway trims/normalizes header values | Signed value may differ | Separate parser behavior from contract value normalization. |
| Gateway adds `X-Verified: true` | Backend may trust spoofed identity | Strip external headers; authenticate gateway→backend hop, block bypass. |
| Proxy compresses/decompresses body | SHA-256 of body bytes differs | Bind Content-Encoding or reject transforms not permitted by contract. |
| Proxy alters unsigned header used for routing | Routes client to different resource | Add to signed scope or forbid using that data for security decisions. |

**Key takeaway:** Canonical order does not replace deciding **which fields must be signed** and **where the server reads them**. If the client signs `X-Timestamp` but the backend executes using an unsigned `X-Effective-Timestamp` field, a vulnerability remains even if the list is sorted properly.

## 7. Java 17: Signing Headers Independent of Wire Order

The Java 17 example below directly implements the **HMAC-HEADER-ORDER-V1** contract and simulates a verifier. Simulated data uses `List<Header>` preserving **order and duplicate fields** for illustration. This is not a production HTTP parser; in real systems, duplicates must be caught at ingress before an HTTP library merges them.

The `canonical(...)` function does not iterate the list in input order. It:

1. Lowercases signed header names via `Locale.ROOT`, permitting only the **defined** set of names.
2. Rejects duplicate signed headers even if names differ in case.
3. Validates value formats; specifically, the body digest must match the **actual received body bytes**.
4. Builds the `signed-headers` line and `name:value` lines per immutable **SIGNED_ORDER**.
5. Computes HMAC over the **UTF-8 bytes** of the canonical string.

### 7.1. Complete Program

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HeaderOrderHmacExample {
    private static final String METHOD = "POST";
    private static final String TARGET = "/v1/payments?currency=VND";
    private static final String AUDIENCE = "payments-api";
    private static final String CLIENT_ID = "partner-42";
    private static final String KEY_ID = "key-2026-11";
    private static final SecureRandom RNG = new SecureRandom();
    private static final List<String> SIGNED_ORDER = List.of(
        "content-type",
        "x-client-id",
        "x-content-sha256",
        "x-key-id",
        "x-nonce",
        "x-timestamp"
    );

    record Header(String name, String value) {}

    record SignedRequest(
        String method, String rawTarget,
        List<Header> headers, byte[] body, String signature
    ) {}

    // Only to demonstrate replay within one JVM, no TTL yet.
    static final class DemoNonceStore {
        private final Set<String> seen = ConcurrentHashMap.newKeySet();

        boolean claim(String clientId, String nonce) {
            return seen.add(clientId + ":" + nonce);
        }
    }

    static Map<String, String> checkedHeaders(List<Header> lines) {
        if (lines == null) {
            throw new IllegalArgumentException("Missing HTTP headers");
        }
        Map<String, String> signed = new HashMap<>();
        for (Header line : lines) {
            if (line == null || line.name() == null ||
                line.value() == null) {
                throw new IllegalArgumentException("Null header");
            }

            String name = line.name().toLowerCase(Locale.ROOT);
            // Demo rejects headers controlling content/method transformation.
            if (name.equals("content-encoding") ||
                name.equals("x-http-method-override")) {
                throw new IllegalArgumentException(
                    "Header disallowed by contract"
                );
            }
            if (!SIGNED_ORDER.contains(name)) {
                // Other HTTP headers are handled per ingress policy.
                // Do not implicitly trust them for routing/authorization.
                continue;
            }
            String value = line.value();
            if (value.isEmpty() ||
                value.charAt(0) == ' ' ||
                value.charAt(value.length() - 1) == ' ' ||
                value.indexOf('\t') >= 0 ||
                value.indexOf('\r') >= 0 ||
                value.indexOf('\n') >= 0) {
                throw new IllegalArgumentException(
                    "Non-canonical signed header value"
                );
            }
            // putIfAbsent catches duplicates including X-NONCE/x-nonce.
            if (signed.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                    "Duplicate signed header: " + name
                );
            }
        }
        if (signed.size() != SIGNED_ORDER.size()) {
            throw new IllegalArgumentException(
                "Missing one or more signed headers"
            );
        }
        if (!"application/json".equals(signed.get("content-type")) ||
            !CLIENT_ID.equals(signed.get("x-client-id")) ||
            !KEY_ID.equals(signed.get("x-key-id")) ||
            !signed.get("x-content-sha256").matches("[0-9a-f]{64}") ||
            !signed.get("x-nonce").matches("[0-9a-f]{32}") ||
            !signed.get("x-timestamp").matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException(
                "Signed header invalid format/policy"
            );
        }
        return signed;
    }

    static String sha256Hex(byte[] body)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(body)
        );
    }

    static String canonical(String method, String rawTarget,
            List<Header> headerLines, byte[] body)
            throws GeneralSecurityException {
        if (!METHOD.equals(method) || !TARGET.equals(rawTarget) ||
            body == null) {
            throw new IllegalArgumentException(
                "Method/URI/body violates contract"
            );
        }
        Map<String, String> headers = checkedHeaders(headerLines);
        String actualBodyHash = sha256Hex(body);
        if (!actualBodyHash.equals(headers.get("x-content-sha256"))) {
            throw new IllegalArgumentException("Body hash mismatch");
        }

        StringBuilder text = new StringBuilder();
        text.append("HMAC-HEADER-ORDER-V1\n")
            .append(method).append('\n')
            .append(rawTarget).append('\n')
            .append("audience:").append(AUDIENCE).append('\n')
            .append("signed-headers:")
            .append(String.join(";", SIGNED_ORDER));
        // Do not use appearance order of headerLines.
        for (String name : SIGNED_ORDER) {
            text.append('\n').append(name).append(':')
                .append(headers.get(name));
        }
        return text.toString(); // No trailing LF.
    }

    static byte[] hmac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static SignedRequest sign(byte[] secret, Clock clock)
            throws GeneralSecurityException {
        byte[] body = "{\"orderId\":\"ord-123\",\"amount\":50000}"
            .getBytes(StandardCharsets.UTF_8);
        String bodyHash = sha256Hex(body);
        byte[] nonceBytes = new byte[16];
        RNG.nextBytes(nonceBytes);
        String nonce = HexFormat.of().formatHex(nonceBytes);
        String timestamp = Long.toString(
            clock.instant().getEpochSecond()
        );

        // List order intentionally NOT alphabetical.
        List<Header> lines = List.of(
            new Header("X-Timestamp", timestamp),
            new Header("X-Nonce", nonce),
            new Header("Content-Type", "application/json"),
            new Header("X-Key-Id", KEY_ID),
            new Header("X-Content-SHA256", bodyHash),
            new Header("X-Client-Id", CLIENT_ID)
        );
        String text = canonical(METHOD, TARGET, lines, body);
        String signature = Base64.getEncoder().encodeToString(
            hmac(secret, text)
        );
        return new SignedRequest(
            METHOD, TARGET, lines, body, signature
        );
    }

    static boolean verify(SignedRequest request, byte[] secret,
            Clock clock, DemoNonceStore nonces)
            throws GeneralSecurityException {
        if (request == null || request.signature() == null) {
            return false;
        }
        final String text;
        final Map<String, String> headers;
        try {
            headers = checkedHeaders(request.headers());
            text = canonical(
                request.method(), request.rawTarget(),
                request.headers(), request.body()
            );
        } catch (IllegalArgumentException invalid) {
            return false;
        }

        final long timestamp;
        try {
            timestamp = Long.parseLong(headers.get("x-timestamp"));
        } catch (NumberFormatException overflow) {
            return false;
        }
        long now = clock.instant().getEpochSecond();
        // Demo window: max 300 s past, max 60 s future.
        if (timestamp < now - 300 || timestamp > now + 60) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(request.signature());
        } catch (IllegalArgumentException badBase64) {
            return false;
        }
        if (supplied.length != 32 ||
            !Base64.getEncoder().encodeToString(supplied)
                .equals(request.signature())) {
            return false;
        }
        byte[] expected = hmac(secret, text);
        if (!MessageDigest.isEqual(expected, supplied)) {
            return false;
        }
        // Claim nonce after valid MAC; production uses shared store with TTL.
        return nonces.claim(
            headers.get("x-client-id"), headers.get("x-nonce")
        );
    }

    public static void main(String[] args) throws Exception {
        byte[] secret = new byte[32];
        RNG.nextBytes(secret); // Test secret within one process.
        Clock fixed = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"), ZoneOffset.UTC
        );
        SignedRequest request = sign(secret, fixed);

        // Build HttpRequest with headers in exact client order.
        URI uri = URI.create(
            "https://api.example.test" + request.rawTarget()
        );
        HttpRequest.Builder builder = HttpRequest.newBuilder(uri)
            .POST(HttpRequest.BodyPublishers.ofByteArray(request.body()));
        for (Header h : request.headers()) {
            builder.header(h.name(), h.value());
        }
        HttpRequest httpRequest = builder
            .header("X-Signature", request.signature())
            .build(); // Not sent over network in example.

        // Reversed wire order, signature unchanged due to fixed canonical order.
        List<Header> reversed = new ArrayList<>(request.headers());
        Collections.reverse(reversed);
        SignedRequest reordered = new SignedRequest(
            request.method(), request.rawTarget(), reversed,
            request.body(), request.signature()
        );
        if (!verify(request, secret, fixed, new DemoNonceStore()) ||
            !verify(reordered, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Reversing header order must remain valid");
        }

        // Duplicate headers rejected even with different capitalization.
        List<Header> duplicated = new ArrayList<>(request.headers());
        duplicated.add(new Header(
            "x-nonce", checkedHeaders(request.headers()).get("x-nonce")
        ));
        SignedRequest duplicateRequest = new SignedRequest(
            request.method(), request.rawTarget(), duplicated,
            request.body(), request.signature()
        );
        if (verify(duplicateRequest, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Duplicate signed header must be rejected");
        }

        // Alter signed header value while keeping old tag.
        List<Header> modified = new ArrayList<>();
        for (Header h : request.headers()) {
            modified.add(h.name().equalsIgnoreCase("X-Client-Id")
                ? new Header(h.name(), "partner-attacker")
                : h);
        }
        SignedRequest tampered = new SignedRequest(
            request.method(), request.rawTarget(), modified,
            request.body(), request.signature()
        );
        if (verify(tampered, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Altering signed header must be rejected");
        }

        DemoNonceStore replay = new DemoNonceStore();
        if (!verify(request, secret, fixed, replay) ||
            verify(request, secret, fixed, replay)) {
            throw new AssertionError("Replay must be rejected");
        }
        System.out.println("PASS: " + httpRequest.method()
            + ", canonical header order/duplicate/tampering/replay");
    }
}
~~~

### 7.2. Things the Example Deliberately Does Not Handle

- `List<Header>` simulates raw field lines to catch duplicates, but `java.net.http.HttpRequest` and server frameworks may normalize/merge headers. A **production server** must enforce blocking duplicates at ingress/parser where original field lines are visible; once merged, the application can hardly prove uniqueness.
- `checkedHeaders` allows headers outside the signed set to illustrate the existence of HTTP metadata. Do not use any **unsigned** header to determine routing, identity, tenant, content decoding, or authorization without proper controls.
- The example rejects `Content-Encoding` and `X-HTTP-Method-Override` because body and method have fixed contracts. If an application supports them, their content/security meaning must be brought into the signing scope and parser policy.
- `DemoNonceStore` is shared inside a single JVM, **without TTL**; production must have a shared atomic store with TTL covering the timestamp window and working across replicas.
- Client and verifier in the example use the same random secret for testing. Production requires a secret manager, key lookup by client ID + key ID, and checks for audience, active/revoked status, expiration date, and rotation.
- `TARGET` and `METHOD` are fixed to one endpoint for illustration; a real API needs canonical raw URI/query from the received request, route checking, parser/encoding, body bytes, and authorization.

## 8. Field Order and Checking HMAC Bytes

**Never equate "correct field order" with "guaranteed valid signature".** Many other causes can make canonical bytes diverge:

| Cause | Example | Fix |
| --- | --- | --- |
| Different order of signed names | Client sorts lexically; verifier follows map order | Fix `SIGNED_ORDER` via contract and tests. |
| Different capitalization of **name** | `X-Key-Id` vs `x-key-id` | Use ASCII lowercase for canonical names. |
| Different **value** | `application/json` vs `application/json; charset=utf-8` | Define exact value policy, do not assume equivalence. |
| Extra SP after `:` | `x-client-id: partner-42` vs `x-client-id:partner-42` | Canonical line has no SP after `:`. |
| LF vs CRLF | One side uses LF, the other CRLF | Join lines with exact one LF byte, do not use OS newline. |
| Trailing LF | One side appends newline after last header | Contract defines **no** trailing LF. |
| JSON body re-serialized | Whitespace or JSON field order differs | SHA-256 on exact body bytes sent by client. |
| URI rewrite | Proxy decodes `%2F` to `/` or reorders query | Sign exact raw target and verify at trust boundary. |
| Wrong Key ID | Verifier picks different secret | Bind key ID in canonical string and key store. |
| Altered timestamp/nonce | HMAC mismatch | Include both fields in signed set and enforce replay checks. |

### 8.1. Safe Debugging Strategy

When HMAC mismatches between client/server, never log raw secrets or payment bodies. In a test environment with dummy data, you can compare:

1. Contract version, method, and raw URI.
2. **Signed names list** in order; confirm both sides define the same list with no duplicates.
3. Each signed value after the parser, string length and UTF-8 bytes, presence or absence of unusual whitespace/delimiters.
4. SHA-256 of actually sent/received body bytes, along with Content-Type and Content-Encoding policy.
5. Key ID/audience, timestamp/nonce, Base64 decoding result, and **32-byte tag length**.

In production, log controlled non-sensitive info such as request ID, error code, version, and **list of header names**. Sensitive header values, signatures, and digests of secret data may also need to be restricted in logs; never dump secrets for "quick debugging".

## 9. Replay, Key Rotation, and Authorization Independent of Header Order

### 9.1. Timestamp and Nonce

If a proxy captures a valid request and replays it verbatim within the allowed window, **HMAC and canonical order remain valid**. To prevent replay:

1. Sign `x-timestamp` and `x-nonce` in the canonical string in fixed order.
2. The server checks timestamp against the **server clock** within a defined window, e.g., max 300 seconds in the past and max 60 seconds in the future.
3. **After valid HMAC**, atomically claim the nonce in a store shared across replicas; duplicate nonces must be rejected.
4. Nonce TTL must cover the entire interval the request remains acceptable, including cases where the timestamp is ahead of the server clock within allowed limits.

For operations with side effects like `POST /v1/payments`, retrying with a **new nonce** can produce a valid signature for the same business action. A signed **idempotency key** processed atomically in the business layer is needed to prevent duplicate transactions.

### 9.2. Key Rotation

Do not use header wire order to select keys. The verifier must extract the single-valued `x-client-id` and `x-key-id`, look up the key store by identity/key ID pair, and check **algorithm, audience, expiration, and revocation status**. During rotation, the server may allow old/new keys within a clear transition window while still enforcing the **same canonical contract** or per-key specified version.

Do not automatically try every key with every algorithm and every header order until a signature matches. Such a "fallback" wastes resources and risks creating a downgrade path that accepts ambiguous representations.

### 9.3. Authentication Differs from Authorization

A valid HMAC proves the request matches the secret and **signed bytes**; it does not prove the client is allowed to access every tenant, resource, or action. The backend must still:

- Bind the authenticated identity to tenant, roles/scopes, and resource.
- Use the exact signed and verified method/URI/body when routing.
- Reject clients with a valid signature that exceed their permissions.

Properly sorting headers cannot fix an **authorization** bug or an **unsigned header** mistakenly trusted as identity by the backend.

## 10. Header Order Test Matrix

Create a test client and verifier with a dedicated shared secret. Run unit tests in one JVM first, then real integration tests across HTTP/1.1, HTTP/2, and the gateway. For replay tests, keep the same nonce; other independent tests need fresh nonces.

| Test case | Input/operation | Expected result |
| --- | --- | --- |
| Happy path | All 6 signed headers, valid body/URI/method | Canonical and tag match; proceed to freshness/nonce/authorization. |
| Reverse wire order | Reverse all differently named field lines | **Same canonical HMAC**, if values/meaning unchanged. |
| Different header name case | `X-Nonce` replaced by `x-nonce` | Produces same canonical name; tag unchanged. |
| Wrong canonical order violating contract | Verifier signs in arbitrary map order | Test must fail; fix implementation per `SIGNED_ORDER`. |
| Missing signed header | Omit `x-key-id` or `x-content-sha256` | Reject, do not auto-remove from signed set. |
| Case-different duplicate | `X-Timestamp` and `x-timestamp` | Reject at ingress/parser; do not pick first/last value. |
| Identical-value duplicate | Two identical `X-Nonce` headers | Reject per single-value contract. |
| Merged values | Single header `x-client-id: partner-42, partner-99` | Reject due to format/identity policy violation. |
| Value OWS | Trailing SP or internal HTAB in signed header | Reject per illustrative contract. |
| CRLF injection | Inject newline into signed value | Parser or validation rejects before verify. |
| Unsigned field controlling method | Add `X-HTTP-Method-Override: DELETE` | Reject, do not alter effective method. |
| Disallowed content encoding | Add `Content-Encoding: gzip` | Reject, do not silently transform body. |
| Body altered after signing | Change JSON amount | SHA-256/body hash and HMAC mismatch. |
| URI altered after signing | Change `currency=VND` query | HMAC mismatch or route rejection. |
| HTTP/1.1 ↔ HTTP/2 | Field names lowercased and field order may change | Same canonical for signed data; pseudo-headers handled per contract. |
| Header from untrusted proxy | Client sets `X-Verified: true` | Cannot bypass verification/authorization. |
| Key rotation | Key ID active, overlap, revoked | Select right secret per policy; revoked key rejected. |
| Sequential replay | Resend exact signature/timestamp/nonce | Subsequent request rejected despite valid HMAC. |
| Concurrent replay | Two replicas receive same nonce | At most one atomic claim succeeds. |
| Missing permission | Valid HMAC but different tenant | Authentication may PASS, **authorization DENY**. |

### Self-Check Questions

1. Why should two requests with the same set of **differently named headers** in different wire order still produce the same HMAC under this lesson's contract?
2. What is the difference between **sorting header names** and **sorting values of a repeated header**?
3. Are two field lines `X-Client-Id` and `x-client-id` two different names? Why must the verifier reject duplicates?
4. If a client sends a signed headers list containing only `x-timestamp` and the server accepts it, which unsigned fields can an attacker manipulate?
5. In HTTP/2, should `:method` and `:path` be put into canonical form as ordinary headers or via the contract's method/request-target?
6. Does a valid HMAC after reversing header order guarantee the request is not replayed? What else is needed?
7. Why might a client with a valid signature on `POST /v1/payments` still be rejected when paying on behalf of another tenant?

## 11. Implementation Checklist

- [ ] Clearly distinguish **wire header order** from **canonical header order**; do not rely on map iteration or field line order for signing.
- [ ] Publish fixed/sorted order and test vectors in the signing contract; identical order at signer/verifier.
- [ ] Lock down the mandatory **signed header set**, forbidding clients from dropping security fields; bind method, raw URI, body digest, and audience.
- [ ] Normalize **header names** to ASCII lowercase; do not auto-normalize values inconsistently with field semantics.
- [ ] For single-valued signed headers, reject case-insensitive duplicates, ambiguously merged fields, CR/LF, HTAB, and out-of-contract OWS at ingress.
- [ ] Do not generically sort/merge repeated values; multi-valued fields if signed must have a dedicated contract preserving order and parsing rules.
- [ ] Define a single LF delimiter, no trailing LF, UTF-8 encoding, and exact `name:value` format.
- [ ] HTTP/1.1, HTTP/2/3, and proxies/gateways must yield the same signed data; pseudo-headers/authority/path have dedicated handling.
- [ ] Secrets are managed by client ID/key ID, audience, expiration, and rotation; no fallback across multiple keys/algorithms/orderings.
- [ ] Timestamp and nonce are in the signed set; shared atomic nonce store has TTL; idempotency protects side effects.
- [ ] Backend trusts identity only across the authenticated boundary and enforces **authorization** by method, tenant, and resource.
- [ ] Test reordering, duplicates, HTTP protocol translation, body/URI rewrites, replay, key rotation, and gateway bypass paths.

**Remember:** **Header order** in HMAC authentication is the **byte order of signed header lines in the canonical request**, not the arbitrary order received by the HTTP stack. Define the signed name list, sort names by a consistent rule, reject duplicate/ambiguous headers, and preserve value meaning. Accurate canonical order stabilizes signatures across proxies, while security still requires full signing scope, secure secrets, timestamp/nonce, key management, and authorization.

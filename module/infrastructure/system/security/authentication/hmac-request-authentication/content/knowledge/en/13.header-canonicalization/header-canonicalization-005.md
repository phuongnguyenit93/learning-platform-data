# Duplicate Headers in HTTP: Safe Canonicalization When Signing Requests with HMAC

## 1. The Problem: One Header, Multiple Values

**Duplicate headers (duplicate HTTP field lines)** occur when the same HTTP header name appears more than once in a request. For example:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
content-type: text/plain
X-Key-Id: merchant-A
X-Key-Id: merchant-B
```

HTTP field names are **case-insensitive**; therefore `Content-Type` and `content-type` are **the same name**, even though written in different case. Different HTTP stacks may interpret duplicate headers differently: pick the first line, pick the last line, return a list, join with commas, or reject. An HMAC authentication system must never assume every component reads them the same way.

The **Duplicate headers** lesson belongs to the **Header canonicalization** chapter, in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module teaches designing HTTP request authentication using **HMAC with a shared secret** and a **canonical request** comprising method, URI, headers, or body per contract; verifying signatures, preventing replay with timestamp/nonce, key rotation, proxy/gateway testing, and distinguishing **authentication** from **authorization**.

When the **HMAC verifier** picks `X-Key-Id: merchant-A` to look up the secret while a downstream **handler** or middleware receives `merchant-B`, the MAC may match the data used by the verifier yet **fail to authenticate the actual executed business context**. Similarly, if the verifier trusts `Content-Type: application/json` while the framework parses the body as `text/plain` or `application/x-www-form-urlencoded`, the signature no longer protects body interpretation.

**Principle:** Ensure **the single verified canonical value** is the **exact value used by downstream processing layers**. For security headers defined as single-valued, the most auditable protection is to **reject all duplicate-name cases before canonicalizing**.

## 2. Distinguishing Multiple Field Lines from One Value Containing a List

The following two representations are **not automatically equivalent**:

```http
Example-List: alpha
Example-List: beta
```

```http
Example-List: alpha,beta
```

The first has **two field lines**, whereas the second has only **one field line** with a comma inside the value. Multiple lines may only be merged if **that field's definition** permits list syntax and specifies how to combine them.

Principles to remember:

- **Case-insensitive field names:** `X-Key-Id`, `x-key-id`, `X-KEY-ID` all refer to the same field name. Duplicate detection must use normalized names.
- **Not every field is list-valued:** single-valued fields must not be automatically comma-joined.
- **List-syntax fields** may be combined per that field's HTTP rules, preserving **order and semantics**. Never recklessly use `split(",")` because commas can appear inside quoted-strings or values with special grammars.
- **`Set-Cookie` in responses** is a prominent exception: do not merge into a single comma-separated list.
- **`Cookie` during HTTP/2 and HTTP/1.1 translation** has dedicated handling (HTTP/2 may split into multiple field lines, typically joined using `"; "`, not a comma). If signing Cookie, a dedicated contract is required; this lesson **does not sign Cookie**.
- **Wire order of header lines** is not a sound basis for canonicalizing single-valued fields. The signing contract should publish a fixed order by name; list-valued fields need separate rules.

| Situation | Automatically comma-joined? | Policy in illustrative profile |
| --- | --- | --- |
| Two `X-Key-Id` | **No**. | Reject, even if both values are identical. |
| Two `X-Timestamp` | **No**. | Reject; do not choose first/last timestamp. |
| Two `X-Nonce` | **No**. | Reject; replay layer must use the exact signed nonce. |
| Two `X-Signature-Version` | **No**. | Reject; do not try multiple algorithms/profiles. |
| Two `X-Signature` | **No**. | Reject; do not try multiple signatures until one matches. |
| Two `Content-Type` | Under this profile: **no**. | Reject; prevent parser from using a different body type than verifier. |
| Two `Accept` | HTTP has list semantics. | Canonicalize only if contract explicitly defines merge rule; this lesson does not sign Accept. |
| Two `Cookie` | No generic "comma-join" rule. | Not signed in sample; follow cookie-specific rules if needed. |
| Multiple `Set-Cookie` in response | Do not join into a single comma list. | Outside request-signing scope. |

## 3. Parser Differential Bugs and Security Impact

A common design flaw:

```text
HTTP ingress
    |
    +-- HMAC verifier: firstValue("X-Key-Id")  -> merchant-A
    |
    +-- App middleware: lastValue("X-Key-Id")  -> merchant-B
    |
    +-- Business handler: uses identity B or different body parser
```

This is a **parser differential**: two components observe the same HTTP request yet produce **two different interpretations**. A signature only proves the client knows the secret corresponding to the canonicalized data; it **does not prove** the business handler reads the same data. Duplicate headers can lead to:

1. **Identity confusion:** verifier picks key/tenant A, business layer uses tenant B.
2. **Signature-version confusion:** verifier uses v2 profile, another adapter reads v1 or silently falls back.
3. **Replay bypass:** MAC covers nonce A while the nonce store checks or records nonce B.
4. **Body interpretation mismatch:** HMAC signs SHA-256(body bytes), yet request parser and handler use different content types or framing.
5. **HTTP request smuggling/desynchronization:** at a lower layer, ambiguous framing fields like `Content-Length` and `Transfer-Encoding` can cause proxy and backend to determine different request boundaries. **HMAC cannot fix HTTP parsing bugs**.

```mermaid
flowchart TD
    A["HTTP request with 2 X-Key-Id"] --> B["Gateway merges or keeps 2 field lines"]
    B --> C["Verifier uses first value"]
    B --> D["Handler uses second value"]
    C --> E["MAC may match context A"]
    D --> F["Business logic runs under context B"]
    E --> G["Identity / access-control mismatch"]
    F --> G
    G --> H["Check duplicates early and use only verified snapshot"]
```

If the framework has already converted two lines into one string, such as `merchant-A, merchant-B`, **original line-count information may be lost**. Therefore, duplicate detection must occur at the **HTTP adapter or gateway that can still observe field lines**, or ingress must forward a checked snapshot over a trusted channel. You cannot reliably recover field line counts solely from `Map<String,String>`.

## 4. Two Canonicalization Strategies

### Strategy A: Reject Duplicate Headers for Signed Fields

This is the strategy used in this lesson and is appropriate for security fields:

1. Publish the **required signed header set** per signature version.
2. Count field lines by **lowercased name**; each signed field must have **exactly one line**, rejecting if missing or duplicated.
3. Validate values contain no CR/LF, controls, out-of-contract encodings, or ambiguous formats; specify leading/trailing whitespace rules explicitly.
4. Canonicalize **names to lowercase** and **validated values**, placing lines into the **fixed order** specified by the signing contract.
5. Reject values containing commas or list syntax if the signed field is defined as single-valued, even when appearing on **one line**.
6. Ensure handlers use the exact validated values; do not re-invoke another parser with a different policy.

**Two lines with identical values are still rejected.** For example, two `X-Nonce: same` lines are not collapsed into one: accepting variant representations helps no business logic while increasing parser-differential surface.

### Strategy B: Controlled Merging for a List-Valued Field

If an API genuinely needs to sign a field with list semantics:

- Confirm the field **is allowed to repeat** per HTTP syntax.
- Explicitly define **separator, value ordering, quoting/escaping, whitespace, empty values, and duplicate handling**.
- Client, gateway, verifier, and business handler must share **the same field interpretation**, not merely agree on MAC string generation.
- Use a **separate signature version or bump the version** if canonicalization rules change.

Suppose a system explicitly defines `Example-List` as a token list and publishes that two field lines `alpha`, `beta` equal one value `alpha,beta`. Only then can it sign:

```text
example-list:alpha,beta
```

However, this is **only a specifically defined example**; do not apply that merge to `X-Key-Id`, `Content-Type`, `X-Nonce`, or arbitrary headers.

## 5. Rules for Names, Values, Whitespace, and Line Order

### 5.1. Case-Insensitive Header Names

In canonical HMAC:

```text
Content-Type     -> content-type
X-Key-Id         -> x-key-id
X-Signature-Version -> x-signature-version
```

Java can use `toLowerCase(Locale.ROOT)` after **verifying the field name is an ASCII token**. The demo contract uses a name set of ASCII letters, digits, and hyphens, deliberately narrower than general HTTP token grammar to keep the example simple. Never use default-locale `String.toLowerCase()` on unvalidated field name input.

### 5.2. Handling OWS Without Changing Semantics

The illustrative contract specifies stripping only **SP (0x20)** or **HTAB (0x09)** at the **start/end** of signed field values. After stripping OWS, signed values in this lesson allow only **visible ASCII and internal SP**, rejecting internal HTAB, CR/LF, controls, or non-ASCII.

```text
Content-Type:   application/json
  -> canonical value: application/json

Content-Type: application/json,text/plain
  -> reject: not the single-valued Content-Type of the profile
```

Trimming OWS is a **rule of this profile**, not an obligation for every header. Do not arbitrarily use `trim()` or `strip()` when they handle whitespace kinds differently from the contract. Do not auto-lowercase header **values**: values may be case-sensitive.

### 5.3. Missing, Empty, Duplicate, and Single Line with Comma

Distinguish four forms:

```http
X-Key-Id: merchant-2026-11
```

```http
X-Key-Id:
```

```http
X-Key-Id: merchant-2026-11
X-Key-Id: merchant-2026-11
```

```http
X-Key-Id: merchant-2026-11,merchant-other
```

Under a contract requiring **one key ID matching a regex**, the last three examples **are all rejected**. The fourth example is not two repeated lines, yet the comma in the value makes it invalid. A completely missing field is also rejected, never falling back to a default key ID.

### 5.4. Canonical Order Is Fixed

Even if the client sends `X-Nonce` before `Content-Type`, canonical output follows the published order:

```text
content-type:application/json
x-key-id:merchant-2026-11
x-signature-version:hmac-header-v1
x-timestamp:2026-11-28T02:05:00Z
x-nonce:jSRtkPAw4mJeE0zB0LhlWw
```

Here we **do not sort alphabetically**, using a **fixed schema order** instead. Alphabetical sorting produces a different order; neither is inherently right or wrong, but it must never vary arbitrarily between client and server.

## 6. Illustrative Signing Contract: HMAC-HEADER-V1

Suppose a service receives payment creation requests via `POST /v1/payments` with a JSON body:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-2026-11
X-Signature-Version: hmac-header-v1
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: jSRtkPAw4mJeE0zB0LhlWw
X-Signature: <64 lowercase hex characters>

{"account":"A123","amount":100000}
```

**This is a self-defined contract for practice**, not a signature standard natively supported by all HTTP servers. Rules include:

| Component | Policy |
| --- | --- |
| Method/target | `POST` and `/v1/payments` matching configured raw target. |
| Audience | `https://api.example.test` taken from trusted route/ingress, not solely from client-declared `Host`/`X-Forwarded-Host`. |
| Signed field lines | `Content-Type`, `X-Key-Id`, `X-Signature-Version`, `X-Timestamp`, `X-Nonce`: **exactly one line per name**. |
| Signature carrier | `X-Signature`: **exactly one line**, though the signature value itself is **not** included in the signed message. |
| Field name/value | Lowercase ASCII name; trim edge SP/HTAB on values, reject controls/internal HTAB/non-ASCII in signed fields. |
| Content-Type | Exact `application/json`; `Content-Encoding` unsupported in this profile. |
| Key/profile | Unique key ID, active key, allowed audience, and signature version `hmac-header-v1`. |
| Timestamp/nonce | Signed, UTC timestamp to the second within ±5 minutes; sufficiently random unused nonce. |
| Body | SHA-256 of body bytes **actually processed by handler**, without parsing and re-serializing JSON before hashing. |
| MAC/encoding | `HmacSHA256` full **32 bytes**, encoded as **64 lowercase hex characters**, untruncated. |

Canonical request in **fixed line order**, joined by **LF (0A)**, UTF-8 encoded, and **no trailing LF**:

```text
HMAC-HEADER-V1
POST
https://api.example.test
/v1/payments
content-type:application/json
x-key-id:merchant-2026-11
x-signature-version:hmac-header-v1
x-timestamp:2026-11-28T02:05:00Z
x-nonce:jSRtkPAw4mJeE0zB0LhlWw
<64 lowercase hex characters of SHA-256(bodyBytes)>
```

The last line is a **placeholder** for the actual digest; do not sign `<` and `>`. HMAC computes:

```text
canonicalBytes = UTF8(canonicalRequest)
macBytes       = HMAC-SHA256(sharedSecret, canonicalBytes)
signatureHex   = lowercaseHex(macBytes)
```

**Important:** `X-Signature` is an output so it does not appear in the canonical message, yet must still have **exactly one field line**. Signature version and key ID are signed; that **does not replace** server checks on version allowlists, key status, service/tenant scope, or replay.

## 7. Java 17+ Example: Rejecting Duplicate Headers Before Computing HMAC

The example uses `List<FieldLine>` to retain **each individual field line**: if `Map<String,String>` were used from the start, duplicates might already have vanished. Logic includes case-insensitive name validation, rejecting missing/duplicate signed fields, canonicalizing OWS and values, verifying HMAC-SHA256, and checking the nonce.

**Precondition:** The HTTP adapter must supply field lines before merging/truncating, raw target, body snapshot, and trusted audience. The HTTP layer must independently catch malformed request framing, rule-violating header names/values, mismatched `Host`/`:authority`, conflicting `Content-Length`/`Transfer-Encoding`, or request smuggling. If the HTTP library already drops duplicates, place duplicate checks at the gateway/ingress and pass only a **protected** snapshot to the verifier.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class DuplicateSignedHeaderVerifier {
    private static final String VERSION = "hmac-header-v1";
    private static final String AUDIENCE = "https://api.example.test";
    private static final String TARGET = "/v1/payments";
    private static final HexFormat HEX = HexFormat.of();
    private static final Duration SKEW = Duration.ofMinutes(5);
    private static final Duration NONCE_TTL = Duration.ofMinutes(11);

    private static final Set<String> REQUIRED = Set.of(
            "content-type", "x-key-id", "x-signature-version",
            "x-timestamp", "x-nonce", "x-signature");

    public record FieldLine(String name, String value) {}

    // Must be raw field lines, not merged or with duplicates dropped.
    public record Request(
            String method, String rawTarget, String trustedAudience,
            List<FieldLine> rawLines, byte[] body) {}

    public record Credential(
            byte[] secret, boolean active, String audience,
            Set<String> allowedVersions) {}

    public interface CredentialStore {
        Credential find(String keyId);
    }

    public interface NonceStore {
        // Atomic insert-if-absent in a store shared across instances.
        boolean claim(String keyId, String nonce, Duration ttl);
    }

    private static String asciiFieldName(String name) {
        if (name == null || name.isEmpty()) {
            throw new IllegalArgumentException("Missing field name");
        }
        for (int i = 0; i < name.length(); i++) {
            char c = name.charAt(i);
            boolean allowed = (c >= 'A' && c <= 'Z')
                    || (c >= 'a' && c <= 'z')
                    || (c >= '0' && c <= '9') || c == '-';
            if (!allowed) {
                // Demo intentionally narrower than HTTP token grammar.
                throw new IllegalArgumentException("Invalid field name");
            }
        }
        return name.toLowerCase(Locale.ROOT);
    }

    private static String canonicalValue(String value) {
        if (value == null) {
            throw new IllegalArgumentException("Null field value");
        }
        int first = 0, last = value.length();
        while (first < last
                && (value.charAt(first) == ' '
                    || value.charAt(first) == '\t')) first++;
        while (last > first
                && (value.charAt(last - 1) == ' '
                    || value.charAt(last - 1) == '\t')) last--;

        String normalized = value.substring(first, last);
        for (int i = 0; i < normalized.length(); i++) {
            char c = normalized.charAt(i);
            // Only visible ASCII and internal SP in signed values.
            if (c < 0x20 || c > 0x7E) {
                throw new IllegalArgumentException("Unsafe field value");
            }
        }
        return normalized;
    }

    public static Map<String, String> readSignedFields(
            List<FieldLine> rawLines) {
        if (rawLines == null) {
            throw new IllegalArgumentException("Headers unavailable");
        }
        Map<String, String> fields = new HashMap<>();
        for (FieldLine line : rawLines) {
            if (line == null) {
                throw new IllegalArgumentException("Null field line");
            }
            String name = asciiFieldName(line.name());
            if (line.value() == null
                    || line.value().indexOf('\r') >= 0
                    || line.value().indexOf('\n') >= 0) {
                throw new IllegalArgumentException("Malformed field line");
            }
            // Profile forbids application-layer body compression.
            if ("content-encoding".equals(name)) {
                throw new IllegalArgumentException("Unsupported encoding");
            }
            if (REQUIRED.contains(name)) {
                String value = canonicalValue(line.value());
                if (fields.putIfAbsent(name, value) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate signed header: " + name);
                }
            }
        }
        if (!fields.keySet().equals(REQUIRED)) {
            throw new IllegalArgumentException(
                    "Missing required signed header");
        }
        return Map.copyOf(fields);
    }

    private static byte[] canonicalBytes(Request r,
                                         Map<String, String> fields)
            throws GeneralSecurityException {
        String bodyDigest = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        String canonical = String.join("\n",
                "HMAC-HEADER-V1",
                r.method(),
                AUDIENCE,
                r.rawTarget(),
                "content-type:" + fields.get("content-type"),
                "x-key-id:" + fields.get("x-key-id"),
                "x-signature-version:"
                    + fields.get("x-signature-version"),
                "x-timestamp:" + fields.get("x-timestamp"),
                "x-nonce:" + fields.get("x-nonce"),
                bodyDigest);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmacSha256(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(message);
    }

    public static boolean verify(
            Request r, CredentialStore credentials,
            NonceStore nonces, Clock clock)
            throws GeneralSecurityException {
        if (r == null || r.method() == null || r.rawTarget() == null
                || r.trustedAudience() == null || r.rawLines() == null
                || r.body() == null) return false;
        if (!"POST".equals(r.method())
                || !TARGET.equals(r.rawTarget())
                || !AUDIENCE.equals(r.trustedAudience())
                || r.body().length == 0
                || r.body().length > 1_048_576) return false;

        final Map<String, String> fields;
        try {
            fields = readSignedFields(r.rawLines());
        } catch (IllegalArgumentException ex) {
            return false;
        }

        String keyId = fields.get("x-key-id");
        String version = fields.get("x-signature-version");
        String timestampText = fields.get("x-timestamp");
        String nonce = fields.get("x-nonce");
        String suppliedHex = fields.get("x-signature");
        if (!"application/json".equals(fields.get("content-type"))
                || !keyId.matches("[A-Za-z0-9._-]{1,128}")
                || !VERSION.equals(version)
                || !nonce.matches("[A-Za-z0-9_-]{22,128}")
                || !suppliedHex.matches("[0-9a-f]{64}")) return false;

        Instant timestamp;
        try {
            timestamp = Instant.parse(timestampText);
        } catch (DateTimeParseException ex) {
            return false;
        }
        if (timestamp.getNano() != 0
                || !timestamp.toString().equals(timestampText)
                || Duration.between(clock.instant(), timestamp)
                        .abs().compareTo(SKEW) > 0) return false;

        Credential key = credentials.find(keyId);
        if (key == null || !key.active() || key.secret() == null
                || key.secret().length < 32
                || !AUDIENCE.equals(key.audience())
                || key.allowedVersions() == null
                || !key.allowedVersions().contains(VERSION)) return false;

        byte[] expected = hmacSha256(
                key.secret(), canonicalBytes(r, fields));
        byte[] supplied = HEX.parseHex(suppliedHex);
        if (!MessageDigest.isEqual(expected, supplied)) return false;

        // Only claim nonce after valid MAC; authorization is a separate step.
        return nonces.claim(keyId, nonce, NONCE_TTL);
    }
}
```

### Directly Testing the Two Same-Name Fields Case

```java
import java.util.List;

List<DuplicateSignedHeaderVerifier.FieldLine> lines = List.of(
    new DuplicateSignedHeaderVerifier.FieldLine(
        "Content-Type", "application/json"),
    new DuplicateSignedHeaderVerifier.FieldLine(
        "content-type", "application/json"),
    new DuplicateSignedHeaderVerifier.FieldLine(
        "X-Key-Id", "merchant-2026-11")
);

try {
    DuplicateSignedHeaderVerifier.readSignedFields(lines);
    throw new AssertionError("Expected duplicate rejection");
} catch (IllegalArgumentException expected) {
    System.out.println("Rejected duplicate Content-Type");
}
```

Two `Content-Type` fields with the **same value** are still rejected by `putIfAbsent` after name lowercasing. The check runs **before key lookup or HMAC computation**. The snippet also rejects `X-Key-Id: merchant-A, merchant-B` via the key ID grammar in `verify`, even when it is only a single field line.

The sample code deliberately forbids `Content-Encoding`; it is also **not a complete HTTP parser**, handling neither all HTTP token/field grammars nor list-valued fields. In production, ingress should block headers that can alter how the server interprets the request while outside the signed contract, or bind them by policy. The business processing layer must use the **same snapshot** of headers/body inspected by the verifier.

## 8. HTTP/1.1, HTTP/2, and Proxies/Gateways Can Lose Duplicates

Translating across HTTP versions and hops sometimes changes field line representations:

| Situation | Risk | Defense requirement |
| --- | --- | --- |
| HTTP/1.1 sends `X-Nonce` twice with different casing. | Verifier and replay layer read different nonces. | Count by case-insensitive name at ingress, reject. |
| Gateway merges two `X-Key-Id` into `A,B`. | Backend no longer sees the two original lines. | Block duplicates before merging and validate value grammar. |
| HTTP/2 uses `:authority` instead of `Host`. | Audience determined from untrusted field or mismatches route. | Adapter establishes trusted audience and enforces consistent authority. |
| HTTP/2 splits multiple `Cookie` fields. | Comma-joining alters cookie semantics. | Do not merge blindly; use Cookie-specific rules when needed. |
| Proxy adds `X-Forwarded-Host`. | Client can spoof header if gateway does not strip. | Only trust forwarding metadata from an authenticated gateway. |
| Reverse proxy reorders header lines. | MAC fails if canonical form depends on arrival order. | Signed fields order fixed by contract. |
| Proxy trims/merges OWS differently from client. | Canonical mismatch or altered business value. | Specify OWS explicitly and test across every hop. |
| Framework only returns `getHeader(name)`. | Unknown how many times header appeared. | Use multi-value API or check at an earlier HTTP layer. |
| Framing has duplicate/conflicting `Content-Length`, anomalous `Transfer-Encoding`. | Inconsistent parsers on two sides, request desync risk. | Validate/reject ambiguous framing at HTTP parser before HMAC. |

When HMAC is verified at the gateway, the backend must accept caller identity and request context only from a **trusted gateway** over a protected channel, blocking direct access and spoofed metadata. Never use client-supplied `X-Verified-Client` or `X-Original-URI` from the Internet to skip authentication.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / HTTP parser
    participant V as HMAC verifier
    participant H as Handler

    C->>G: HTTP request + signed headers + signature
    G->>G: Validate framing, duplicates, authority, body snapshot
    alt Ambiguous headers
        G-->>C: Reject
    else Single-valued snapshot
        G->>V: Method, target, signed fields, trusted route, body
        V->>V: Verify HMAC, timestamp, nonce, key policy
        alt Invalid HMAC/replay
            V-->>C: Reject
        else Success
            V->>H: Same snapshot + verified caller
            H->>H: Authorization + business logic
            H-->>C: HTTP response
        end
    end
```

## 9. How Do Duplicate Headers Relate to Replay, Key Rotation, and Authorization?

For HMAC request authentication, certain signed fields undergo independent checks as well:

1. **`X-Key-Id`:** the server uses one key ID to look up the secret, verify the key is active, tenant, service/audience, and scope. During key rotation, old and new keys may coexist temporarily, yet **each request selects only one key ID**.
2. **`X-Signature-Version`:** uses the exact one canonicalizer and MAC algorithm from the credential's allowlist. If MAC fails, **do not fall back** to an old version/algorithm or try multiple keys sequentially.
3. **`X-Timestamp`:** signed and checked for freshness against the server clock. Another unsigned timestamp cannot be used to extend the validity window.
4. **`X-Nonce`:** signed and claimed using an **atomic insert-if-absent** operation on a shared store; if the MAC is valid but the nonce is already used, it must still be rejected.
5. **`X-Signature`:** merely the MAC carrier; verify format/length then compare bytes via `MessageDigest.isEqual`. Never try multiple signature values on the same request.

A valid signature still only authenticates the **credential and integrity of signed bytes**; the handler must check **authorization** before creating a payment or reading a resource. HMAC also does not encrypt requests or replace **HTTPS/TLS server authentication**.

## 10. Duplicate Headers Test Matrix

Maintain **golden fixtures** recording each HTTP field line and order, canonical names/values, body bytes, key ID, signature version, expected MAC, and verdict. Beyond unit tests, send malformed requests through the exact proxy/gateway used in production.

| Test scenario | Expected outcome |
| --- | --- |
| One `Content-Type`, all signed headers present, valid HMAC, fresh nonce. | Allow proceeding to authorization. |
| Two `Content-Type`, same value but different casing. | Reject duplicate. |
| Two `Content-Type`, one JSON and one form. | Reject; do not pick first/last parser. |
| Two different `X-Key-Id` headers. | Reject before key lookup/verification. |
| One `X-Key-Id: A,B`. | Reject via value grammar, despite not being multiple lines. |
| Two `X-Signature-Version`, one legacy. | Reject; do not downgrade. |
| Two timestamps, one expired and one valid. | Reject, do not pick the convenient timestamp. |
| Two nonces, one already used. | Reject; replay store must not use a different nonce than HMAC. |
| Two `X-Signature` headers. | Reject; do not try two MACs sequentially. |
| Missing or empty signed header. | Reject per schema. |
| One signed header in different case. | Accept if syntactically valid; canonical name lowercase. |
| Value has leading/trailing OWS. | Trim SP/HTAB per contract; still validate valid value. |
| Value has CR/LF, internal HTAB, or obs-text. | Reject. |
| `Content-Type: application/json,text/plain`. | Reject because value violates contract. |
| List-shaped `Accept` field sent across multiple lines. | If signed in another profile, use list-specific contract; current sample does not sign it. |
| Cookie split across HTTP/2. | Do not auto-join with commas; follow Cookie rules. |
| Gateway merges two `X-Nonce` fields before backend. | Testing catches it; move duplicate check to ingress. |
| Duplicate `Content-Length` / conflicting with `Transfer-Encoding`. | Reject HTTP framing before HMAC. |
| Valid MAC but revoked key, old nonce, or expired timestamp. | Reject per credential/replay policy. |
| Valid MAC but caller lacks permission to create payment. | Authorization rejects. |

### Practice Exercises

1. Add two identical `X-Nonce` headers differing in name capitalization. Verify `readSignedFields` rejects before computing HMAC.
2. Test a single field line `X-Key-Id: merchant-2026-11, another`. Explain the difference between a **duplicate field line** and an **invalid value**.
3. Swap the order of valid signed headers without changing values. With a fixed canonical order, does the MAC change?
4. Test `Content-Type:   application/json ` and `Content-Type: application/ json`; determine the outcomes after OWS trimming and schema checking.
5. Send a request through a gateway configured to merge headers, observing field lines at ingress and backend. Pinpoint the step **where duplicates must be rejected**.
6. Replay the exact signed request; demonstrate that non-duplicate headers and a valid MAC are **still insufficient** without a nonce store.
7. Send a request with a key authorized for tenant A where the body requests paying for tenant B; verify authorization is still enforced.

## 11. Implementation Checklist

- [ ] Enumerate signed fields and distinguish **single-valued** from **list-valued** per HTTP definitions and signature version.
- [ ] Check field line counts by **case-insensitive** name at an unmerged boundary; reject single-valued duplicates even with identical values.
- [ ] Do not use `getHeader`, `firstValue`, or `Map<String,String>` as proof a header appeared only once.
- [ ] Validate value grammar, including **single line containing commas**, missing/empty, CR/LF, and controls.
- [ ] Canonicalize lowercase field names, OWS, and line order per contract; do not auto-merge single-valued fields.
- [ ] If signing list-shaped fields, publish a **dedicated combination rule**, order, and quoting; test with HTTP/1.1 and HTTP/2.
- [ ] HTTP layer handles authority, `Content-Length`/`Transfer-Encoding`, body snapshot, and malformed framing **before HMAC verification**.
- [ ] Gateway does not erase duplicates before the check; backend trusts identity/context only from a protected gateway.
- [ ] HMAC binds method, URI, trusted audience, signed headers, body digest, version, and schema-valid key ID.
- [ ] Check timestamp/nonce, key scope, key rotation/revocation, and do not fall back on signature failure.
- [ ] Valid HMAC must still pass authorization; HTTPS/TLS authenticates the server and protects transport.
- [ ] Maintain golden fixtures/negative tests for duplicate headers, casing, whitespace, comma values, gateway merging, parser differentials, and replay.

**Key takeaway:** Duplicate headers are dangerous when the **HMAC verifier and business processing layer interpret the same request as two different values**. For signed headers carrying identity, version, time, nonce, or body-parsing instructions, the easily auditable policy is **one single field line, rejecting duplicates before canonicalization**. Only merge field lines when the field genuinely has list syntax and a dedicated signing contract consistent from client through proxy to handler.

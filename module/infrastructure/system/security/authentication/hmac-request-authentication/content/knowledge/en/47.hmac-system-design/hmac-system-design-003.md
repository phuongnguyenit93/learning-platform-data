# Choosing a Canonical Format for HMAC HTTP Request Authentication

## 1. The Design Problem: Signing the Exact Bytes the Server Trusts

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client generates an **HMAC** using a shared secret over a **canonical request**; the server reconstructs that exact byte sequence and verifies the signature. The signing contract must specify HTTP method, URI/path/query, headers, or body according to the protection scope, while binding timestamp/nonce for anti-replay, key identifier for rotation, and principal for subsequent authorization.

From the **HMAC System Design** perspective, choosing a canonical format is not merely choosing how to concatenate a few strings. It is choosing the **semantics that the signature authenticates**: which two HTTP representations are considered the same request? Which parts must be byte-for-byte identical? Is the gateway allowed to rewrite? When HMAC succeeds, is the controller guaranteed to process the exact data just verified?

Suppose the client sends:

~~~http
POST /v1/orders?item=book&quantity=1 HTTP/1.1
Content-Type: application/json
X-HMAC-Key-Id: client-a-k1
X-HMAC-Timestamp: 1795834800
X-HMAC-Nonce: 54e74014b5f248d0

{"deliveryAddress":"A","amount":100000}
~~~

If the client signs `/v1/orders?item=book&quantity=1` while the gateway reorders the query; or if the verifier signs body bytes before a transform while the handler reads the body after the transform, the result is a **signature mismatch**—or worse, a **mismatch between signed data and executed data**. If the contract omits the body, an attacker able to tamper with the payload at a trust boundary could alter `amount` while preserving a valid HMAC. If the contract signs one representation of the query while the framework lets the handler read the last value of a duplicate parameter, verifier and business logic may interpret things differently despite a valid HMAC.

Lesson objectives:

- Choose among signing **raw request-target**, **normalized URI/query**, and **structured parameters** based on system constraints.
- Author a byte-level contract for version, algorithm, keyId, method, path, query, signed headers, timestamp, nonce, and body digest.
- Distinguish **wire representation**, **canonical bytes**, and **business meaning**; control ambiguity across layers.
- Design the signer/verifier flow across proxies/gateways with an algorithm allowlist, credential binding, freshness, and anti-replay.
- Implement a consistent Java 17 serializer, produce test vectors, and test HMAC independently.
- Plan migration/rotation, observability, and post-authentication authorization.

> **Convention:** This lesson uses an *illustrative contract* named `hmac-v1`. It **does not** claim there is a single default canonical format suitable for every API. Every organization must align on the contract, HTTP/proxy layer configuration, and client compatibility before release.

## 2. Threat Model: What Do Representation Discrepancies Cause?

HMAC protects the bytes in the signed message assuming the shared secret remains safe. However, overall API security also depends on all layers interpreting those bytes consistently.

| Discrepancy Point | Example | Potential Consequence |
|---|---|---|
| Method | `get` / `GET`, method override header | Client/verifier signs one method while handler executes another |
| Path | `/a/../admin`, `%2F`, double slash | Router, proxy, and verifier pick different routes |
| Query order | `a=1&b=2` / `b=2&a=1` | False reject if policy allows permutation but sides disagree |
| Query duplicates | `role=user&role=admin` | One layer picks first value, another picks last value |
| Percent encoding | `%2f`, `%2F`, `%252F` | Wrong number of decode passes or escape normalization |
| Plus/space | `q=a+b`, `q=a%20b` | Form decoding turns `+` into space unexpectedly |
| UTF-8/Unicode | `%C3%A9` vs `e%CC%81` | Different byte sequences or code points |
| Header names/values | `Content-Type`/`content-type`, whitespace, multi-value | Client and server sign differently; attacker exploits header ambiguity |
| Authority/Host | Gateway changes `Host`, tenant routing depends on hostname | Signing URI path while business selects tenant from unsigned host |
| Body | JSON re-serialization, gzip decompression, chunked transport | Hash differs or business uses different body than verified |
| Signature metadata | Unbound keyId/algorithm/version | Processing path misselected or downgraded |
| Time and replay | Epoch milliseconds vs seconds; per-pod nonce store | Legitimate requests rejected or replays succeed across instances |

**Security goal:** For every accepted request, the data the verifier considers authenticated must have **one unambiguous interpretation** matching the data the handler uses. Requests failing the contract must be **rejected**; never silently try multiple canonicalization variants until one signature matches.

### 2.1. Three Failure Types to Distinguish

1. **False reject (compatibility):** client and verifier share the same intent yet produce different canonical bytes. For example, one side sorts query parameters while the other preserves order.
2. **Signing confusion (integrity):** HMAC validates according to the verifier, yet the handler interprets the request differently from the signed data. For example, duplicate query keys use first-wins at the verifier and last-wins at the controller.
3. **Credential compromise (loss of secret control):** an attacker possesses the shared secret or access to the signer and can mint valid HMACs for arbitrary requests. Canonicalization cannot solve this; keys/clients must be revoked and the environment recovered.

Timestamps and nonces prevent **replaying already-signed requests**, but they solve neither of the first two issues nor rescue a leaked secret.

## 3. Choosing a Strategy: Raw Target, Normalized Target, or Semantic Object?

| Strategy | Signing Approach | Advantages | Risks / Conditions |
|---|---|---|---|
| **Raw request-target** | Sign URI/path/query bytes seen at ingress | Easy byte comparison, distinguishes every encoding form | Proxies may rewrite; does not by itself eliminate mismatch with how business parsers interpret queries |
| **Normalized path + query** | Canonicalize URI by published rules before signing | Equivalent wire forms share a signature; aids multi-client support | Every rule must be specified and tested across gateway/router/controller; unsafe if normalization diverges |
| **Structured parameters** | Parse into typed fields then serialize canonically | Fits schema-controlled APIs, can reduce semantic ambiguity | Parsing, duplicate fields, JSON numbers/Unicode, and schema evolution are complex |
| **Raw body digest + canonical metadata** | Hash exact body bytes, sign digest plus other fields | Common, independent of client JSON serializer | All sides must agree on body representation at sign/verify points; control streaming |

There is no single universally right choice. If a system has one client and a gateway preserving raw request-target, raw signing can be simple. If an API serves clients in multiple languages and must tolerate reordered query parameters, a well-specified canonical query may fit better. For huge JSON payloads or multipart uploads, consider streaming hashes and transformation policies.

**Choice for this lesson:** Use a **strict canonical path**, a **once-parsed/re-encoded canonical query**, a **body digest over exact bytes**, and a **versioned fixed list of signed fields**. This choice is illustrative; it **intentionally rejects** many valid HTTP URLs to minimize ambiguity in a small internal API.

### 3.1. Design Invariants

- **Deterministic:** identical valid request inputs and contract version produce the exact same bytes.
- **Unambiguous:** no second interpretation causes the handler to use different values than the verifier.
- **Fail closed:** unsupported data, duplicates, or malformed encodings are rejected; never guess and repair.
- **Bounded:** length and processing-time limits are enforced; never run unbounded parsers on attacker-controlled input.
- **Versioned:** changing canonicalization logic requires a new version, new test vectors, and a formal migration.
- **Domain-separated:** HTTP request HMAC carries an explicit prefix, avoiding format collisions with other tokens or commands.
- **Bound to credential:** version/algorithm/keyId and server policy are validated and bound into the signed data.

## 4. Proposed `hmac-v1` Contract for the Example

### 4.1. Canonical Byte Representation

Let `C(request)` be the 11-line string below, joined by a **single LF byte (0x0A)** between lines, with **no trailing LF**. Finally, encode the entire string as UTF-8 and compute the HMAC over the byte array:

~~~text
HMAC-HTTP-REQUEST
hmac-v1
HMAC-SHA256
<keyId>
<METHOD>
<CANONICAL_PATH>
<CANONICAL_QUERY>
<CONTENT_TYPE>
<TIMESTAMP_SECONDS>
<NONCE>
<BODY_SHA256_LOWER_HEX>
~~~

**Note:** There are **11 lines**: line 1 is the domain separator, line 11 is the body digest. The query line is still present as an empty string when there is no query; in that case, the signing string has **two consecutive LF characters** between canonical path and content type. Never omit the empty line or call `trim()` on the full string.

Formulas:

\[
\mathrm{bodyDigest} = \mathrm{SHA256}(\mathrm{exactBodyBytes})
\]

\[
\mathrm{signature} = \mathrm{HMAC\mbox{-}SHA256}
\bigl(\mathrm{sharedSecret},\ \mathrm{UTF8}(C(request))\bigr)
\]

The signature sent in the header is encoded as **64 lowercase hex characters**, since HMAC-SHA256 outputs a full 32-byte tag. The server computes the digest from the **actual received body bytes**, never trusting only a client-supplied hash header.

### 4.2. Detailed Per-Field Rules

| Field | Example Policy | Invalid Input Handling |
|---|---|---|
| Domain | Literal `HMAC-HTTP-REQUEST` | Caller cannot alter |
| Version | Literal `hmac-v1`; protocol must bind version | Reject unknown version |
| Algorithm | Literal `HMAC-SHA256`, checked against server/per-key allowlist | Reject unknown or mismatch |
| KeyId | `[A-Za-z0-9_-]{1,64}`; look up active credential | Reject invalid syntax/state |
| Method | One of `GET`, `POST`, `PUT`, `PATCH`, `DELETE` | Reject unknown methods or method overrides |
| Path | `/` or ASCII segments `[A-Za-z0-9._~-]+` separated by `/`; no `.`, `..`, percent escapes, double slashes, or trailing slash | Reject without silent normalization |
| Query | Empty query = empty line; if present, `key=value` pairs separated by `&`, unique keys after percent decoding | Reject bare keys, empty keys/segments, duplicates |
| Content-Type | Literal `application/json` for sample endpoints, no suffixes/parameters | Reject contract mismatch |
| Timestamp | Unix epoch **seconds**, unsigned decimal digits, no leading zeros (except `0`) | Reject malformed and out-of-window |
| Nonce | `[A-Za-z0-9_-]{16,128}`, sufficient entropy and unique per credential | Reject invalid syntax or replay |
| Body digest | SHA-256 of exact body bytes, 64 lowercase hex chars | Client cannot dictate digest |

**Path policy is intentionally restrictive.** Real APIs with Unicode paths, matrix parameters, URL-encoded slashes, or different URL templates need a **dedicated path contract**; never copy this policy verbatim and then accept untested forms.

**Content-Type** is an example of a signed metadata field. In APIs supporting `application/json; charset=utf-8` or multipart, define media type parsing and canonicalization rules explicitly. Never alter header values arbitrarily before signing, and never let the handler pick a different parser from an unprotected value.

### 4.3. Canonical Query Contract

Rules for `rawQuery` captured at HTTP ingress **before the framework parses a parameter map**:

1. `null` or empty string means **no query**, producing an empty canonical query line.
2. Raw query may only contain ASCII **unreserved** (`A–Z a–z 0–9 - . _ ~`), `+`, `%` for escapes, `&` separating pairs, and `=` separating key/value. Raw non-ASCII characters, spaces, `;`, `#`, or `?` in the raw query are rejected.
3. Every pair must have a **non-empty key and `=`**; `x=` is valid, `x` is invalid. Additional `=` inside values must be percent-encoded, not raw.
4. Percent-decode `%HH` sequences **exactly once** into bytes, then decode bytes using **strict** UTF-8. Reject malformed percent escapes and malformed UTF-8. `+` always represents a **literal plus**, never a space; spaces must be `%20`.
5. Decoded keys must match `[A-Za-z0-9_.~-]+` and not exceed 128 bytes; values must not exceed 1,024 UTF-8 bytes, may be valid Unicode, and must not contain ASCII control bytes.
6. Reject duplicate keys **after decoding**, including `a=1&%61=2`. This policy does not support arrays as repeated keys; supporting them requires a different version/schema and a unified handler policy.
7. Re-encode keys/values using RFC 3986 unreserved rules: keep unreserved bytes literal, encode all other bytes as **uppercase** `%HH`. For example, `%7e` becomes `~`, `%2f` becomes `%2F`, `+` becomes `%2B`, and space becomes `%20`.
8. Sort pairs by **canonical encoded key** (ASCII byte order) and join with `&`. Since keys are unique, there is no question of preserving duplicate-value ordering.
9. Limit raw query to 4,096 characters, max 64 pairs, canonical output max 4,096 characters; the adapter must also cap path, headers, and body.

| Raw Query | Canonical Query or Outcome |
|---|---|
| `b=2&a=1` | `a=1&b=2` |
| `a=%7e&b=%2f` | `a=~&b=%2F` |
| `q=hello+world` | `q=hello%2Bworld` |
| `q=hello%20world` | `q=hello%20world` |
| `x=%252F` | `x=%252F`, not double-decoded |
| `x=%2F` | `x=%2F`, **distinct from** `%252F` |
| `n=%C3%A9` | `n=%C3%A9`, valid UTF-8 |
| `a=1&%61=2` | **REJECT** duplicate after decode |
| `a=1&a=2` | **REJECT** duplicate key |
| `x`, `=a`, `x=1&` | **REJECT** ambiguous syntax |
| `x=%G0`, `x=%C0%AF` | **REJECT** invalid percent/UTF-8 |
| `q=a b`, `q=é`, `a=1;b=2` | **REJECT** out-of-contract raw character |

**Do not automatically apply Unicode NFC/NFD normalization.** Two strings with different code points might be treated as business-equivalent by a handler while having different canonical bytes. If the application requires Unicode normalization, specify the algorithm and version explicitly so databases or frameworks do not silently transform data outside the contract.

### 4.4. Body: Exact Bytes, Not Re-Serialized DTOs

The body digest of an **empty byte array** must always be:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

Never replace an empty body by "omitting the hash field." For JSON, do not deserialize and re-serialize to compute the hash: property order, whitespace, number formatting, escaping, and Unicode can alter bytes. If you want to sign a canonical JSON object, define a formal canonical JSON specification governing duplicate keys, number/string serialization, and independent test vectors.

Pick the **hash computation point**: after which transformations, and before which transformations? If a gateway decompresses gzip or re-serializes JSON, signer and verifier can hash different bytes even though both compute SHA-256 properly. This lesson's v1 contract assumes **body bytes are delivered intact from client signer to verifier**, and the handler reads from that exact verified data.

The example adapter caps the body at **1 MiB**. Large file uploads require dedicated stream hashing or chunk signing; never buffer unbounded payloads in memory just for authentication.

### 4.5. Signed Headers and Authority

In the example, `Content-Type` is included in canonical bytes and HMAC metadata fields appear explicitly. Other APIs may need to sign `Host`/authority, route namespace, tenant ID, content encoding, or business-critical headers. **Sign every piece of information whose alteration could change the endpoint identity or request meaning.** If routing/tenant selection relies on `Host` and host is covered by neither the signature nor an equivalent trusted binding, vulnerabilities can emerge.

HTTP header names are case-insensitive, while value rules are determined by contract. The system must handle duplicate headers, coalescing, whitespace, and proxy-added headers **before** constructing canonical bytes. Never arbitrarily take the first or last header when multiple values exist, and never sign caller-supplied `X-Forwarded-*` headers without a trust-boundary policy.

## 5. Signer/Verifier Flow and Gateway Boundaries

~~~mermaid
sequenceDiagram
    participant C as Client signer
    participant G as Gateway / Proxy
    participant V as HMAC verifier
    participant K as Credential store
    participant N as Shared nonce store
    participant H as Handler + authorization

    C->>C: Canonical fields → UTF-8 bytes
    C->>C: HMAC-SHA256(shared secret, canonical bytes)
    C->>G: HTTP request + signature
    G->>V: Forward per v1 contract
    V->>V: Reject ambiguity / parse / limits
    V->>K: keyId → secret + algorithm + client policy
    K-->>V: Active credential
    V->>V: Canonical bytes + full HMAC compare
    V->>V: Timestamp within window
    V->>N: Atomic nonce claim after valid HMAC
    N-->>V: New or replay
    alt Verify failed
        V-->>C: Authentication reject
    else Verify passed
        V->>H: Principal + verified request bytes
        H->>H: Authorization(resource, principal)
        H-->>C: Business response
    end
~~~

The verifier must validate `version`, algorithm allowlist, credential state, and the binding between `keyId` and principal **via server-side policy**. Never let client headers select an arbitrary JCA algorithm. The signature must be decoded to exact length and compared **byte-for-byte** using an appropriate timing-resistant primitive such as `MessageDigest.isEqual` over equal-length tags.

Unix-second timestamps can be checked by policy, e.g. `now - 300s <= ts <= now + 60s`; nonces are **atomically claimed** only after the request passes signature and freshness checks. Across multiple instances, the nonce store must share a common uniqueness domain; if unavailable, **fail closed** rather than disabling anti-replay.

A verified HMAC establishes only an **authenticated principal**. The handler still needs `authorization` based on tenant/resource, quotas, and action, even when the client holds a valid signature. For requests signed with a compromised client secret, HMAC cannot tell attacker from legitimate client; the key must be revoked and the incident investigated.

### 5.1. Gateway Decisions to Finalize

- **Ingress source:** where does the verifier read raw path/query? Servlet containers and HTTP/2 proxies may already decode/normalize before the app receives data; if compliant input cannot be obtained, reject or move the verification point.
- **No unauthorized rewrite:** do not silently alter `%2F`, `+`, duplicate queries, `Host`, `Content-Type`, or signed bodies. If rewrites are unavoidable, sign/verify at the appropriate boundary or use a different version/contract.
- **HTTP/1.1 and HTTP/2:** request-target, `:path`, and authority may be represented differently; use the **same canonical field definitions** rather than relying on an HTTP start-line string that does not exist in HTTP/2.
- **Routing consistency:** verifier and controller must operate on the same meaning of the verified path/query. Do not allow one parser to drop duplicates while another selects last-wins.
- **Header control:** reject duplicate signed headers and headers with CR/LF/multiple values outside contract; test how the gateway coalesces headers.
- **Observability:** log request ID, policy version, and internal reason code; never log shared secrets, full signatures, canonical bytes containing PII, or sensitive bodies.

## 6. Java 17: Building Canonical Bytes with a Controlled Serializer

The code below implements the **example contract** from Section 4. It intentionally supports only strict ASCII paths, unique query keys, bodies up to 1 MiB, and `Content-Type: application/json`. That is **deliberate input narrowing to reduce ambiguity**, not a general-purpose URL parser.

**`CanonicalRequestV1.java`**

~~~java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.StringJoiner;
import java.util.TreeMap;

public final class CanonicalRequestV1 {
    private CanonicalRequestV1() {}

    public static final int MAX_BODY_BYTES = 1_048_576;
    public static final int MAX_QUERY_CHARS = 4_096;
    public static final int MAX_PAIRS = 64;
    private static final String HEX = "0123456789ABCDEF";
    private static final Set<String> METHODS =
            Set.of("GET", "POST", "PUT", "PATCH", "DELETE");

    public record Input(
            String keyId,
            String method,
            String path,
            String rawQuery,
            String contentType,
            String timestampSeconds,
            String nonce,
            byte[] body) {

        public Input {
            body = Objects.requireNonNull(body, "body").clone();
        }

        @Override
        public byte[] body() {
            return body.clone();
        }
    }

    public static byte[] canonicalBytes(Input input) {
        Objects.requireNonNull(input, "input");
        checkToken(input.keyId(), "[A-Za-z0-9_-]{1,64}", "keyId");
        checkToken(input.nonce(), "[A-Za-z0-9_-]{16,128}", "nonce");

        if (input.method() == null || !METHODS.contains(input.method())) {
            throw new IllegalArgumentException("unsupported_method");
        }
        validatePath(input.path());

        // Example policy: do not implicitly trim, lowercase, or add charset.
        if (!"application/json".equals(input.contentType())) {
            throw new IllegalArgumentException("unsupported_content_type");
        }

        String ts = input.timestampSeconds();
        if (ts == null || !ts.matches("0|[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("invalid_timestamp");
        }
        try {
            Long.parseLong(ts); // Syntax/range; freshness is checked at verifier.
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("invalid_timestamp", ex);
        }

        byte[] body = input.body();
        if (body.length > MAX_BODY_BYTES) {
            throw new IllegalArgumentException("body_too_large");
        }

        String query = canonicalQuery(input.rawQuery());
        String bodyHash = sha256Hex(body);

        String canonical = String.join("\n",
                "HMAC-HTTP-REQUEST",
                "hmac-v1",
                "HMAC-SHA256",
                input.keyId(),
                input.method(),
                input.path(),
                query,                       // Empty line is preserved.
                input.contentType(),
                ts,
                input.nonce(),
                bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static void checkToken(
            String value, String pattern, String name) {
        if (value == null || !value.matches(pattern)) {
            throw new IllegalArgumentException("invalid_" + name);
        }
    }

    private static void validatePath(String path) {
        if (path == null || path.length() > 1_024
                || !path.matches(
                    "/(?:[A-Za-z0-9._~-]+(?:/[A-Za-z0-9._~-]+)*)?")) {
            throw new IllegalArgumentException("invalid_path");
        }
        for (String segment : path.split("/", -1)) {
            if (".".equals(segment) || "..".equals(segment)) {
                throw new IllegalArgumentException("dot_segment");
            }
        }
        // Raw percent-encoded paths, double slashes, and trailing slashes
        // are rejected by the regex under v1 policy.
    }

    public static String canonicalQuery(String rawQuery) {
        if (rawQuery == null || rawQuery.isEmpty()) {
            return "";
        }
        if (rawQuery.length() > MAX_QUERY_CHARS) {
            throw new IllegalArgumentException("query_too_long");
        }

        String[] parts = rawQuery.split("&", -1);
        if (parts.length > MAX_PAIRS) {
            throw new IllegalArgumentException("too_many_pairs");
        }

        Set<String> seenDecodedKeys = new HashSet<>();
        // Sort by encoded key; ASCII unreserved key names make ordering stable.
        Map<String, String> encodedPairs = new TreeMap<>();

        for (String part : parts) {
            int delimiter = part.indexOf('=');
            if (delimiter <= 0) {
                throw new IllegalArgumentException("invalid_query_pair");
            }

            String key = decodeComponent(
                    part.substring(0, delimiter), 128);
            String value = decodeComponent(
                    part.substring(delimiter + 1), 1_024);

            if (!key.matches("[A-Za-z0-9_.~-]+")) {
                throw new IllegalArgumentException("invalid_query_key");
            }
            if (!seenDecodedKeys.add(key)) {
                throw new IllegalArgumentException("duplicate_query_key");
            }
            encodedPairs.put(encodeComponent(key), encodeComponent(value));
        }

        StringJoiner joiner = new StringJoiner("&");
        for (var entry : encodedPairs.entrySet()) {
            joiner.add(entry.getKey() + "=" + entry.getValue());
        }
        String canonicalQuery = joiner.toString();
        if (canonicalQuery.length() > MAX_QUERY_CHARS) {
            throw new IllegalArgumentException("canonical_query_too_long");
        }
        return canonicalQuery;
    }

    private static String decodeComponent(String raw, int maxBytes) {
        ByteArrayOutputStream out = new ByteArrayOutputStream();

        for (int i = 0; i < raw.length();) {
            char c = raw.charAt(i);
            if (c == '%') {
                if (i + 2 >= raw.length()) {
                    throw new IllegalArgumentException("invalid_escape");
                }
                int hi = hex(raw.charAt(i + 1));
                int lo = hex(raw.charAt(i + 2));
                if (hi < 0 || lo < 0) {
                    throw new IllegalArgumentException("invalid_escape");
                }
                out.write((hi << 4) | lo);
                i += 3;
            } else if (c < 128 && (unreserved(c) || c == '+')) {
                // '+' is a literal plus; do not convert to space.
                out.write(c);
                i++;
            } else {
                throw new IllegalArgumentException("raw_character_not_allowed");
            }
            if (out.size() > maxBytes) {
                throw new IllegalArgumentException("component_too_long");
            }
        }

        byte[] bytes = out.toByteArray();
        for (byte b : bytes) {
            int value = b & 0xFF;
            if (value < 0x20 || value == 0x7F) {
                throw new IllegalArgumentException("control_character");
            }
        }

        try {
            return StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes))
                    .toString();
        } catch (CharacterCodingException ex) {
            throw new IllegalArgumentException("invalid_utf8", ex);
        }
    }

    private static String encodeComponent(String decoded) {
        StringBuilder out = new StringBuilder();
        for (byte b : decoded.getBytes(StandardCharsets.UTF_8)) {
            int value = b & 0xFF;
            if (unreserved(value)) {
                out.append((char) value);
            } else {
                out.append('%')
                        .append(HEX.charAt(value >>> 4))
                        .append(HEX.charAt(value & 0x0F));
            }
        }
        return out.toString();
    }

    private static boolean unreserved(int c) {
        return (c >= 'A' && c <= 'Z')
                || (c >= 'a' && c <= 'z')
                || (c >= '0' && c <= '9')
                || c == '-' || c == '.' || c == '_' || c == '~';
    }

    private static int hex(char c) {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        return -1;
    }

    private static String sha256Hex(byte[] body) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(body);
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
~~~

### 6.1. Why Must the Serializer Be Strict?

- **Builds canonical bytes directly**, rather than stitching together a `Map<String,String>` that the framework already parsed outside the contract. Raw query is inspected before normalization.
- **Always computes the body digest**, even for empty bodies. The server must hash the bytes the handler will process; never merely compare a client-claimed `X-Body-SHA256`.
- **Does not use `URLDecoder`** for URI queries in this example, because form decoding converts `+` to space; under this contract, `+` is a literal plus sign.
- **Rejects duplicates after decoding**. Two raw keys `a` and `%61` both represent `a`, so checking duplicates only before decoding leaves a gap.
- **Does not silently normalize Unicode to NFC/NFD**. If business logic requires Unicode normalization, that is a new protocol decision.
- **Multi-line integrity is controlled**: fields keyId/nonce/method/path/contentType/timestamp are strictly validated; query values are percent-encoded so CR/LF cannot enter the signing string. Callers cannot inject LF into a line to create ambiguous canonical formatting.
- **Body buffer is defensively copied** to prevent byte-array mutation after sign/verify. Still, the adapter and handler must consume the exact same verified data rather than reading from another mutable stream.

**Intentional scope limit:** This code is a canonicalizer, **not a full HMAC verifier**. It does not read the raw HTTP start-line, check duplicate headers at the gateway, look up `keyId` in a credential store, perform MAC verification, enforce replay protection, or check authorization. Those steps belong to the authentication pipeline and must be integration-tested.

### 6.2. Wiring the Serializer Into the HMAC Verifier

Signer and verifier must feed the serializer's output bytes **without subsequent modification**:

~~~java
// Illustrative verify core (assuming HTTP adapter and policy already validated).
byte[] canonical = CanonicalRequestV1.canonicalBytes(input);

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secretForVerifiedKeyId, "HmacSHA256"));
byte[] expected = mac.doFinal(canonical);

if (suppliedSignatureBytes.length != 32
        || !MessageDigest.isEqual(expected, suppliedSignatureBytes)) {
    throw new AuthenticationException("invalid_hmac");
}
~~~

`secretForVerifiedKeyId` must come from an **active credential** after verifying `keyId`, client/principal, version, and algorithm policy. Never pull the secret from the request, never share one secret across all clients, and never fall back to another key when the tag fails.

`AuthenticationException` above is **application-exception pseudocode**; class names are project-defined. Public rejection responses follow the API contract; detailed error codes belong to internal audits/monitoring. Check timestamp and atomically claim the nonce per policy before creating the authenticated principal, then enforce authorization in the next layer.

## 7. JUnit 5: Golden and Metamorphic Test Suite

Golden test vectors should specify **expected canonical bytes computed independently**, rather than simply calling the same canonicalizer on both signer and verifier and concluding they match. The tests below prove the serializer produces deterministic bytes for cases defined by the contract.

**`CanonicalRequestV1Test.java`**

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Random;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import org.junit.jupiter.api.Test;

class CanonicalRequestV1Test {
    private static final byte[] TEST_KEY =
            "educational-only-key-not-for-production"
                    .getBytes(StandardCharsets.UTF_8);

    private static CanonicalRequestV1.Input input(
            String query, String body) {
        return new CanonicalRequestV1.Input(
                "client-a-k1",
                "POST",
                "/v1/orders",
                query,
                "application/json",
                "1795834800",
                "nonce-test-000001",
                body.getBytes(StandardCharsets.UTF_8));
    }

    private static byte[] hmac(byte[] canonical) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(TEST_KEY, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    @Test
    void canonicalLinesHaveFixedOrderAndNoTrailingLf() {
        var bytes = CanonicalRequestV1.canonicalBytes(
                input("b=2&a=1", ""));
        String canonical = new String(bytes, StandardCharsets.UTF_8);
        String[] lines = canonical.split("\n", -1);

        assertEquals(11, lines.length);
        assertEquals("HMAC-HTTP-REQUEST", lines[0]);
        assertEquals("hmac-v1", lines[1]);
        assertEquals("HMAC-SHA256", lines[2]);
        assertEquals("client-a-k1", lines[3]);
        assertEquals("POST", lines[4]);
        assertEquals("/v1/orders", lines[5]);
        assertEquals("a=1&b=2", lines[6]);
        assertEquals("application/json", lines[7]);
        assertEquals("1795834800", lines[8]);
        assertEquals("nonce-test-000001", lines[9]);
        assertEquals(
            "e3b0c44298fc1c149afbf4c8996fb924"
            + "27ae41e4649b934ca495991b7852b855",
            lines[10]);
        assertFalse(canonical.endsWith("\n"));
    }

    @Test
    void noQueryStillHasAnExplicitEmptyCanonicalLine() {
        String canonical = new String(
                CanonicalRequestV1.canonicalBytes(input(null, "")),
                StandardCharsets.UTF_8);
        String[] lines = canonical.split("\n", -1);
        assertEquals(11, lines.length);
        assertEquals("", lines[6]);
        assertEquals("application/json", lines[7]);
    }

    @Test
    void equivalentUniqueQueryOrderProducesIdenticalBytes() {
        assertArrayEquals(
                CanonicalRequestV1.canonicalBytes(input("b=2&a=1", "x")),
                CanonicalRequestV1.canonicalBytes(input("a=1&b=2", "x")));
        assertEquals("a=~&b=%2F",
                CanonicalRequestV1.canonicalQuery("b=%2f&a=%7e"));
    }

    @Test
    void plusAndSpaceHaveDifferentCanonicalRepresentations() {
        assertEquals("q=hello%2Bworld",
                CanonicalRequestV1.canonicalQuery("q=hello+world"));
        assertEquals("q=hello%20world",
                CanonicalRequestV1.canonicalQuery("q=hello%20world"));
        assertNotEquals(
                CanonicalRequestV1.canonicalQuery("q=a+b"),
                CanonicalRequestV1.canonicalQuery("q=a%20b"));
    }

    @Test
    void percentDecodeRunsOnlyOnce() {
        assertEquals("x=%252F",
                CanonicalRequestV1.canonicalQuery("x=%252F"));
        assertEquals("x=%2F",
                CanonicalRequestV1.canonicalQuery("x=%2f"));
        assertNotEquals(
                CanonicalRequestV1.canonicalQuery("x=%252F"),
                CanonicalRequestV1.canonicalQuery("x=%2F"));
    }

    @Test
    void duplicateAfterDecodeMustBeRejected() {
        for (String raw : List.of("a=1&a=2", "a=1&%61=2")) {
            assertThrows(IllegalArgumentException.class,
                    () -> CanonicalRequestV1.canonicalQuery(raw), raw);
        }
    }

    @Test
    void malformedQueryAndInvalidUtf8AreRejected() {
        for (String raw : List.of(
                "a", "=x", "x=1&", "x=1&&y=2", "a=%",
                "a=%G0", "a=%C0%AF", "a=%FF", "a=%00",
                "a=%0D%0A", "a=bad value", "a=1;b=2",
                "a=1=2", "a=é")) {
            assertThrows(IllegalArgumentException.class,
                    () -> CanonicalRequestV1.canonicalQuery(raw), raw);
        }
    }

    @Test
    void rejectsUnsupportedOrAmbiguousPath() {
        for (String path : List.of(
                "/a/../admin", "/a/%2F/b", "//admin",
                "/v1/orders/", "/v1/./orders", "/a?x=1")) {
            var input = new CanonicalRequestV1.Input(
                    "client-a-k1", "POST", path, "x=1",
                    "application/json", "1795834800",
                    "nonce-test-000001", new byte[0]);
            assertThrows(IllegalArgumentException.class,
                    () -> CanonicalRequestV1.canonicalBytes(input), path);
        }
    }

    @Test
    void changingBodyInvalidatesThePreviousHmac() throws Exception {
        byte[] signed = hmac(CanonicalRequestV1.canonicalBytes(
                input("currency=VND", "{\"amount\":100000}")));
        byte[] tampered = hmac(CanonicalRequestV1.canonicalBytes(
                input("currency=VND", "{\"amount\":900000}")));

        // Same keyId, method, path/query, timestamp, nonce.
        // Only body altered before request verification.
        assertFalse(MessageDigest.isEqual(signed, tampered));
    }

    @Test
    void bodyArrayIsDefensivelyCopied() {
        byte[] supplied = "data".getBytes(StandardCharsets.UTF_8);
        var input = new CanonicalRequestV1.Input(
                "client-a-k1", "POST", "/v1/orders", "",
                "application/json", "1795834800",
                "nonce-test-000001", supplied);

        byte[] before = CanonicalRequestV1.canonicalBytes(input);
        supplied[0] = 'X';
        byte[] accessor = input.body();
        accessor[0] = 'Y';

        assertArrayEquals(before, CanonicalRequestV1.canonicalBytes(input));
    }

    @Test
    void enforcesBoundsOnQueryAndBody() {
        assertThrows(IllegalArgumentException.class,
                () -> CanonicalRequestV1.canonicalQuery(
                        "x=" + "a".repeat(4096)));

        var oversized = new CanonicalRequestV1.Input(
                "client-a-k1", "POST", "/v1/orders", "",
                "application/json", "1795834800",
                "nonce-test-000001",
                new byte[CanonicalRequestV1.MAX_BODY_BYTES + 1]);

        assertThrows(IllegalArgumentException.class,
                () -> CanonicalRequestV1.canonicalBytes(oversized));
    }

    @Test
    void randomPermutationsOfUniqueKeysAreEquivalent() {
        Random random = new Random(0x5EEDL);
        String[] values = {"", "abc", "%7e", "%2F", "+", "%C3%A9"};

        for (int iteration = 0; iteration < 1_000; iteration++) {
            java.util.ArrayList<String> pairs = new java.util.ArrayList<>();
            int count = 1 + random.nextInt(12);
            for (int i = 0; i < count; i++) {
                pairs.add("k" + i + "="
                        + values[random.nextInt(values.length)]);
            }
            String first = CanonicalRequestV1.canonicalQuery(
                    String.join("&", pairs));
            Collections.shuffle(pairs, random);
            assertEquals(first, CanonicalRequestV1.canonicalQuery(
                    String.join("&", pairs)));
            assertEquals(first, CanonicalRequestV1.canonicalQuery(first));
        }
    }
}
~~~

### 7.1. Adding Independent Signer ↔ Verifier Tests

The JUnit tests above use **the same Java canonicalizer**, so they check internal consistency but do not guarantee cross-language compatibility. Publish vectors containing:

- Non-sensitive raw HTTP request-target and body bytes.
- Parsed individual fields, canonical query, 11 canonical lines, byte length, and **canonical bytes in hex**.
- **Test-vector-only** shared secret and expected HMAC-SHA256 tag.
- Negative vectors: malformed percent escapes, duplicate queries, raw Unicode, bad timestamps, repeated nonces, modified bodies, algorithm/key mismatches.
- Execution results from at least **two independent implementations** (e.g., a Java client and a verifier in another language), tested both directly and through the gateway.

Signing formats differing by a single LF byte, space, Unicode code point, or body digest will yield different tags. Do not "fix" discrepancies by calling `trim()`, changing value casing, or dropping the failing component from the signature.

## 8. End-to-End Testing: From Canonical Bytes to Business Logic

A correct serializer is insufficient if the gateway alters the request, the controller binds queries differently, the nonce store is isolated per instance, or the handler reads a different body than the verified data. Therefore, tests must traverse **signer → gateway → HTTP adapter → verifier → authorization → handler**.

### 8.1. Mandatory Test Matrix

| ID | Input / Action | Expected Result |
|---|---|---|
| CF-01 | Active key, valid HMAC, fresh timestamp/nonce, intact body | Authentication passes, then authorization runs |
| CF-02 | Permute query pairs with **unique keys** | Identical canonical bytes |
| CF-03 | `q=a+b` vs `q=a%20b` | Different canonical bytes and tag |
| CF-04 | `x=%2f` vs `x=%2F` | Identical canonical bytes |
| CF-05 | `x=%2F` vs `x=%252F` | Different canonical bytes |
| CF-06 | `role=user&role=admin` or `a=1&%61=2` | Duplicate rejected before handler |
| CF-07 | `x=%`, `x=%G0`, `x=%C0%AF`, raw Unicode or control chars | Controlled rejection, no unhandled 500 |
| CF-08 | `/a/../admin`, `//admin`, `/a%2Fb` | Rejected per v1 path policy |
| CF-09 | Body altered by one byte, old signature kept, **unused nonce** | HMAC rejected |
| CF-10 | `Content-Type` altered outside contract | Contract/HMAC rejected |
| CF-11 | Alter keyId/algorithm/version/nonce after signing | Policy or signature rejected |
| CF-12 | Timestamp `now - 301s`, properly re-signed | Rejected as expired |
| CF-13 | Timestamp `now - 300s`, properly re-signed | Passes freshness at lower boundary |
| CF-14 | Timestamp `now + 60s`, properly re-signed | Passes freshness at upper boundary |
| CF-15 | Timestamp `now + 61s`, properly re-signed | Rejected as future |
| CF-16 | Two valid HMAC requests with same keyId+nonce hit two instances concurrently | At most one passes |
| CF-17 | Revoked key, valid HMAC, fresh timestamp and nonce | Credential rejected |
| CF-18 | Algorithm not on allowlist or violates per-key policy | Rejected |
| CF-19 | Valid HMAC, principal accesses another tenant's resource | Authorization denied |
| CF-20 | Nonce store unavailable | Fail closed; no side effects |
| CF-21 | Request passes through gateway rewriting path/query/headers/body | Rejected if contract consistency breaks |
| CF-22 | Oversized raw query/header/body or anomalous fuzz inputs | Bounded rejection, no exhaustion |

**Isolating independent variables:** For CF-09, mutate the body **before the first send**; replaying a previously accepted request could trigger nonce-store rejection and mask a missing body-signing bug. For CF-17, sign properly using the revoked key with a **fresh** timestamp and nonce, because an expired request does not prove revocation works. For CF-12 through CF-15, mint a new signature for the exact timestamp under test.

### 8.2. Verifying Verifier and Handler Share the Same Meaning

In staging, use a non-sensitive fixture to log:

- Request ID, policy version, gateway/verifier builds, and canonical bytes digest for **both signer and verifier**.
- Canonical path/query processed by the verifier and actual query values bound by the handler.
- Digest of the verified body and the exact body bytes consumed by the handler.
- Authenticated principal, tenant/resource, and authorization outcome.
- Nonce claim status, timestamp freshness, and business outcome/transaction ID.

If the verifier rejects duplicate queries while the handler still receives them, or the verifier hashes one body while the controller reads a different stream, that is an integration bug. If the framework cannot expose raw path/query as required by the contract, move verification to an appropriate trust boundary or design a different version; do not assume every method named `getRawPath()` preserves original wire bytes.

### 8.3. Body Streaming and Gateways

In Servlet/MVC, a caching wrapper often caches **only as the stream is read**. Calling `getContentAsByteArray()` too early can return an empty array while the handler reads the real body afterward. Use a bounded adapter that computes the digest and ensures the handler consumes the **exact verified bytes**.

In WebFlux, the body is a reactive stream. Do not arbitrarily subscribe twice; buffer/decorate with bounds and manage memory/`DataBuffer` lifecycles. For large uploads, consider streaming digests or ordered chunk signing with a final marker. **Never perform irreversible side effects before finishing verification of the relevant data.**

Proxies may translate HTTP/2 to HTTP/1.1, decompress payloads, normalize queries, or coalesce headers. Inspect **client inputs, gateway state, and what the verifier/handler actually receive**, against the specific versioned contract. Never paper over signature mismatches by trying multiple normalizations and accepting whichever matches first.

## 9. Version Migration, Key Rotation, and Replay

### 9.1. Changing the Canonical Format Is Changing the Protocol

Any change to field order, signed headers, path/query normalization, Unicode encoding, content type, body digest, or LF handling can break old HMACs. The process should be:

1. Write an **Architecture Decision Record** describing the change, risks, affected clients, and rollback conditions.
2. Publish `hmac-v2` with independent golden and negative test vectors.
3. Deploy verifiers supporting v2 **governed by per-credential/client policy version**; never fall back v2 → v1 when an HMAC v2 fails.
4. Update client signers and, if needed, issue new `keyId`s to bind version/algorithm cleanly.
5. Run canaries directly and via gateway, comparing canonical bytes and handler inputs.
6. Monitor request share by version/key generation and set a v1 sunset deadline.
7. Revoke legacy credentials/versions; send an HMAC request **valid under v1** to confirm policy actually rejects it.

Client-sent version headers are untrusted input: they must be **signed** and checked against server-side policy. Never allow a client to pick a weaker version when its credential is restricted to the newer version.

### 9.2. Algorithm Agility and Rotation

Algorithm and canonical format are **two separate policies**. A global allowlist may contain multiple algorithms, yet each credential should be issued **one** explicit algorithm. Never pass a request's algorithm name directly into a crypto provider or loop over all secrets/algorithms until a tag matches.

Planned key rotation can use a short approved overlap window, with old and new keyIds carrying distinct metadata. If an old secret leaks or a client signer is compromised, immediately suspend/revoke the endangered key and recover the environment; **never use a planned rotation overlap** to keep a compromised key alive.

### 9.3. Freshness and Distributed Nonces

An example contract rule:

~~~text
now - 300 seconds <= timestamp <= now + 60 seconds
~~~

Nonces must be unique within the credential scope and **atomically** claimed after signature/freshness checks succeed. All verifiers need a shared anti-replay domain. Illustrative Redis operation:

~~~text
SET hmac:nonce:<verified-key-scope>:<nonce-digest> 1 NX EX 600
~~~

A 600-second TTL is only an illustrative padded example; calculate it from the freshness window, clock skew, and real operations. Never use separate `GET` then `SET`, never fall back to a per-pod cache on Redis errors, and never treat a nonce as a business idempotency key. When the store is unavailable, **fail closed** for requests requiring anti-replay.

### 9.4. Authorization After HMAC

The canonical request may carry `tenantId` or `resourceId`, yet HMAC only proves a credential could sign that data. The server must extract the principal from the verified credential and verify the principal's permissions on the **actual resource**. A properly signed request can still receive HTTP 403 (or denial per contract). When a key leaks, attackers can validly sign malicious requests; the remedy is revocation/client recovery and incident response, not tweaking the serializer.

## 10. Decision Record and Architecture Checklist

| Decision | Illustrative Policy | Trade-off |
|---|---|---|
| Domain/version | `HMAC-HTTP-REQUEST` + `hmac-v1` | Clear purpose, easier migration |
| Format | 11 UTF-8 lines, LF bytes, no trailing LF | Easy to test, must block newline injection |
| Algorithm | `HMAC-SHA256`, per-key policy | Requires new version/key when changing algorithms |
| Path | Strict ASCII, reject percent/dot segments | Safe for sample API, unsuitable for all URLs |
| Query | Single-pass parse, strict UTF-8, unique keys, sort + percent-encode | No repeated keys/arrays |
| Content type | Signed `application/json` | Needs versioned extension to support other media types |
| Body | SHA-256 of exact bytes | Must preserve exact representation across gateway |
| Credential | keyId + server-side policy | Lifecycle and distribution management |
| Replay | Timestamp + atomic nonce store | Adds stateful dependency, requires fail-closed |
| Proxy | No mutations to signed fields outside contract | Requires HTTP/1.1, HTTP/2 interoperability tests |
| Limits | Bounded path/query/body | May reject very large requests |

**Do not reuse the v1 format verbatim** if your API requires Unicode/percent-encoded paths, repeated query keys, unbounded multipart streaming, routing tied to unsigned authority, multiple content types, or semantic JSON canonicalization. Build a contract tailored to those needs with explicit schema/byte rules and dedicated test vectors; never loosen policy silently per client.

Pre-approval checklist:

- [ ] Field order, separator, charset, empty values, byte-level test vectors, and version are defined.
- [ ] Domain separation, algorithm allowlist, and keyId binding to active credentials exist.
- [ ] Path, query, percent-encoding, Unicode, duplicate keys, and signed headers have clear rules.
- [ ] Verifier parser, gateway, and handler do not interpret inputs differently.
- [ ] Body hash is HMAC-bound and the handler uses the exact verified bytes.
- [ ] Timestamp/nonce have window rules, atomic claims, sufficient TTL, shared storage, and fail-closed behavior.
- [ ] HMAC tags undergo exact-length validation and safe byte comparison.
- [ ] Test vectors are generated independently on client/server, with fuzzing and gateway tests.
- [ ] Key rotation, revocation, policy rollout, and authorization are tested separately.
- [ ] Resource limits, observability, and migration plans are in place.

## 11. Capstone Exercise

**Context:** API `POST /v1/orders` accepts a JSON body, query parameters `currency` and `orderId`, a Java 17 client, and a gateway that may reorder query parameters.

1. Write out the **11 canonical lines** for `currency=VND&orderId=123`, a specific timestamp/nonce, and body `{"amount":150000}`; compute the digest of the exact body bytes.
2. Demonstrate that `orderId=123&currency=VND` yields identical canonical query bytes, whereas `q=a+b` differs from `q=a%20b` and `x=%2F` differs from `x=%252F`.
3. Feed `role=user&%72ole=admin`, `/v1/../admin`, and invalid percent escapes into tests; verify the parser rejects them before the handler runs.
4. Sign `{"amount":150000}`, then change `amount` to `950000` keeping the original signature with **an unused nonce**. Verify body tampering is detected by HMAC.
5. Run the fixture through the gateway, comparing canonical bytes and handler inputs; prove a validly signed request accessing another tenant is rejected by authorization.
6. Propose `hmac-v2` migrating from raw query signing to canonical query signing, covering migration policy, keyId/version binding, test vectors, canary, and v1 sunset deadline.

**Conclusion:** Choosing a canonical format is a security decision about **exactly what data HMAC authenticates**. A solid design produces identical bytes on client and verifier, eliminates ambiguous requests, covers the body and essential metadata, verifies behavior across gateways, coordinates timestamps/nonces, supports key rotation, and maintains a clear boundary between authentication and authorization.

# Documenting the Authorization header for HTTP HMAC: specification, examples, and verification rules

> **Chapter:** Authorization header  
> **Lesson:** Documenting headers  
> **Module:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — designing HTTP request authentication using HMAC over a shared secret, with a canonical request protecting method, URI, headers, and/or body. This lesson teaches how to **write header protocol documentation** so client SDKs, gateways, and servers agree on: HTTP `Authorization` syntax, signing input, signature transport, malformed header handling, anti-replay timestamp/nonce, key rotation, and the boundary between authentication and authorization.

## 1. Why is header documentation part of security design?

An HMAC mechanism can call `Mac.getInstance("HmacSHA256")` properly yet still fail when two sides interpret headers differently:

- Client sends the signature under `Authorization`, while the server reads `X-Signature`.
- Client writes `keyId`, the gateway normalizes it to `keyid`, and a downstream parser mishandles it.
- Client uses standard Base64 with `+`, while the server expects unpadded Base64URL.
- Client signs `X-Timestamp`, yet the server omits that header from the canonical request.
- The `Authorization` header is duplicated; the gateway picks the first value while the backend picks the last.
- An HTTP library alters the body or `Content-Type` after the signer has computed the tag.
- The API uses the term “Authorization”, causing implementers to assume a valid signature means the caller is permitted to act on any resource.

**Good header documentation is a testable byte-level contract and security policy**, not merely a table listing header names. It must be concrete enough that two independent teams can implement signer and verifier to produce **identical byte inputs/identical tags**.

### After this lesson, learners can

1. Distinguish `Authorization` under the HTTP authentication framework from custom `X-*` headers.
2. Specify a custom HMAC authentication scheme with a **single unambiguous format** and strict validation.
3. Document exact header tables covering name, requirement, cardinality, syntax, signing scope, and generation timing.
4. Distinguish auth-scheme, auth-param, credential identifier, secret, and HMAC signature.
5. Document canonical request, signature encoding, and golden vectors in a cross-verifiable form.
6. Describe `401`/`WWW-Authenticate` and `403` responses in their proper roles.
7. Integrate OpenAPI, Java 17+ SDKs, proxies/gateways, timestamp/nonce, and key rotation.
8. Design tests for malformed, duplicate, and tampered headers without creating bypass paths.

## 2. What HTTP field is `Authorization`?

Under HTTP semantics, the `Authorization` field carries a user agent's **credentials** for a request to an origin server. It belongs to the **HTTP authentication framework**, not the application's fine-grained access-control mechanism.

Familiar scheme examples:

```http
Authorization: Basic <credentials>
Authorization: Bearer <token>
```

In this lesson we define an **illustrative custom scheme** named `HMAC-Request`:

```http
Authorization: HMAC-Request keyId="merchant-a-k2",version="1",algorithm="hmac-sha256",signedHeaders="content-type;idempotency-key;x-nonce;x-timestamp",signature="<BASE64URL_43_CHARS>"
```

**Important:** `HMAC-Request` and version `1` in this lesson are a **self-designed teaching contract**; this is not a standardized HMAC Authorization scheme automatically recognized by every client/server, nor is it identical to **RFC 9421 HTTP Message Signatures**. When building a real API, publish your own contract or adopt a specific standard/protocol with explicit compatibility rules.

### 2.1. Components of the field

| Component | Example value | Purpose |
| --- | --- | --- |
| Field name | `Authorization` | Tells the HTTP stack this is a request credential field. Field names are **case-insensitive**. |
| Auth-scheme | `HMAC-Request` | Selects the authentication mechanism. Auth-scheme names are compared **case-insensitively** per HTTP. |
| Auth-param `keyId` | `merchant-a-k2` | Looks up credential in server-side registry; **not a secret**. |
| Auth-param `version` | `1` | Selects the exact canonical/signature contract. |
| Auth-param `algorithm` | `hmac-sha256` | Fixed and allowlisted protocol value; never let callers force downgrades. |
| Auth-param `signedHeaders` | `content-type;idempotency-key;x-nonce;x-timestamp` | Fixed list of covered headers, with specified order and normalization. |
| Auth-param `signature` | 43-char Base64URL | Carries the full 32-byte HMAC-SHA256 tag encoded **without padding**. |

In the HTTP authentication framework, a scheme may use `token68` **or** an `auth-param` list per scheme syntax. The example here uses **quoted-string auth-params**. The server **does not try both forms** in version `1` when the contract publishes only one.

### 2.2. Field name differs from auth-scheme

```http
authorization: hmac-request keyId="merchant-a-k2",version="1",algorithm="hmac-sha256",signedHeaders="content-type;idempotency-key;x-nonce;x-timestamp",signature="<TAG>"
```

In HTTP, field name `authorization` and auth-scheme `hmac-request` are interpreted case-insensitively. Yet the `keyId` **value** and Base64URL tag string are **case-sensitive**.

Documentation and parsers must state clearly what gets normalized:

- Normalize field **names** to lowercase when matching the signed field list.
- Normalize auth-scheme and auth-param names for **syntax comparison**, never auto-lowercasing all values.
- Preserve exact values of key ID, nonce, idempotency key, and signature per the signed grammar.
- Never turn `+` into spaces, never auto-strip `=` Base64 padding, and never auto URL-decode header values.
- Never alter `X-Timestamp` or `Idempotency-Key` before or after computing the signature.

## 3. Choosing where the signature lives: `Authorization` or custom headers?

There are two common designs that must be **distinguished in documentation**, never mixed implicitly without protocol versioning.

### Option A — `Authorization` with a custom HMAC auth-scheme

```http
Authorization: HMAC-Request keyId="merchant-a-k2",version="1",algorithm="hmac-sha256",signedHeaders="content-type;idempotency-key;x-nonce;x-timestamp",signature="<TAG>"
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
Idempotency-Key: pay-order-42
```

Pros: integrates with the HTTP authentication framework, easy to describe as a security scheme in OpenAPI. Requires designing proper challenges, parsers, interoperability, and proxy/API gateway behavior.

### Option B — Separate custom headers

```http
X-Key-Id: merchant-a-k2
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
X-Signature: v1=<TAG>
Idempotency-Key: pay-order-42
```

Pros: may fit existing middleware/SDKs well. However, it does not inherently follow `Authorization`/`WWW-Authenticate` semantics; documentation must specify everything explicitly, and security layers must know the exact header names.

| Criterion | `Authorization: HMAC-Request` | `X-Key-Id` / `X-Signature` |
| --- | --- | --- |
| Mechanism identification | Auth-scheme inside one field | API-defined combination of headers |
| Credential transport | Tied to HTTP auth framework | Custom fields, needs dedicated spec |
| API documentation | Can use OpenAPI `type: http` | Usually uses `apiKey` or explicit parameters |
| Duplicate parsing | Must reject duplicate `Authorization` and auth-params | Reject duplicates for each security header |
| Proxy/gateway | Many gateways apply special rules to `Authorization` | Gateways need forwarding policies for custom headers |
| `401` response | Should publish a `WWW-Authenticate` challenge | Needs a suitable status/error contract |
| Mathematical HMAC | Unchanged | Unchanged |

**This lesson chooses Option A** to dive deep into **Authorization header documentation**. This does not imply Option A is automatically more secure merely due to the field name; security depends on the signing contract, credential policy, anti-replay, and implementation.

## 4. What must a minimal header documentation set publish?

Never publish just a single sample request. At minimum include:

1. **Scheme name**, version, and algorithm allowlist.
2. **Full grammar** of `Authorization`, mandatory params, casing handling, and duplicate params.
3. **Companion headers**: names, cardinality, grammar, timezone/unit/encoding, whether signed.
4. **Canonical request**: byte encoding, method, URI, query, signed header ordering, body digest, LF/CRLF.
5. **String-to-sign**, HMAC key bytes, output encoding, and how the server compares tags.
6. **Credential lifecycle**: key ID, active/revoked, environment/tenant, rotation, and secret storage.
7. **Freshness/replay**: signed timestamp, signed nonce, window, and atomic store/TTL.
8. **Error semantics**: malformed, authentication failure, replay, forbidden, unavailable.
9. **Proxy/redirect**: exact request components at the trust boundary, distrusting spoofed headers.
10. **Golden fixtures and negative tests** so two independent implementation teams confirm compatibility.

This lesson concretizes these under a **custom protocol** named `HMAC-AUTHZ-V1`.

## 5. The `HMAC-AUTHZ-V1` contract: complete request

Example payment-creation POST:

```http
POST /v1/payments?currency=VND&orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: pay-order-42
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
Authorization: HMAC-Request keyId="merchant-a-k2",version="1",algorithm="hmac-sha256",signedHeaders="content-type;idempotency-key;x-nonce;x-timestamp",signature="<BASE64URL_43_CHARS>"

{"amount":100000,"currency":"VND"}
```

`<BASE64URL_43_CHARS>` is an **uncomputed HMAC placeholder**, not a valid signature. `X-Timestamp` and `X-Nonce` are fixed test fixtures and must never be reused in production.

### 5.1. Detailed field table

| Field or element | Required | Cardinality | Grammar / semantics | Bound into HMAC? |
| --- | --- | --- | --- | --- |
| `Authorization` | Yes | **Exactly 1 field** | Custom scheme `HMAC-Request`, 5 required params. | Do not sign raw `Authorization` since it holds output signature; bind each component via contract. |
| `keyId` param | Yes | Exactly 1 | `[A-Za-z0-9._-]{1,64}`, case-sensitive. | **Yes**, as a canonical line. |
| `version` param | Yes | Exactly 1 | Exactly `1`. | **Yes via fixed domain/version prefix**. |
| `algorithm` param | Yes | Exactly 1 | Exactly `hmac-sha256`. | **Yes via HMAC algorithm allowlist and signing prefix**. |
| `signedHeaders` param | Yes | Exactly 1 | Exactly `content-type;idempotency-key;x-nonce;x-timestamp`. | **Yes**, list string sits inside canonical request. |
| `signature` param | Yes | Exactly 1 | `[A-Za-z0-9_-]{43}`, unpadded Base64URL, decodes to 32 bytes and re-encode must match. | Is the **output tag**, never fed into its own input. |
| `Content-Type` | Yes | 1 | Exactly `application/json`, no content-coding in fixture. | **Yes**. |
| `Idempotency-Key` | Yes | 1 | `[A-Za-z0-9._-]{1,64}`. | **Yes**. |
| `X-Timestamp` | Yes | 1 | Unix epoch **seconds**, 10–11 ASCII digits, no leading zeros. | **Yes**. |
| `X-Nonce` | Yes | 1 | 16 CSPRNG bytes as 32 lowercase hex chars. | **Yes**. |
| HTTP method | Yes | 1 | `POST`. | **Yes**. |
| Request target | Yes | 1 | HTTPS authority `api.example.test`, path `/v1/payments`, canonical raw query `currency=VND&orderId=42`. | **Yes**. |
| Request body | Yes per endpoint | 1 | UTF-8 JSON bytes ≤64 KiB; SHA-256 of **raw body bytes**, not a Java object. | **Yes via SHA-256**. |

**Example limitation:** Endpoint and query are fixed to avoid misrepresenting a general URI canonicalizer. Real APIs must specify percent-encoding, duplicate query keys, path traversal/encoded slashes, normalization, authority, port, Content-Encoding, and media types per business policy.

### 5.2. `Authorization` syntax at the auth-param level

The contract accepts:

```text
Authorization = HMAC-Request SP auth-params

auth-params (illustrative version):
  keyId="<id>"
  version="1"
  algorithm="hmac-sha256"
  signedHeaders="content-type;idempotency-key;x-nonce;x-timestamp"
  signature="<43-char-Base64URL>"

The auth-params:
  - are separated by commas
  - may have SP after a comma
  - have case-insensitive param names
  - may appear in any order
  - each name appears EXACTLY once
  - allow only the 5 names above, no extensions in version 1
  - all values are quoted-strings yet contain ONLY the safe
    characters specified per param, without quoted escaping
```

This is a **documented strict subset** of HTTP auth-params: the example parser does not support every quoted-string/OWS variant permitted by generic HTTP syntax. If SDKs/gateways must interoperate with a broader parser, use a standard HTTP parser with **equivalent semantic validation policies** and golden fixtures, rather than splitting tokens with an untested regex.

**Never** use `value.split(",")` blindly for a general quoted-string grammar. Commas can appear inside quoted-strings in other protocols. This lesson picks comma-free value grammars, yet real parsers must still distinguish valid delimiters and reject out-of-contract escapes/quoted-values.

### 5.3. Duplicates are a security flaw

```http
Authorization: HMAC-Request keyId="merchant-a-k2",version="1",algorithm="hmac-sha256",signedHeaders="content-type;idempotency-key;x-nonce;x-timestamp",signature="<TAG_A>"
authorization: HMAC-Request keyId="attacker-k9",version="1",algorithm="hmac-sha256",signedHeaders="content-type;idempotency-key;x-nonce;x-timestamp",signature="<TAG_B>"
```

Both field names refer to the **same `Authorization`** per HTTP. If the gateway picks the first line and the backend picks the last, layers can authenticate/route under two different principals.

**Rule:** Reject duplicate authorization fields **before the HTTP framework merges them or calls `getFirst()`**. Likewise, reject duplicate `X-Timestamp`, `X-Nonce`, `Idempotency-Key`, and single-valued signed headers.

Disallow:

```http
Authorization: HMAC-Request keyId="merchant-a-k2",keyId="merchant-b-k1",...
```

Reject duplicate auth-params even with differing case (`keyId` and `KEYID`). **Never pick first/last**, and never let callers mix multiple authentication schemes into one request on an HMAC-only endpoint.

## 6. Canonical request: document every byte entering the HMAC

Header documentation is incomplete if it says only “signature = HMAC(secret, request)” without defining which bytes `request` comprises.

For the request in section 5, the canonical request consists of **11 lines**, separated by LF `\n` and **with no trailing LF**:

```text
POST
api.example.test
/v1/payments
currency=VND&orderId=42
content-type:application/json
idempotency-key:pay-order-42
x-nonce:87a3d56ea72d40af89f5b68cb3e831d4
x-timestamp:1767225600
content-type;idempotency-key;x-nonce;x-timestamp
merchant-a-k2
<SHA256_HEX_OF_EXACT_RAW_BODY_BYTES>
```

The digest line is a placeholder and must be replaced with **64 lowercase hex characters** of SHA-256 over the final body bytes:

```text
UTF8 bytes of body exactly:
{"amount":100000,"currency":"VND"}

No trailing LF/CRLF on body unless actually sent by client.
```

### 6.1. String-to-sign

```text
canonicalRequest = joinLF(11 components above)

stringToSign =
    "HMAC-REQUEST/1\n" + canonicalRequest

bytesToSign =
    UTF8(stringToSign)

rawTag =
    HMAC-SHA256(secretBytesForKeyId, bytesToSign)

signatureParam =
    Base64URLNoPadding(rawTag)
```

**All** parties—client, gateway, and service—must agree on:

- Algorithm fixed to **HmacSHA256**, never an unkeyed SHA-256 substitute.
- Secret is **`byte[]`** from the credential registry, not text of an undecoded Base64 string.
- `keyId` is a line in the canonical request; someone swapping key ID cannot keep the old tag to authenticate under another key.
- `HMAC-REQUEST/1` in the prefix binds domain and version; the `algorithm` param must be `hmac-sha256` per allowlist.
- `signedHeaders` must match the fixed list and appear in canonical bytes; never let callers omit sensitive headers for easier signing.
- `Authorization` is not signed as a raw header because it contains the output signature and may have benign auth-param ordering/spacing differences.
- Raw body is protected **via its SHA-256 digest**; identical JSON objects with different bytes (spaces, field order, newlines, BOM) produce different tags per contract.
- `X-Timestamp`, `X-Nonce`, and `Idempotency-Key` are all signed.
- Host/authority enters canonical input **with a trusted value**, never taken from caller-claimed `X-Forwarded-Host`.

### 6.2. Why sign key ID without signing the raw Authorization field?

The raw field:

```http
Authorization: HMAC-Request keyId="merchant-a-k2",version="1",algorithm="hmac-sha256",signedHeaders="...",signature="..."
```

lives in the request yet has a **self-referential signature**. Putting the entire field into signing input would require signing the not-yet-computed output itself. The solution is:

1. Select **security-affecting auth-params**.
2. Bind version/algorithm via a protocol prefix and strict validation.
3. Bind key ID via a canonical line.
4. Bind signedHeaders via a canonical line + each signed field's content.
5. Carry the tag in `signature` param while excluding that tag from `bytesToSign`.

Under this contract, **varying auth-param order does not alter the signature**, because the server extracts parsed values and rebuilds one unique canonical string. Yet altering a **signed value** or changing version/algorithm against policy must be rejected.

## 7. Signature encoding must be explicitly specified

`HmacSHA256` produces **32 raw bytes**. With unpadded Base64URL:

```text
32 raw bytes -> 43 Base64URL chars
Alphabet    -> A-Z a-z 0-9 - _
Padding     -> NO '=' sign
```

Java 17 example:

```java
byte[] rawTag = mac.doFinal(bytesToSign);
String encoded = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(rawTag);
```

The server must verify:

1. `signature` is exact 43 chars matching `[A-Za-z0-9_-]{43}`.
2. Decoded via `Base64.getUrlDecoder()`, exact 32 bytes.
3. Re-encoded with unpadded Base64URL **strictly equals** the received text (verifies canonical pad bits).
4. Compare **raw `byte[]`** against expected tag via `MessageDigest.isEqual(expected, supplied)`.
5. Never auto-try standard Base64, hex, tag truncation, or another version unless permitted by contract.

Using `String.equals()` on two signature strings instead of parsing/comparing raw tags can miss noncanonical representation bugs. Using `new String(rawTag)` is even worse because tags are binary, **not UTF-8 text**.

### Cryptographic known-answer test

Verify the algorithm separately before debugging HTTP:

```text
RFC 4231, HMAC-SHA256 test case 1:
key = 20 bytes of value 0x0b
message = ASCII "Hi There"

raw tag hex:
b0344c61d8db38535ca8afceaf0bf12b
881dc200c9833da726e9376c2e32cff7
```

A KAT confirms the HMAC implementation on a known vector; **it does not prove** canonical URI/headers/body or signature transport are right.

## 8. Java 17+: strict Authorization parser and illustrative verifier

The self-contained program below runs **offline on JDK 17+**. It **does not start an HTTP server**: the request model simulates data already validated at ingress by an HTTP adapter.

Goals:

- Read **all occurrences** of headers via `List<Field>` to catch duplicates before merging.
- Parse `Authorization: HMAC-Request` into auth-params; allow case-insensitive param names and reordering, **rejecting** duplicates.
- Reject malformed signatures, unknown/inactive keys, HMAC mismatches, expired timestamps, nonce replays, unauthorized principals, and unavailable replay stores.
- Independently construct the canonical request per `HMAC-AUTHZ-V1`; signer and verifier never feed raw `Authorization` as HMAC input.
- Use `MessageDigest.isEqual` for the full 32-byte tag and canonical Base64URL re-encoding.
- Test valid fixture, tampered body, duplicate headers, parameter injection, stale timestamp, rotation, and a same-nonce concurrency race.

**Important limitations:** The example parser is a strict subset, not a general HTTP parser. `LocalNonceStore` is atomic **only within one JVM**; production must use a shared atomic store with TTL/durability. Frameworks/gateways must faithfully supply body bytes and all header occurrences before constructing the request model.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Predicate;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacAuthorizationHeaderDemo {
    private static final HexFormat HEX = HexFormat.of();
    private static final String SCHEME = "HMAC-Request";
    private static final String PREFIX = "HMAC-REQUEST/1\n";
    private static final String SIGNED_NAMES =
            "content-type;idempotency-key;x-nonce;x-timestamp";
    private static final Set<String> ALLOWED_PARAMS =
            Set.of("keyid", "version", "algorithm",
                    "signedheaders", "signature");
    private static final long PAST = 300L;
    private static final long FUTURE = 300L;
    private static final long MARGIN = 60L;

    private HmacAuthorizationHeaderDemo() {}

    record Field(String name, String value) {}

    // A real HTTP adapter must forward all header occurrences
    // and raw body bytes to this layer, never calling getFirst().
    record Request(String method, String authority, String path,
                   String query, List<Field> fields, byte[] body) {
        Request {
            Objects.requireNonNull(method);
            Objects.requireNonNull(authority);
            Objects.requireNonNull(path);
            Objects.requireNonNull(query);
            fields = List.copyOf(fields);
            body = body.clone();
        }
        @Override public byte[] body() {
            return body.clone();
        }
    }

    record Credential(String principal, byte[] secret, boolean active) {
        Credential {
            Objects.requireNonNull(principal);
            secret = secret.clone();
        }
        @Override public byte[] secret() {
            return secret.clone();
        }
    }

    record Auth(String keyId, byte[] tag) {
        Auth {
            tag = tag.clone();
        }
        @Override public byte[] tag() {
            return tag.clone();
        }
    }

    enum Decision {
        ACCEPT, BAD_REQUEST, UNAUTHENTICATED, STALE,
        REPLAY, FORBIDDEN, UNAVAILABLE
    }

    interface NonceStore {
        boolean claim(String scopedKey, long expiresAt, long now);
    }

    // ONE JVM only; not durable, no automatic cleanup.
    static final class LocalNonceStore implements NonceStore {
        private final ConcurrentHashMap<String, Long> used =
                new ConcurrentHashMap<>();

        @Override public boolean claim(
                String scopedKey, long expiresAt, long now) {
            if (expiresAt <= now) {
                throw new IllegalStateException("Bad nonce expiry");
            }
            AtomicBoolean inserted = new AtomicBoolean(false);
            used.compute(scopedKey, (key, oldExpiry) -> {
                if (oldExpiry == null || oldExpiry <= now) {
                    inserted.set(true);
                    return expiresAt;
                }
                return oldExpiry;
            });
            return inserted.get();
        }
    }

    private static void require(boolean condition) {
        if (!condition) {
            throw new IllegalArgumentException("Invalid HMAC contract");
        }
    }

    // Accepts printable ASCII header field values only; strict subset
    // to reduce ambiguity, not replacing a full HTTP/2/HTTP/1 parser.
    private static Map<String, String> singleFields(Request r) {
        require(r.fields().size() <= 24);
        Map<String, String> result = new HashMap<>();
        for (Field f : r.fields()) {
            require(f != null && f.name() != null && f.value() != null);
            require(f.name().matches("[A-Za-z0-9-]{1,64}"));
            require(f.value().length() <= 1024);
            require(f.value().equals(f.value().strip()));
            for (int i = 0; i < f.value().length(); i++) {
                char c = f.value().charAt(i);
                require(c >= 0x20 && c <= 0x7E);
            }
            String name = f.name().toLowerCase(Locale.ROOT);
            require(result.putIfAbsent(name, f.value()) == null);
        }
        return result;
    }

    private static String required(
            Map<String, String> h, String name) {
        String value = h.get(name);
        require(value != null && !value.isEmpty());
        return value;
    }

    private static long parseEpoch(String text) {
        require(text.matches("[1-9][0-9]{9,10}"));
        return Long.parseLong(text);
    }

    private static void validate(
            Request r, Map<String, String> h) {
        require(r.method().equals("POST"));
        require(r.authority().equals("api.example.test"));
        require(r.path().equals("/v1/payments"));
        require(r.query().equals("currency=VND&orderId=42"));
        require(r.body().length <= 64 * 1024);
        require(required(h, "content-type").equals("application/json"));
        require(required(h, "idempotency-key")
                .matches("[A-Za-z0-9._-]{1,64}"));
        require(required(h, "x-nonce").matches("[0-9a-f]{32}"));
        parseEpoch(required(h, "x-timestamp"));
        // Illustrative endpoint accepts only uncompressed JSON body:
        require(!h.containsKey("content-encoding"));
    }

    // Strict subset parser:
    // scheme case-insensitive; param names case-insensitive;
    // all values must be quoted, escaping and internal commas
    // unsupported, SP around '=' and after commas allowed.
    private static Auth parseAuthorization(String text) {
        require(text != null && text.length() <= 1024);
        int space = text.indexOf(' ');
        require(space > 0);
        require(text.substring(0, space).equalsIgnoreCase(SCHEME));
        String params = text.substring(space + 1);
        Map<String, String> parsed = new HashMap<>();

        int i = 0;
        while (i < params.length()) {
            while (i < params.length() && params.charAt(i) == ' ') {
                i++;
            }
            require(i < params.length()); // Reject trailing comma + spaces.
            int nameStart = i;
            while (i < params.length()
                    && ((params.charAt(i) >= 'A'
                         && params.charAt(i) <= 'Z')
                        || (params.charAt(i) >= 'a'
                            && params.charAt(i) <= 'z'))) {
                i++;
            }
            require(i > nameStart);
            String name = params.substring(nameStart, i)
                    .toLowerCase(Locale.ROOT);

            while (i < params.length() && params.charAt(i) == ' ') {
                i++;
            }
            require(i < params.length() && params.charAt(i) == '=');
            i++;
            while (i < params.length() && params.charAt(i) == ' ') {
                i++;
            }
            require(i < params.length() && params.charAt(i) == '"');
            i++;
            int valueStart = i;
            while (i < params.length() && params.charAt(i) != '"') {
                char c = params.charAt(i);
                // Strict values: visible ASCII except backslash,
                // comma, and quotes (quoted escaping not supported).
                require(c >= 0x21 && c <= 0x7E
                        && c != '\\' && c != ',');
                i++;
            }
            require(i < params.length());
            String value = params.substring(valueStart, i);
            i++;

            require(ALLOWED_PARAMS.contains(name));
            require(parsed.putIfAbsent(name, value) == null);

            while (i < params.length() && params.charAt(i) == ' ') {
                i++;
            }
            if (i < params.length()) {
                require(params.charAt(i) == ',');
                i++;
                require(i < params.length());
            }
        }

        require(parsed.keySet().equals(ALLOWED_PARAMS));
        String keyId = parsed.get("keyid");
        require(keyId.matches("[A-Za-z0-9._-]{1,64}"));
        require(parsed.get("version").equals("1"));
        require(parsed.get("algorithm").equals("hmac-sha256"));
        require(parsed.get("signedheaders").equals(SIGNED_NAMES));

        String encoded = parsed.get("signature");
        require(encoded.matches("[A-Za-z0-9_-]{43}"));
        byte[] tag = Base64.getUrlDecoder().decode(encoded);
        require(tag.length == 32);
        require(encoded.equals(Base64.getUrlEncoder()
                .withoutPadding().encodeToString(tag)));
        return new Auth(keyId, tag);
    }

    private static String canonical(
            Request r, Map<String, String> h, String keyId)
            throws GeneralSecurityException {
        validate(r, h);
        String digest = HEX.formatHex(MessageDigest
                .getInstance("SHA-256").digest(r.body()));
        return String.join("\n",
                "POST",
                "api.example.test",
                r.path(),
                r.query(),
                "content-type:" + required(h, "content-type"),
                "idempotency-key:" + required(h, "idempotency-key"),
                "x-nonce:" + required(h, "x-nonce"),
                "x-timestamp:" + required(h, "x-timestamp"),
                SIGNED_NAMES,
                keyId,
                digest);
    }

    private static byte[] hmac(
            Request r, Map<String, String> h,
            String keyId, byte[] secret)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        String input = PREFIX + canonical(r, h, keyId);
        return mac.doFinal(input.getBytes(StandardCharsets.UTF_8));
    }

    private static String authorizationValue(
            Request unsigned, String keyId, byte[] secret)
            throws GeneralSecurityException {
        Map<String, String> fields = singleFields(unsigned);
        require(!fields.containsKey("authorization"));
        require(keyId.matches("[A-Za-z0-9._-]{1,64}"));
        byte[] tag = hmac(unsigned, fields, keyId, secret);
        String encoded = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(tag);

        return SCHEME + " keyId=\"" + keyId
                + "\",version=\"1\",algorithm=\"hmac-sha256\""
                + ",signedHeaders=\"" + SIGNED_NAMES
                + "\",signature=\"" + encoded + "\"";
    }

    private static Request appendField(
            Request r, String name, String value) {
        List<Field> copy = new ArrayList<>(r.fields());
        copy.add(new Field(name, value));
        return new Request(r.method(), r.authority(),
                r.path(), r.query(), copy, r.body());
    }

    private static Request replaceField(
            Request r, String name, String value) {
        List<Field> copy = new ArrayList<>();
        for (Field f : r.fields()) {
            copy.add(f.name().equalsIgnoreCase(name)
                    ? new Field(f.name(), value) : f);
        }
        return new Request(r.method(), r.authority(),
                r.path(), r.query(), copy, r.body());
    }

    private static Request withBody(Request r, String body) {
        return new Request(r.method(), r.authority(),
                r.path(), r.query(), r.fields(),
                body.getBytes(StandardCharsets.UTF_8));
    }

    static Decision verify(
            Request r, Map<String, Credential> registry,
            NonceStore nonceStore, Clock clock,
            Predicate<String> authorized) {
        try {
            Map<String, String> h = singleFields(r);
            validate(r, h);
            String wire = h.get("authorization");
            if (wire == null) return Decision.UNAUTHENTICATED;

            Auth auth = parseAuthorization(wire);
            Credential credential = registry.get(auth.keyId());
            if (credential == null || !credential.active()) {
                return Decision.UNAUTHENTICATED;
            }
            byte[] expected = hmac(
                    r, h, auth.keyId(), credential.secret());
            if (!MessageDigest.isEqual(expected, auth.tag())) {
                return Decision.UNAUTHENTICATED;
            }

            long signedAt = parseEpoch(required(h, "x-timestamp"));
            long now = clock.instant().getEpochSecond();
            if (signedAt < now - PAST || signedAt > now + FUTURE) {
                return Decision.STALE;
            }
            long expiresAt = signedAt + PAST + MARGIN;
            String nonceKey = auth.keyId() + ":"
                    + required(h, "x-nonce");
            if (!nonceStore.claim(nonceKey, expiresAt, now)) {
                return Decision.REPLAY;
            }

            // HMAC authenticates principal; business permission checked separately.
            if (!authorized.test(credential.principal())) {
                return Decision.FORBIDDEN;
            }
            return Decision.ACCEPT;
        } catch (IllegalArgumentException invalid) {
            return Decision.BAD_REQUEST;
        } catch (GeneralSecurityException cryptoFailure) {
            return Decision.UNAVAILABLE;
        } catch (RuntimeException infrastructureFailure) {
            return Decision.UNAVAILABLE;
        }
    }

    private static void check(boolean yes, String why) {
        if (!yes) throw new AssertionError(why);
    }

    private static void expect(Decision result, Decision wanted) {
        check(result == wanted,
                "Expected " + wanted + " but got " + result);
    }

    public static void main(String[] args) throws Exception {
        // RFC 4231 KAT: prove HMAC provider before debugging HTTP.
        byte[] testKey = new byte[20];
        Arrays.fill(testKey, (byte) 0x0b);
        Mac kat = Mac.getInstance("HmacSHA256");
        kat.init(new SecretKeySpec(testKey, "HmacSHA256"));
        byte[] katTag = kat.doFinal(
                "Hi There".getBytes(StandardCharsets.US_ASCII));
        check(HEX.formatHex(katTag).equals(
                "b0344c61d8db38535ca8afceaf0bf12b"
              + "881dc200c9833da726e9376c2e32cff7"),
                "RFC 4231 HMAC KAT failed");

        byte[] secret = HEX.parseHex(
                "000102030405060708090a0b0c0d0e0f"
              + "101112131415161718191a1b1c1d1e1f");
        Map<String, Credential> registry = Map.of(
                "merchant-a-k2",
                new Credential("merchant-a", secret, true));
        Clock fixed = Clock.fixed(
                Instant.ofEpochSecond(1767225600L), ZoneOffset.UTC);

        Request unsigned = new Request(
                "POST", "api.example.test",
                "/v1/payments", "currency=VND&orderId=42",
                List.of(
                    new Field("Content-Type", "application/json"),
                    new Field("Idempotency-Key", "pay-order-42"),
                    new Field("X-Timestamp", "1767225600"),
                    new Field("X-Nonce",
                            "87a3d56ea72d40af89f5b68cb3e831d4")
                ),
                "{\"amount\":100000,\"currency\":\"VND\"}"
                    .getBytes(StandardCharsets.UTF_8));

        String authValue = authorizationValue(
                unsigned, "merchant-a-k2", secret);
        Request valid = appendField(
                unsigned, "Authorization", authValue);
        Auth parsed = parseAuthorization(authValue);
        check(parsed.tag().length == 32, "Wrong tag length");

        LocalNonceStore nonceStore = new LocalNonceStore();
        expect(verify(valid, registry, nonceStore,
                fixed, p -> true), Decision.ACCEPT);
        expect(verify(valid, registry, nonceStore,
                fixed, p -> true), Decision.REPLAY);

        // Even when auth-param order changes, same semantics must still verify.
        String b64 = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(parsed.tag());
        String reordered =
                "hmac-request signature=\"" + b64
                + "\", signedHeaders=\"" + SIGNED_NAMES
                + "\", algorithm=\"hmac-sha256\""
                + ", version=\"1\", keyId=\"merchant-a-k2\"";
        expect(verify(replaceField(valid,
                "Authorization", reordered),
                registry, new LocalNonceStore(),
                fixed, p -> true), Decision.ACCEPT);

        // Repeated Authorization header, even differing in name casing: reject.
        Request duplicate = appendField(
                valid, "authorization", authValue);
        expect(verify(duplicate, registry,
                new LocalNonceStore(), fixed, p -> true),
                Decision.BAD_REQUEST);

        // Duplicate auth-param: never pick first/last key ID.
        String doubled = authValue + ",keyId=\"merchant-b-k1\"";
        expect(verify(replaceField(valid,
                "Authorization", doubled),
                registry, new LocalNonceStore(),
                fixed, p -> true), Decision.BAD_REQUEST);

        // Valid signature yet body changed WITHOUT re-signing.
        expect(verify(withBody(valid,
                "{\"amount\":900000,\"currency\":\"VND\"}"),
                registry, new LocalNonceStore(),
                fixed, p -> true), Decision.UNAUTHENTICATED);

        // Signature encoding violates no-padding grammar.
        expect(verify(replaceField(valid, "Authorization",
                authValue.replace("signature=\"" + b64 + "\"",
                "signature=\"" + b64 + "=\"")),
                registry, new LocalNonceStore(),
                fixed, p -> true), Decision.BAD_REQUEST);

        // Unsupported version and algorithm: reject, no downgrade.
        expect(verify(replaceField(valid, "Authorization",
                authValue.replace("version=\"1\"", "version=\"2\"")),
                registry, new LocalNonceStore(),
                fixed, p -> true), Decision.BAD_REQUEST);

        // Expired timestamp yet tag validly re-signed.
        Request old = replaceField(unsigned,
                "X-Timestamp", "1767225299");
        Request oldSigned = appendField(old,
                "Authorization", authorizationValue(
                        old, "merchant-a-k2", secret));
        expect(verify(oldSigned, registry,
                new LocalNonceStore(),
                fixed, p -> true), Decision.STALE);

        // Revoked key even though HMAC with old key still computes.
        Map<String, Credential> revoked = Map.of(
                "merchant-a-k2",
                new Credential("merchant-a", secret, false));
        expect(verify(valid, revoked, new LocalNonceStore(),
                fixed, p -> true), Decision.UNAUTHENTICATED);

        // Valid authentication does not grant tenant/resource permissions.
        expect(verify(valid, registry,
                new LocalNonceStore(),
                fixed, p -> false), Decision.FORBIDDEN);

        NonceStore broken = (key, expiry, now) -> {
            throw new IllegalStateException("Nonce store down");
        };
        expect(verify(valid, registry, broken,
                fixed, p -> true), Decision.UNAVAILABLE);

        // Two concurrent verifiers, one nonce: exactly one accepts.
        LocalNonceStore racing = new LocalNonceStore();
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch go = new CountDownLatch(1);
        Callable<Decision> task = () -> {
            ready.countDown();
            go.await();
            return verify(valid, registry, racing,
                    fixed, p -> true);
        };
        try {
            Future<Decision> a = pool.submit(task);
            Future<Decision> b = pool.submit(task);
            check(ready.await(5, TimeUnit.SECONDS),
                    "Threads did not become ready");
            go.countDown();
            Decision da = a.get(5, TimeUnit.SECONDS);
            Decision db = b.get(5, TimeUnit.SECONDS);
            check((da == Decision.ACCEPT && db == Decision.REPLAY)
                    || (db == Decision.ACCEPT
                        && da == Decision.REPLAY),
                    "Nonce claim was not atomic");
        } finally {
            go.countDown();
            pool.shutdownNow();
        }

        System.out.println(
                "PASS: HMAC Authorization header contract");
    }
}
```

Save as `HmacAuthorizationHeaderDemo.java` and run with JDK 17+:

```bash
javac HmacAuthorizationHeaderDemo.java
java HmacAuthorizationHeaderDemo
```

**Distinguishing verification levels:** The code in this lesson is a runnable example; this documentation **does not claim it was compiled or sent over live HTTP traffic**. Unit tests simulate only the ingress adapter and local replay store, and do not replace end-to-end integration tests.

### Mandatory constraints when moving to production

- **Parser:** The real HTTP layer must reject header ambiguity, request smuggling, duplicate fields/params, and values with control chars before the framework collapses them. The example accepts only a strict subset with **SP** as whitespace inside auth-params, supporting neither quoted escapes nor extensions.
- **HTTP/2:** `:authority`/`:method` are pseudo-headers and do not appear in the demo's `List<Field>`; the adapter must extract them from a verified representation and preserve HTTP/1.1 equivalence.
- **Body:** Never buffer unboundedly in RAM; enforce byte limits/streaming, inspect raw body bytes at the exact point shared by verifier and handler, and specify Content-Encoding if supported.
- **URI:** The example accepts only the fixture endpoint/query. Production needs a canonicalizer for raw path/query, percent-encoding, dot segments, and duplicate keys per contract.
- **Secret:** The code's registry is a test `Map`. Production reads secret bytes/key handles from a secret manager, verifying ACTIVE/REVOKED, scope, and expiry; never log secrets.
- **Nonce:** `ConcurrentHashMap` is atomic only in **one JVM** and has no automatic cleanup; production needs a shared atomic store with TTL computed from signed timestamp and consistency/durability on failover.
- **Timestamp:** `Clock.fixed` is for tests only. Production needs synchronized clocks and clock-skew monitoring.
- **Authorization:** `Predicate<String>` does not verify tenant, resource, or role/action. Business logic must enforce permissions independently on the authenticated principal.
- **HTTP transport:** Run integration tests with real JDK `HttpClient`/SDKs, interceptors, redirects, proxies/gateways, and backend to ensure signing inputs stay unaltered.

## 9. Client SDK and `Authorization`: when to sign, what to send?

### Correct order

```mermaid
flowchart TD
    A["Finalize method, URI, query"] --> B["Serialize body to final raw byte[]"]
    B --> C["Finalize Content-Type/Idempotency-Key"]
    C --> D["Retrieve credential/keyId, generate fresh timestamp + nonce"]
    D --> E["Freeze finalized request snapshot"]
    E --> F["Body SHA-256 + canonical request + HMAC"]
    F --> G["Encode Base64URL and construct Authorization"]
    G --> H["HTTP transport sends exact signed snapshot"]
    H --> I{"Proxy/serializer alters covered bytes?"}
    I -->|Yes| J["Fix pipeline/contract, never send stale tag"]
    I -->|No| K["Verifier can rebuild identical input"]
```

In Java, with a JSON body:

```java
byte[] bodyBytes = jsonSerializer.serializeToUtf8Bytes(payment);
byte[] tag = signer.sign(
        finalizedMethod, finalizedUri, finalizedSignedHeaders, bodyBytes);
String authorization = authorizationFormatter.format(keyId, tag);

// HttpRequest.BodyPublishers.ofByteArray(bodyBytes)
// must use the EXACT signed byte snapshot.
```

This is pseudocode without defining `jsonSerializer`/`signer`. The idea is **never sign a JSON object and let the HTTP library re-serialize it**. Signatures sign bytes, not “intent”, unless using a separately specified JSON canonicalization scheme.

### Production timestamp and nonce

```java
import java.security.SecureRandom;
import java.time.Clock;
import java.util.HexFormat;

Clock clock = Clock.systemUTC();
String timestamp =
        Long.toString(clock.instant().getEpochSecond());

byte[] nonceBytes = new byte[16];
new SecureRandom().nextBytes(nonceBytes);
String nonce = HexFormat.of().formatHex(nonceBytes);
```

Clients should generate a fresh nonce for every signing attempt that could reach the server. Timestamp is epoch **seconds**, not milliseconds. Real SDKs may reuse a single `SecureRandom` instance.

When retrying a POST after a timeout:

- **Generate a fresh timestamp/nonce/signature**.
- **Preserve the old Idempotency-Key**, along with the same business intent/body.
- The replay database blocks replaying the old nonce; the idempotency store handles retries with a new nonce so **payments are not duplicated**.
- Never auto-forward an old Authorization to a different URI/host on redirect; verify authority and credential policy before signing/sending.

## 10. Ready-to-use API documentation patterns

An API reference for `Authorization` should include all five concise and accurate parts:

### 10.1. Client developer description

> **Authentication:** Every request to `POST /v1/payments` must send a valid `Authorization: HMAC-Request`. Use your server-provisioned key ID and secret; compute full HMAC-SHA256 over the `HMAC-AUTHZ-V1` signing input, transmitting the tag in unpadded Base64URL. `X-Timestamp` is Unix epoch seconds; `X-Nonce` is 16 CSPRNG bytes lowercase hex-encoded and must not be reused within the window. For POST, `Idempotency-Key` is mandatory and must be signed. Never send the shared secret over HTTP. The server verifies signature, freshness, and nonce before checking access permissions.

That summary fits well in API docs, **yet must accompany the grammar and canonicalization tables** in sections 5–7 so clients can implement it.

### 10.2. OpenAPI 3.1 describing a custom HTTP auth scheme

```yaml
openapi: 3.1.0
info:
  title: HMAC Payment API - illustrative contract
  version: 1.0.0
servers:
  - url: https://api.example.test
paths:
  /v1/payments:
    post:
      summary: Create payment with HMAC request authentication
      security:
        - HmacRequest: []
      parameters:
        - name: X-Timestamp
          in: header
          required: true
          schema:
            type: string
            pattern: '^[1-9][0-9]{9,10}$'
          description: Signed Unix epoch seconds.
        - name: X-Nonce
          in: header
          required: true
          schema:
            type: string
            pattern: '^[0-9a-f]{32}$'
          description: Signed single-use 128-bit nonce.
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            pattern: '^[A-Za-z0-9._-]{1,64}$'
          description: Signed stable identifier for the business intent.
        - name: currency
          in: query
          required: true
          schema:
            type: string
            enum: [VND]
        - name: orderId
          in: query
          required: true
          schema:
            type: string
            enum: ["42"]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [amount, currency]
              properties:
                amount:
                  type: integer
                  minimum: 1
                currency:
                  type: string
                  enum: [VND]
      responses:
        "201":
          description: Payment created.
        "400":
          description: Malformed request/header.
        "401":
          description: Authentication or replay rejected.
        "403":
          description: Authenticated but not authorized.
        "409":
          description: Idempotency conflict.
        "503":
          description: Verification/idempotency service unavailable.
components:
  securitySchemes:
    HmacRequest:
      type: http
      scheme: HMAC-Request
      description: |
        Custom illustrative scheme HMAC-AUTHZ-V1.
        Authorization auth-params:
        keyId, version=1, algorithm=hmac-sha256,
        signedHeaders=content-type;idempotency-key;x-nonce;x-timestamp,
        signature=43-char unpadded Base64URL.
        Canonical request details are defined in the API security guide.
```

**Notes:**

- `type: http` and `scheme: HMAC-Request` describe a **custom** HTTP auth scheme; Swagger UI or code generators will not automatically know how to compute signatures.
- Never declare `Authorization` both as a security scheme **and** as an arbitrary query/header parameter, which causes tooling conflicts.
- The OpenAPI snippet above **does not replace** specifications for canonical bytes, replay policy, duplicate headers, and signing examples. If the contract changes versions, update security docs, fixtures, and clients.
- Query values are fixed in the example to match the Java demo; production APIs have broader query/schema structures requiring explicit canonicalization.

### 10.3. Illustrative cURL wire format

```bash
curl --request POST \
  'https://api.example.test/v1/payments?currency=VND&orderId=42' \
  --header 'Content-Type: application/json' \
  --header 'Idempotency-Key: pay-order-42' \
  --header 'X-Timestamp: 1767225600' \
  --header 'X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4' \
  --header 'Authorization: HMAC-Request keyId="merchant-a-k2",version="1",algorithm="hmac-sha256",signedHeaders="content-type;idempotency-key;x-nonce;x-timestamp",signature="<CALCULATED_TAG>"' \
  --data-binary '{"amount":100000,"currency":"VND"}'
```

**Do not copy to call production:** Signature is still a placeholder, the fixed timestamp is stale against real-time clocks, and `api.example.test` is an illustrative hostname. In real runs, the SDK must generate a fresh nonce/timestamp, sign the exact `--data-binary` body bytes, and attach the computed header.

### 10.4. Golden test fixture

An API must publish at least one **independently computed** fixture:

```yaml
fixtureId: hmac-authz-v1-post-payment
contract: HMAC-AUTHZ-V1
method: POST
authority: api.example.test
rawPath: /v1/payments
rawQuery: currency=VND&orderId=42
keyId: merchant-a-k2
version: "1"
algorithm: hmac-sha256
contentType: application/json
idempotencyKey: pay-order-42
timestamp: "1767225600"
nonce: 87a3d56ea72d40af89f5b68cb3e831d4
bodyUtf8: '{"amount":100000,"currency":"VND"}'
secretBytesHex: <FIXTURE_SECRET_HEX_ONLY>
bodyBytesHex: <EXPECTED_RAW_BODY_HEX>
bodySha256Hex: <EXPECTED_SHA256_HEX>
canonicalRequestUtf8Hex: <EXPECTED_CANONICAL_BYTES_HEX>
bytesToSignHex: <EXPECTED_SIGNING_BYTES_HEX>
expectedTagHex: <EXPECTED_FULL_HMAC_TAG_HEX>
expectedAuthorization: <EXPECTED_AUTHORIZATION_VALUE>
```

**This is a fixture template, not a complete golden vector.** All `<...>` placeholders must be genuinely computed and **cross-checked by an independent implementation** before release. Never put production secrets in public fixtures. Store UTF-8 hex to catch LF/CRLF, trailing newlines, and Unicode differences.

## 11. `WWW-Authenticate`, `401`, `403`, and why “Authorization” does not mean “access control”

### 11.1. Authentication failure: `401`

When a request lacks valid credentials, an HTTP API using the authentication framework may return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC-Request realm="payments",version="1"
Cache-Control: no-store
Content-Type: application/json

{"error":"request_not_authenticated","requestId":"req-example-001"}
```

`WWW-Authenticate` carries a **challenge** per HTTP semantics; clients can see which scheme/realm is supported. For a custom scheme, docs must define challenge grammar, when it is sent, and SDK reactions. **Never assume browsers/HTTP libraries auto-generate HMAC** merely upon seeing a challenge.

Do not disclose:

- “keyId X exists yet is revoked”.
- Secrets, expected tags, or signing bytes of sensitive real requests.
- Exact index of the first differing signature byte.
- Nonce store/credential registry state to unauthenticated callers.

### 11.2. Authorization denial: `403`

A request may carry a valid HMAC and ACTIVE credential yet lack permissions:

```text
Authenticated principal: merchant-A
Requested action: create payment
Target tenant: merchant-B
Result: FORBIDDEN
```

The outcome is usually **403 Forbidden**, not telling the client to alter its signature to escalate privileges. The API must check principal, action, and resource/tenant **after authentication**, and the idempotency store must never return cached sensitive responses to an unauthorized caller.

### 11.3. `Proxy-Authorization` differs from `Authorization`

`Proxy-Authorization` serves proxy authentication, paired with `407 Proxy Authentication Required` and `Proxy-Authenticate`. It **does not substitute** for origin server `Authorization`. Documentation must never instruct clients to move HMAC credentials arbitrarily into proxy authentication headers.

### 11.4. Suggested response mapping table

| Error category | Internal decision | Applicable HTTP response |
| --- | --- | --- |
| Missing field/param, duplicate, CRLF injection, invalid signature syntax. | `malformed_header` | 400 or contract-appropriate 4xx. |
| Missing credential, unknown/revoked key, bad tag. | `unauthenticated` | 401 with challenge if using HTTP auth semantics. |
| Timestamp too old / too far in future. | `stale_timestamp` | Authentication/freshness error per policy, usually without excessive detail. |
| Nonce already used. | `replay_detected` | 401 or dedicated published error; execute no side effects. |
| Credential/nonce store unavailable. | `verification_unavailable` | 503 or transient error, **fail closed**. |
| Principal lacks permissions. | `forbidden` | 403. |
| Same Idempotency-Key with different fingerprint. | `idempotency_conflict` | 409 is a common choice. |
| Rate limit exceeded. | `rate_limited` | 429 with appropriate retry policy. |

HTTP codes do not replace **security outcomes**. Tests must assert that rejected requests create no payments, claim no nonces before HMAC, and never bypass authorization.

## 12. Replay protection: header documentation must cover the full lifecycle

Because `Authorization` carries the HMAC tag, client/server must agree on companion headers:

```http
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
```

**Timestamp** must be signed and interpreted as UTC epoch seconds. Example policy:

```text
serverNow - 300 <= signedTimestamp <= serverNow + 300
```

**Nonce** must be signed, freshly generated from 16 random `SecureRandom` bytes per signing attempt, and claimed under a trusted scope, e.g., `(credentialId, nonce)`. The server must use a **shared atomic insert-if-absent**: a validly signed request may be claimed only once.

### Replay store expiry must not be too short

Let `T` be signed timestamp, `P` past window, and `F` future window:

\[
N-P \le T \le N+F
\]

Hence a request with `T` can be accepted when:

\[
T-F \le N \le T+P
\]

Thus the nonce record must be retained at least until `T+P+margin`, **not** merely `now+P`.

With a ±300-second window, a nonce claimed early at `T-300` must live at least until `T+300`, i.e. **600 seconds from earliest claim** plus margin. The replay store is mandatory to the acceptance policy; if it fails, **never fail open**.

### POST retries must preserve business intent

Valid retry after a timeout:

```text
Idempotency-Key: PRESERVED
Business payload : PRESERVED
X-Timestamp      : REGENERATED
X-Nonce          : REGENERATED
Authorization    : RE-SIGNED, new tag
```

The replay database blocks the old nonce, while the idempotency store prevents duplicating business effects when the new request carries a fresh nonce. **Never use nonce as Idempotency-Key**.

## 13. Key rotation: Authorization docs must describe the credential lifecycle

Suppose a client rotates from `merchant-a-k1` to `merchant-a-k2`:

| Phase | Authorization header | Verifier behavior |
| --- | --- | --- |
| k1 ACTIVE | `keyId="merchant-a-k1"`, tag signed with K1. | Looks up exact key, verifies HMAC, assigns matching principal. |
| Controlled overlap | Each request claims **one key ID** and signs with its matching secret. | Accepts only policy-permitted keys. |
| k2 ACTIVE | `keyId="merchant-a-k2"`, tag signed with K2. | Verifies with K2, principal can stay identical. |
| k1 REVOKED | New requests using k1 are rejected. | Never falls back to “try every secret”. |
| Credential leak | Revoke/rotate K1, audit, and contain impact. | Never treat encoding Base64 to hex as rotation. |

**Key ID is not proof of identity.** Caller-sent `keyId` serves solely for lookup; the server assigns principal only after credential policy and HMAC pass.

The idempotency store should scope by **stable principal/tenant/operation**, not solely by keyId, if key rotation must not spawn duplicate business transactions. The replay nonce namespace should rely on **stable credential identity** when aliases/keys share scopes.

Java's `Mac.reset()` **does not change the key**. Switching credentials requires `Mac.init(newKey)` or a fresh Mac instance.

## 14. Proxies, gateways, HTTP/2, and redirects: where can headers mutate?

```mermaid
sequenceDiagram
    participant C as Client SDK
    participant G as API Gateway
    participant V as HMAC Verifier
    participant S as Shared Nonce Store
    participant B as Business Service
    C->>C: Freeze method/URI/headers/body
    C->>C: HMAC -> Authorization
    C->>G: Authorization + signed headers + raw body
    G->>V: Forward per signing/trust contract
    V->>V: Strict parse + rebuild canonical request
    V->>V: HMAC match + freshness
    V->>S: Atomic claim credential:nonce
    S-->>V: New
    V->>B: Authenticated principal across trusted boundary
    B->>B: Authorization + idempotency + business
```

### Transformations requiring integration tests

| Scenario | Risk | Handling |
| --- | --- | --- |
| Gateway strips `Authorization`. | Verifier loses credential/tag. | Reject; never bypass because “already inside internal network”. |
| Proxy swaps `Authorization` to `Bearer` or adds another scheme. | Wrong contract/credential confusion. | Reject unsupported versions/schemes. |
| Two `Authorization` headers coalesced into one value. | Verifier loses original occurrences, diverges from interpreter. | Reject duplicates at ingress **before** coalescing. |
| Gateway alters field name casing. | HTTP field names are case-insensitive. | Normalize names, never alter casing of sensitive values. |
| Gateway alters `Host`/`:authority` or path prefix. | Canonical input diverges. | Verify before rewrite or secure original-target contract. |
| Query percent-encoding/duplicate keys normalized. | Routing and HMAC may see different meanings. | Keep raw query/canonicalizer and business parser aligned. |
| `Content-Type` auto-added by HTTP client post-signer. | Signed metadata differs. | Finalize headers before signing. |
| Proxy decompresses or re-serializes JSON. | Raw body digest changes. | Verify at exact point/representation, never drop digest. |
| HTTP/1.1 ↔ HTTP/2. | `Host`/`:authority` and framing differ in form. | Sign specified semantic components and test protocol adapter. |
| Cross-host redirect. | Signatures/key metadata could go to wrong target. | Never auto-forward old Authorization to another authority; check policy and re-sign if allowed. |
| Proxy cache serves authenticated response to someone else. | Cross-client data leak. | Proper HTTP caching policy, `Cache-Control: private, no-store` where needed, distrust shared caches by default. |
| Backend called directly bypassing gateway. | Bypasses HMAC/replay. | Network ACLs/mTLS/service auth; lock down trust boundary. |

**Never trust client-sent `X-Original-URI`, `X-Forwarded-Host`, or `X-Authenticated-Client`**. If the gateway passes verified data to the backend, it must strip/overwrite Internet headers and secure the internal channel; never let caller-claimed principals dictate permissions.

### Verify at gateway or service?

- **Gateway verifier:** gateway verifies HMAC before rewrites, claims the nonce at one authoritative point, and forwards the principal over a trusted service boundary; the service handles authorization/idempotency. The service must not re-claim the same nonce as a fresh Internet attempt.
- **Service verifier:** gateway preserves canonical components or passes a protected original request target; the service verifies and claims the nonce itself. Never take arbitrary forwarded headers as source of truth.

Never resolve mismatches by omitting method/path/query/body from signing inputs if they affect permissions and business behavior.

## 15. Negative tests: proving header documentation is faithfully implementable

Tests should separate **malformed syntax**, **authentication failure**, **replay**, **authorization denial**, and **infrastructure failure**. Crucially, two independent implementations must agree on the same fixtures and wire traffic.

| # | Test case | Expected result |
| --- | --- | --- |
| 1 | Single valid `Authorization: HMAC-Request`, matching tag, fresh nonce. | HMAC/freshness/replay pass, proceeds to authorization. |
| 2 | Missing `Authorization`. | Reject unauthenticated. |
| 3 | Two `Authorization` fields, even differing in name case. | Reject duplicate before picking value. |
| 4 | Two `keyId` auth-params. | Reject duplicate parameter. |
| 5 | `keyId` and `KEYID` in same field. | Reject case-insensitive duplicate. |
| 6 | Other auth-schemes `Bearer`, `Basic`. | Reject unsupported scheme. |
| 7 | Lowercase scheme `hmac-request` with valid params. | Accept case-insensitive scheme syntax. |
| 8 | Reordered auth-params with identical values. | Rebuilds exact same canonical signing input; tag still passes. |
| 9 | Added SP after comma in auth-param list. | Accepted within specified strict subset. |
| 10 | Param name differing in casing without duplicating. | Parser matches case-insensitively. |
| 11 | Missing a required param. | Reject malformed. |
| 12 | Unknown auth-param in version 1. | Reject, never ignore out-of-contract security metadata. |
| 13 | Unsupported version `2` auth-param. | Reject version, no downgrade/fallback. |
| 14 | Algorithm param `none`, `sha256`, or `hmac-sha1`. | Reject allowlist. |
| 15 | SignedHeaders omits `x-timestamp` or `idempotency-key`. | Reject contract, never let caller shrink covered set. |
| 16 | Signature uses hex instead of Base64URL. | Reject grammar/tag length. |
| 17 | Standard Base64 signature containing `+` or `/`. | Reject under Base64URL contract. |
| 18 | Signature with `=` padding. | Reject no-padding grammar. |
| 19 | Signature under 43 characters. | Reject. |
| 20 | Signature with noncanonical pad bits decoding to same bytes. | Reject when re-encoding mismatches. |
| 21 | Tag altered by one char yet still valid Base64URL. | HMAC mismatch. |
| 22 | Header contains CR/LF injection, out-of-grammar tab/control. | Reject malformed, skip authn evaluation. |
| 23 | Quoted value contains out-of-subset escape/backslash. | Reject per current contract. |
| 24 | Duplicate `X-Nonce` with differing name case. | Reject duplicate. |
| 25 | Duplicate `X-Timestamp`. | Reject duplicate. |
| 26 | Duplicate `Idempotency-Key`. | Reject duplicate. |
| 27 | Missing `Content-Type` or gateway alters value. | Reject or HMAC mismatch. |
| 28 | Change method `POST` to `GET`, keep tag. | Reject contract/HMAC. |
| 29 | Change authority/tenant host, keep tag. | Reject target/HMAC. |
| 30 | Change path `/v1/payments` to `/v1/refunds`. | Reject contract/HMAC. |
| 31 | Change query `orderId=42` to `orderId=99`. | Reject HMAC. |
| 32 | Duplicate query `orderId` / ambiguous percent-encoding. | Reject before business parser disagrees. |
| 33 | Body changes amount, keep signature. | HMAC mismatch. |
| 34 | Body adds LF/BOM or alters JSON whitespace. | Raw-body digest differs, HMAC mismatch. |
| 35 | Key ID changed while keeping old tag. | Reject credential/HMAC. |
| 36 | Unknown key ID. | Reject authentication without leaking key existence. |
| 37 | Revoked key even though tag with old key computes. | Reject credential policy. |
| 38 | Client signs with Base64 text bytes instead of raw secret. | Tag differs from golden fixture, reject. |
| 39 | Timestamp in milliseconds instead of seconds. | Reject grammar/freshness. |
| 40 | Timestamp too old, tag validly recomputed. | Reject freshness. |
| 41 | Timestamp too far in future, tag validly recomputed. | Reject freshness. |
| 42 | Timestamp altered keeping tag. | HMAC mismatch. |
| 43 | Nonce altered keeping tag. | HMAC mismatch. |
| 44 | Verbatim replay of valid HMAC request. | Replay store rejects nonce. |
| 45 | Two verifier instances claim same nonce concurrently. | One claim succeeds, one rejects replay. |
| 46 | Nonce store unavailable/timeout. | Fail closed, block request progression. |
| 47 | Key registry unavailable. | Fail closed, never “treat as authenticated”. |
| 48 | Client A has valid HMAC yet targets tenant B. | Authentication may pass; authorization 403. |
| 49 | POST retry with new nonce, same Idempotency-Key and body. | Idempotency store returns prior outcome, no duplicate payment. |
| 50 | Retry with same Idempotency-Key yet different body. | Idempotency conflict. |
| 51 | Gateway strips `Authorization`. | Reject, no bypass. |
| 52 | Gateway rewrites method/URI/query or re-serializes body. | HMAC mismatch or verify at defined boundary. |
| 53 | HTTP/1.1 to HTTP/2, lowercased field names. | Identical canonical semantics, valid request passes. |
| 54 | Redirect to disallowed authority. | Never transmit credential/signature uncontrolled. |
| 55 | HTTP `401` includes `WWW-Authenticate` challenge matching scheme. | SDK understands contract; never leaks secret or expected tag. |
| 56 | HTTP `403` for principal lacking permissions. | Not treated as “bad signature”, zero business side effects. |
| 57 | OpenAPI describes custom `type: http` scheme. | Docs/tooling understand custom signer is needed. |
| 58 | SDK upgrades HTTP serializer version. | Golden body/canonical fixtures and wire-level tests stay valid. |
| 59 | Client signs body bytes A yet server business parses bytes B. | Catch request interpretation mismatch; never execute wrongly. |
| 60 | Valid signature yet idempotency store fails. | Business flow fails closed, never skips deduplication. |

### Do not assert only the status code

A worthwhile test verifies:

- Request body **triggers no** payment/event when HMAC/replay/authorization fails.
- Unknown/revoked credentials cannot query cached business responses and leak data.
- Invalid tags do not claim nonces, preventing poisoning.
- Duplicate security headers are blocked **before** parser loss of information.
- A request traversing the gateway carries **the exact same method/URI/query/signed headers/body semantics** that the verifier signed.
- Golden signing bytes match between the Java client and an independent implementation.
- No-store / replay-store errors **never fall back to allow**.
- Fresh-nonce retries do not alter the idempotency key/business fingerprint.

## 16. Troubleshooting when a client says “Authorization is right yet still gets 401”

Diagnose on a **non-sensitive test fixture**, walking from syntax down to bytes:

```text
01. Does the actual endpoint expect HMAC-Request or Bearer/Basic?
02. Is there exactly one Authorization field on the HTTP wire?
03. Do scheme name / mandatory params / duplicates / escaping match contract?
04. Does keyId point to an ACTIVE credential in the right environment?
05. Are Version=1, algorithm=hmac-sha256, signedHeaders pinned?
06. Is Signature unpadded Base64URL, 43 chars, and canonical?
07. Is the client's secret raw bytes or encoded secret text?
08. Do method/authority/path/query pre- and post-gateway match contract?
09. Are all signed field occurrences and values exact on the wire?
10. Body raw bytes: length, SHA-256, UTF-8, BOM, LF/CRLF?
11. Do canonical request bytes use LF with no trailing LF?
12. stringToSign prefix HMAC-REQUEST/1 and keyId canonical line?
13. Do expected 32-byte raw tag and supplied decoded tag match?
14. Timestamp epoch seconds, freshness, and server clock skew?
15. Was nonce already claimed; is store shared/atomic with right TTL?
16. Credential rotation, revoked key, principal, and authorization?
17. POST retry: Idempotency-Key/fingerprint or provider outcome?
```

| Symptom | First suspect |
| --- | --- |
| RFC 4231 HMAC KAT fails. | Secret bytes / JCA algorithm / provider. |
| KAT passes, client/server signing bytes differ. | URI/query/header/body canonicalization or gateway rewrite. |
| Signing bytes match, raw tags differ. | Different secret, HMAC algorithm, or bad key rotation. |
| Raw tags match yet Authorization rejected. | Encoding grammar, credential policy, freshness, nonce, or authorization. |
| Direct call passes yet gateway fails. | Proxy drops/merges Authorization, rewrites authority/query, alters body. |
| Valid signature yet HTTP 403. | Principal lacks permissions, not an HMAC encoding bug. |
| POST retry creates two payments. | Idempotency scope/fingerprint/business transaction, not Authorization field alone. |

**Never “fix” a 401 by dropping body/method/path from the signature, turning off nonces, or accepting arbitrary auth-schemes**. Find the exact byte and rule being interpreted differently.

## 17. Header documentation review checklist before SDK release

- [ ] Clearly state `HMAC-Request` is a custom scheme, along with protocol/version compatibility.
- [ ] Document **exactly one `Authorization`** and every required auth-param.
- [ ] Specify field/param casing rules, OWS, quoting syntax, duplicate handling, and max lengths.
- [ ] Define key ID, algorithm allowlist, raw secret bytes, and credential lifecycle.
- [ ] Specify required signedHeaders, body hash, canonical URI/query, UTF-8, LF, and no trailing newline.
- [ ] Include raw HTTP request examples and a **complete independently computed golden vector**.
- [ ] Specify 32-byte HMAC tag → 43 unpadded Base64URL chars, strict decode/re-encode.
- [ ] Timestamp/nonce signed; include CSPRNG policy, freshness window, and atomic/expiring replay store.
- [ ] Document `401`/`WWW-Authenticate`, `403`, malformed/replay/infrastructure errors.
- [ ] Document handling POST retries with fresh nonce and stable Idempotency-Key.
- [ ] Document key rotation, revocation, aliases, and stable business identity for idempotency.
- [ ] Verify OpenAPI security scheme does not mislead tools into guessing a signer.
- [ ] Include direct and gateway-traversed integration tests (HTTP/1.1/HTTP/2).
- [ ] Include log redaction, no-store/sensitive response, and direct-backend bypass prevention policies.

## 18. Hands-on exercises

### Exercise A — Write an API reference for `Authorization`

From the sample request, write a complete header table covering: name, required, cardinality, grammar, signed/unsigned, and error response. Document `keyId`, `version`, `algorithm`, `signedHeaders`, and `signature`, omitting no duplicate rules.

**Completion criterion:** A developer reading only the documentation can construct valid requests and determine which requests will be rejected without guessing formats from a single example.

### Exercise B — Golden vectors across two implementations

Create a **test-only** public fixture secret, fixed body bytes, and fixed timestamp/nonce. Using the Java signer and an independent verifier (e.g., another language):

1. Compare body bytes hex and body SHA-256.
2. Compare canonical request UTF-8 hex.
3. Compare string-to-sign bytes.
4. Compare full HMAC tag hex.
5. Compare `Authorization` signature param Base64URL.

**Completion criterion:** All byte-level fixtures match; flipping any single signed byte changes the tag.

### Exercise C — Find gateway ambiguity

Send test requests with two `Authorization` headers, duplicate `X-Nonce`, repeated `keyId` auth-param, and duplicate query keys. Compare gateway logs, verifier parse results, and data executed by the backend.

**Completion criterion:** Zero paths allow ambiguous requests past authentication or cause the backend to interpret differently from the verifier; duplicates are blocked at ingress with full raw occurrences visible.

### Exercise D — Retries and rotation

A POST already committed a payment yet the response was lost; the client rotates from `merchant-a-k1` to `merchant-a-k2` during retry.

**Requirement:** Build a new request using secret k2, keyId k2, and fresh nonce/timestamp/signature; **keep the old Idempotency-Key** and business fingerprint. Revoked key k1 must not work; the principal must still be authorized.

**Completion criterion:** The retry avoids replay due to the fresh nonce; the idempotency store returns the prior payment; no second payment is created; revoked credentials cannot fetch cached responses.

### Exercise E — Check `401`/`403` and troubleshooting

Construct three cases:

- `Authorization` missing `signature` param.
- Valid signature, already-spent nonce.
- Valid signature, fresh nonce, principal lacking target tenant permissions.

**Requirement:** State internal reason, response per contract, and nonce/business side-effect state.

**Completion criterion:** Never confuse authentication with authorization and never rely on a single status code alone to infer authentication state.

## 19. Self-check questions

**Question 1.** Why does `Authorization` have that name yet not mean the client is granted permissions?

*Answer:* It is an HTTP credential field for the authentication framework. Signatures authenticate possession of the secret; **authorization** must still check principal, action, and resource/tenant.

**Question 2.** Are field name `Authorization` and auth-scheme `HMAC-Request` case-sensitive?

*Answer:* Field names and auth-schemes are case-insensitive per HTTP. However, key IDs, Base64URL signatures, and signed values have their own grammar/semantics and are usually case-sensitive.

**Question 3.** If two `Authorization` fields appear, may we pick the first value?

*Answer:* Not under a single-field contract. Reject duplicates **before** proxies/frameworks collapse them because two layers could extract different principals.

**Question 4.** Why does the `signature` param not sit directly inside the HMAC signing input?

*Answer:* It is the output of HMAC; putting raw Authorization containing signature into input is self-referential. Bind keyId/version/algorithm/covered headers per canonical contract while excluding the output tag itself.

**Question 5.** Should we pick the algorithm from `algorithm="sha1"` if sent by the client?

*Answer:* No. Version 1 allows only `hmac-sha256` per allowlist; unsupported/downgrade values must be rejected. Never try weaker algorithms until a tag matches.

**Question 6.** How long is a full 32-byte HMAC-SHA256 tag in unpadded Base64URL?

*Answer:* **43 characters**. Decoders must check 32 bytes, grammar, and canonical re-encoding.

**Question 7.** Why must `signedHeaders` contain `x-timestamp` and `x-nonce`?

*Answer:* Without them, an attacker could edit timestamp or nonce on an old request while keeping the tag and bypass freshness/replay policies.

**Question 8.** Should a request with a valid HMAC yet already-claimed nonce be accepted?

*Answer:* No. HMAC can still pass on a request copy; the shared atomic replay store must reject duplicate nonces within the validity span.

**Question 9.** Does `Idempotency-Key` replace nonce?

*Answer:* No. An idempotency key identifies a business intent across retries; a nonce identifies a single signing attempt and must be single-use. Valid retries keep the idempotency key while generating a fresh nonce/tag.

**Question 10.** What happens if a client sends a valid `Authorization` yet the gateway edits `Content-Type` post-signing?

*Answer:* HMAC mismatches if Content-Type is signed. Finalize headers before signing or verify the exact representation at the signing trust boundary; never drop signed headers as a quick workaround.

**Question 11.** How do HTTP `401` and `403` differ?

*Answer:* `401` belongs to authentication/challenge semantics, whereas `403` usually indicates refusal even though the request was understood/authenticated because policy denies permission. APIs need a consistent error contract.

**Question 12.** Does rotating keys k1→k2 force changing the `Idempotency-Key` of the same payment?

*Answer:* No. The idempotency key and business fingerprint for the same intent should stay stable; the new request signs with the new secret/key ID, and the principal is still checked for permissions.

**Question 13.** Does OpenAPI `type: http`, `scheme: HMAC-Request` make every client automatically sign HMAC properly?

*Answer:* No. Custom schemes need custom signers/interceptors and byte-level/canonicalization documentation; many code generators only record the scheme name.

**Question 14.** Can `Proxy-Authorization` replace `Authorization` in requests to the origin?

*Answer:* No. It is meant for proxy authentication, a different mechanism/boundary from origin-server credentials.

**Question 15.** Why is a golden test comparing two signature strings from the same Java signer insufficient?

*Answer:* Both runs could share the same canonical request bug. Independent byte fixtures and a verifier building signing inputs from the actual received request are needed.

**Question 16.** If the nonce database is unavailable yet HMAC matches, may business logic proceed?

*Answer:* Not for endpoints requiring anti-replay. Verification is incomplete, so fail closed rather than letting requests through on store failure.

---

## References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP authentication framework, `Authorization`, `WWW-Authenticate`, auth-scheme/auth-param, and status 401/403.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing, request-line, and checking parser ambiguity.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): header fields, pseudo-headers, and mapping request semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cached responses for requests bearing `Authorization` and cache-control.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): authority/path/query and percent-encoding.
- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): keyed HMAC cryptography.
- [RFC 4231 — Test Vectors for HMAC-SHA-224/256/384/512](https://www.rfc-editor.org/rfc/rfc4231): known-answer tests for HMAC-SHA256.
- [RFC 4648 — Base16, Base32, and Base64 Data Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64URL, padding, and canonical encoding.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): an independent HTTP signing standard, **distinct** from the custom `HMAC-AUTHZ-V1` scheme.
- [OpenAPI Specification 3.1 — Security Scheme Object](https://spec.openapis.org/oas/v3.1.0#security-scheme-object): describing custom HTTP authentication schemes.
- [Oracle Java SE 17 — `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HmacSHA256 via JCA.
- [Oracle Java SE 17 — `Base64`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Base64.html): Base64URL encoding/decoding.
- [Oracle Java SE 17 — `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): SHA-256 and comparing raw HMAC bytes.
- [Oracle Java SE 17 — `HttpRequest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.html): building requests and body publishers.
- [Oracle Java SE 17 — `SecureRandom`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): generating unpredictable nonces.

**Takeaway:** Writing **Authorization header documentation** for an HMAC API means defining **a byte-for-byte reproducible contract**, not just naming `Authorization`. You must publish scheme/params, cardinality and duplicate rules, canonical method/URI/headers/body, tag encoding, credential/key rotation, signed timestamp/nonce, HTTP challenge/error semantics, and trust boundaries across gateways. **HMAC authenticates the request; the nonce store blocks replays; Idempotency-Key handles business retries; authorization checks permissions** — four distinct responsibilities that must never be merged or skipped merely because a header looks valid.

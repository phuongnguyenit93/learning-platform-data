# Non-Canonical Query Signing: An Anti-Pattern in HMAC Request Authentication

## 1. Problem: One Request, Two Interpretations of the Query

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, the client uses a shared secret to sign HTTP requests with HMAC. The signing contract typically includes the HTTP method, URI, selected headers, timestamp, nonce, and potentially the body or body digest. The server reconstructs the exact same byte sequence from the received request, computes the HMAC, and compares signatures. Timestamp/nonce limit replay; after authentication, the system must still perform **authorization** independently.

**The "non-canonical query signing" anti-pattern** appears when sender and receiver put the query string into the signing input in imprecisely specified ways, or when one side uses the raw URL while the other uses a query parsed/normalized arbitrarily. Even when both use `HmacSHA256` and the same secret, they can still sign **two different byte sequences**. Worse, two parts of the server may extract **two different business meanings** from a request sharing the same signature.

Example:

```http
GET /v1/orders?status=paid&page=2 HTTP/1.1
Host: api.example.test
X-HMAC-Key-Id: partner-17
X-HMAC-Timestamp: 2026-11-28T06:00:00Z
X-HMAC-Nonce: n-7d4f203a
X-HMAC-Signature: <base64-hmac>
```

An SDK signs `status=paid&page=2`; the verifier signs `page=2&status=paid` because the framework returns a map in a different order. The result is an invalid signature even though the user did not alter the request. If, as a "quick fix," the verifier removes the query from the MAC, an attacker can change `page=2` to `page=200` or change business filters while keeping the signature valid when other components are unchanged.

Lesson objectives:

- Explain why queries must be canonicalized according to an **explicit byte-level contract** before computing HMAC.
- Distinguish errors caused by parameter order, percent-encoding, `+` signs, duplicate parameters, empty parameters, Unicode, and proxies/gateways.
- Design a canonical query rule that can be implemented consistently in Java and other SDKs.
- Prevent parser differential flaws where the verifier and business handler process queries differently.
- Create test vectors, perform end-to-end testing, and migrate safely when a canonical contract must change.

## 2. What Role Does Canonical Query Play in the Signature?

The query is the part after `?` in the **request-target**, excluding the `#...` fragment (fragments are handled by the user agent and are not sent to the HTTP server in a normal request-target). For the URI:

```text
/v1/orders?status=paid&page=2
```

the path is `/v1/orders`, and the raw query is `status=paid&page=2`. If the signing contract includes the query, any change meaningful to the handler must alter the signed input and invalidate the old signature.

An **illustrative** canonical request might be:

```text
HMAC-REQ-V1
GET
/v1/orders
page=2&status=paid
x-hmac-timestamp:2026-11-28T06:00:00Z
x-hmac-nonce:n-7d4f203a
body-sha256:<hex-sha256-of-request-body>
```

In this example, `page=2&status=paid` is the **canonical query**, not the accidental parameter order seen on the wire. Lines are joined by `LF`, UTF-8 encoded; the contract must also specify whether a trailing newline exists. The digest value is a placeholder. The full request construction, canonical path, body digest, and headers here are for design reference only; clients/servers must use **the same published signing contract version**.

For incoming requests `?status=paid&page=2` or `?page=2&status=paid`, if **query semantics are single-valued, order-independent parameters**, both strings can canonicalize to the same `page=2&status=paid`. If an API allows parameter order to express list ordering or contains ordered duplicate parameters, that sorting must not be applied arbitrarily.

**Invariant to maintain:** If the canonicalizer produces the same output for two distinct queries, the backend must treat them as having the exact same meaning for security and business decisions. If the backend can process them differently, there is a risk of accepting a signature for an action not intended by the signer.

## 3. Typical Manifestations of the Anti-Pattern

| Manifestation | Why it is dangerous or error-prone | How to handle |
| --- | --- | --- |
| Signing raw query in client order, server rebuilding from `Map` | Parameter order can change when frameworks or proxies process it | Pick an explicit sorting contract, or sign raw order if order is meaningful |
| Using `request.getParameterMap().toString()` as signing input | `Map` formatting, key order, array/value rendering is not a canonical format | Never sign object debug representations; serialize per byte-level rules |
| Using `URLEncoder` to canonicalize URI query without specifying format | `URLEncoder` targets `application/x-www-form-urlencoded`, turning spaces into `+` | Specify exact RFC 3986 percent-encoding or an explicit form-encoding profile |
| One side decodes `%2F`, the other keeps `%2F` | Different HMAC inputs; also risks semantic mismatch between verifier/backend | Decode strictly once then re-encode per contract, or use an agreed raw-byte contract |
| Signing first param while business logic takes last param | `role=user&role=admin` interpreted differently by verifier and handler | Reject duplicates or unify multi-value semantics end-to-end |
| Dropping empty parameters during canonicalization | `flag`, `flag=`, and missing `flag` may mean different things | Explicitly allow/forbid each form; do not silently drop |
| Sorting only by key, ignoring duplicate values | Duplicate parameters can reorder and change meaning | Define sorting on both key/value, or reject multi-values if unneeded |
| Canonicalizing the URL after gateway rewrite | Backend sees different path/query than client signed | Standardize verification point and trusted original representation |
| Accidental differences in Unicode normalization | Single code point `é` vs `e` + combining mark can yield different UTF-8 bytes | Publish Unicode normalization policy, verify with test vectors |
| On HMAC failure, drop query and try another MAC | Accepts signatures under a weaker contract, opening downgrade paths | Select profile once, no arbitrary fallback |

### 3.1. Percent-Encoding Is Not an Arbitrary Transformation

In URIs, unreserved characters consist of `A-Z a-z 0-9 - . _ ~`. Different representations can denote the same character sequence under URI rules; for example, `%7E` and `~`. However, not every pair of representations is equivalent in application semantics:

```text
?name=a%20b     # percent-encoded space
?name=a+b       # '+' sign: space in form-encoding, but literal '+' in other profiles
?name=a%2Bb     # percent-encoded '+' sign
?name=a%2520b   # after one decode is a%20b, not a b
```

If the client uses RFC 3986 rules while the backend uses a form decoder treating `+` as space, comparing raw strings or decoding multiple times creates contradictions. You cannot pick a "universal URL canonicalizer" without first determining **the application's query parser semantics**.

### 3.2. Duplicate Parameters and Encoded Names

```text
?scope=read&scope=write
?scope=read&%73cope=write
```

After percent-decoding, `scope` and `%73cope` have the same name. A verifier might take the first value `read`, whereas the handler takes the last value `write`, or vice versa. If only one value is signed while the backend acts on another, this directly compromises request integrity.

For endpoints that do not require repeated parameters, the most verifiable approach is to **reject duplicates after decoding/normalizing names**. For endpoints genuinely needing multi-value parameters, sign a clearly defined representation: whether order is preserved, whether duplicate values are allowed, how missing `=` is handled, and ensure the business API uses that exact same parser.

### 3.3. Query Present vs. Absent

These three request-targets may be treated similarly or differently by frameworks:

```text
/v1/orders
/v1/orders?
/v1/orders?sort=
```

The contract must define whether `query = null` and `query = ""` share the same canonical form. Furthermore, `sort=` has **a present key with an empty value**, which is not equivalent to `sort` being absent unless explicitly specified by business policy. Never silently drop `sort=` when building the MAC.

## 4. Designing a Concrete Canonical Query Contract

There is no single mandatory canonical query algorithm for all custom HMAC systems. To illustrate a **testable** design, consider the following profile for an API with **single-valued parameters whose order carries no meaning**. This is a design choice, not an assertion of a universal standard:

1. Take the **raw query** from the request-target at the trust boundary; do not use `Map.toString()` or queries pre-normalized by another library. `null` and empty strings both canonicalize to empty string under this example API contract.
2. Split on raw `&`; each item **must have exactly one `=` separating name/value**, with a non-empty name and an optionally empty value. Any `=` inside a value must be encoded as `%3D`. Reject empty elements, trailing `&`, `&&`, or `?flag` missing `=`.
3. For each name and value, allow only ASCII unreserved characters directly; all other bytes **must** appear as valid `%HH`. Raw `+` is rejected; a literal plus sign must be `%2B`. Raw non-ASCII must be UTF-8 percent-encoded. This strict rule avoids dependency on form decoders.
4. Percent-decode **strictly once** into bytes, decode UTF-8 in error-reporting mode if bytes are invalid, and reject control characters. **Do not perform Unicode NFC/NFD normalization** in this illustrative profile.
5. Re-percent-encode UTF-8 bytes: unreserved characters appear directly; other bytes become `%HH` with **uppercase** hex. Never turn `+` into space.
6. Reject duplicate parameter names after normalization, including names with different encoded representations like `a` and `%61`.
7. Sort parameter pairs by their encoded name using lexicographical ASCII comparison; join with `&` as `name=value`. Because duplicate keys are forbidden, no secondary sort by value is needed.
8. Compute HMAC over **the full canonical request**, where canonical query is one delimited line/field alongside method, path, timestamp, nonce, and body digest per the same signing contract.

**Important:** An API using this algorithm must ensure handlers/authorization layers use the exact same semantics. If Servlet or a gateway parses `+`, duplicates, `%2F`, or Unicode characters differently, input must be validated/normalized at the boundary before both verifier and handler process it. Incompatible backend semantics cannot be protected solely by swapping canonicalizers.

### Test Vectors for the Illustrative Profile's Canonical Query

| Raw query received | Canonical query / decision | Explanation |
| --- | --- | --- |
| `b=2&a=hello%20world` | `a=hello%20world&b=2` | Sorted by name, space kept as `%20` |
| `a=hello%20world&b=2` | `a=hello%20world&b=2` | Same meaning under single-valued profile |
| `q=%7e` | `q=~` | Unreserved characters written directly |
| `x=%2f` | `x=%2F` | Percent-encoding hex normalized to uppercase |
| `q=a%2Bb` | `q=a%2Bb` | Literal plus sign must be encoded |
| `q=a+b` | **Reject** | Raw plus sign is outside this grammar |
| `k=` | `k=` | Preserves key with empty value |
| `k` | **Reject** | Missing `=` |
| `id=1&id=2` | **Reject** | Duplicate decoded name |
| `a=1&%61=2` | **Reject** | Name `%61` duplicates `a` |
| `a=1&&b=2` | **Reject** | Contains empty segment |
| `x=%GG` | **Reject** | Invalid percent-encoding |
| `x=%C3%A9` | `x=%C3%A9` | Valid UTF-8, no automatic Unicode normalization |
| `x=e%CC%81` | `x=e%CC%81` | Byte-different from `x=%C3%A9` under this profile |
| `x=%252F` | `x=%252F` | Decoded once then encoded; not turned into `x=%2F` |
| `(no query)` | Empty string | Convention for example API |

These test vectors describe **canonicalization outputs**, not expected MACs. During integration, also publish vectors with a test secret, full canonical request, and standard Base64 HMAC so Java, mobile SDKs, and other languages verify **identical input bytes** before going to production.

## 5. Java Example: Strict Query Canonicalization

The Java 17 example below implements the single-valued profile described above. It accepts `rawQuery` (without leading `?`), rejects ambiguous input, and returns the normalized ASCII string. This is a **learning component**: applications still need request-target/trusted-proxy checks and parser alignment with the business layer.

```java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

public final class CanonicalQuery {
    private static final String HEX = "0123456789ABCDEF";

    private CanonicalQuery() {}

    private record Param(String name, String value) {}

    public static String canonicalize(String rawQuery) {
        if (rawQuery == null || rawQuery.isEmpty()) {
            return "";
        }

        List<Param> params = new ArrayList<>();
        Set<String> seenNames = new HashSet<>();

        for (String entry : rawQuery.split("&", -1)) {
            if (entry.isEmpty()) {
                throw new IllegalArgumentException("Empty query entry");
            }

            int equal = entry.indexOf('=');
            if (equal <= 0) {
                throw new IllegalArgumentException("Expected name=value");
            }

            String name = normalize(entry.substring(0, equal));
            String value = normalize(entry.substring(equal + 1));
            if (!seenNames.add(name)) {
                throw new IllegalArgumentException("Duplicate query name");
            }
            params.add(new Param(name, value));
        }

        params.sort(Comparator.comparing(Param::name));
        return params.stream()
                .map(p -> p.name() + "=" + p.value())
                .collect(Collectors.joining("&"));
    }

    private static String normalize(String rawComponent) {
        ByteArrayOutputStream decodedBytes = new ByteArrayOutputStream();

        for (int i = 0; i < rawComponent.length();) {
            char c = rawComponent.charAt(i);
            if (c == '%') {
                if (i + 2 >= rawComponent.length()) {
                    throw new IllegalArgumentException("Truncated percent escape");
                }
                int hi = Character.digit(rawComponent.charAt(i + 1), 16);
                int lo = Character.digit(rawComponent.charAt(i + 2), 16);
                // Accept only ASCII 0-9, A-F, a-f.
                if (hi < 0 || lo < 0
                        || !isAsciiHex(rawComponent.charAt(i + 1))
                        || !isAsciiHex(rawComponent.charAt(i + 2))) {
                    throw new IllegalArgumentException("Bad percent escape");
                }
                decodedBytes.write((hi << 4) | lo);
                i += 3;
            } else {
                // Do not use URLDecoder: '+' must not become a space.
                if (!isUnreserved(c)) {
                    throw new IllegalArgumentException("Encode non-unreserved byte");
                }
                decodedBytes.write(c);
                i++;
            }
        }

        String decoded;
        try {
            decoded = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(decodedBytes.toByteArray()))
                    .toString();
        } catch (CharacterCodingException ex) {
            throw new IllegalArgumentException("Invalid UTF-8 query", ex);
        }
        if (decoded.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException("Control character in query");
        }

        StringBuilder canonical = new StringBuilder();
        for (byte b : decoded.getBytes(StandardCharsets.UTF_8)) {
            int unsigned = b & 0xFF;
            if (isUnreserved(unsigned)) {
                canonical.append((char) unsigned);
            } else {
                canonical.append('%');
                canonical.append(HEX.charAt(unsigned >>> 4));
                canonical.append(HEX.charAt(unsigned & 0x0F));
            }
        }
        return canonical.toString();
    }

    private static boolean isUnreserved(int c) {
        return (c >= 'A' && c <= 'Z')
                || (c >= 'a' && c <= 'z')
                || (c >= '0' && c <= '9')
                || c == '-' || c == '.' || c == '_' || c == '~';
    }

    private static boolean isAsciiHex(char c) {
        return (c >= '0' && c <= '9')
                || (c >= 'A' && c <= 'F')
                || (c >= 'a' && c <= 'f');
    }
}
```

**Explanation of key decisions:**

- `split("&", -1)` preserves trailing empty elements; using the default `split("&")` would misinterpret `a=1&` as `a=1`.
- `indexOf('=')` picks the first `=` delimiter; a second `=` is invalid under this grammar and rejected by `normalize`. To pass `=` inside a value, use `%3D`.
- `%61` decodes to `a`, so `a=1&%61=2` is detected as a duplicate **after normalization**.
- `Character::isISOControl` rejects control characters after decoding. Production policy may be stricter for characters with special meaning in the business layer, provided verifier and handler stay aligned.
- `URLDecoder.decode` is not used because it applies form-encoding semantics and turns `+` into spaces; in this illustrative profile, raw `+` must be rejected.
- The UTF-8 decoder uses `CodingErrorAction.REPORT` so invalid bytes are not silently replaced with replacement characters.

Usage example:

```java
String canonical = CanonicalQuery.canonicalize(
        "b=2&a=hello%20world");
// canonical == "a=hello%20world&b=2"

// Both of these must throw IllegalArgumentException:
CanonicalQuery.canonicalize("id=1&id=2");
CanonicalQuery.canonicalize("q=a+b");
```

Note that this example **is not a complete HMAC verifier yet**. In Spring MVC/Servlet, `HttpServletRequest.getQueryString()` typically provides the raw query; verify that proxies preserve the contract representation and enforce query length limits **before parsing** to prevent abnormal CPU/memory overhead. In WebFlux, choose the appropriate API to retrieve the raw query from the request URI and ensure adapters do not silently decode/reassemble before canonicalization.

## 6. From Canonical Query to Safe HMAC Verification

Recommended verification flow:

```mermaid
flowchart TD
    A[Incoming client HTTP request] --> B[Select signing contract<br/>and obtain trusted request-target]
    B --> C[Parse raw query per grammar]
    C --> D{Duplicates, bad encoding<br/>or ambiguous query?}
    D -- Yes --> E[Reject request and log internal reason]
    D -- No --> F[Consistent canonical query]
    F --> G[Join method, path, query,<br/>signed headers, timestamp, nonce, body digest]
    G --> H[Compute HMAC with shared secret]
    H --> I{MAC matches?}
    I -- No --> J[Reject authentication]
    I -- Yes --> K[Check time window,<br/>atomically claim nonce]
    K --> L{Timestamp and nonce valid?}
    L -- No --> M[Reject replay]
    L -- Yes --> N[Create authenticated principal]
    N --> O[Check client/key block and authorization]
    O --> P[Execute business logic if permitted]
```

Ensure these additional conditions:

1. **Do not omit query from MAC.** If the endpoint uses query parameters to select tenant, filter, object ID, price tier, pagination, or business permissions, the query must be protected by the appropriate signing contract.
2. **Delimit fields clearly.** Concatenating method, path, query, and headers without delimiters/escaping conventions allows two different combinations to produce the same string. Use a versioned format with fixed field order, separators, and exact escaping.
3. **Keep method and canonical URI consistent.** `GET` differs from `POST`, path differs from query; confirm whether the contract includes host/scheme in the MAC based on the gateway model.
4. **Signed timestamp and nonce** must be in the canonical request; the nonce store uses atomic insert-if-absent within the valid timeframe. Never record a nonce for a request with a bad MAC if doing so lets an outsider consume another client's nonce.
5. **Secret and key ID.** `keyId` from the initial header is untrusted; use it solely for credential lookup in a leak-resistant manner before validating the signature. Revoked keys must not remain usable simply because canonicalization succeeded.
6. **Compare MAC** over bytes whose length and encoding have been checked first, using a comparison function that does not leak the position of the first differing byte instead of `String.equals`; restrict error details returned externally.
7. **Separate authorization.** A valid MAC proves the sender can use the shared secret; it does not prove permission to access every tenant/endpoint. Authorization must use the verified principal and consistently parsed business object.
8. **Never sign one representation and process another.** If the verifier uses raw requests while the handler uses another parser, the system must prove both parsers have compatible semantics, especially regarding duplicates, normalization, and decode-once rules.

In Java HMAC, the MAC computation portion typically looks like:

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
byte[] expected = mac.doFinal(canonicalRequest.getBytes(StandardCharsets.UTF_8));
byte[] actual = Base64.getDecoder().decode(signatureHeader);
boolean verified = actual.length == 32
        && MessageDigest.isEqual(expected, actual);
```

This snippet uses `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`, `java.util.Base64`, and `java.nio.charset.StandardCharsets`. Before running it, `canonicalRequest` must come from the signing contract, `secretBytes` from an active credential, and `signatureHeader` must be parsed per grammar and size bounds; do not use this snippet as a full HTTP filter.

## 7. Proxies, Gateways, and Frameworks Parsing Queries Differently

Suppose a client sends:

```http
GET /api/search?q=java%20security&sort=asc HTTP/1.1
```

A gateway might forward this as `/internal/search?sort=asc&q=java%20security`. Reordering query parameters itself causes no issue if both sides sign an order-invariant canonical query and **the backend processes single-valued parameters**. However, changing the path from `/api/search` to `/internal/search`, decoding `%20` to a space, or altering reserved characters can break the canonical request. You must choose and document one verification boundary:

- **Verifier at edge/gateway:** check MAC on the original request-target, then pass the authenticated principal and authorization context to the backend over a trusted internal mechanism (e.g., mTLS/protected metadata); strip all client-asserted identity headers.
- **Verifier at backend:** the gateway must preserve the signable representation or pass **an authenticated original request-target** over a trusted channel; the backend must never directly trust Internet-supplied `X-Original-URI` or `X-Forwarded-*`.
- **Multiple verifiers:** share the exact same profile, test vectors, query handling, and key policy; one node cannot sign raw order while another signs sorted order.

Actors that must be tested directly include: reverse proxy prefix rewrites, HTTP/1.1 vs. HTTP/2, caches/CDNs, proxies merging duplicate queries, SDKs encoding `+`, URL builders appending `&`, proxies normalizing percent-encoding, routing based on raw paths, and frameworks calling `getParameterMap()` (which often applies form decoding).

**Crux of the issue:** Even when HMAC protects the canonical query properly, the backend must still prevent **semantic request smuggling**: two parsers receiving one raw request yet outputting two different sets of business parameters. If compatibility cannot be proven, use the same library/parser or reject ambiguous representations before authentication and business handling.

## 8. Procedure for Investigating Query-Related Signature Failures

When `INVALID_SIGNATURE` rates spike after an SDK or gateway upgrade, do not jump to assuming the secret leaked or automatically block clients. Separate three categories: **representation changes**, **canonical contract bugs**, and **actual attacks**.

1. Collect request ID, timestamp, key ID (explicitly noting whether unauthenticated or authenticated), signing SDK/profile version, gateway/node name, and authentication failure reason. Never log shared secrets, raw signatures, full URIs containing sensitive data, or actual bodies.
2. In an authorized test environment, reproduce the request using a **test** secret and compare client/server **canonical bytes** and digests of the canonical string. For production, prefer comparing protected hashes/traces and PII-free test vectors.
3. Inspect the raw query at the initial receiving point and at the verifier, including `&` order, `%HH`, `+`, duplicates, UTF-8 encoding, and empty cases. Rely only on metadata from trusted proxies.
4. Check that backend parsing shares the same meaning as the canonical query: if repeated queries or encoded aliases can produce different results, reject those representations and align the parser.
5. Verify timestamp/nonce are inside signed fields, and check clock skew and replay store health; never confuse `REPLAY` with `INVALID_SIGNATURE`.
6. If a deployed canonical query algorithm must change, publish a **new versioned signing profile**, support a time-bounded transition per key/client, and test both v1/v2. Never silently alter the canonicalizer of a live profile.
7. After fixing, test end-to-end through real proxies/gateways, measure success/failure rates per profile, and ensure rejected requests cause no side effects.

### Example of How a Spoofing Bug Causes Impact

A legacy application allows `?limit=10&limit=10000`. The verifier takes `limit=10` when signing, while the controller takes `limit=10000` as the export limit. If an attacker obtains a valid request with `limit=10`, the ability to inject a duplicate parameter without affecting the verifier's signed data can cause the backend to execute an oversized query while the signature still passes.

The fix is to **reject duplicates right at the boundary**, or update both contract and controller together to sign/process the full list of values per published semantics. You also need **independent business limits** (e.g., max records per client permission), since a valid HMAC does not constrain query cost on its own.

## 9. Mandatory Tests to Prevent Recurrence

| Test case | Input | Expected result |
| --- | --- | --- |
| Swapped order | `b=2&a=1` and `a=1&b=2` | Same canonical query in single-valued parameter profile |
| Hex escape casing | `q=%2f` and `q=%2F` | Same canonical `q=%2F` |
| Percent-encoded unreserved | `x=%7E` and `x=~` | Same canonical `x=~` |
| Literal plus sign | `q=a+b` | Reject because grammar forbids raw `+` |
| Percent-encoded space | `q=a%20b` | Canonical preserves `%20` |
| Equals sign in value | `token=a%3Db` | Valid, canonical preserves `%3D` |
| Unencoded equals in value | `token=a=b` | Reject because grammar forbids raw `=` in values |
| Duplicate parameter | `id=1&id=2` | Reject before business processing |
| Encoded alias of name | `a=1&%61=2` | Reject duplicate after decoding |
| Empty-value parameter | `flag=` | Preserve `flag=`, do not drop |
| Missing `=` | `flag` | Reject |
| Extra delimiters | `a=1&&b=2`, `a=1&` | Reject |
| Bad escaping | `x=%`, `x=%G1` | Reject |
| Invalid UTF-8 | `x=%C3%28` | Reject, do not silently substitute `U+FFFD` |
| Different Unicode normalization | `x=%C3%A9` and `x=e%CC%81` | Two different canonical byte sequences under this profile |
| Double-decoding | `x=%252F` | Canonical remains `x=%252F`; does not become `x=%2F` |
| Query altered after signing | Sign `page=2`, send `page=3` | Invalid HMAC |
| Body/header altered after signing | Alter body or signed timestamp | Invalid HMAC |
| Nonce replayed | Resend request with used nonce inside window | Replay store rejects subsequent call |
| Gateway rewrite | Edge receives target A, backend sees B | HMAC follows chosen trust boundary; no wrong representation verified |
| Valid signature, missing permission | Client signs valid query but accesses another tenant | Authorization denies, not confused with HMAC failure |
| Multiregion/SDK | Java, Go/Node SDK, cross-region gateways | Canonical bytes and expected MAC match test vectors |

Tests should include **golden vectors** with input, canonical query, canonical request, test secret, and expected Base64 HMAC; supplement with property-based/fuzz testing for duplicates, special characters, invalid UTF-8, random percent-encoding, and length limits. Cross-check the business parser to prove no pair of queries yields identical canonical bytes yet produces different security decisions.

## 10. Checklist for Designers and Operators

- [ ] Documented signing profile/version and byte-level canonical query, including path/URI, headers, and body digest per contract.
- [ ] Explicitly defined null/empty query, allowed characters, percent-encoding, `+`, Unicode, `=`, `&`, and duplicates.
- [ ] Do not sign `Map.toString()`, `getParameterMap().toString()`, or query data decoded arbitrarily multiple times.
- [ ] Verifier and handler use identical query semantics; ambiguous parameters are rejected.
- [ ] Do not drop query from MAC to solve compatibility issues; never retry with a weaker canonical profile.
- [ ] Signature verified over canonical request containing method, path, signed headers, timestamp/nonce, and body per published contract.
- [ ] Atomic replay store, timestamp window, and key rotation/revocation tested independently.
- [ ] Tested across proxies, gateways, HTTP/1.1, HTTP/2, and actual SDKs in use.
- [ ] Golden vectors and malformed-input tests stored alongside the signing contract version.
- [ ] Metrics/internal reasons distinguish `BAD_QUERY`, `INVALID_SIGNATURE`, `REPLAY`, `KEY_REVOKED`, and `AUTHORIZATION_DENIED`.
- [ ] Logs and traces contain no secrets, raw MACs, sensitive URIs, or unprotected bodies.
- [ ] Any incompatible canonicalization changes shipped via an explicit migration profile with a sunset plan.

**Core takeaway:** HMAC protects only **the exact signed bytes**. Non-canonical query signing causes both sides to compute different signatures or, more dangerously, accept the same signature for two different interpretations of a request. The canonical query contract must be exact, backed by test vectors, and aligned with backend parameter interpretation—without sacrificing replay controls, key lifecycle, and business authorization.

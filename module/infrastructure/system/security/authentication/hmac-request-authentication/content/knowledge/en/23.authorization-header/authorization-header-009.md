# Header injection

In HTTP request authentication, **header injection** occurs when data controlled by an untrusted party causes an HTTP parser, proxy, gateway, logging layer, or application **to create, accept, merge, or interpret header fields differently from the original contract**. With HMAC, the impact can be far worse than a routine parse bug: the verifier computes a signature over **one set of headers/URI/metadata**, while the backend or another component decides identity, route, permissions, or payload based on **another interpretation**.

Common forms include CRLF/control-character injection, **duplicate Authorization headers**, uppercase/lowercase header name discrepancies, legacy header folding, improper comma coalescing, HTTP/2 → HTTP/1.1 conversion, HTTP request smuggling, spoofing `X-Forwarded-*` or `X-Authenticated-*` headers, and authentication scheme confusion. Not every form directly yields a valid HMAC tag; their common thread is **breaking the trust boundary between caller-sent data and system-verified/consumed data**.

This lesson belongs to the **Authorization header** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module teaches HTTP request authentication using HMAC with a **shared secret** and a **canonical request** comprising method, URI, signed headers, or body; learners must verify signatures, stop replays with timestamp/nonce, manage key rotation, test proxies/gateways, and distinguish **authentication** from **authorization**.

> **Core principle:** HTTP parsers must block framing/control-byte ambiguity; gateway and verifier must agree on **exactly one Authorization field, one authentication scheme, one set of signed fields, and one request semantics**. If layers could disagree, **reject the request** rather than trying multiple parse/canonicalization paths until an HMAC matches.

## 1. Learning objectives

After this lesson, you can:

1. Explain header injection and the conditions under which it impacts HMAC authentication.
2. Distinguish **CRLF injection**, **duplicate-header ambiguity**, **header concatenation**, **request smuggling**, and **trusted-proxy header spoofing**.
3. Design `Authorization` syntax carrying versioned HMAC metadata with clear size bounds and format.
4. Ensure **only one** valid Authorization field reaches the verifier.
5. State why the canonical request must be rebuilt from the **request at the signing boundary** without trusting caller-claimed canonical strings.
6. Write a Java 17 strict parser and decoder for `Authorization: HMAC-V1 ...`.
7. Appropriately use `javax.crypto.Mac`, `MessageDigest.isEqual`, and header adapters.
8. Test HTTP/1.1, HTTP/2, gateway/proxy rewrites, duplicate fields, spoofed identity, and smuggling-related parser differentials.
9. Integrate HMAC authentication with timestamp/nonce, key lifecycle, authorization, and secure auditing.
10. Distinguish **mismatched signing** errors from **different parser views of the request**.

## 2. What does header injection mean for HMAC?

An HTTP request at the application layer is typically interpreted into:

~~~text
start-line / HTTP/2 pseudo-headers
header fields
message body

    -> request method
    -> target / path / query
    -> named header values
    -> body bytes
~~~

HMAC protects a canonical representation agreed upon by both sides:

~~~text
expectedTag = HMAC(secretBytes, canonicalRequestBytes)
~~~

Yet if:

~~~text
Verifier sees: Authorization = A's HMAC-V1 credential
Handler sees:  B's Authorization or identity header
~~~

or:

~~~text
Verifier hashes body/URI of request X
Router processes body/URI of request Y
~~~

then HMAC proves something **different** from what the application uses to make decisions. This cannot be fixed merely by switching from SHA-256 to SHA-384, or making HMAC tag comparison more constant-time; **parsing and trust boundaries** must be fixed.

### 2.1. Header injection does not equal HMAC forgery

An attacker lacking the shared secret usually **cannot forge a valid HMAC** for modified canonical bytes. However, an attacker can:

- Exploit verifier and handler choosing **two different values** from duplicate headers.
- Trick a gateway into generating or retaining an untrusted identity header.
- Push parsers into a state where one layer sees **one request** and another sees **two requests**.
- Reuse an old signed request when nonce/replay gates are misimplemented.
- Combine signed and unsigned fields so business semantics change while the signed subset's MAC remains intact.

That is why both **semantics of the signed request** and **final executed semantics** must be examined.

### 2.2. Distinct classes of issues

| Class | Example | Affected boundary |
| --- | --- | --- |
| CRLF injection | Value contains carriage return + line feed creating a new field | Bytes → HTTP header parser |
| Header duplication | Two `Authorization` fields present | Multiplicity / first-wins / last-wins |
| Case variation | `Authorization` and `authorization` | HTTP field name case-insensitivity |
| Comma coalescing | Proxy joins two Authorization values with a comma | Field list semantics |
| obs-fold | Continuation header line starts with whitespace | Legacy folding and normalization |
| HTTP request smuggling | Conflicting framing between proxy/backend | Message boundary |
| Forwarded-header spoofing | Caller claims `X-Authenticated-User` | Identity between gateway/backend |
| Canonicalization mismatch | Headers/URI normalized inconsistently | Signed request vs routed request |
| Scheme confusion | `Basic`, `Bearer`, `HMAC-V1` handled by multiple filters | Authentication routing |
| Response header injection | User data reflected into `Location`/`Set-Cookie` | Server response generation |

Not every item above is the same vulnerability; this lesson analyzes them in the context of an HMAC endpoint behind multiple HTTP intermediaries.

## 3. CRLF injection and HTTP parser boundaries

In HTTP/1.1, header lines are separated by **CRLF**, byte `0x0D` followed by `0x0A`. If an application concatenates untrusted strings to build raw HTTP headers without validation, line breaks can inject additional header fields or alter message boundaries.

**Illustrative malicious data** (not a valid request permitted for processing):

~~~text
X-Client-Label: partnerA\r\nX-Authenticated-User: admin
~~~

If a component mistakenly concatenates raw headers directly:

~~~text
"X-Client-Label: " + untrustedLabel + "\r\n"
~~~

it can turn `\r\n` inside the value into a new header line. **Standard HTTP parsers and modern HTTP client/server libraries must reject CR/LF control bytes in field values**, never “sanitizing by stripping characters and continuing verification” under diverging rules.

### 3.1. Sources that introduce control characters into headers

- User input placed directly into custom authentication/identity headers.
- Values copied from URL/query/body into headers by gateway scripts.
- Proxy metadata read from Internet-claimed `X-Forwarded-*`.
- Code manually serializing HTTP requests or building response headers via string concatenation.
- Untrusted data used to construct headers for downstream calls.
- HTTP/2 ↔ HTTP/1.1 translation or adapters with differing control-byte checks.

**Mitigation:** Use standard HTTP libraries, validate fields at the receiving boundary, reject CTL/CR/LF per contract, and never inject untrusted strings into raw header framing.

### 3.2. CRLF inside Java Strings is invalid data

~~~java
String attackerValue = "partner-a\r\nX-Authenticated-User: admin";

// Never write attackerValue directly into a raw HTTP header line.
~~~

In Java source, `\r` and `\n` are escape sequences representing CR and LF. The HTTP adapter must reject field values containing those characters **before canonicalizing or forwarding**.

### 3.3. Do not check only adjacent `\r\n`

A strict policy should also check:

- Standalone `CR`.
- Standalone `LF`.
- `NUL` and other C0 control bytes.
- `DEL`.
- Tabs/whitespace outside published positions.
- Non-ASCII/Unicode in HMAC metadata when the contract permits ASCII only.
- Header length exceeding limits.
- Duplicate names and merged field values.

Never simply replace `"\r\n"` with `""`: attackers can use alternate encodings, and different layers may normalize differently. For authentication headers, **rejecting** is a safer default than “repairing”.

## 4. Duplicate Authorization: same field name, multiple values

HTTP field names are **case-insensitive**. These names are equivalent:

~~~http
Authorization: HMAC-V1 ...
authorization: HMAC-V1 ...
AUTHORIZATION: HMAC-V1 ...
~~~

If a caller sends all three, the request carries **three occurrences of the same field**, not three independent identity channels. `Authorization` is not an arbitrary list field whose credentials can be joined by commas and treated as one.

Ambiguous example:

~~~http
Authorization: HMAC-V1 partner-a-k3.1800000030.6bfb21974a08417199273b09ca49a3ec.<tagA>
authorization: Bearer <tokenB>
~~~

One layer may pick the first header; another picks the last; another proxy may merge both into a single comma-joined string. If the gateway authenticates identity A while the backend picks B, **the signed request's principal and the processed request's principal no longer match**.

### 4.1. Recommended policy: exactly one Authorization field

For this lesson's V1 HMAC endpoint:

1. The HTTP edge detects **all occurrences** of `Authorization`, matching names **case-insensitively**.
2. If absent: reject for missing authentication credentials.
3. If more than one field: reject, **even if contents are identical**.
4. If the field was already proxy-merged into a string containing out-of-grammar commas: reject.
5. Only then parse the authentication scheme and credential grammar.
6. The backend enforces the same unified contract; the gateway must never mask ambiguity.

### 4.2. Why is getHeader() insufficient?

A framework API typically returns **one** value:

~~~java
String value = request.getHeader("Authorization");
~~~

Yet if an incoming request has multiple Authorization lines, `getHeader` may choose one value per container behavior while another layer chooses differently. Hence an HTTP adapter able to inspect occurrence counts before middleware merges/drops/extracts a single field is necessary.

In Servlet:

~~~java
Enumeration<String> values = request.getHeaders("Authorization");
~~~

is useful for checking values the container **still retains**, yet cannot guarantee visibility into **all raw header occurrences prior to a reverse proxy**. The edge/gateway must reject ambiguity **early**, not rely solely on the application container post-rewrite.

### 4.3. Header name case normalization

Never write logic like:

~~~java
if (name.equals("Authorization")) {
    // Matches only capital 'A'.
}
~~~

When working on raw HTTP field names, use ASCII HTTP case-insensitive comparison; HTTP/2 mandates lowercase field names, and HTTP/2 → HTTP/1.1 translation must not alter which header gets selected. Even with `getHeaders("Authorization")` in a Java adapter, verify whether the gateway/container detects duplicate names before merging.

## 5. HTTP header coalescing and commas

Some HTTP field definitions allow **list** syntax, permitting occurrences to be combined with commas under their rules. **Never apply that rule to Authorization credentials**.

If a proxy converts:

~~~http
Authorization: HMAC-V1 <credentialA>
Authorization: Bearer <credentialB>
~~~

into:

~~~http
Authorization: HMAC-V1 <credentialA>, Bearer <credentialB>
~~~

the system can suffer:

- Gateway reads credential A, backend parses B.
- Parser splits on comma even though HMAC V1 grammar forbids commas.
- A Basic/Bearer filter runs before the HMAC filter.
- Audit logs record a different identity than the security context.
- Part of Authorization is ignored rather than rejected.

**Right design:** HMAC-V1 grammar **contains no commas**, and requests with multiple Authorization fields must be rejected at the unmerged boundary. Never “split on comma and take the first” or “try each credential”.

## 6. Authentication scheme confusion

`Authorization` is the HTTP authentication channel; the scheme declares how credentials are interpreted. APIs supporting `Basic`, `Bearer`, and HMAC simultaneously can have complex middleware routing.

Example endpoint allowing only HMAC:

~~~http
Authorization: HMAC-V1 <credential>
~~~

Do not:

- Accept `Basic` or `Bearer` on an HMAC endpoint and silently transfer principals.
- Try Basic/Bearer/HMAC sequentially on one value “until one succeeds”.
- Let clients select `algorithm=none` or “HMAC scheme version 0” not permitted by policy.
- Use `X-Api-Key` or cookies as a fallback without explicit endpoint policy.
- Ignore the gateway's Authentication outcome and derive principal from a client-sent header.

### 6.1. Scheme tokens and field names follow different rules

Under HTTP authentication, **authentication scheme names are compared case-insensitively**. The V1 contract may accept `HMAC-V1`, `hmac-v1`, or `Hmac-V1` yet **map them to the same version**, never inferring version from arbitrary strings.

Conversely, key ID, nonce, signature encoding, and canonical request components may require case-sensitive/canonical representation. Simply because the scheme name is case-insensitive **does not mean** all metadata may be lowercased.

### 6.2. Minimizing surface

If an endpoint always requires HMAC, the filter enforces a single scheme. For multi-scheme endpoints, establish explicit routing order, scopes, issuer/credential separation, and principal-construction policies; prevent a request from “upgrading identity” via caller-claimed headers.

## 7. Illustrative Authorization HMAC-V1 contract

To demonstrate strict parsing, this lesson picks a simple protocol, **not a general Internet HMAC Authentication standard**.

~~~http
Authorization: HMAC-V1 partner-a-k3.1800000030.6bfb21974a08417199273b09ca49a3ec.<43-char-base64url-signature>
~~~

The credential portion after the space consists of **four segments** separated by dots:

~~~text
<keyId>.<unixSeconds>.<nonceHex>.<tagBase64Url>
~~~

| Component | V1 Grammar |
| --- | --- |
| Scheme | `HMAC-V1`, scheme name matched case-insensitively |
| Separator after scheme | **Exactly one** ASCII space |
| Key ID | `[A-Za-z0-9_-]{1,64}`, contains no dots |
| Timestamp | `0` or `[1-9][0-9]{0,18}`; parsed into `long` |
| Nonce | `[0-9a-f]{32}` (16 random bytes lowercase hex) |
| Signature | `[A-Za-z0-9_-]{43}`, **unpadded** Base64URL |
| Decoded tag | Full **32-byte** HMAC-SHA256 |
| Total header length | Bounded by grammar max, e.g. at most **256 chars** |
| Header count | **Exactly one** Authorization field |
| Control/Unicode | ASCII only per grammar; reject CTL, tabs, CR/LF, Unicode |
| Authentication fallback | No Basic/Bearer fallback for this endpoint |
| Audience | Confirmed by service/credential policy, never arbitrarily caller-chosen |

This is an **illustrative contract**. If an API must interoperate with an already-defined partner HMAC scheme, follow that scheme's exact grammar and build its matching parser rather than changing the wire format.

### 7.1. Advantages of a fixed grammar

- Easy to reject commas, strange whitespace, extra dots, or duplicate auth-params.
- Easy to parse with `Pattern.matcher(...).matches()`, avoiding ad-hoc split/trim.
- Metadata length is bounded prior to decoding and key lookup.
- Impossible for clients to declare extra signed-header names inside Authorization that the verifier silently skips.
- Signature undergoes strict Base64URL decoding and **byte-tag** comparison rather than prefix string matching.
- Protocol version is explicit; changing algorithm/key format requires a new version with its own policy.

### 7.2. Do not treat metadata in Authorization as trusted before MAC

`keyId`, `timestamp`, and `nonce` inside Authorization are solely **caller claims**. The server must bind those values inside the signed canonical request, look up the trusted key registry via `keyId`, and only then accept the principal.

Never use Authorization-supplied timestamp/nonce to claim the replay store **before the HMAC succeeds**.

## 8. The canonical request must protect HMAC metadata

Example:

~~~http
POST /v1/orders/42?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: HMAC-V1 partner-a-k3.1800000030.6bfb21974a08417199273b09ca49a3ec.<signature>

{"status":"confirmed"}
~~~

Illustrative canonical text:

~~~text
HMAC-REQUEST-V1
POST
/v1/orders/42
dryRun=false
audience:orders-api
content-type:application/json
key-id:partner-a-k3
timestamp:1800000030
nonce:6bfb21974a08417199273b09ca49a3ec
body-sha256:<actual-sha256-hex-of-raw-body>
~~~

Lines are joined by LF and UTF-8 encoded, with no trailing LF per contract. `<actual-sha256-hex-of-raw-body>` must be replaced with the real digest computed by the **server from raw body bytes**; the example value is not a precomputed test vector.

**An Authorization header containing the output tag must not be placed verbatim into HMAC input**, otherwise creating a circular dependency. Yet **keyId, timestamp, nonce, and version** impacting authentication must be bound in the canonical representation. The server can include a **protocol marker** `HMAC-REQUEST-V1` in signed bytes and choose the algorithm from **server-side key policy**.

### 8.1. What happens if key ID or nonce is swapped?

If an attacker takes a signed request for k3 and alters key ID to k4:

- The trusted key registry selects credential k4 (or none).
- Canonical bytes contain a different `key-id:k4`.
- Expected HMAC is computed with another secret or the request is rejected.
- There is no “try every secret until one matches” mechanism.

If an attacker alters the nonce while keeping the tag, canonical bytes differ and the MAC fails to match. The replay store is written only after HMAC passes, so fake nonces do not pollute state.

### 8.2. Signed headers differ from unsigned headers

If business handlers rely on `X-Tenant-Id`, `X-Acting-User`, `X-Transfer-Account`, or route authority for access decisions, an explicit policy is needed:

- Signed if that value is security-relevant request data.
- And/or never trust client-claimed headers as a source of authority.
- Read principal/tenant/scope from the key registry and server-side policy.
- Ensure verifier and handler see the exact same header values and request target.

A valid HMAC over method/path/body **does not prove** an unsigned `X-Role: admin` header is trustworthy.

## 9. Header injection across proxies/gateways

A request can traverse multiple layers:

~~~mermaid
flowchart LR
    C[Internet client] --> E[Edge HTTP parser]
    E --> G[API gateway / WAF]
    G --> V[HMAC verifier]
    V --> R[Router and authorization]
    R --> B[Business handler]
~~~

Possible transformations:

- HTTP/2 pseudo-headers `:method`, `:scheme`, `:authority`, `:path` translated to HTTP/1.1 request semantics.
- Header names lowercased; gateway merges/drops/alters signed header values.
- Duplicate Authorization fields resolved via first-wins or last-wins.
- Path prefixes stripped/rewritten; encoded slashes and dot segments decoded differently.
- Duplicate query keys or percent-encoding handled differently.
- JSON bodies parsed/re-serialized, altering raw-bytes SHA-256.
- Identity headers added by the gateway or spoofed by clients.
- Request framing inconsistent between proxy and backend.

### 9.1. Where to place the verifier

**Verify at edge/gateway:** HMAC is verified on the external representation before rewrites. The gateway forwards only the authenticated principal across a protected internal trust boundary, and the backend blocks bypass routes. All Internet-sent identity headers must be stripped before the gateway attaches trusted info.

**Verify at backend:** The gateway must preserve signed semantics or use trusted, versioned mappings known to both signer and verifier. Never trust Internet-claimed `X-Original-URI` as a source for recovering the signed path.

### 9.2. Header injection in proxy-provided identity

Suppose a gateway attaches:

~~~http
X-Authenticated-Client: partner-a-service
~~~

If Internet clients can also send a field of the same name and the gateway fails to strip it, the backend may see two values or pick the client's value. **Never treat this header as identity** unless the gateway strips upstream values, generates its own post-authentication value, and secures the path/gateway identity to the backend.

Use mTLS or an equivalent protected internal authentication context mechanism, and **block direct backend access** from the Internet.

### 9.3. HTTP request smuggling and framing

Another risk class is proxies and backends disagreeing on **message boundaries**, e.g., due to conflicting `Content-Length` and `Transfer-Encoding` handling or inconsistent HTTP/2 downgrades. This can make one layer verify request X while a downstream layer executes request Y.

This lesson does not teach smuggling exploitation; the defensive requirement is **strict parsers**, rejecting framing ambiguity, uniform proxy/backend configuration, end-to-end testing with malformed requests in authorized environments, and never reusing pooled downstream connections with ambiguous framing states.

## 10. Java 17: strict parser for Authorization HMAC-V1

The example below intentionally **accepts only one specific grammar**. Never use `split(",")` to find credentials, never call `trim()` to repair requests, and never parse arbitrary `key=value` parameters while ignoring unknown keys.

### 10.1. Parser and credential model

~~~java
import java.util.Base64;
import java.util.Enumeration;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class AuthorizationHmacV1 {
    /**
     * Scheme name matched case-insensitively per HTTP authentication.
     * Metadata and Base64URL signature remain canonical/case-sensitive.
     *
     * Wire format:
     * HMAC-V1 <keyId>.<unixSeconds>.<32-lower-hex-nonce>.<43-char-tag>
     */
    private static final Pattern HEADER = Pattern.compile(
            "(?i:HMAC-V1) "
            + "([A-Za-z0-9_-]{1,64})"
            + "\\.(0|[1-9][0-9]{0,18})"
            + "\\.([0-9a-f]{32})"
            + "\\.([A-Za-z0-9_-]{43})");

    private static final int MAX_HEADER_CHARS = 256;
    private static final int TAG_BYTES = 32;

    public record Credential(
            String keyId, long timestampSeconds,
            String nonceHex, byte[] presentedTag) {}

    private AuthorizationHmacV1() {}

    /**
     * HTTP adapter must supply all Authorization field values
     * unmerged and undropped by upstream components.
     */
    public static String requireSingle(
            Enumeration<String> authorizationValues) {

        if (authorizationValues == null
                || !authorizationValues.hasMoreElements()) {
            throw new IllegalArgumentException(
                    "Missing Authorization header");
        }

        String only = authorizationValues.nextElement();

        if (authorizationValues.hasMoreElements()) {
            // Reject even when both values are identical.
            throw new IllegalArgumentException(
                    "Duplicate Authorization header");
        }

        return only;
    }

    public static Credential parse(String rawHeaderValue) {
        if (rawHeaderValue == null
                || rawHeaderValue.isEmpty()
                || rawHeaderValue.length() > MAX_HEADER_CHARS) {
            throw new IllegalArgumentException(
                    "Invalid Authorization");
        }

        // Reject CR, LF, NUL, TAB, DEL, Unicode, and other CTLs.
        for (int i = 0; i < rawHeaderValue.length(); i++) {
            char ch = rawHeaderValue.charAt(i);
            if (ch < 0x20 || ch > 0x7E) {
                throw new IllegalArgumentException(
                        "Invalid Authorization");
            }
        }

        Matcher match = HEADER.matcher(rawHeaderValue);
        if (!match.matches()) {
            // Reject commas, extra spaces, extra auth-params, unknown tokens.
            throw new IllegalArgumentException(
                    "Invalid Authorization");
        }

        final long timestamp;
        try {
            timestamp = Long.parseLong(match.group(2));
        } catch (NumberFormatException malformed) {
            throw new IllegalArgumentException(
                    "Invalid Authorization", malformed);
        }

        String signatureText = match.group(4);
        final byte[] tag;
        try {
            tag = Base64.getUrlDecoder().decode(signatureText);
        } catch (IllegalArgumentException badBase64) {
            throw new IllegalArgumentException(
                    "Invalid Authorization", badBase64);
        }

        // Reject noncanonical signatures even with permissive decoders.
        String canonicalEncoded =
                Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(tag);

        if (tag.length != TAG_BYTES
                || !canonicalEncoded.equals(signatureText)) {
            throw new IllegalArgumentException(
                    "Invalid Authorization");
        }

        return new Credential(
                match.group(1), timestamp, match.group(3), tag);
    }
}
~~~

The code uses a full-match pattern, so it rejects “valid string + arbitrary suffix”. `String.equals` in the **Base64URL re-encode** step compares only **a caller-known representation**, never serving as the secret comparison between expected HMAC and presented tag; HMAC comparison uses `MessageDigest.isEqual`.

### 10.2. An illustrative Servlet adapter

~~~java
import jakarta.servlet.http.HttpServletRequest;

// Older Servlet API projects may use javax.servlet.*.
public final class HmacAuthorizationServletAdapter {
    private HmacAuthorizationServletAdapter() {}

    public static AuthorizationHmacV1.Credential read(
            HttpServletRequest request) {

        String headerValue = AuthorizationHmacV1.requireSingle(
                request.getHeaders("Authorization"));

        return AuthorizationHmacV1.parse(headerValue);
    }
}
~~~

**Important:** `getHeaders("Authorization")` reflects only what the Servlet container **received and retained**. If a reverse proxy already merged two Authorization fields beforehand, the adapter cannot rewind to the raw HTTP packet to learn the original occurrences. Therefore:

- The edge HTTP parser/gateway must check header multiplicity before merging.
- If a component does not preserve data needed to detect duplicates, block ambiguity at the preceding component.
- Avoid middleware exhibiting “take first authorization token” or “last header wins” outside contract.
- Test suites must run **end-to-end across gateway and backend**, not just Java parser unit tests.

### 10.3. Parser output is not yet authentication

After `parse`, the server has only:

~~~text
keyId claimed by caller
timestamp claimed by caller
nonce claimed by caller
presented 32-byte tag
~~~

All remain **untrusted claims** until bound by an expected HMAC computed from a trusted credential record and server-built canonical request.

Never write the nonce into Redis solely because the parser accepted a grammatically valid string.

## 11. Java 17: canonical request without trusting self-claimed Authorization

Illustrative HMAC-REQUEST-V1 contract for a `POST` JSON API:

| Component | Rule |
| --- | --- |
| Method | Exact-case `POST` |
| Path | ASCII unreserved segments, no encoded slashes/dots or trailing slash in V1 |
| Query | Unique-key map; `&`/`=`; ASCII unreserved; sorted by key |
| Body | SHA-256 of actual received raw body bytes |
| Content-Type | Exact `application/json` per illustrative policy |
| Credential metadata | Key ID, timestamp, nonce taken from parsed Authorization |
| Audience | `orders-api` determined from server route/key policy |
| Encoding | UTF-8; LF between lines; no trailing LF |
| Tag | Full 32-byte HMAC-SHA256, unpadded Base64URL signature text |

These are **V1 learning constraints**, not an RFC for arbitrary URIs or MIME types. Production contracts can permit percent-encoding, Unicode, duplicate query keys, or other charsets, yet must define unique semantics and keep signer/verifier/router aligned.

### 11.1. Java 17 canonicalizer

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Map;
import java.util.TreeMap;
import java.util.StringJoiner;
import java.util.regex.Pattern;

public final class HmacCanonicalV1 {
    public record Request(
            String method, String rawPath, String rawQuery,
            String contentType, byte[] rawBody) {}

    private static final Pattern PATH =
            Pattern.compile("/|/[A-Za-z0-9._~-]+(?:/[A-Za-z0-9._~-]+)*");
    private static final Pattern QUERY_NAME =
            Pattern.compile("[A-Za-z0-9._~-]+");
    private static final Pattern QUERY_VALUE =
            Pattern.compile("[A-Za-z0-9._~-]*");

    private HmacCanonicalV1() {}

    private static String canonicalPath(String path) {
        if (path == null || path.length() > 2048
                || !PATH.matcher(path).matches()) {
            throw new IllegalArgumentException("Invalid path");
        }

        // Reject dot segments; never normalize and silently sign another path.
        if (!path.equals("/")) {
            for (String seg : path.substring(1).split("/", -1)) {
                if (seg.equals(".") || seg.equals("..")) {
                    throw new IllegalArgumentException("Dot segment");
                }
            }
        }
        return path;
    }

    private static String canonicalQuery(String query) {
        if (query == null) return ""; // Query absent.
        if (query.isEmpty() || query.length() > 4096) {
            // Present-but-empty query is rejected by V1.
            throw new IllegalArgumentException("Invalid query");
        }

        String[] pairs = query.split("&", -1);
        if (pairs.length > 50) {
            throw new IllegalArgumentException("Too many pairs");
        }

        Map<String, String> sorted = new TreeMap<>();
        for (String pair : pairs) {
            int separator = pair.indexOf('=');
            if (separator <= 0
                    || separator != pair.lastIndexOf('=')) {
                throw new IllegalArgumentException("Invalid pair");
            }

            String name = pair.substring(0, separator);
            String value = pair.substring(separator + 1);

            if (!QUERY_NAME.matcher(name).matches()
                    || !QUERY_VALUE.matcher(value).matches()
                    || sorted.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                        "Invalid or duplicate query parameter");
            }
        }

        StringJoiner joined = new StringJoiner("&");
        for (var e : sorted.entrySet()) {
            joined.add(e.getKey() + "=" + e.getValue());
        }
        return joined.toString();
    }

    public static byte[] canonicalBytes(
            Request request,
            AuthorizationHmacV1.Credential credential)
            throws java.security.NoSuchAlgorithmException {

        if (request == null || credential == null
                || !"POST".equals(request.method())
                || !"application/json".equals(request.contentType())
                || request.rawBody() == null
                || request.rawBody().length > 1024 * 1024) {
            throw new IllegalArgumentException("Invalid signed request");
        }

        String canonicalPath = canonicalPath(request.rawPath());
        String canonicalQuery = canonicalQuery(request.rawQuery());
        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(request.rawBody()));

        String canonicalText = String.join("\n",
                "HMAC-REQUEST-V1",
                request.method(),
                canonicalPath,
                canonicalQuery,
                "audience:orders-api",
                "content-type:" + request.contentType(),
                "key-id:" + credential.keyId(),
                "timestamp:" + credential.timestampSeconds(),
                "nonce:" + credential.nonceHex(),
                "body-sha256:" + digest);

        return canonicalText.getBytes(StandardCharsets.UTF_8);
    }
}
~~~

### 11.2. Conditions for the canonicalizer to be accurate at the HTTP boundary

- `rawPath` is the request-target path before middleware/routers decode or rewrite it against the contract.
- `rawQuery` must preserve delimiters and duplicate parameters to catch ambiguity, rather than a map that silently applied first-wins/last-wins.
- `rawBody` is exact bytes per the body-signing contract, not a JSON object re-serialized with differing whitespace.
- `contentType` comes from **exactly one validated Content-Type field**; never pick arbitrarily among duplicates.
- `credential` is parsed from a single Authorization field, not treated as identity until MAC succeeds.
- The actual route the handler executes must correspond to the signed canonical path/query.
- If ingress supports Unicode/percent-encoding/path matrix parameters, an **explicit new contract** is needed rather than auto-normalizing to “make it valid”.

### 11.3. Why not sign raw Authorization?

Putting `Authorization: HMAC-V1 ...<signature>` into the message creating that signature creates a self-dependency on the output tag. Instead, the protocol signs **meaningful metadata** (key ID, timestamp, nonce, version marker) and signed HTTP components; the tag is checked separately.

If a contract signs client-specified signed-header names, properly validate **allowlist/multiplicity/canonicalization**; never let callers drop security-relevant headers from the signed set.

## 12. Java 17: expected HMAC, timing-safe comparison, and identity

A verifier must load the secret from a trusted key registry:

~~~text
Authorization claims keyId=partner-a-k3
  -> lookup exact registry record
  -> validate status, audience, allowed algorithm, validity window
  -> resolve trusted secret bytes
  -> HMAC(secret, canonicalRequestBytes)
  -> compare tag bytes
~~~

Never read caller-sent `X-Secret`, `X-Signature-Algorithm`, or `X-Canonical-Request` to decide secret/algorithm/canonical bytes.

### 12.1. HMAC primitive and tag comparison

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacTagVerifierV1 {
    private HmacTagVerifierV1() {}

    public static boolean matches(
            byte[] trustedSecret,
            byte[] canonicalRequestBytes,
            byte[] presentedTag) throws GeneralSecurityException {

        if (trustedSecret == null || trustedSecret.length == 0
                || canonicalRequestBytes == null
                || presentedTag == null || presentedTag.length != 32) {
            return false;
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(trustedSecret, "HmacSHA256"));

        byte[] expectedTag = mac.doFinal(canonicalRequestBytes);
        return MessageDigest.isEqual(expectedTag, presentedTag);
    }
}
~~~

In Java, `Mac` is stateful; the example instantiates one per computation. Use `MessageDigest.isEqual` to avoid writing a hand-rolled comparator that exits early on the first differing byte. Still, this protects only **the byte comparison**, without making key lookup, HTTP parsing, or response timing constant-time overall.

### 12.2. Authentication result separate from parser result

A secure pipeline can be depicted as:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Strict HTTP framing, limits, duplicate checks]
    B --> C[Exactly one Authorization field]
    C --> D[Strict HMAC-V1 credential parse]
    D --> E[Lookup key record + status + audience]
    E --> F[Recreate canonical HTTP bytes]
    F --> G[Calculate expected HMAC and compare full tag]
    G --> H{MAC valid?}
    H -- No --> X[Reject authentication]
    H -- Yes --> I{Timestamp fresh?}
    I -- No --> X
    I -- Yes --> J[Atomic nonce claim]
    J --> K{Nonce new?}
    K -- No or unknown --> X
    K -- Yes --> L[Set trusted principal from key record]
    L --> M{Authorized action/resource?}
    M -- No --> Y[Reject authorization]
    M -- Yes --> N[Business handler with idempotency]
~~~

### 12.3. Principal must not come from client-supplied X headers

An anti-pattern:

~~~java
// WRONG: caller can send this header before authentication.
String principal = request.getHeader("X-Authenticated-User");
securityContext.setPrincipal(principal);
~~~

Instead, once the MAC passes, take `principalId` from the credential record matching the exact key ID and use it as the authenticated identity. A gateway-generated `X-Authenticated-User` is trustworthy only if the gateway authenticated the request, stripped client copies, and protected the internal channel.

### 12.4. Generic errors do not replace strict validation

Externally, a generic authentication error code can cover multiple causes without exposing key existence/revocation or expected tags. Internally, record **redacted reason codes** to distinguish duplicate Authorization, malformed credential, MAC mismatch, replay, authorization denial, and store outages.

Never log raw `Authorization` containing unexpired signatures/nonces/metadata that could be used to replay requests.

## 13. Header injection and anti-replay

Example of a caller altering the nonce in Authorization:

~~~text
Original: HMAC-V1 k3.T.N1.sig1
Tampered: HMAC-V1 k3.T.N2.sig1
~~~

If nonce is a signed component, `sig1` is invalid for `N2`. The server must reject at HMAC before recording `N2` in the replay store.

### 13.1. Timestamp and nonce must be signed together

Replay defense requires:

- Unix seconds timestamp in canonical format, window-checked.
- Nonce generated randomly and unique per credential namespace.
- Nonce included in canonical bytes, not an unsigned header.
- Replay store shared across instances, atomic insert-if-absent.
- Nonce TTL long enough to cover freshness window, future skew, and clock margin.
- When replay store is indeterminate/outage, fail-closed policy for sensitive APIs.

### 13.2. TTL and future skew

Let `A` be max past age, `F` max future skew, and `M` safety margin. A conservative policy:

\[
\text{nonceTtl} \ge A + F + M
\]

For example `A=300` seconds, `F=30` seconds, `M=30` seconds → 360-second TTL. If keeping a nonce only 300 seconds from first arrival while the timestamp was signed 30 seconds in the future, the replay entry could expire before the request goes stale.

Never let clients pick TTL via a header like `X-Nonce-TTL` to shorten retention below server policy.

### 13.3. One nonce is not one business operation

A client can send two signed requests with different nonces yet the same paymentId. Both have valid MACs and fresh nonces. The replay gate does not replace **business idempotency**, so a signed operation ID/idempotency key and transactional store are needed to avoid duplicate effects.

### 13.4. Do not record the nonce before MAC

If a parser reads a grammatically valid credential and records the nonce prior to HMAC, an attacker can copy a key ID/nonce seen on a real request and send a bad-MAC request to occupy the replay entry. That is **nonce poisoning**. Admission must sit **after** MAC and proper freshness.

## 14. Key rotation and header ambiguity

When a client rotates keys:

~~~text
partner-a-k2 -> RETIRING, secret v2
partner-a-k3 -> ACTIVE, secret v3
~~~

The server fetches **one** exact record by key ID from the parsed Authorization. Never try old/new secrets until a tag matches, never infer algorithm from caller-sent signature format, and never allow one Authorization header to carry multiple k2/k3 credentials.

A request:

~~~http
Authorization: HMAC-V1 partner-a-k2....
Authorization: HMAC-V1 partner-a-k3....
~~~

must **be rejected as duplicate**, even when one key is ACTIVE and the other RETIRING. The client must send **one request with one unambiguous credential**.

### 14.1. Revocation must apply across all nodes

Gateways or backends with inconsistent key-status caches could accept revoked credentials. While not solely header injection, parser ambiguity and key-cache inconsistency can interact to obscure identity. Versioned invalidation/rotation policies, auditing, and audience checks are needed.

### 14.2. Algorithm confusion

Never let callers add:

~~~http
X-HMAC-Algorithm: none
X-Signature-Encoding: ignore-padding
~~~

causing the verifier to swap `HmacSHA256` or drop strict formatting. The algorithm is decided by server contract/key record. To deploy HMAC-SHA384/512, create a separate version/policy and test vectors.

## 15. Why does the Authorization header not equate to Authorization policy?

The header name `Authorization` easily leads to assuming verifying it means **granting permissions**. In reality:

**Authentication:** HMAC proves the request was signed with the credential record's secret and unaltered across signed fields. Combined with timestamp/nonce and key state, it establishes request authenticity.

**Authorization:** Based on the authenticated principal from the registry, action, resource, tenant, scope, and server-side policy to decide whether that request is permitted.

Example:

~~~http
DELETE /v1/tenants/tenant-B/orders/42 HTTP/1.1
Authorization: HMAC-V1 tenant-a-k3.1800000030.6bfb21974a08417199273b09ca49a3ec.<valid-A-tag>
~~~

A tenant A client holding its secret can sign a request targeting tenant B. **The MAC may be completely valid**, yet the system must deny because principal A lacks permissions on B.

### 15.1. Injection into role/tenant headers

Data like:

~~~http
X-Tenant-Id: tenant-B
X-Role: admin
X-Authenticated-User: system
~~~

must never be treated as security authority simply because they are named “role/tenant/authenticated”. If passed across a gateway, distinguish **client-supplied data** from **trusted gateway assertions**. The gateway must strip client-supplied identity headers, re-attach post-authentication assertions, and the backend must protect that channel.

### 15.2. Even a signed header does not become a permission

Even when `X-Role: admin` is HMAC-signed, the signature proves only **the caller requested that value**, not that policy granted the role. Permissions always come from a server-side registry/policy or a delegated token with independent verification and issuer/claims validation.

## 16. Logging, monitoring, and error responses

### 16.1. Do not write raw Authorization to logs

An Authorization header holds key ID, timestamp, nonce, and HMAC tag. Although an HMAC tag is not a secret cryptographically, an entire **still-valid signed request** can be replayed if it falls into attacker hands when anti-replay has not claimed it or a system misimplements nonces. Avoid writing full headers and sensitive bodies into access logs/traces/exporters.

Recommended:

- Redact `Authorization` and credential-bearing headers before logging.
- Log event codes, request correlation ID, service, outcome, and policy-protected/classified key ID.
- Never log raw request lines/payloads containing control characters unescaped.
- Never return expected HMACs, secret refs, prefix-match counts, or key registry details in responses.
- Separate internal reason codes from generic external authentication messages.

### 16.2. Table of common errors

| Error | Handling |
| --- | --- |
| Missing Authorization | Authentication reject |
| Two Authorization fields | Reject ambiguous request |
| Scheme other than HMAC-V1 | Reject per endpoint policy |
| CR/LF/CTL in header | HTTP parser/adapter reject |
| Oversized header | Reject size limit |
| Invalid Base64URL format | Reject |
| Non-existent/revoked key | Reject without disclosing credential details |
| HMAC mismatch | Reject |
| Expired timestamp | Reject freshness |
| Nonce already claimed | Reject replay |
| Replay store unavailable | Fail closed per policy |
| Principal lacks permission | Authorization reject |
| Self-claimed gateway identity header | Strip/reject, grant no principal |

Some framing errors may be handled directly at the edge before reaching the Java controller. **Never assume all errors pass through the same exception handler**; run e2e tests and monitor across layers.

## 17. Header injection test matrix

Testing should separate **parser behavior**, **signature validation**, and **end-to-end proxy semantics**. A parser unit test run on a single Java String will not detect an HTTP gateway merging two raw header occurrences into one value.

### 17.1. Authorization multiplicity and grammar

| Test | Input | Expected outcome |
| --- | --- | --- |
| One valid header | `Authorization: HMAC-V1 ...` | Parses to credential, not yet authenticated |
| Missing header | Missing Authorization | Reject |
| Two identical Authorizations | Two raw header occurrences with same value | Reject duplicate |
| Two different Authorizations | HMAC and Bearer both present | Reject duplicate |
| Differing name casing | `Authorization` + `authorization` | Reject duplicate |
| Single header with comma | `HMAC-V1 ... , Bearer ...` | Reject grammar |
| Multiple spaces | Two spaces after scheme | Reject V1 |
| Tab after scheme | HTAB instead of space | Reject V1 |
| Leading whitespace | ` Authorization: ...` at raw boundary | Reject invalid HTTP |
| Trailing space | Credential with trailing whitespace | Reject V1 |
| Newline injection | Credential contains CR+LF | Reject at HTTP edge/parser |
| Bare CR | Credential contains standalone CR | Reject |
| Bare LF | Credential contains standalone LF | Reject |
| NUL / DEL | `0x00` or `0x7F` in header | Reject |
| Unicode metadata | Non-ASCII key ID/nonce in V1 | Reject |
| Extra auth-param | Suffix `,role=admin` | Reject |
| Wrong scheme | `Basic`/`Bearer` | Reject per HMAC endpoint policy |
| Scheme casing | `hmac-v1` | Same scheme per contract |
| Unknown version | `HMAC-V2` | Reject unless endpoint supports it |
| Length over cap | Header > 256 chars | Reject before decode |
| Empty key ID | `HMAC-V1 .ts.nonce.tag` | Reject |
| Key ID containing dot | Creates extra segment | Reject |
| Timestamp leading zero | `000123` | Reject |
| Timestamp `+` sign | `+123` | Reject |
| Millisecond timestamp | 13-digit value when real time uses seconds | Reject per freshness window |
| Timestamp overflows long | Numeric string exceeding `long` | Reject |
| Bad nonce format | Uppercase or 31 chars | Reject |
| Standard base64 signature | Contains `+` or `/` | Reject URL-safe grammar |
| Signature padding | Trailing `=` | Reject V1 no-padding |
| Wrong signature length | 42 or 44 chars | Reject |
| Noncanonical signature | Decoder may accept yet re-encode differs | Reject |
| Valid syntax, bad HMAC | 43 chars yet wrong tag | Authentication reject |

### 17.2. Canonicalization and signed fields

| Test | Change | Expectation |
| --- | --- | --- |
| Same canonical bytes + secret | Same request, same credential | Expected tag matches |
| Modify method | `POST` → `DELETE` | Bad tag or contract reject |
| Modify path | `/orders/42` → `/orders/43` | Bad HMAC |
| Trailing slash | Adding `/` beyond root | V1 rejects |
| Encoded slash | `%2F` in path | V1 rejects, never arbitrarily decodes |
| Dot segment | `/a/../b` | V1 rejects |
| Query reorder | `b=2&a=1` ↔ `a=1&b=2` | Same V1 canonical query |
| Query duplicate | `tenant=A&tenant=B` | Rejects |
| Encoded separator | `%26`, `%3D` in V1 | Rejects if outside contract |
| Query absent vs empty | No query vs explicit `?` | Per V1, explicit empty rejects |
| Content-Type altered | `application/json` → `text/plain` | Rejects |
| Duplicate Content-Type | Two inconsistent values | Rejects at edge/adapter |
| Body byte altered | JSON whitespace/order/value changed | Different digest/HMAC |
| Signed key ID altered | k3 → k4 keeping tag | Rejects key/MAC |
| Signed nonce altered | N1 → N2 keeping tag | Bad MAC |
| Signed timestamp altered | T1 → T2 keeping tag | Bad MAC |
| Unsigned header altered | `User-Agent` value changed | MAC may stay valid; never use it for permissions |
| Spoof role | Caller adds `X-Role: admin` | Never replaces trusted principal/authorization |
| Spoof gateway user | Caller adds `X-Authenticated-User` | Strip/reject, grants no identity |

### 17.3. HTTP/2, gateway, and parser differentials

| Test | Scenario | Goal |
| --- | --- | --- |
| HTTP/2 lowercase field name | `authorization` | Equivalent to Authorization |
| HTTP/2 duplicate field instances | Multiple occurrences after translation | Never silently pick one |
| HTTP/2 → HTTP/1.1 downgrade | Header/framing normalization | Does not inject extra headers or alter signed semantics |
| Gateway merges Authorization | Two fields become comma-separated string | Verifier rejects, never split-and-try |
| Gateway drops first/last field | Two Authorizations before gateway | Edge rejects before evidence is lost |
| Gateway rewrites path | `/public/v1/orders` → `/v1/orders` | Consistent signing boundary |
| Gateway normalizes query | Duplicates/reordering/percent-decode | Signer/verifier/router share unified contract |
| Gateway alters body bytes | Re-serializes JSON | HMAC mismatches or verifies pre-rewrite |
| Request framing ambiguity | Content-Length/Transfer-Encoding conflict | HTTP edge rejects |
| Connection reuse after malformed framing | Ambiguous parser state | Never reuse bad request boundary |
| Forged forwarded headers | Caller sends `X-Forwarded-Host` | Distrust unless proxy strips/rewrites |
| Forged identity headers | Caller sends `X-Authenticated-Client` | Backend distrusts |
| Direct backend access | Bypassing gateway | Blocked at network/service auth boundary |
| Gateway strips credentials | Gateway removes Authorization post-verify | Protected internal authenticated context |
| Double verifier | Gateway + backend both claim nonce | Assign single owner, no erroneous double-claim |

### 17.4. Replay, rotation, and authorization

| Test | Condition | Expectation |
| --- | --- | --- |
| Bad MAC with unseen nonce | Forged request | Reject before replay claim |
| Valid MAC + fresh nonce | ACTIVE credential, fresh timestamp | Claim atomically, proceed to policy |
| Valid MAC + duplicate nonce | Exact request replay | Reject replay |
| Future skew boundary | Timestamp at `now+F` | Fresh if contract inclusive |
| Timestamp too old | Less than `now-A` | Reject |
| Replay store timeout | Unknown whether claim succeeded | Fail closed per policy |
| Non-existent key ID | Caller claims kX | Reject without leaking secrets |
| Revoked key | Valid HMAC under old key | Reject |
| Key rotation overlap | k2/k3 both active | Each request selects exact record |
| Header contains two key IDs | Two credentials in one request | Reject ambiguous |
| Wrong audience | Orders credential calling payments | Reject |
| Valid MAC, unauthorized tenant | Principal A accesses tenant B | Authorization rejects |
| Fresh nonce, same payment ID | Business retry | Idempotency prevents double effect |

## 18. Real-world scenario: gateway and backend pick two different credentials

Suppose an API accepts `Authorization` and a gateway runs an HMAC verifier before forwarding to the backend. An anomalous request contains:

~~~http
POST /v1/orders/42 HTTP/1.1
Authorization: HMAC-V1 partner-a-k3.1800000030.6bfb21974a08417199273b09ca49a3ec.<valid-A-tag>
authorization: Bearer <another-credential>
~~~

In a flawed implementation:

1. Gateway HTTP library takes the **first value** → verifies A's HMAC.
2. Gateway forwards raw fields to the backend or merges per its own behavior.
3. Backend security filter takes the **last value** → treats request as carrying Bearer identity B.
4. Router/handler may execute as principal B even though the gateway checked a request signed by A.

This is **identity confusion**, not an attacker forging A's HMAC without the secret. The vulnerability arises because two layers **pick different credentials**.

### 18.1. Mitigation

- Reject **every request with two Authorization fields** right at ingress, regardless of which value is valid.
- Never merge Authorization into a comma-separated list.
- Support only HMAC-V1 on the corresponding endpoint; never silently fall back to Bearer/Basic.
- Enforce identical policy across gateway, backend, and HTTP versions.
- Gateway forwards principal via a **protected internal context**, stripping raw client identity claims.
- Backend blocks gateway bypass and never infers identity from untrusted proxy headers.
- Run e2e tests sending malformed requests directly to the **real edge**, not solely mocked `HttpServletRequest`s.

### 18.2. Why Java parser unit tests remain necessary yet insufficient

`AuthorizationHmacV1.parse` can reject all `CR/LF` and commas in a String; yet once a gateway drops one Authorization occurrence, the Java parser receives a clean single String and **has no evidence the original request was ambiguous**.

Hence **two testing layers** are needed: unit tests for the strict parser and integration tests for the raw HTTP ingress/gateway/proxy/backend boundary. If a layer cannot observe the initial duplicate state, block it at the preceding layer.

## 19. Second scenario: spoofing X-Authenticated-User

A gateway is designed to verify HMAC and then forward:

~~~http
X-Authenticated-User: partner-a-service
X-Authenticated-Tenant: tenant-A
~~~

If the gateway **fails to strip** client-sent headers of the same name before adding info, the backend can receive:

~~~http
X-Authenticated-User: administrator
X-Authenticated-User: partner-a-service
~~~

A first-wins backend will see `administrator`, even though the gateway thinks it safely attached identity. That is header spoofing across a **trust boundary**.

The right fix:

1. Strip all client-supplied identity/authorization-context headers at the edge, matching field names case-insensitively.
2. Once HMAC, freshness, nonce admission, and key policy pass, the gateway resolves principal/tenant from the trusted registry.
3. Pass internal context over a service-to-service authenticated channel (e.g., mTLS) or an integrity-protected assertion mechanism.
4. The backend trusts context only from the verified gateway, blocking direct untrusted access.
5. Authorization still checks principal/action/resource at the backend.
6. Test both duplicate identity headers and `X-Forwarded-*` spoofing.

It is **not** sufficient merely to “sign `X-Authenticated-User`” as client-claimed data: a secret-holding caller could request an ungranted role. Roles must come from a policy server or an authorized source with issuer validation.

## 20. Common implementation mistakes

### 20.1. “`String.trim()` then parse is good enough”

Trimming can **mask** whitespace injection or cause gateway/verifier to accept two wire representations while the router interprets differently. Contracts should pin canonical format and reject out-of-grammar values rather than trying to fix them.

### 20.2. “`getHeader()` returns one string so there are no duplicates”

`getHeader` typically exposes only one value. Gateway/container may have already dropped/merged occurrences. Inspect raw multiplicity at the edge and use `getHeaders` where available.

### 20.3. “Only capitalized Authorization is valid”

HTTP field names are case-insensitive; `authorization` and `Authorization` are one field name. Case-sensitive logic lets attackers slip undetected duplicates past checks.

### 20.4. “Authorization can be comma-joined like any other header”

Never blindly apply list coalescing to credentials. The HMAC V1 protocol rejects commas and duplicate fields.

### 20.5. “Proxy already stripped CRLF so backend doesn't need to check”

Layers can change, routes can vary, or bypass paths can exist. Edge must be strict; backend still validates grammar and distrusts out-of-contract forwarded data. Never rely on a single bypassable filter.

### 20.6. “Try each scheme until one succeeds”

Creates scheme/identity confusion and audit difficulty. Endpoint policy must specify allowed schemes with no uncontrolled fallback.

### 20.7. “Sign the entire Authorization including signature”

The tag is the calculation output; putting the raw tag into input creates a circular dependency. Sign the protocol marker and meaningful metadata, then compare the tag separately.

### 20.8. “A body hash from a client header is enough”

If the server does not hash **actual received body bytes**, an attacker can claim an old digest while sending a new body. Recompute the digest and guarantee the handler processes the exact verified data.

### 20.9. “Proxy X-Original-URI is trustworthy because it's named Original”

If a client sends that header and the proxy fails to strip/rewrite it, it is merely untrusted input. Proxy metadata is trusted only across a protected trust boundary.

### 20.10. “Valid HMAC means X-Role: admin is effective”

HMAC proves the caller sent the value, not that policy permits the role. Authorization is a separate server-side decision.

### 20.11. “Nonce is saved as soon as Authorization is parsed”

Bad-MAC requests can still claim/poison nonces. Record replay entries only after valid HMAC and freshness.

### 20.12. “Log Authorization for easier debugging”

A logged Authorization holds metadata and an HMAC tag that may form part of an unexpired signed request; it poses leakage/replay risks. Redact and log reason codes instead.

## 21. Hands-on exercises

### Exercise 1 — Strict grammar

From the `Authorization: HMAC-V1 kid.ts.nonce.sig` contract, write JUnit tests for `AuthorizationHmacV1.parse` covering valid tokens, two spaces after scheme, tabs, CRLF, commas, dot-containing key IDs, leading-zero timestamps, uppercase nonces, and wrong-length signatures.

### Exercise 2 — Duplicate Authorization

Design an integration test sending two differently cased Authorization occurrences to ingress. Verify the request is rejected **before** the proxy merges or drops them. Compare with a `getHeaders` unit test and note the limitation once a proxy has normalized them.

### Exercise 3 — Gateway identity spoofing

Simulate a caller sending `X-Authenticated-User` while the gateway verifies HMAC and attaches the real principal. Write tests ensuring the backend uses **only** the trusted identity context, never picking the first/last client field.

### Exercise 4 — Canonical request

Use `HmacCanonicalV1` to generate canonical bytes for method/path/query/Content-Type/body. Flip one raw body byte and prove the SHA-256 body digest/HMAC tag changes. Verify duplicate query names and encoded paths are rejected per V1.

### Exercise 5 — Key rotation

Provision k2 and k3 with separate secrets. Send Authorization with a tag computed using k2 yet key ID k3; must reject. Send two Authorization values (k2/k3) in one request; must reject duplicate rather than trying both.

### Exercise 6 — Replay poisoning

Craft a bad-MAC request with well-formatted key ID and nonce, then verify the replay store **has no new entry**. Send a valid-MAC request with that nonce; it is claimed once via atomic insert.

### Exercise 7 — HTTP versions

Send test cases over HTTP/1.1 and HTTP/2, including lowercase `authorization` and duplicate occurrences. Observe what gateway/nginx/server adapter receives. Never conclude from mock requests alone; test the actual deployed path.

### Exercise 8 — Authorization vs authentication

Client A signs a valid request to tenant B's resource. HMAC and nonce gates must succeed cleanly; authorization must deny the action on tenant B. Never use caller-claimed roles/tenants to grant permissions.

### Exercise 9 — Operational review

Audit WAF/gateway/logging configs for Authorization. Check duplicate-field handling, header size limits, identity header stripping, request framing checks, backend bypass protection, and how logs are redacted. Document as a deployment checklist.

## 22. Header injection defense checklist

- [ ] Ingress HTTP parser rejects CR/LF, NUL/CTL, and framing ambiguity in header fields.
- [ ] Bound total header size and `Authorization` specifically before parse/decode.
- [ ] Match HTTP field names case-insensitively, including HTTP/2 lowercase names.
- [ ] **Exactly one** Authorization occurrence; reject duplicates even with identical values.
- [ ] Gateway does not merge Authorization as an arbitrary comma-separated list.
- [ ] Scheme selected per endpoint policy; no Basic/Bearer fallback on HMAC endpoints.
- [ ] HMAC scheme/version metadata parsed strictly with full-match; no split/trim recovery of malformed input.
- [ ] Validate key ID/timestamp/nonce/tag format, length, ASCII, and canonical Base64URL.
- [ ] HMAC algorithm/encoding picked from server-side contract/key record, never from untrusted headers.
- [ ] Verifier rebuilds canonical bytes from actual received request at the signing boundary.
- [ ] Key ID, timestamp, nonce, and version marker bound into signature; no circular signing of output tag.
- [ ] Signed headers have an allowlist and clear duplicate/whitespace/casing handling.
- [ ] Raw body digest computed by server and handler operates on exact verified semantics.
- [ ] Gateway/backend/router never disagree on signed path/query/authority/body.
- [ ] HTTP/2→HTTP/1.1 conversion and Content-Length/Transfer-Encoding ambiguity tested.
- [ ] Client-supplied `X-Forwarded-*`/`X-Authenticated-*` stripped or used only per trusted-proxy policy.
- [ ] Internal authenticated context protected (mTLS/assertion or equivalent); backend cannot be bypassed.
- [ ] Full-length HMAC tag compared via `MessageDigest.isEqual`, never prefix comparison.
- [ ] Nonce claimed only after valid HMAC and freshness; shared atomic store has proper TTL.
- [ ] Key rotation/revocation never arbitrarily tries multiple secrets; enforces exact credential policy.
- [ ] Authenticated principal comes from trusted registry; independent authorization by action/resource/tenant.
- [ ] Logs/tracing redact Authorization and sensitive headers; external errors leak no key registry state.
- [ ] Unit tests, raw HTTP ingress tests, gateway integration tests, and replay/rotation/authz tests exist.
- [ ] All parser ambiguity is **rejected**, never patched across multi-step normalizations to rescue a signature.

## 23. Self-check questions

1. **What is header injection?** Untrusted data causing HTTP headers or semantics to be constructed/interpreted differently from the contract.
2. **What can CRLF injection cause?** When serializers/parsers fail, CRLF inside a value can inject new header lines or shift message boundaries.
3. **Are HTTP field names case-sensitive?** No; `Authorization` and `authorization` are the same name.
4. **May two Authorization fields with identical values be accepted?** V1 rejects because multiplicity is ambiguous.
5. **Why not join Authorization values with commas?** Credentials are not an arbitrary list field; doing so invites parser/scheme confusion.
6. **Should scheme `HMAC-V1` be matched case-sensitively?** HTTP authentication scheme tokens are matched case-insensitively; metadata still follows protocol grammar.
7. **Why is `getHeader()` insufficient for catching duplicates?** It may return only one value; edge/proxy may have merged/dropped occurrences.
8. **If a Java parser rejects CRLF, do we still need gateway tests?** Yes; injection/normalization before reaching Java may have destroyed evidence.
9. **Is a key ID declared by Authorization immediately trustworthy?** No; it only looks up a trusted credential, and MAC must match before establishing a principal.
10. **Why not put raw Authorization including signature into the canonical request?** The tag is the output; including the raw tag creates a circular dependency.
11. **Must nonce and timestamp be signed?** Yes; otherwise an attacker could alter metadata while keeping the old tag.
12. **When is the nonce recorded?** After valid HMAC and freshness, via an atomic replay claim.
13. **Is gateway `X-Authenticated-User` trustworthy if the client can also send it?** No, unless the edge strips client fields and the internal context is protected.
14. **Does a valid HMAC mean the caller may modify another tenant?** No; authorization must check principal and resource.
15. **Can proxy-caused HMAC mismatches be fixed by trying multiple canonicalizations?** No; define a consistent signing boundary and unified contract.
16. **Why test both HTTP/1.1 and HTTP/2?** Translation/normalization and parser behavior can differ.
17. **If the body is re-serialized after HMAC, is it safe?** Only if the transformation is trusted and semantics are contract-guaranteed; ideally the handler consumes the exact verified data.
18. **Why is logging raw Authorization unsafe?** It can expose credential metadata and parts of a signed request valuable for replay within the window.

## 24. References and further reading

- **RFC 9110 — HTTP Semantics.** The `Authorization` field, HTTP authentication schemes, field names, field value parsing, and list-field semantics.
- **RFC 9112 — HTTP/1.1.** Message framing, CRLF, and header/folding handling requirements.
- **RFC 9113 — HTTP/2.** Lowercase field names, pseudo-headers, and semantic translation.
- **RFC 3986 — Uniform Resource Identifier: Generic Syntax.** Raw path/query and percent-encoding affecting canonical requests.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** Shared-secret MAC foundation.
- **RFC 4231 — HMAC-SHA-224/256/384/512 Test Vectors.** Known-answer tests for the HMAC primitive.
- **Java SE 17 API — `javax.crypto.Mac`, `MessageDigest.isEqual`, `Base64`, `Pattern`.** Crypto foundations and strict signature decoding.
- **Jakarta Servlet API — `HttpServletRequest.getHeaders`.** Example of inspecting container-exposed field values; does not replace raw ingress validation.
- **OWASP guidance — HTTP header injection, HTTP request smuggling, and trusted proxy boundaries.** Multi-layer application testing framework.

**Conclusion:** **Header injection in HMAC authentication is a bug breaking the HTTP request interpretation boundary**, not merely a string containing CRLF. A verifier might compute a valid HMAC while gateway/router/backend pick a different credential, signed headers, target, or principal due to duplicate fields, header coalescing, scheme confusion, or spoofed proxy identities. Defense demands **strict HTTP parsers, exactly one Authorization field, fixed protocol grammar, unified canonical request, trusted proxy boundaries, HMAC tag verification, timestamp/nonce replay gates, key rotation, and independent authorization**. Reject ambiguous requests at the earliest point, test end-to-end across the exact deployed proxy/gateway path, and never treat a passing parser unit test as proof that the entire system is secure.

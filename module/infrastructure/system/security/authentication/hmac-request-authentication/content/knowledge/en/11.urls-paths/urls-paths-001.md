# URL Parsing in HMAC Request Authentication

## 1. Why Is URL Parsing a Security Issue for HMAC?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client and server share a secret to sign and verify HTTP requests using HMAC. Both parties must transform the request into the same sequence of **canonical bytes**, typically including the HTTP method, URI, selected headers, and/or raw body digest. When resources are identified via URL/path/query, **how the URL is parsed** becomes part of the security contract, not just a matter of calling a utility API.

Consider two requests:

```http
GET /v1/files/a%2Fb?view=raw HTTP/1.1
Host: api.example.test
```

```http
GET /v1/files/a/b?view=raw HTTP/1.1
Host: api.example.test
```

The request target strings **differ at the byte level** (`%2F` versus `/`), yet some intermediaries or routers may interpret them as the same path after decoding. If the client signs the original request target, while the gateway or backend normalizes it before verification, the signature can fail. More dangerously, if the **verifier and authorizer/router interpret the path differently**, a request may be verified for one resource but executed on another.

**Key takeaway:** HMAC protects the bytes that are signed. It **does not automatically resolve** ambiguity among multiple URL representations that carry the same (or different) meaning for parsers across the client → gateway → backend chain. The design must specify **which URLs are accepted, where they are parsed, whether normalization occurs, and exactly which result is used for both verification and authorization**.

This lesson, **"URL parsing"**, belongs to the **"URLs and paths"** chapter and focuses on these points in HMAC request authentication. Timestamps, nonces, key rotation, and authorization are discussed where they directly relate to URL processing boundaries.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish among a **full URL**, **HTTP request target**, **path**, **query**, **authority**, **fragment**, and **decoded value**.
2. Explain commonly confused pairs: `%2F`/`/`, `%2e`/`.`, `+`/`%20`, duplicate query keys, empty query, and absent query.
3. Define an HMAC contract that signs the **raw origin-form request target** or an explicitly versioned canonical target form.
4. Write a Java 17+ parser for a supported set of URLs, avoiding misusing `URLDecoder` out of context.
5. Test across reverse proxies, API gateways, HTTP/1.1, and HTTP/2; prevent signature verifiers, routers, and authorizers from interpreting resources differently.

## 2. Map of URL Components and the Request Target

Example of a full URL:

```text
https://api.example.test:8443/v1/tenants/t-42/orders/o-7?expand=items&tag=a%2Bb#summary
|-----scheme-----|--------authority--------|-----------path-----------|-------query--------|fragment
```

The components:

| Component | Example | Role in the system |
| --- | --- | --- |
| Scheme | `https` | Connection protocol; behind a TLS terminator, the backend may see a different scheme from the client if relying on untrusted metadata. |
| Authority | `api.example.test:8443` | Target host/port; used to distinguish services/audiences if required by the contract. |
| Path | `/v1/tenants/t-42/orders/o-7` | Usually determines the route, tenant ID, and resource ID. |
| Query | `expand=items&tag=a%2Bb` | Filtering, action, or response-selection parameters; may affect permissions. |
| Fragment | `summary` | Handled on the user-agent side; **not** included in a standard HTTP request target and cannot be signed as part of the URL sent to the server. |

In HTTP/1.1, a client calling an origin server directly typically sends an **origin-form request target**:

```http
GET /v1/tenants/t-42/orders/o-7?expand=items&tag=a%2Bb HTTP/1.1
Host: api.example.test:8443
```

Here, the request target is **`/v1/tenants/t-42/orders/o-7?expand=items&tag=a%2Bb`**, **excluding** the scheme, host, or fragment. If the client signs the full URL while the server signs the origin-form path/query, both sides will compute different HMACs.

### 2.1 HTTP Request Target Forms to Distinguish

| Form | Example | Notes for HMAC |
| --- | --- | --- |
| **Origin-form** | `/v1/orders?limit=10` | Common when calling origin APIs. Can be chosen as the sole contract for standard endpoints. |
| **Absolute-form** | `http://api.example.test/v1/orders?limit=10` | May appear when a client sends to an HTTP/1.1 forward proxy; requires dedicated rules if supported, rather than guessing by slicing strings for a path. |
| **Authority-form** | `api.example.test:443` | Used with `CONNECT` in HTTP/1.1; not a typical API route. |
| **Asterisk-form** | `*` | Used with `OPTIONS *`; must have a separate contract if supported by the API. |
| **HTTP/2 `:path`** | `/v1/orders?limit=10` | Pseudo-header carrying path and query, though a gateway may transform it before it reaches the framework. |

In this lesson, the sample contract accepts only **origin-form starting with `/`** for regular API endpoints. Other forms are rejected by the verifier under the sample contract, or must be handled under a **separately specified version**. This is an **API design decision**, not a claim that other request target forms are inherently invalid in HTTP.

**HTTP/2/HTTP/3** have the pseudo-headers `:scheme`, `:authority`, and `:path`. You cannot blindly grab a backend variable named `requestURL` and assume it is the raw target signed by the client; a gateway may have converted or normalized it earlier.

### 2.2 Authority, Host, and Audience

If two services share the same secret or the same signing rules, a request signed for service A can be replayed to service B if the contract **does not bind the intended destination**. There are two appropriate design approaches:

- **Server-side audience binding:** key metadata defines that the key is strictly for `orders-api/prod`; the canonical request contains a fixed line `audience:orders-api/prod`, and the verifier checks that the key matches the actual audience.
- **Signing a canonicalized authority:** if host/port truly must be signed, specify rules for host casing, default ports, IPv6 literals, IDN/punycode, `Host` in HTTP/1.1, and `:authority` in HTTP/2. Do not trust client-supplied `X-Forwarded-Host`.

This lesson uses **server-side audience** to avoid depending on gateway `Host` rewriting. Whichever approach is chosen, signing only the target while ignoring audience binding when sharing keys creates the risk of **cross-service replay**. Secrets should be isolated across services and environments where appropriate.

## 3. How Does a Raw Path Differ from a Decoded Path?

### 3.1 Percent-Encoding Is a Byte Representation, Not Decorative Text

In a URL, the `%` character introduces the percent-encoding of a single byte using two hexadecimal digits. For example:

```text
raw path:        /v1/files/a%2Fb
decoded path:    /v1/files/a/b       // if the processor decodes %2F to a slash
```

The `/` character is a **segment delimiter** in a path, whereas `%2F` is the percent-encoded representation of the slash byte. One router might allow an encoded slash inside a single segment, another decodes and splits it into multiple segments, and some gateways reject encoded slashes for security reasons.

| Two raw values | Can their meanings differ? | Why it matters for HMAC |
| --- | --- | --- |
| `/files/a%2Fb` and `/files/a/b` | Yes: one resource ID containing a slash versus two segments. | Signatures over raw bytes must differ; router and authorizer must not interpret differently from the verification point. |
| `/files/%2e%2e/admin` and `/admin` | May coincide after percent-decoding and `..` resolution. | Never assume a raw path is safe as-is; evaluate dot-segment normalization. |
| `/files/%252F` and `/files/%2F` | May coincide after **double decoding**. | Decode only once under a clear rule; never let downstream layers decode again. |
| `/files/a//b` and `/files/a/b` | Depends on whether the router collapses duplicate slashes. | Decide explicitly whether to reject or preserve. |
| `/FILES` and `/files` | Depends on whether the system/router is case-sensitive. | Raw bytes differ; avoid mismatch between routing and authorization. |
| `/%41` and `/A` | Same decoded character once unescaped. | If the contract signs the raw target, the two signatures differ; if normalizing, specify the exact version. |
| `/%2f` and `/%2F` | Usually decode to the same slash byte. | **Hex case differs in raw bytes**; do not silently uppercase/lowercase escapes outside the contract. |

Under a contract signing the **raw target**, `%2f` and `%2F` are two distinct textual byte sequences, even though both represent byte `0x2F` when decoded. Their HMACs will differ. If you want to canonicalize percent-encoding to treat them as equivalent, that is a **protocol-changing decision** requiring full versioning and test vectors.

### 3.2 Dot Segments and Path Traversal

Special segments `.` and `..` carry relative-path semantics. Percent-encoded variants `%2e`, `%2e%2e`, the backslash character `\` (when proxies or frameworks treat it as a slash), and double-encoded sequences can produce different outcomes across layers.

A **simple defensive** option for APIs that do not need ambiguous representations is to **reject**:

- Paths containing an exact `.` or `..` segment.
- Encoded dots (`%2e` in any case) in the path.
- Encoded slashes `%2f`, encoded backslashes `%5c`, or literal backslashes.
- Encoded percent `%25` in the path unless the system proves every layer decodes strictly once.
- Two consecutive slashes in the path if the router might collapse them.

This policy is quite strict and is **not mandatory for every API**. For example, an object-storage application might need encoded slashes in object keys; in that case, you must design consistent parsing/routing/authorization, define a canonical version, and test thoroughly. Never just slap on `URI.normalize()` and assume every case is safe: normalization can alter the resource the client signed.

### 3.3 Unicode and IRIs

Users may see URLs containing Vietnamese characters, but on the wire, URIs typically use **percent-encoding of UTF-8 bytes** for non-ASCII characters. Different Unicode normalization forms (NFC/NFD), casing, and encoders can produce different bytes even if they look identical in the UI.

The sample contract in this lesson requires the raw origin-form target to be **printable ASCII** with valid escapes; those exact ASCII bytes are signed. If an API allows signing raw Unicode URIs or some IRI form, it must clearly specify **UTF-8/percent-encoding/Unicode normalization** and prove that proxies and the backend produce identical bytes. Avoid letting Java `URI`, JavaScript `URL`, and reverse proxies make conflicting decisions on their own.

## 4. Query Strings: Plus Signs, Duplicate Parameters, and Delimiters

### 4.1 A Query String Is Not Always Form Data

In URI syntax, `+` is a character that can appear in a query. When processing **`application/x-www-form-urlencoded`** data, many decoders interpret `+` as a space. These two contexts are **not the same**.

```text
raw query A: name=a+b
raw query B: name=a%20b
raw query C: name=a%2Bb
```

If the client signs the **raw query**:

- A, B, and C have **three different byte sequences**, so their MACs differ.
- A form-style parser may interpret both A and B as `name = "a b"`, and C as `name = "a+b"`.
- If the verifier uses the raw query while the backend uses a form decoder, a consistent permission policy is needed, especially when the query contains tenant/resource/action parameters.

**Do not use `java.net.URLDecoder` to "extract a raw query" or normalize arbitrary URL paths.** `URLDecoder` is designed for form encoding and interprets `+` according to form rules. It may be used **at the form-value processing layer** if the API adopts that standard, but never as an implicit canonicalizer for the HMAC target.

### 4.2 Duplicate Query Keys: First-Wins or Last-Wins?

```http
GET /v1/orders?tenant=t-42&tenant=t-99 HTTP/1.1
```

One library might keep the first value `t-42`, another keeps the last value `t-99` or returns a list. An HMAC over the entire raw query only proves the client signed **that entire string**; it does not make two parsers agree on which tenant will be used.

For **security-sensitive** query parameters (`tenant`, `resourceId`, `scope`, `redirectUri`, `action`), you should:

1. Reject duplicate keys when the endpoint defines no semantics for repetition.
2. Or use a shared parser returning a **multimap** with an explicit policy for repeated parameters (never silently picking first vs. last differently).
3. Keep this rule **identical** across ingress/verifier/router/authorization and the service layer.
4. If choosing to normalize/sort queries before signing, explicitly specify how duplicates, percent-encoding, empty keys, and delimiters are ordered, and include this in the canonical format version.

### 4.3 Ordering, the `=` Sign, and Empty Queries

| Raw target | Observable difference |
| --- | --- |
| `/orders?x=1&y=2` | Key `x` before `y`. |
| `/orders?y=2&x=1` | Same key/value pairs, but **different raw query ordering**. |
| `/orders?x` | Key `x` without an `=` sign. |
| `/orders?x=` | Key `x` with an empty value after `=`. |
| `/orders` | **No** `?` character. |
| `/orders?` | Has `?` but an empty query. |

Under a raw-target signing contract, all of those strings are **different**. The backend must not parse the query into a map and re-join it, because a map can lose ordering, drop duplicates, and erase the distinction between `x`/`x=` or empty/absent queries.

In sensitive APIs, you can **reject** empty queries, values missing `=`, duplicate keys, or `;` if they are outside the contract. What matters is **failing early and consistently**, rather than letting each layer guess differently.

## 5. Choosing a URL Canonicalization Strategy for the HMAC Contract

There are two main approaches; no single rule automatically fits every system.

### Approach A — Sign the Raw Origin-Form Request Target

```text
canonicalTarget = originalRawPathAndQuery
```

**Advantages:** preserves original bytes, requires no guessing of query ordering or percent-escape casing, and makes byte-for-byte test vectors straightforward. **Requirements:** the server must receive the exact raw target at the verification point, and must **reject or uniformly handle** ambiguous URL forms at the router/authorizer.

For REST APIs with relatively simple URLs, this is a solid choice if the gateway can preserve the raw request target or verify directly at ingress.

### Approach B — Sign a Versioned Normalized Target

For instance, a protocol may specify normalizing percent escapes of unreserved characters, sorting queries deterministically by UTF-8 bytes, enforcing a charset, and binding the host. **Avoid ad-hoc normalization** because:

- Duplicate keys, order-sensitive queries, and `+` signs can change meaning.
- `%2F`, dot segments, and double decoding can alter path segments.
- A minor change in normalization rules can break older clients.
- If the router/authorizer parses differently, an HMAC match still fails to protect resource access.

Choose Approach B only when the specification is precise enough that **two independent implementations** produce the exact agreed bytes, backed by test vectors for all edge cases. The version must be fixed in the canonical string or pinned via key metadata; do not allow clients to downgrade versions arbitrarily.

### Decision Table

| Aspect | Choose raw target | Choose normalized target |
| --- | --- | --- |
| Reproducing HMAC bytes | Preserves exact raw path/query. | Must execute the identical byte-for-byte normalization algorithm. |
| Gateway rewrite | Must verify before rewrite or preserve raw target over a trusted channel. | Safe only when gateway and backend normalize identically per contract. |
| Duplicate query | Signs raw string; still must unify semantics or reject. | Needs deterministic ordering/duplicate rules, or rejection. |
| Encoded slash/dot | Can be rejected early in the URL policy. | Must be handled strictly to avoid resource mismatch. |
| Rule changes | Contract changes only if supported URLs or signing fields change. | Any canonicalization change requires a new version/test vectors. |

## 6. Sample Contract: URL Parsing in an HMAC Canonical Request

Suppose the `orders-api` has an endpoint:

```http
GET /v1/tenants/t-42/orders/o-7?mode=full&tag=a%2Bb HTTP/1.1
Host: api.example.test
Accept: application/json
X-HMAC-Key-Id: partner-17:v3
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 9fc41749ac56ccfd4589b032779f6aee
X-HMAC-Signature: <base64-tag>
```

This is an illustrative request; the timestamp and placeholder tag **are not ready-to-use valid signatures**.

The `HMAC-REQUEST/URL-V1` contract in this lesson specifies:

| Component | Rule |
| --- | --- |
| HTTP method | `GET` (in the example); actual method from the HTTP request line or corresponding pseudo-header. |
| Target | **Origin-form** only, raw path + raw query, no fragment/authority; do not decode for signing. |
| Audience | `orders-api/prod`, sourced from server-side key metadata and endpoint configuration. |
| Signed headers | `Accept` as `application/json`, plus key ID, timestamp, nonce; each header single-valued. |
| Body digest | SHA-256 of **raw body bytes**; for GET with no body, SHA-256 of an empty byte array. |
| Canonical bytes | UTF-8, **10 lines** separated by `LF`, no trailing LF. |
| MAC | HMAC-SHA256, full 32-byte tag; standard Base64 with padding, 44 characters. |
| Replay | Epoch-seconds timestamp and nonce are signed; server checks time window and reserves nonce atomically. |
| URL policy | ASCII origin-form; for this example, reject encoded slash/dot/backslash, dot segments, and duplicate query keys. |

Exact canonical string for the sample request with an empty raw body:

```text
HMAC-REQUEST/URL-V1
HMAC-SHA256
GET
/v1/tenants/t-42/orders/o-7?mode=full&tag=a%2Bb
audience:orders-api/prod
accept:application/json
x-hmac-key-id:partner-17:v3
x-hmac-timestamp:1795838400
x-hmac-nonce:9fc41749ac56ccfd4589b032779f6aee
body-sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

The digest `e3b0c442...b855` is the **SHA-256 of an empty byte array**, not an HMAC signature. Computing the signature requires a secret key, so no specific tag value is given in the example. For POST/PATCH requests with a body, hash the **raw body bytes at the signing point**, not re-serialized parsed JSON.

Note: **having a key and a valid HMAC does not automatically grant a client permission to read tenant `t-42`**. After authentication and replay protection, authorization must still check the principal `partner-17` against the tenant/resource and actual operation.

## 7. Java 17+: Parsing an Origin-Form Target Without Losing Signed Bytes

Java's `java.net.URI` distinguishes between **raw** and **decoded** components:

| `URI` API | Result |
| --- | --- |
| `getRawPath()` | Path in percent-encoded form, not decoded. |
| `getPath()` | Path with percent-encoding decoded. |
| `getRawQuery()` | Query in raw percent-encoded form, or `null` if absent. |
| `getQuery()` | Query with percent-encoding decoded. |
| `normalize()` | Can alter the path when resolving dot segments; **do not call implicitly on inputs requiring raw signing**. |

**Important:** `URI.create(...)` only parses **the string supplied by the application**. It **does not recover the original wire bytes** if a reverse proxy or HTTP framework already rewrote the URL before the call. You must obtain the raw request target from a trusted ingress layer, or verify HMAC right where those bytes are still intact.

### 7.1 Sample Parser with a Conservative Policy

This Java example **intentionally supports only a restricted subset of origin-form URLs**: printable ASCII, path starting with a slash, no fragment, no encoded slash/dot/backslash/percent in the path, no dot segments or duplicate slashes, and query keys restricted to well-controlled non-duplicate ASCII names. APIs requiring richer URLs must **modify the policy intentionally**, rather than blindly removing checks.

```java
import java.net.URI;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

record RawTarget(String original, String rawPath, String rawQuery) {
    private static final Pattern QUERY_NAME =
            Pattern.compile("[A-Za-z0-9._-]+");

    static RawTarget parseOriginForm(String wireTarget) {
        if (wireTarget == null
                || wireTarget.length() > 4096
                || !wireTarget.startsWith("/")) {
            throw new IllegalArgumentException("Unsupported request target");
        }

        // For interoperable raw-target signing: allow printable ASCII.
        for (int i = 0; i < wireTarget.length(); i++) {
            char c = wireTarget.charAt(i);
            if (c < 0x21 || c > 0x7e || c == '#' || c == '\\') {
                throw new IllegalArgumentException("Invalid target character");
            }
        }

        final URI uri;
        try {
            uri = URI.create(wireTarget); // validates % escapes
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Malformed target", ex);
        }

        if (uri.isAbsolute() || uri.isOpaque()
                || uri.getRawAuthority() != null
                || uri.getRawFragment() != null
                || uri.getRawPath() == null
                || !uri.getRawPath().startsWith("/")) {
            throw new IllegalArgumentException("Not an origin-form target");
        }

        String rawPath = uri.getRawPath();
        String rawQuery = uri.getRawQuery();

        // Do not silently drop '?' or alter the raw target.
        String reconstructed = rawPath
                + (rawQuery == null ? "" : "?" + rawQuery);
        if (!wireTarget.equals(reconstructed)) {
            throw new IllegalArgumentException("Ambiguous target");
        }

        String lowerPath = rawPath.toLowerCase(Locale.ROOT);
        if (rawPath.contains("//")
                || lowerPath.contains("%2f")
                || lowerPath.contains("%5c")
                || lowerPath.contains("%2e")
                || lowerPath.contains("%25")) {
            throw new IllegalArgumentException("Unsupported path encoding");
        }
        for (String segment : rawPath.split("/", -1)) {
            if (".".equals(segment) || "..".equals(segment)) {
                throw new IllegalArgumentException("Dot segment not allowed");
            }
        }

        if (rawQuery != null && !rawQuery.isEmpty()) {
            Set<String> names = new HashSet<>();
            for (String pair : rawQuery.split("&", -1)) {
                // Do not form-decode the query; values remain raw.
                String name = pair.split("=", 2)[0];
                if (!QUERY_NAME.matcher(name).matches()
                        || !names.add(name)) {
                    throw new IllegalArgumentException(
                            "Ambiguous or duplicate query name");
                }
            }
        }
        return new RawTarget(wireTarget, rawPath, rawQuery);
    }
}
```

This policy **catches duplicate query names**, including repeated parameters that might be valid in other systems. In a real API, certain query keys may repeat if the **verifier, router, and authorizer** agree on their semantics. In this example, keys named `tenant` and `Tenant` are still treated as distinct (ASCII case-sensitive); if the business layer is case-insensitive, it **must reject or normalize under one shared policy** instead of using the sample parser directly.

The code also permits raw query values like `a%2Bb`, but **does not decode values**. At the service layer, a controlled parser is needed (decoding strictly once with the defined charset and `+` rules) and **the same value model** must be used for authorization and business logic. Cases like `?x` and `?x=` remain raw-distinct in this parser; endpoints must define whether both are allowed and how they are handled.

### 7.2 Building the Canonical Request from a Validated Target

The snippet below illustrates joining the lines; the HTTP adapter must verify that signed headers are **strictly single-valued**, the body is read verbatim, and the key/algorithm come from server-side metadata.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Objects;

final class UrlCanonicalV1 {
    private UrlCanonicalV1() {}

    static byte[] build(
            String method,
            RawTarget target,
            String audience,
            String accept,
            String keyId,
            String epochSeconds,
            String nonce,
            byte[] rawBody) {

        Objects.requireNonNull(target);
        Objects.requireNonNull(rawBody);
        if (!"GET".equals(method)
                || !"orders-api/prod".equals(audience)
                || !"application/json".equals(accept)
                || keyId == null
                || !keyId.matches("[A-Za-z0-9._:-]{1,100}")
                || epochSeconds == null
                || !epochSeconds.matches("(0|[1-9][0-9]{0,11})")
                || nonce == null
                || !nonce.matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException("Invalid signed fields");
        }
        if (rawBody.length != 0) {
            // Sample GET contract forbids a body.
            throw new IllegalArgumentException("Unexpected GET body");
        }

        final String bodyHex;
        try {
            bodyHex = HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256")
                            .digest(rawBody));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }

        String canonical = String.join("\n",
                "HMAC-REQUEST/URL-V1",
                "HMAC-SHA256",
                method,
                target.original(), // raw path + query, no decode/sort
                "audience:" + audience,
                "accept:" + accept,
                "x-hmac-key-id:" + keyId,
                "x-hmac-timestamp:" + epochSeconds,
                "x-hmac-nonce:" + nonce,
                "body-sha256:" + bodyHex);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }
}
```

Server-side HMAC-SHA256 verification uses `Mac.getInstance("HmacSHA256")` with the secret retrieved from the key store, comparing the full 32-byte tag via `MessageDigest.isEqual` after decoding the standard Base64 signature. **Do not take the algorithm from a client-chosen header**, and never try a sequence of URI normalizations and accept the first one that matches.

### 7.3 Testing Raw Targets and Canonical Bytes with `Clock.fixed`

Example of testing the parser independently of any HTTP framework:

```java
RawTarget target = RawTarget.parseOriginForm(
        "/v1/tenants/t-42/orders/o-7?mode=full&tag=a%2Bb");

if (!target.rawPath().equals("/v1/tenants/t-42/orders/o-7")) {
    throw new AssertionError("Raw path mismatch");
}
if (!target.rawQuery().equals("mode=full&tag=a%2Bb")) {
    throw new AssertionError("Raw query mismatch");
}

RawTarget noQuery = RawTarget.parseOriginForm("/v1/orders");
RawTarget emptyQuery = RawTarget.parseOriginForm("/v1/orders?");
if (noQuery.rawQuery() != null || !"".equals(emptyQuery.rawQuery())) {
    throw new AssertionError("Missing/empty query were conflated");
}

byte[] canonical = UrlCanonicalV1.build(
        "GET", target, "orders-api/prod", "application/json",
        "partner-17:v3", "1795838400",
        "9fc41749ac56ccfd4589b032779f6aee", new byte[0]);

String text = new String(canonical, java.nio.charset.StandardCharsets.UTF_8);
if (!text.startsWith("HMAC-REQUEST/URL-V1\nHMAC-SHA256\nGET\n")
        || !text.contains(
                "/v1/tenants/t-42/orders/o-7?mode=full&tag=a%2Bb\n")
        || !text.endsWith(
                "body-sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")) {
    throw new AssertionError("Canonical vector mismatch");
}
```

This test checks part of a golden vector, but **does not replace a complete byte-for-byte golden test**. A complete test should compare the entire `canonical` output and expected tag against an independent implementation with a shared test key. The timestamp in a fixture is just signed data; when running end-to-end authentication tests, also inject an appropriate test clock such as `Clock.fixed` to avoid rejections due to expiration.

## 8. Trust Boundaries: Gateway, HTTP Framework, Router, and Authorizer

```mermaid
flowchart LR
    C[Client signs raw request target] --> G[Ingress / gateway<br/>May rewrite]
    G --> V[HMAC verifier<br/>Needs raw target matching contract]
    V --> R[Router / request parser<br/>Determines action and resource]
    R --> A[Authorization<br/>Checks principal + resource]
    A --> D[DB / business logic]
```

All of these components must agree that the request targets the **same resource**. Even a single component decoding differently can introduce a **parser differential**: the verifier treats `/files/a%2Fb` as one resource ID, whereas the backend router interprets it as `/files/a/b` and invokes a different action.

### 8.1 Verify at the Gateway or at the Backend?

**Verify at the gateway:** the gateway obtains the request target from a trusted ingress source (before rewriting) and verifies the HMAC, timestamp, and nonce. It then passes a **trusted principal context** to the backend over an authenticated connection such as mTLS or a secure internal assertion. The gateway must strip/overwrite any external `X-Verified-Client` headers sent by callers. The backend still performs **resource-level authorization** and must know the actual URI/resource approved by the gateway.

**Verify at the backend:** the gateway must preserve the signed target verbatim, or pass the **original via a protected internal channel** while also ensuring this metadata corresponds to the route/resource the backend executes. Never trust `X-Original-URI` or `X-Forwarded-Host` from the Internet: clients can spoof them unless set and protected by the gateway.

In a JVM servlet container, `getRequestURI()` and common routing APIs may already have been processed by the container depending on configuration; do not assume they return the exact ingress request-target bytes. For Spring, Netty, or a specific gateway, test the API used to obtain the **raw target** at the chosen layer, including URLs with encoded slashes, duplicate queries, Unicode, and HTTP/2.

### 8.2 Valid Signature, Wrong Resource: Why Authorization Is Still Needed

A legitimate client can sign a request targeting **another tenant/resource** using its own secret:

```http
GET /v1/tenants/t-99/orders/o-7?mode=full HTTP/1.1
X-HMAC-Key-Id: partner-17:v3
X-HMAC-Timestamp: <epoch-seconds>
X-HMAC-Nonce: <new-nonce>
X-HMAC-Signature: <valid-hmac>
```

If key `partner-17` was issued for `tenant=t-42`, the HMAC can be valid and the nonce fresh. The server **must block** access to `t-99` by authorizing against the principal and resource. HMAC proves the sender knows the secret; it does not mean the sender is allowed to pick any tenant ID.

For complex URLs, authorization must not inspect the path string from one parser while the controller uses another. Good practice is to route and extract the resource from **one consistently validated representation**, enforce permissions on the actual resource ID used in the DB query, and bind tenant/ownership inside the transaction or query.

## 9. URL Parsing, Replay, and Key Lifecycle

### 9.1 Replay Protection Remains Independent of URL Parsing

Even when a URL is parsed accurately and the HMAC is valid, an attacker can replay the **exact request** within the timestamp window. The contract must include `X-HMAC-Timestamp` and `X-HMAC-Nonce` in the canonical request. The server checks the time against a trusted clock, then reserves the nonce **atomically** in a store shared across replicas:

```redis
SET hmac:nonce:partner-17:v3:9fc41749ac56ccfd4589b032779f6aee 1 NX EX 630
```

`NX` blocks already-used nonces, and `EX` sets the TTL atomically. With a symmetric ±300-second timestamp window, the total span during which a timestamp can be valid is up to 600 seconds; a 630-second TTL is only an example providing a small margin for clock skew/latency. The system must calculate TTL based on actual constraints, synchronize clocks, and **fail closed** when the nonce store is unavailable. Never use separate `GET` then `SET` calls due to race conditions.

A nonce controls replay of the **same signed request**. For operations with side effects, an **idempotency key** is still required so two fresh requests with different nonces but the same business intent do not create duplicate transactions. If the idempotency key is passed in a header, include it in the canonical contract whenever it is security-relevant.

### 9.2 Key Rotation and Canonical Format Version

When rotating key `partner-17:v3` to `partner-17:v4`, the new key can continue using the same `URL-V1` rules. The system looks up key metadata to determine the **secret, HMAC algorithm, canonical format version, audience, principal, and verification status**. Never try `URL-V1`, a "sorted query" variant, and a "URL-decoded" variant in sequence until a MAC matches.

When genuinely changing canonicalization (e.g., switching from signing raw queries to sorted queries), you must publish a **new version**, multi-language golden vectors, a time-bounded migration, and key metadata pinned to the version. When a key is revoked, requests carrying an older still-valid timestamp must not "regain" verification rights.

## 10. System-Wide URL Parsing Test Matrix

Run an integration test flow across **client → gateway/proxy → HMAC verifier → router → authorization → business logic**, because unit tests on `java.net.URI` alone cannot reproduce all HTTP server rewrites.

| Case | Input / Action | Expected Outcome |
| --- | --- | --- |
| U01 | `/v1/orders?x=1&y=2`, raw target signed properly. | Parser preserves bytes; HMAC passes when key/nonce/timestamp are valid. |
| U02 | Reorder `x=1&y=2` to `y=2&x=1` after signing. | HMAC fails because the raw query differs. |
| U03 | `/files/a%2Fb` and `/files/a/b`. | Conservative URL policy rejects encoded slash; does not route to an unexpected resource. |
| U04 | `%2f` vs. `%2F` in path. | Not treated as identical raw bytes; sample policy rejects both. |
| U05 | `/%2e%2e/admin` or `/../admin`. | Rejected by dot-segment prevention policy. |
| U06 | `/%252F` in path with an application layer that double-decodes. | Sample policy rejects `%25`; downstream layers never decode further. |
| U07 | Path with `//` or backslash `\`. | Rejected if unsupported by the contract. |
| U08 | Queries `name=a+b`, `name=a%20b`, `name=a%2Bb`. | Raw queries differ; do not use `URLDecoder` when signing raw targets. |
| U09 | `?tenant=t-42&tenant=t-99`. | Duplicate keys rejected under sample policy; no divergent first/last-wins behavior. |
| U10 | Query param name is percent-encoded or outside the example's allowlist. | Rejected if the name does not match the chosen format. |
| U11 | `?x` vs. `?x=`. | Raw bytes differ; endpoint defines explicit semantics. |
| U12 | `/orders` vs. `/orders?`. | Distinguish absent query from empty query; do not silently drop `?`. |
| U13 | `POST http://api.example.test/v1/orders` sent to an origin-form-only verifier. | Reject absolute-form; do not auto-strip and re-sign. |
| U14 | `CONNECT api.example.test:443` or `OPTIONS *`. | Must not enter the origin-form canonicalizer; needs a separate contract if supported. |
| U15 | URL containing `#fragment` in the raw request target. | Rejected; fragments do not belong in a standard request target. |
| U16 | URL containing `%G0` or incomplete `%` without two hex digits. | Rejected as malformed percent-encoding. |
| U17 | Raw Unicode URI vs. percent-encoded UTF-8. | Sample ASCII policy rejects raw non-ASCII; signed bytes are consistent. |
| U18 | HTTP/2 `:path` translated by gateway to HTTP/1.1. | Raw target used for verification matches the contract; observe and reject mismatches. |
| U19 | Gateway normalizes `%2F` or reorders query after client signs. | MAC fails or ingress rejects per policy; no multi-normalization fallback. |
| U20 | Conflicting `Host`/`:authority` headers during HTTP version translation. | Consistent authority/audience rule; do not trust unauthenticated forward headers. |
| U21 | Route rewritten to another tenant after gateway verification. | Backend does not execute a resource conflicting with verified context and authorization; reject mismatch. |
| U22 | Valid HMAC/key, duplicate nonce across two replicas. | At most one atomic nonce reservation succeeds. |
| U23 | Server clock skewed or nonce store unreachable. | Fail-closed; never bypass anti-replay. |
| U24 | Key revoked while old URL and HMAC still match. | Authentication rejected per current key status. |
| U25 | Client has valid HMAC for `t-42` but signs path for `t-99`. | Authentication passes; authorization denies out-of-grant resource. |
| U26 | Two requests with identical business intent, different nonces, valid URLs. | Idempotency prevents duplicate side effects. |
| U27 | `/orders` with empty body, standard SHA-256 hash. | Canonical vector contains exact empty digest, not converted to empty string. |
| U28 | Java, Go, and Node/Python sign identical raw target and body fixture. | Canonical bytes, raw HMAC tag, and Base64 signature match identically. |

### Testing for "Resource Meaning", Not Just MAC Verification

For every potentially ambiguous input, record **three outcomes** in the test environment:

1. **Which bytes did the verifier sign/compare?** From which ingress point?
2. **Which route/resource did the router select?** How were the path and query decoded and matched?
3. **Which resource did the authorizer decide on?** Is it the exact resource executed by the DB/controller?

A test checking only `401` vs. `200` is insufficient to detect cross-tenant resource access. For requests with side effects, confirm no unintended update/creation occurred even when parsing is ambiguous or authentication fails.

## 11. Deployment and Operations: Brief Checklist

Before releasing an HMAC API that includes URL/path/query in its signature:

- **Lock down URL scope:** origin-form or another form; raw target or normalized target; which version.
- **Lock down parsing rules:** percent-encoding, casing, slash/dot segments, duplicate queries, `+`, keys without `=`, empty queries, charset, and size limits.
- **Lock down trust boundaries:** verify at ingress or backend; where raw target is sourced; how metadata is protected across gateways.
- **Lock down signed fields:** method, URL, audience/authority, headers/body, key ID, timestamp, nonce, and canonical version.
- **Lock down server-side security:** key status/rotation, clock skew, sufficiently long atomic nonce TTL, principal, and resource-level authorization.
- **Lock down test vectors:** exact canonical bytes and expected HMAC from independent clients; HTTP/1.1/HTTP/2 and proxy test cases.
- **Lock down telemetry:** count `malformed_target`, `ambiguous_query`, `canonical_mismatch`, `invalid_hmac`, `timestamp_out_of_window`, `nonce_replay`, and authorization denials without logging secrets or full sensitive signed requests.

**Never log secrets, full signatures, or sensitive payloads.** For canonical mismatch errors, log a correlation ID, key/version, mismatching component category, and digests/diagnostics compliant with data policy; avoid logging raw URIs containing PII or tokens. Protect URL logs because query strings are frequently captured in access logs and telemetry.

## 12. Case Study: One Request, Three Interpretations

**Scenario:** A client with a valid HMAC key for tenant `t-42` sends:

```http
GET /v1/tenants/t-42/orders?tenant=t-42&tenant=t-99&tag=a%2Bb HTTP/1.1
X-HMAC-Key-Id: partner-17:v3
X-HMAC-Timestamp: <epoch-seconds>
X-HMAC-Nonce: <new-nonce>
X-HMAC-Signature: <valid-hmac-over-raw-target>
```

The gateway preserves the raw target and verifies the signature successfully. One application layer reads the **first** `tenant` parameter (`t-42`) for authorization, while the repository layer reads the **last** `tenant` (`t-99`) to query data.

**Analysis:**

1. **This is a parser differential and authorization vulnerability**, not weak HMAC-SHA256. The MAC can be valid because a legitimate client signed the raw target itself.
2. Under this lesson's conservative policy, the verifier/router must **reject the duplicate query key `tenant`** before reaching business logic. If an API genuinely allows repeated keys, all layers must use the exact same data structure and unambiguous rules for extracting permissions/resources.
3. Verifying that the query was signed is not enough: **permissions must be checked on the exact tenant/resource that the backend uses to read or write**.
4. `tag=a%2Bb` keeps raw bytes for signing; the decoder at the business layer must handle it per contract without implicitly applying a form decoder to the entire request.
5. Signed timestamp and nonce, key rotation, and idempotency remain independent controls: none of them automatically fixes layers interpreting the same request as different resources.

### Self-Check Questions

1. How do a full URL and an HTTP origin-form request target differ in their components?
2. Why should a `#...` fragment not appear in a canonical HTTP request target?
3. How does `URI.getRawPath()` differ from `URI.getPath()`?
4. Why do `/a%2Fb` and `/a/b` need to be tested across the verifier, router, and authorizer?
5. Why must `URLDecoder` not be used as a general-purpose canonical URL parser?
6. Given the raw query `?x=1&x=2`, what happens if the verifier picks the first value while the backend uses the last?
7. Why does signing the raw target not guarantee that all layers agree on parser/resource semantics?
8. If an HTTP/2 gateway modifies `:path` before the backend, where should HMAC be verified or what information must be preserved?
9. Do a valid key ID and algorithm automatically grant permission to read another tenant?
10. When switching strategy from raw target to query sorting, what must be done to avoid breaking older client versions?
11. What type of replay do signed timestamps/nonces prevent, and why is business idempotency still needed?
12. What test vector would you design to catch differences between a Java parser and a Node parser?

**Key takeaway:** **URL parsing is part of the HMAC signature contract.** Identify the request target accurately, preserve the signed bytes or use an **explicitly versioned canonicalization**, and handle percent-encoding, queries, and proxy rewrites consistently. Even after HMAC + timestamp/nonce succeed, the server must still **authorize against the actual resource**. A strong signature cannot compensate for two layers interpreting the same URL as two different resources.

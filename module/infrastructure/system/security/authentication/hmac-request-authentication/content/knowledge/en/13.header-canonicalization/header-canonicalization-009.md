# Unsigned Headers

In HTTP request authentication using HMAC, not **every header appearing on a request is protected by the signature**. If the signing contract selects only a subset of headers, the remaining headers are **unsigned headers**: modifying their values typically **does not change the HMAC**, provided the rest of the canonical request remains unchanged.

This can be entirely reasonable. For instance, a reverse proxy might modify `Connection` or `Content-Length`, an observability system might generate a fresh `X-Request-Id`, and an HTTP client might change `User-Agent`. However, if an application reads an unsigned header to **determine the tenant, effective HTTP method, resource, amount, permissions, or idempotency**, the design can allow an attacker to alter the request's meaning while keeping the signature valid.

This lesson belongs to the **Header canonicalization** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module designs HTTP request authentication using a **shared secret and canonical request** covering method, URI, headers, or body per contract; while practicing signature verification, replay protection via timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing **authentication** from **authorization**.

> **Core principle:** "Unsigned header" does not mean that header is always harmless. A header should stay outside HMAC only when the system **does not trust it to make security decisions**, or its value is protected by a **controlled independent trust boundary**. If a header affects request meaning or security policy, it must be **signed, stripped, derived server-side**, or set and protected at a trusted intermediary.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **signed headers**, **unsigned headers**, **signature metadata**, and **non-header request components**.
2. Explain why altering an unsigned header may leave HMAC unaffected and when that poses a risk.
3. Classify headers: business-impacting application headers, observability/tracing headers, framing/connection headers, gateway-injected headers, and signature values.
4. Design a signing contract with a **required header set** and policies for handling out-of-set headers.
5. Properly handle case-insensitive header names, whitespace, repeated values, empty headers, and parser differences across client/proxy/server.
6. Write Java 17 code to construct canonical signed headers and verify HMAC-SHA256 in an illustrative contract.
7. Test tampering on unsigned headers, key rotation, timestamp/nonce, gateway behavior, request smuggling, and authorization.

## 2. How Do Signed Headers and Unsigned Headers Differ?

Suppose a client sends:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Request-Id: req-100
User-Agent: DemoClient/1.0
X-Signature: <base64url-hmac-tag>

{"orderId":"order-42","amount":125000}
~~~

An illustrative signing contract specifies that HMAC covers **method**, **canonical path**, **canonical query**, **audience**, **Content-Type**, **X-Key-Id**, **X-Timestamp**, **X-Nonce**, and **SHA-256 of the raw body**. Under this contract:

| Component | Included in canonical request? | Consequence |
| --- | --- | --- |
| `POST` | Yes | Altering method invalidates HMAC |
| `/v1/orders` | Yes | Altering path invalidates HMAC |
| Canonical query | Yes | Altering meaningful query invalidates HMAC |
| `audience:orders-api` | Yes | Binds request to target determined by contract/server |
| `Content-Type: application/json` | Yes | Altering content type invalidates HMAC or gets rejected per contract |
| `X-Key-Id` | Yes | Altering key ID invalidates HMAC; server looks up right key record |
| `X-Timestamp`, `X-Nonce` | Yes | Altering freshness metadata invalidates HMAC |
| Raw body SHA-256 | Yes | Altering body invalidates HMAC |
| `X-Request-Id` | **No** | Changing tracing ID does not alter HMAC |
| `User-Agent` | **No** | Changing client-declared string does not alter HMAC |
| `X-Signature` | **No**, in the canonical bytes of that signature itself | It is the tag to compare, not self-signed data |
| `Host` | No, **in this specific example** | Safe only if audience and routing are reliably bound; see Section 6 |

Note: **A header transmitted over HTTPS does not automatically become a signed header.** TLS protects headers on a single connection, yet application-layer HMAC protects only the bytes included in the canonical request; at the gateway where TLS terminates, some headers may change before reaching the backend.

### 2.1. "Unsigned" Is a Contract Choice, Not a Fixed Property of a Header

`User-Agent` is typically unsigned, though technically it **could** be included in HMAC. `Content-Type` is sometimes unsigned in other protocols, yet **should be protected** when it dictates how parsers read the body.

There is no universal list like "always sign header A, never sign header B". Decisions must be based on:

- **Request semantics:** Does the header alter the action, resource, body interpretation, tenant, permission, or idempotency?
- **Ownership:** Is the value chosen by the client, derived by the server, or set by a trusted gateway?
- **Stability:** Might the HTTP stack/proxy legitimately modify the header in transit?
- **Security boundary:** Can the backend verify the header came from a trusted source and reject client spoofing?
- **Interoperability:** Can client and server reproduce the exact same canonical bytes for that header?

### 2.2. Tampering Example with an Unsigned Header

A client signs a request having:

~~~http
X-Request-Id: req-100
X-Signature: <valid-tag>
~~~

An intermediary modifies it to:

~~~http
X-Request-Id: req-999
X-Signature: <same-valid-tag>
~~~

Because `X-Request-Id` is outside the canonical request, the HMAC **may still remain valid**. This is acceptable if `X-Request-Id` is used solely for logging/tracing and does not affect business decisions.

Conversely, if the backend uses `X-Request-Id` as an **idempotency key** to enforce "pay only once", an attacker can swap the header value to trigger duplicate actions while the MAC stays valid. In that case, **sign the idempotency key** (or move it into the signed body), while still maintaining a server-side idempotency store.

## 3. Categories of Commonly Unsigned Headers

### 3.1. Headers Used Only for Observability and Telemetry

Examples:

- `User-Agent` — describes the HTTP client, caller-asserted.
- `X-Request-Id` — correlation ID, **if used solely for tracing**.
- `traceparent`, `tracestate` — propagate distributed tracing context.
- Internal debug headers that do not affect handlers.

They can remain unsigned when modifying them **cannot alter permissions or important business outcomes**.

Even so, still enforce size limits, validate syntax, prevent log injection, and never use self-declared tracing data as identity. If `traceparent` or a correlation ID is used as a deduplication key for operations, it is **no longer pure telemetry** and must be bound or replaced by a dedicated signed idempotency key.

### 3.2. Connection-Related and Hop-by-Hop Headers

In HTTP/1.1, certain headers manage a **specific connection** rather than the end-to-end content of an operation. Examples:

| Header | Typical role | Handling when signing HMAC |
| --- | --- | --- |
| `Connection` | Declares connection options and connection-specific field names | Usually unsigned; HTTP parser/gateway must still control properly |
| `Keep-Alive` | Connection persistence parameters (in HTTP/1.x context) | Usually unsigned |
| `Transfer-Encoding` | HTTP/1.1 message framing/transfer coding | Never trust client-declared value to determine trusted body; handle framing strictly |
| `TE` | Transfer coding/trailer capabilities per protocol context | Handle per HTTP version; never treat as signed business metadata |
| `Trailer` | Declares trailer fields per HTTP framing | If trailers affect application data, require a dedicated contract; never ignore blindly |
| `Upgrade` | Requests protocol change on the connection | Usually outside REST HMAC request contract |
| `Proxy-Connection` | Non-standard header appearing in legacy systems | Distrust; typically reject or handle at proxy |
| `Proxy-Authorization` | Credential sent to a proxy in a separate context | Never use as application credential at backend |

A proxy may add or strip certain headers per hop. Therefore, signing raw bytes of these headers from client to backend is usually **brittle**, yet **unsigned does not mean unvalidated**.

**Specifically:** `Content-Length` is a **framing field** in HTTP; it should not be described in all cases as hop-by-hop. A proxy may recompute `Content-Length` when translating HTTP/1.1 ↔ HTTP/2, buffering bodies, or changing framing. An HMAC design typically avoids signing raw `Content-Length`, while ensuring the **exact entity body bytes** are hashed and processed by the handler.

### 3.3. Proxy-Added Headers That May Change

Examples:

- `Via`, connection and diagnostic info added by proxies.
- `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`.
- `X-Original-URI` or `X-Forwarded-Prefix` used by gateway configurations.

These fields usually **cannot be signed by the client with their final values** if proxies add them after the client computes HMAC.

Yet this is also a dangerous group: they can affect how the backend determines **client IP, scheme, host, original URL, or tenant**. Never trust `X-Forwarded-*` values sent directly from the Internet. The gateway must **strip or sanitize header chains from untrusted sources**, establish trusted metadata, and protect the gateway–backend hop.

### 3.4. Headers Affecting Response Representation Negotiation

Examples like `Accept`, `Accept-Language`, or `Accept-Encoding` are sometimes omitted from the request signing contract.

They may remain unsigned if they **affect only response formatting per server policy**, unable to alter accessible data. However:

- If `Accept` determines whether an API returns more sensitive details, re-evaluate.
- If `Accept-Language` selects different content policies, do not blindly treat it as harmless.
- If `Range` or conditional headers affect the volume of returned or updated data, apply corresponding signing/authorization policies.
- Caches/CDNs must be configured properly (`Vary`, cache keys, and access controls); HMAC does not automatically make caching safe.

## 4. Headers That **Cannot Be Arbitrarily Omitted from the Signature**

"Unsigned headers" is a study topic, not a recommendation to **sign as little as possible**. If a caller-controlled header can alter the **HTTP operation's semantics**, bind it in HMAC or prohibit clients from sending it.

| Header or header group | What can happen if unsigned? | Handling approach |
| --- | --- | --- |
| `Content-Type` | Parser switches from JSON to form/multipart or alters body interpretation | Sign and validate exact MIME type, or enforce fixed parser server-side |
| `Content-Encoding` | Gateway/backend decompresses or interprets body via another path | Sign if permitted; simpler to reject unsupported encodings |
| `X-HTTP-Method-Override` | Handler executes `DELETE` despite signed method being `POST` | Reject overrides or sign **effective method** per unified contract |
| `X-Tenant-Id`, `X-Account-Id` | Swaps tenant/account used for routing/business logic | Never trust as identity; derive principal/policy from server, and sign if acting as parameter |
| `X-Role`, `X-Scope`, `X-Authenticated-User` | Caller asserts elevated privileges | Forbid caller setting them; must be established at trust boundary and verified |
| `Idempotency-Key` | Swaps key to bypass duplicate-processing guard | Sign or place in signed body, alongside idempotency store |
| `If-Match` | Alters optimistic concurrency condition of updates | Sign if affecting write operation semantics |
| `X-Api-Version`, `X-Feature-Flag` | Selects a different API version or processing branch | Sign or lock via server-side policy |
| `Host` / HTTP/2 `:authority` | Can dictate virtual host, tenant, or routed service | Sign canonical authority or use signed audience bound to actual routing |
| `X-Signature-Version`, `X-Signed-Headers` | Downgrades version or drops critical fields from signature | Fix contract or protect metadata and enforce mandatory signed fields |

A header can be protected **indirectly**: for instance, the client sends no `X-Tenant-Id`, and the backend derives the tenant from the authenticated key record. Then that header need not be signed because it is **disallowed as a decision input**.

Conversely, if the client sends `X-Tenant-Id` as a **request parameter**, signing only proves the client requested that tenant; authorization is still required to prove the principal **is permitted** to operate on that tenant.

### 4.1. Dangerous Case: Modifying `Content-Type`

Suppose a client computes HMAC solely over method, path, and body bytes:

~~~http
POST /v1/payments HTTP/1.1
Content-Type: application/json
X-Signature: <valid-tag>

{"amount":100}
~~~

An attacker or proxy changes `Content-Type` to `application/x-www-form-urlencoded` while preserving body bytes. HMAC may remain valid if content type is unsigned, yet the application parser may alter processing or fail.

This is not a reason to **sign every header by default**, but a reason to protect headers that change parsers/semantics. For JSON-only endpoints, the simple path is **signing `Content-Type` and validating the exact allowed value**.

### 4.2. Method Override: Valid Signature, Wrong Action

~~~http
POST /v1/orders/42 HTTP/1.1
X-HTTP-Method-Override: DELETE
X-Signature: <tag-over-POST-and-path>
~~~

If the verifier signs only the HTTP method `POST` while the router executes `DELETE` due to the override header, HMAC fails to protect the **effective action**. The safe solution is disabling method override on HMAC APIs, or designing a signed effective-method contract enforced by both verifier and router.

Never implement "HMAC over original method, authorization over overridden method" without aligning both interpretations.

### 4.3. Conditional Requests and Range

`If-Match`, `If-Unmodified-Since`, `Range`, and conditional headers can affect the executed operation or response. If an endpoint relies on those headers for **conditional updates** or **scope of disclosed data**, assess risk and sign them when they are security-relevant inputs.

If the API does not support conditional/range behavior, **reject the corresponding headers** rather than signing them.

## 5. Why Is `X-Signature` Normally Unsigned?

An HMAC signature is computed as follows:

~~~text
canonicalBytes = Canonicalize(method, URI, selectedHeaders, bodyDigest, ...)
signature = HMAC-SHA256(sharedSecret, canonicalBytes)
~~~

If **the `X-Signature` value itself** were placed into `canonicalBytes` while requiring `X-Signature` to be computed from those canonical bytes, a **circular dependency** arises: computing the signature would require knowing the signature already.

Hence standard HMAC protocols **exclude the tag-carrying field itself from signed data**. The server reads `X-Signature` to decode and compare against its recomputed tag.

This **does not** mean validation can be skipped:

- Require exactly one `X-Signature` value, rejecting duplicate headers.
- Validate Base64URL syntax and tag length per algorithm/version.
- Reject truncated signatures or non-canonical encodings disallowed by the protocol.
- Compare tag bytes using a safe mechanism like `MessageDigest.isEqual` after decoding and length validation.
- Do not expose key/nonce details in responses; avoid logging full signed requests if replay risk exists.

### 5.1. Signature Metadata vs. Signature Value

Fields like `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature-Version`, or `X-Signed-Headers` are **metadata**. Many of them **must reside inside the canonical request** because attackers could modify them to switch keys, evade replay checks, or downgrade protection scope.

`X-Signature` itself is the **output** to verify, typically unsigned by that same HMAC. The two categories must not be confused.

## 6. Host, Authority, and Audience: A Case Requiring Separate Analysis

HTTP/1.1 `Host` and HTTP/2 `:authority` can be altered or mapped at proxies/gateways. Some APIs have multiple hostnames pointing to one backend:

~~~text
api.partner.example.test -> Gateway -> orders-api
orders.internal.test     -> Backend -> orders-api
~~~

If the client signs raw `Host: api.partner.example.test` while the backend receives `Host: orders.internal.test`, HMAC will fail unless the contract defines canonical authority or an appropriate verification point.

To avoid depending on hostnames subject to rewriting, a contract can sign a **stable audience**, for example:

~~~text
audience:orders-api
~~~

However, **do not just sign the string `orders-api` and blindly ignore routing**. The verifier must check:

1. The credential/key record is authorized for audience `orders-api`.
2. The gateway/router actually selected the service the verifier treats as `orders-api`.
3. Requests cannot be routed to another service/tenant merely by altering an unsigned `Host` or `:authority`.
4. If the application uses hostname to select tenant, the hostname must be reliably bound via signed canonical authority, trusted routing context, or server-side policy.

**Conclusion:** Raw `Host` may stay unsigned in a contract with a stable audience, yet it must never become a channel for switching processing targets outside the verified scope.

## 7. Unsigned Framing/Transport Headers Must Still Be Validated

A very dangerous mistake is thinking: "`Content-Length` and `Transfer-Encoding` are not in HMAC, so the verifier doesn't need to care about them."

This is false because framing headers dictate **where the HTTP parser sees the body start and end**. If a front proxy and backend parse request boundaries differently, **HTTP request smuggling** or desynchronization can occur, even if HMAC is implemented accurately for normal requests.

Risk example in HTTP/1.1:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Length: 5
Transfer-Encoding: chunked
X-Signature: <illustrative-tag>
~~~

This is an **inconsistent structural example**, not a valid request to send. Ambiguous framing combinations must be blocked/normalized per HTTP rules at receipt, never forwarded across parsers with differing behaviors.

### 7.1. Byte Boundaries of the Body Digest

If the protocol signs:

~~~text
body-sha256 = SHA-256(applicationBodyBytes)
~~~

`applicationBodyBytes` must be explicitly defined. With HTTP/1.1 chunked transfer coding, chunk-size lines and framing bytes **are not the same as the entity content bytes** processed by the application. With HTTP/2, the body travels in DATA frames rather than HTTP/1.1 framing.

A common choice is signing the **content body bytes seen identically by both verifier and handler after proper HTTP framing removal**, prior to any out-of-contract parses/transforms. If `Content-Encoding` permits compression, specify whether the digest is computed **before or after decompression** and who is authorized to transform.

Only when all parties agree on those exact bytes does the HMAC body digest accurately bind the request payload.

### 7.2. Trailer Headers

If the backend uses trailer values to check checksums, state, or permissions, they cannot be blindly treated as harmless merely because they sit outside initial headers. The protocol must **forbid trailers from affecting semantics** or explicitly define how permitted trailers bind into the signature. Gateways/HTTP versions can alter trailer propagation, so test at every hop.

## 8. Canonicalization and Unsigned Headers

### 8.1. Fixed Set of Signed Headers

An easily auditable design is **HMAC-REQUEST-V1** with required signed headers:

~~~text
content-type
x-key-id
x-timestamp
x-nonce
~~~

Alongside non-header signed components:

~~~text
method
canonical-path
canonical-query
audience
body-sha256
~~~

Headers such as `User-Agent`, `X-Request-Id`, `traceparent`, `Accept-Encoding`, and `Connection` **are not inserted into the V1 canonical request**.

An illustrative canonical request:

~~~text
HMAC-REQUEST-V1
POST
/v1/orders

audience:orders-api
content-type:application/json
x-key-id:partner-a-k3
x-timestamp:1790000000
x-nonce:6bfb21974a08417199273b09ca49a3ec
body-sha256:<64-lowercase-hex-characters>
~~~

Specific conventions:

- Input uses **UTF-8**; lines joined by LF, **no trailing LF**.
- The query line in the example is empty, yet retains an empty line preserving structure.
- Signed header names are converted to **ASCII lowercase**.
- Protocol fixes **line order**; server does not rely on wire header order.
- `Content-Type` must be `application/json` in this example; other token headers must match defined formats.
- `<64-lowercase-hex-characters>` is a placeholder for the actual SHA-256 of raw body bytes.
- `X-Signature` carries the HMAC tag yet **does not sit inside canonical bytes**.
- `audience:orders-api` is determined by trusted contract/key registry; server matches it against the receiving service.

This is an **illustrative contract**, not a universal format applicable to every HMAC API.

### 8.2. Why Not Sign "All HTTP Headers"?

Headers can be added, stripped, or changed by HTTP stacks/proxies per connection. Signing all of them:

- `Content-Length` can change when requests are buffered or protocol versions change.
- `Connection` is not stable end-to-end metadata.
- `User-Agent` can change when an HTTP library upgrades.
- Tracing IDs may be generated by the gateway after the client signs.
- Requests may cross multiple hops of TLS termination, HTTP/1.1, and HTTP/2.

Signing every header creates **fragility** without necessarily increasing security. The right approach is **signing a minimal set sufficient to protect request meaning**, while defining strict policies for remaining headers.

### 8.3. Case-Insensitive Header Names

Two names:

~~~http
Content-Type: application/json
content-type: application/json
~~~

have the same field name under HTTP semantics. When canonicalizing, fold to `content-type`. However, if **both appear in a single request**, they create **duplicate headers** and can cause proxies/frameworks to merge or choose different values.

For single-valued signed headers such as `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `Content-Type` in the example, **reject all duplicate or ambiguous cases**. The HTTP adapter must preserve duplicate-value information before the canonicalizer decides.

### 8.4. Whitespace Around Values

~~~http
X-Key-Id: partner-a-k3
X-Key-Id:  partner-a-k3
X-Key-Id: partner-a-k3  
~~~

Some libraries strip optional whitespace (OWS), while others keep it in the read string. The protocol can mandate **deterministically trimming SP/HTAB OWS before signing**, or require strict canonical values as in the Java example below. Whichever is chosen, client, gateway, and verifier must execute the same rule.

Never arbitrarily trim whitespace **inside** values when it carries meaning, such as in quoted strings. Reject CR/LF and obsolete line folding to prevent request/header injection.

## 9. Rules for Unsigned Headers

A contract with a fixed signed headers set still needs a policy for **other headers**. Never assume "unsigned means any value is allowed".

Three main groups exist:

| Group | Examples | Appropriate policy |
| --- | --- | --- |
| **Unsigned yet permitted for non-security purposes** | `User-Agent`, tracing/correlation IDs | Permit within limits, parse safely, never use for permissions/idempotency |
| **Unsigned yet belonging to transport/proxy layer** | `Connection`, framing headers, `Via` | Handled strictly by HTTP parser/proxy per protocol, never passed as trusted business input |
| **Capable of altering semantics/security** | Method override, tenant, role, idempotency, content encoding | **Must sign**, or **reject**, or **derive from trusted source** |

Specifically, an unsigned header can be **added by an attacker**, not just modified in place. To protect business handlers, systems should enforce a "**deny-or-ignore unsupported semantic headers**" policy at the gateway/HTTP filter.

### 9.1. Never Use Unsigned Headers as User Authentication Sources

Dangerous example:

~~~http
POST /v1/orders HTTP/1.1
X-Authenticated-User: administrator
X-Signature: <valid-tag-for-other-fields>
~~~

If the backend trusts client-sent `X-Authenticated-User`, an attacker can set any value while the HMAC stays valid. Even if `X-Authenticated-User` **were signed by the client**, that only proves the client holds a secret that signed that claim, not that they truly are an administrator.

Identity must come from an **authenticated credential/key record or a trusted gateway assertion**. If the gateway uses a header to pass principal to the backend, it must strip all Internet-originated values, protect the internal hop, and inform the backend of the trusted source.

### 9.2. Never Use Unsigned Headers to Drive Trusted Rate Limits

If a rate limiter uses unverified client `X-Forwarded-For` as the "real IP", an attacker can spoof IPs to evade limits. The gateway must determine source address based on a **trusted proxy chain**, sanitize caller-asserted `Forwarded/X-Forwarded-*`, then transmit source metadata to services over a protected channel.

At the HMAC layer, the principal authenticated by secret can serve as a better rate-limit key than self-declared IP addresses.

## 10. Java 17: Properly Canonicalizing Signed Headers, Excluding Unsigned Headers

Illustrative code uses Java 17 and JCA. Contract:

- Only `POST /v1/orders` endpoint with JSON body.
- Signed headers: `Content-Type`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`.
- `Content-Type` must equal the exact canonical string `application/json`.
- `keyId`, timestamp, and nonce have fixed ASCII formats.
- `User-Agent`, `X-Request-Id`, `traceparent`, `Connection`, or `Content-Length` are excluded from canonical bytes.
- `Host` is excluded directly **only because the contract signs a stable audience and the server enforces routing/audience checks separately**.
- Signature uses HMAC-SHA256, unpadded Base64URL of 32 bytes (43 characters).

**Trust boundary of the example:** The `HeaderValues` interface must return **all values** of a header, including headers with the same name in different casing. Never use an adapter that merged/discarded duplicate header information prior to verification.

### 10.1. Reading Required Signed Headers

~~~java
import java.util.List;
import java.util.regex.Pattern;

public final class SignedHeaderV1 {
    public interface HeaderValues {
        // lowerCaseName is always ASCII lowercase.
        // Adapter must return ALL values (including duplicates).
        List<String> values(String lowerCaseName);
    }

    public record Fields(
            String contentType, String keyId,
            String timestamp, String nonce) {}

    private static final Pattern KEY_ID =
            Pattern.compile("[A-Za-z0-9._:-]{1,80}");
    private static final Pattern TIMESTAMP =
            Pattern.compile("(0|[1-9][0-9]{0,18})");
    private static final Pattern NONCE =
            Pattern.compile("[0-9a-f]{32}");

    private SignedHeaderV1() {}

    private static String exactlyOne(
            HeaderValues headers, String lowerCaseName) {
        List<String> values = headers.values(lowerCaseName);
        if (values == null || values.size() != 1) {
            throw new IllegalArgumentException("Invalid signed header");
        }

        String value = values.get(0);
        if (value == null || value.isEmpty()
                || value.indexOf('\r') >= 0
                || value.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid signed header");
        }
        return value;
    }

    public static Fields read(HeaderValues headers) {
        String contentType = exactlyOne(headers, "content-type");
        String keyId = exactlyOne(headers, "x-key-id");
        String timestamp = exactlyOne(headers, "x-timestamp");
        String nonce = exactlyOne(headers, "x-nonce");

        // Example contract: do not trim/re-case VALUES.
        // HTTP adapter must convert to a stable form or reject
        // input that components might parse differently.
        if (!"application/json".equals(contentType)
                || !KEY_ID.matcher(keyId).matches()
                || !TIMESTAMP.matcher(timestamp).matches()
                || !NONCE.matcher(nonce).matches()) {
            throw new IllegalArgumentException("Invalid signed header");
        }

        return new Fields(contentType, keyId, timestamp, nonce);
    }
}
~~~

**Note:** `SignedHeaderV1.read` checks syntax/multiplicity, **not validating the key ID**. The server must still look up the exact key record, check status/audience/algorithm/notBefore/acceptUntil, and fetch the secret. Caller-sent header values remain untrusted before MAC matches.

In production, the HTTP adapter must preserve the **actual post-parse value aligned with wire format**, rejecting obs-fold, duplicate headers, and ambiguous multi-value merges. For token-shaped signed headers as above, extraneous commas/whitespace are rejected by the regex.

### 10.2. Building Canonical Request and Verifying HMAC

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacHeaderVerifierV1 {
    private HmacHeaderVerifierV1() {}

    public static byte[] canonicalBytes(
            String method,
            String canonicalPath,
            String canonicalQuery,
            SignedHeaderV1.Fields fields,
            byte[] rawBody) throws GeneralSecurityException {

        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(rawBody);
        String bodyHash = HexFormat.of().formatHex(digest);

        // method/path/query are canonicalized and validated in a separate layer.
        // They must not contain CR/LF or ambiguous delimiters.
        String canonical = String.join("\n",
                "HMAC-REQUEST-V1",
                method,
                canonicalPath,
                canonicalQuery,
                "audience:orders-api",
                "content-type:" + fields.contentType(),
                "x-key-id:" + fields.keyId(),
                "x-timestamp:" + fields.timestamp(),
                "x-nonce:" + fields.nonce(),
                "body-sha256:" + bodyHash);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static String sign(
            byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(mac.doFinal(canonicalBytes));
    }

    public static boolean verify(
            byte[] secret, byte[] canonicalBytes,
            String signature) throws GeneralSecurityException {

        if (signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(signature)) {
            return false;
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] expected = mac.doFinal(canonicalBytes);
        return MessageDigest.isEqual(expected, supplied);
    }
}
~~~

In `canonicalBytes`, **parameters `User-Agent` or `X-Request-Id` do not appear at all**; they do not affect the HMAC tag. That behavior is **intentional**. If the backend starts using `X-Request-Id` as an idempotency key, update the contract and sign that header or use another signed field.

### 10.3. Testing Modifying Unsigned Headers

Suppose two requests differ only by:

~~~http
User-Agent: DemoClient/1.0
~~~

and:

~~~http
User-Agent: DemoClient/2.0
~~~

If signed fields and raw body stay unchanged, `canonicalBytes(...)` and `sign(...)` in the example yield the **exact same tag**. This proves `User-Agent` is unprotected by HMAC, not that `User-Agent` originates from a trusted source.

To avoid confusion with replay protection, test tampering at the **primitive/canonical-bytes level** or use a fresh signed request whose nonce has not been recorded. When running the full middleware, a second request with the **same nonce** must be rejected even though the HMAC remains valid.

### 10.4. Freshness, Key Rotation, and Authorization Checks Reside Outside Helpers

The code above is incomplete for receiving production requests. The full flow requires:

1. Receive request within size/header-count limits and validate framing.
2. Parse unique signed headers, validate values.
3. Look up `keyId` by exact match, verify key record/algorithm/audience/status.
4. Retrieve trusted secret, canonicalize method/path/query/signed headers/raw body.
5. Verify HMAC via format-checked tag and safe byte comparison.
6. Check timestamp within acceptance window.
7. Record nonce **atomically** in shared replay store; reject duplicate nonces.
8. Construct principal from key record and authorize per action/resource/tenant.
9. Apply idempotency/rate limits/business validation before executing the handler.

Freshness format and window can be checked **before computing HMAC** to save cost, yet never record a nonce in the store based on unauthenticated data.

## 11. What If the Protocol Passes a `SignedHeaders` List?

Some protocols do not hardcode the header list; the client sends metadata listing signed headers. For example:

~~~http
X-Signed-Headers: content-type;x-key-id;x-timestamp;x-nonce
~~~

This is a viable design but carries extra security requirements:

- Normalize header names to lowercase ASCII, split, and sort per a versioned rule.
- Reject duplicate names, empty names, absent headers, or headers impossible to canonicalize.
- The `SignedHeaders` list itself must be **bound into signed content**.
- The server enforces **mandatory signed components** that the client cannot remove: method, URI, freshness, key ID, body digest, and semantics-impacting headers.
- Never allow an arbitrary header to be excluded from signature merely because the caller dropped it from the list.
- Any new header the handler starts using for permissions or business logic must trigger a **contract re-evaluation**.

### 11.1. Signing Scope Downgrade Attack

A client sends:

~~~http
X-Signed-Headers: x-key-id;x-timestamp
X-Tenant-Id: tenant-B
Content-Type: application/json
X-Signature: <hmac-over-only-two-headers>
~~~

If the server verifies strictly against the caller-declared list without requiring signing body, method, path, or tenant header, it could accept a heavily altered request. That is a **signing-set design flaw**, not an HMAC-SHA256 flaw.

**Fix:** Define a server-side minimum set. Clients may choose to sign **additional** headers, never omit mandatory components. For simple APIs, a version-fixed list is usually easier to implement.

## 12. Proxies/Gateways and Changes to Unsigned Headers

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant G as API Gateway / Proxy
    participant V as HMAC Verifier
    participant A as Authorized Handler

    C->>G: HTTPS + signed fields + unsigned headers
    Note over G: TLS termination / framing / tracing headers
    G->>V: Forward request, may modify some unsigned headers
    V->>V: Parse signed fields and key record
    V->>V: Canonicalize HMAC, verify tag, timestamp/nonce
    V->>A: Trusted principal + validated request
    A->>A: Authorization then business logic
~~~

At the gateway, distinguish:

**Legitimately modifiable:** tracing/correlation fields, `Connection`, protocol-compliant message framing, policy-compliant proxy info. These changes do not break HMAC if outside the signed set and not altering signed semantics/body bytes.

**Must not be arbitrarily modified:** `Content-Type` (when signed), `X-Key-Id`, `X-Timestamp`, `X-Nonce`, method, path, query, and signed raw body. Changes must be rejected or use a re-signing protocol with a different trust boundary, never silently skipping verification.

**Must be reliably reset:** `X-Authenticated-Principal`, `X-Forwarded-*`, or original URI headers if needed by the backend. The gateway must strip client-supplied data, generate trusted data, and protect it to the backend.

### 12.1. Verifier at the Gateway

If the gateway verifies HMAC from the Internet:

- Check all signed fields **before rewrites** disallowed by the contract.
- Create trusted principal and context after authentication.
- Allow the backend to trust principals only from the gateway via an authenticated internal channel.
- Ensure final routing/handler matches the signed method, URI, and audience.
- Never feed client-supplied unsigned headers into backend permission decisions.

### 12.2. Verifier at the Backend

If the backend verifies:

- The gateway must preserve semantics and canonical representation of signed fields.
- If the gateway modifies headers outside the signed set, the backend must not treat those headers as client-authenticated data.
- If the proxy adds routing-mandatory metadata, there must be a **separate trust mechanism** between gateway and backend, rather than trusting raw self-asserted unsigned headers.
- HTTP/2 ↔ HTTP/1.1 can alter framing/`Host`; test across real protocol versions.
- Never use signature fallback to "try signing both pre- and post-proxy headers" without explicit contract versions and policies.

## 13. Special Risk: Unsigned Headers Affecting Authorization

Consider a client holding tenant A's secret:

~~~http
POST /v1/orders HTTP/1.1
X-Key-Id: partner-a-k3
X-Tenant-Id: tenant-B
X-Signature: <valid-hmac-for-other-fields>

{"orderId":"order-42"}
~~~

If `X-Tenant-Id` is unsigned, it can be modified while HMAC stays valid. Yet even if it **were signed by client A**, the server must never automatically allow A to operate on B.

**Authentication** proves which credential signed the request, while **authorization** determines whether that credential's principal has permission on the specific tenant/resource/action.

A sound design:

- `keyId` maps to a server-managed `principalId` and tenant/scope.
- If tenant is a business parameter, it can reside in the signed URI/body/header to protect the integrity of the **request**.
- The server still compares the requested tenant against the tenants the principal is allowed to access.
- Never let callers choose principal via headers like `X-Authenticated-User`, even if that header is somehow signed.

A similar rule applies to `X-Scope`, `X-Role`, `X-Is-Admin`, and `X-Internal-Request`: **caller-declared values cannot create privileges.**

## 14. Replay, Key Rotation, and Unsigned Headers

### 14.1. Replay Still Requires Signed Timestamp and Nonce

A valid HMAC does not prove the request was never sent before. With signed metadata:

~~~text
x-timestamp:1790000000
x-nonce:6bfb21974a08417199273b09ca49a3ec
~~~

The server validates timestamp within the allowed window and records nonce in a shared replay store with **atomic put-if-absent**, only **after valid HMAC**. Nonce TTL must cover the **entire duration the request can remain acceptable**.

An unsigned `X-Request-Id` **must not substitute for an anti-replay nonce**. Attackers can swap request IDs while keeping HMAC intact, or retry with a fresh request. For payments, business idempotency is still required even when nonces are enforced.

### 14.2. Key Rotation and the Signed Header Set

During rotation:

~~~text
keyId: partner-a-k2 -> secret v2, RETIRING
keyId: partner-a-k3 -> secret v3, ACTIVE
~~~

The server looks up exact `keyId` to get secret, algorithm, audience, and status. **The signed header set must not accidentally change** merely because a secret rotated. If adding `Idempotency-Key` or `Content-Encoding` to signed fields:

1. Release an explicit signing contract version.
2. Provision or bind the protocol version to credential/key records.
3. Provide client/server test vectors.
4. Establish a finite transition window and restrict allowed algorithm/header policies.
5. Revoke old contracts/credentials on schedule; never "try all header lists" until an HMAC matches.

If a secret is compromised, attackers can craft valid HMACs for new requests. Adding more signed headers cannot fix a key compromise; **revoke, reissue, and execute credential incident response**.

## 15. Signed and Unsigned Headers Test Matrix

The matrix should run from **canonicalizer unit tests** to **HTTP integration tests through the gateway**.

| Test | Change or configuration | Expected |
| --- | --- | --- |
| Basic HMAC | Valid signed headers, method, path, body | MAC matches, proceed to freshness/authorization |
| Change `User-Agent` | 1.0 to 2.0, signed fields unchanged | **Tag unchanged**; never use User-Agent as identity |
| Change `X-Request-Id` | Change correlation ID | **Tag unchanged** if used solely for tracing |
| Change `traceparent` | Change trace context | **Tag unchanged** if no security/business impact |
| Add unsigned telemetry header | Add permitted `X-Debug-Trace` | HMAC unchanged, still enforce size/value limits |
| Change `Content-Type` | JSON to another type | HMAC fails or contract rejects |
| Change `X-Key-Id` | Use another credential ID | Reject |
| Change `X-Timestamp` | Alter signed timestamp | HMAC fails |
| Change `X-Nonce` | Alter signed nonce | HMAC fails |
| Alter body | Change JSON byte | HMAC fails due to body digest |
| Alter method/path/query | Change signed component | HMAC fails |
| Add unsigned `X-Tenant-Id` | Caller selects another tenant | Header ignored/rejected as identity; server-based authorization |
| Add `X-Authenticated-User` | Caller claims admin | No privilege escalation; gateway strips or backend rejects |
| Add method override | `X-HTTP-Method-Override: DELETE` | Reject if unsupported by contract |
| Add unsigned `Idempotency-Key` | Used for business idempotency | Test exposes design flaw; add to signature before use |
| Duplicate `X-Key-Id` header | Two values with same name | Reject |
| Duplicate differing in casing | `X-Key-Id` and `x-key-id` | Reject instead of picking one |
| Empty signed header | `X-Timestamp:` | Reject |
| Out-of-contract whitespace | Signed value has OWS differing from client | Reject or canonicalize per unified rule |
| CR/LF/obs-fold | Header line folding or injection | Reject ambiguous input |
| Wrong tag length/encoding | Truncated signature, disallowed padding | Reject |
| Ambiguous framing | Conflicting `Content-Length` and `Transfer-Encoding` | HTTP parser/gateway rejects before business logic |
| HTTP/2 ↔ HTTP/1.1 | Proxy rebuilds framing and authority | Alters only permitted parts; canonical HMAC and routing align |
| Gateway rewrites `Host` | Backend host differs from external host | Matches audience/routing policy or rejects |
| Caller spoofs `X-Forwarded-For` | Arbitrary IP set | Does not influence trusted source IP/rate limits |
| Revoked key | Tag validly computed with revoked secret | Reject |
| Expired timestamp | Tag valid yet request stale | Reject freshness |
| Replay exact request | Resend same nonce | Subsequent attempt rejected at nonce store |
| Concurrent replay | Two instances same nonce | At most one request passes replay gate |
| Valid MAC, wrong tenant | Principal A requests tenant B's resource | Authorization rejects |

**Note on tampering tests:** A request sent a second time with the same timestamp/nonce may be rejected by the replay gate **even when the HMAC tag matches**. To prove an unsigned header does not affect the tag, compare **canonical bytes/MAC at the primitive level**; to test end-to-end, distinguish "valid HMAC" from "request accepted past replay check".

### 15.1. Golden Tests for Canonical Bytes

For the same sample request, store a test fixture with:

- Method, canonical path/query.
- Signed headers and canonical order.
- List of permitted unsigned headers.
- SHA-256 of raw body bytes.
- Complete canonical UTF-8 bytes.
- Base64URL HMAC tag using a test secret.
- Test vectors after altering individual signed/unsigned headers.

Golden tests should run on both client and verifier, catching discrepancies when HTTP libraries or gateways are upgraded.

## 16. Real-World Scenario: Signing Webhooks Through an API Gateway

A partner signs payment-status update webhooks. The gateway receives HTTPS, adds `X-Request-Id` and `traceparent`, and forwards to the backend. The backend uses `X-Key-Id` to authenticate the partner and uses the JSON body to update transactions.

### 16.1. Requirements

- The gateway may modify telemetry headers.
- The backend must detect tampering with method, path, query, JSON body, or authentication metadata.
- Internet-originated `X-Tenant-Id` must not be trusted as principal/tenant.
- `Content-Type` must be JSON per contract.
- Each signed request is accepted at most once within the timestamp window.
- No route/handler or policy may rely on headers without trusted binding.

### 16.2. Design

1. Fixed contract `HMAC-REQUEST-V1` signing method, URI, audience, `Content-Type`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and raw body digest.
2. `X-Signature` carries only the Base64URL tag, unsigned itself.
3. `User-Agent`, `X-Request-Id`, and tracing headers may change yet serve only observability; never used as idempotency key or principal.
4. Gateway validates framing/ambiguous headers, strips Internet-originated principal headers, and forwards signed fields per contract.
5. Backend verifies HMAC using secret from key registry, validates timestamp, and atomically records nonce.
6. Backend derives permitted principal/tenant from key record, handling idempotency and transaction authorization.
7. Run gateway tests proving telemetry changes do not break signatures, while tampering with `Content-Type` or body is rejected.

### 16.3. Hypothetical Incident Analysis

**Incident A:** HMAC fails after the gateway alters `User-Agent`.  
**Assessment:** If the contract truly leaves `User-Agent` unsigned, altering this header is **not the direct cause**. Compare canonical bytes, body digest, path/query, and signed headers before/after the gateway.

**Incident B:** A request with a valid HMAC executes in a different tenant.  
**Assessment:** An unprotected header such as `X-Tenant-Id`/`X-Forwarded-Host` may still affect routing/authorization. Review trust boundaries and tenant derivation sources, not just the HMAC algorithm.

**Incident C:** Proxy alters `Content-Length`, yet HMAC remains valid.  
**Assessment:** This can be normal if final body bytes seen by verifier and handler remain unchanged. Still ensure proper HTTP framing and absence of request smuggling.

**Incident D:** Webhook retried with same signature, new `X-Request-Id`.  
**Assessment:** HMAC may still match because correlation ID is unsigned. Yet the already-used HMAC nonce must be rejected; webhook event idempotency also protects against re-delivery via a newly signed request.

## 17. Practice Exercises

### Exercise 1 — Classifying Signed/Unsigned Headers

For endpoint `POST /v1/payments`, classify `Content-Type`, `Content-Length`, `X-Key-Id`, `X-Nonce`, `User-Agent`, `Idempotency-Key`, `X-Tenant-Id`, and `X-HTTP-Method-Override`. For each header, answer: **does it affect semantics, who owns it, does it need signing, and if unsigned, what other control is needed?**

### Exercise 2 — Tampering Test

Create a signed request with unsigned `X-Request-Id` and `User-Agent`. Compute the original tag; modify these two headers then recompute canonical bytes and HMAC. Compare against modifying `Content-Type` or `X-Nonce`.

### Exercise 3 — Detecting Duplicate Headers

Configure an HTTP adapter returning both values for `X-Key-Id` if a request contains:

~~~http
X-Key-Id: partner-a-k3
x-key-id: partner-b-k1
~~~

Prove `SignedHeaderV1.read(...)` rejects instead of picking first/last value. Also test whitespace, CR/LF, and empty values.

### Exercise 4 — Gateway/HTTP Protocol

Route a request through an HTTP/2 → HTTP/1.1 gateway; compare `Host`, `:authority`, `Content-Length`, framing, and raw body bytes. Prove audience/key records still pick the right service and signed fields remain unmodified outside the contract.

### Exercise 5 — Assessing Idempotency and Authorization

A backend currently uses unsigned `X-Request-Id` to prevent duplicate transactions. Redesign it to use a signed `Idempotency-Key` or an event ID inside the signed body, backed by a server-side idempotency store. Then explain why signing `X-Tenant-Id` still does not grant client A permission to access tenant B.

## 18. Implementation Checklist

- [ ] HMAC contract is versioned, declaring the **required signed header** set and method/URI/body digest components.
- [ ] Every header is selected because it affects request semantics, not out of implementation convenience.
- [ ] Unsigned headers serve explicit purposes; self-declared data is never used for principal, permissions, or idempotency.
- [ ] `X-Signature` is treated as a tag to verify, excluded from the canonical text that produces it.
- [ ] `X-Key-Id`, timestamp, nonce, and auth-affecting protocol metadata are bound and validated.
- [ ] Signed header names are ASCII lowercase; canonical ordering and values have explicit rules, including OWS and empty values.
- [ ] Reject duplicate/ambiguous headers, CR/LF, obs-fold, and out-of-contract formats.
- [ ] `Content-Type`/`Content-Encoding` are signed or fixed/rejected if affecting parsers.
- [ ] Prevent caller-declared method-override, tenant/role/client principal headers from crossing the trust boundary.
- [ ] Message framing (`Content-Length`, `Transfer-Encoding`, HTTP/2 frames) is strictly handled by parser/gateway; body digest covers exact application bytes.
- [ ] `Host`/`:authority`, routing, and audience are bound by a trusted policy.
- [ ] Gateway strips untrusted identity/forwarded headers; secures connections and context to backend.
- [ ] Signed timestamp/nonce pair with an atomic replay store, sufficiently long TTL, and safe fail-closed store-error policy.
- [ ] Key ID resolves exact secret/algorithm/audience; rotation, revocation, and cache invalidation have procedures.
- [ ] Authorization checks principal/action/resource/tenant, never inferring permissions from request headers.
- [ ] Golden tests for signed header canonicalization and tampering tests verifying unsigned headers do not change MAC.
- [ ] End-to-end tests across real HTTP/1.1, HTTP/2, reverse proxies, API gateways, and frameworks.

## 19. Self-Check Questions

1. **Does an unsigned header mean it is HMAC-protected?** No. Only fields included in the canonical request are bound by HMAC.
2. **Does changing `User-Agent` always invalidate the signature?** No. If `User-Agent` is outside the signed set and signed fields stay unchanged, HMAC does not change.
3. **Why is `X-Signature` usually excluded from signed content?** Because it is the HMAC output; placing the output inside its own input creates a circular dependency.
4. **Should `X-Timestamp`/`X-Nonce` remain unsigned?** No, if used for freshness/replay. They must be cryptographically bound to the request.
5. **Why can `Content-Length` remain unsigned yet framing still require inspection?** Because transport/framing can change across proxies, while parser differentials can cause request smuggling.
6. **Is an unsigned `X-Request-Id` suitable as an idempotency key?** No, if its value can be altered without changing HMAC; a bound field and business store are needed.
7. **Why must `X-Forwarded-For` from the Internet never be blindly trusted?** It can be spoofed by callers; trust only configured/assured proxy chains.
8. **Can `Host` stay unsigned?** Yes in a contract with trusted audience/routing; however, changing Host must never reach another service/tenant outside verification scope.
9. **When signer and verifier sign properly yet the handler reads unsigned `X-Tenant-Id`, what is the risk?** The handler can operate on a tenant different from the authenticated identity/permissions.
10. **Is signing `X-Tenant-Id` too enough for client A to access tenant B?** No. HMAC protects the request claim; authorization decides rights on B.
11. **When a client alters an unsigned telemetry header and resends the exact request, why is it still rejected?** HMAC may match yet the duplicate nonce causes the replay gate to reject.
12. **Why is a fixed signed header list safer than a client-chosen list?** Because the server prevents clients from omitting mandatory components protecting semantics/freshness.

**Conclusion:** **Unsigned headers remain data unprotected by HMAC**, even when sitting alongside signed headers in the same HTTP request. Leave outside canonical signatures only headers serving auxiliary roles, legitimately modified in transit, or set across an independent trust boundary. Headers influencing identity, action, resource, body interpretation, replay, or idempotency must be protected, derived server-side, or rejected. Secure design rests on a **sufficiently strong signed-field contract, consistent canonicalization, controlled gateways, replay protection, key management, and independent authorization**.

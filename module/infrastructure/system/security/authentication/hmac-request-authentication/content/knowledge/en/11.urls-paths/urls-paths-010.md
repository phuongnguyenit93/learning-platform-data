# Avoiding Path Ambiguity in URLs During HMAC HTTP Request Authentication

**Path ambiguity** occurs when two HTTP processing components disagree on **which path is actually being requested**. For instance, a gateway may observe `/v1/orders/%34%32` while the backend router decodes it to `/v1/orders/42`; or a proxy strips `/../` while the HMAC verifier signs the unprocessed string. In request authentication, this is not merely a compatibility bug: if the verifier approves one path while the handler acts on another resource, security decisions may be applied to **the wrong object**.

This lesson, **Avoiding path ambiguity**, belongs to the **URLs and paths** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module contract authenticates HTTP requests using **HMAC and a shared secret**, with a canonical request binding method, URI, headers, or body; paired with signature verification, timestamp/nonce replay protection, key rotation, proxy/gateway testing, and separating authentication from authorization. This lesson adopts one guiding practical principle: **the signed path, the verified path, the authorized path, and the executed path must align semantically**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how path ambiguity arises among raw URIs, decoded paths, normalized paths, route mappings, and post-rewrite paths.
2. Recognize risks from `%2F`, `%5C`, `%2e`, `..`, multiple `/`, `;`, multi-pass percent-decoding, Unicode encodings, and ambiguous queries.
3. Define a versioned HMAC signing contract, choose a **trusted path source**, and avoid relying on data already reinterpreted by another parser.
4. Design a policy rejecting ambiguous paths (*reject noncanonical representations*) for a specific endpoint group rather than auto-fixing URIs to "make signatures pass".
5. Write a Java 17 example signing/verifying HMAC-SHA256 bound to the **raw request target** and test dangerous variants.
6. Combine path controls with nonces/timestamps, key rotation, tenant/resource authorization, and end-to-end gateway testing.

## 2. Why Can One URL Be Interpreted as Multiple Paths?

A URL typically takes the form:

```text
https://api.example.test/v1/orders/42?expand=items
\___/  \______________/ \___________/ \__________/
scheme     authority       path         query
```

In an HTTP/1.1 request sent directly to an origin server, the client normally sends an **origin-form request target**:

```http
GET /v1/orders/42?expand=items HTTP/1.1
Host: api.example.test
```

In HTTP/2 or HTTP/3, path and query for ordinary requests live in the `:path` pseudo-header, while method lives in `:method`. The client-side URL **fragment** `#section` is excluded from the HTTP request target. Path and query belong to the same request target yet must be distinguished during routing and signing.

| Concept | Example | Distinction to keep in mind |
| --- | --- | --- |
| **Raw request target** | `/v1/orders/%34%32?x=1` | URI representation per request received at verification, not arbitrarily decoded/rebuilt. |
| **Raw path** | `/v1/orders/%34%32` | Portion before `?`; percent escapes are preserved. |
| **Decoded path** | `/v1/orders/42` | A possible result after percent-decoding. Do not silently substitute for raw path. |
| **Normalized path** | `/v1/orders/42` | Possible result after dot-segment removal, `/` collapsing, or other normalization. |
| **Effective route** | `OrderController.update(42)` | Endpoint executed by the backend after matching/rewriting. |
| **Trusted original path** | Path recorded by edge before rewrite via trusted internal mechanism | Must prove provenance and integrity; never sourced from client-supplied headers. |

Here **raw** must be understood in context: the HTTP layer may have normalized before handing a value to a Java filter. An API named `getRawPath()` preserves percent escapes **within the already-constructed URI object**, without promising to restore the original request target if a proxy modified it earlier.

### Failures Caused by Processing the Same Path at Multiple Points

```mermaid
flowchart TD
    A["Client: PATCH /public/v1/orders/%34%32"] --> B["Edge listener: receives raw target"]
    B --> C["HMAC verifier: canonical path"]
    B --> D["Proxy / middleware: decode, normalize, rewrite"]
    D --> E["Backend router: effective resource"]
    C --> F{"Does verified path carry the same meaning as executed route?"}
    E --> F
    F -->|Yes| G["Proceed to nonce verification and authorization"]
    F -->|No or ambiguous| H["Reject / align contract at ingress"]
```

If the verifier signs `/public/v1/orders/%34%32` while a proxy rewrites it to `/v1/orders/42`, the transformation is **understandable and may be intentional**. However, you cannot assume safety without binding the transformation pipeline to the resource executed by the backend. The easiest design to verify is authenticating at the edge before rewriting, then passing the **authenticated principal** and controlled routing metadata to the backend.

## 3. Common Sources of Path Ambiguity

Not every alternate representation is an attack. Danger arises when verifier, WAF, gateway, router, and backend **accept or interpret representations differently**.

| Input representation | Potential disagreement | Risk |
| --- | --- | --- |
| `/v1/orders/%34%32` vs. `/v1/orders/42` | Percent-decoding turns `%34%32` into `42`. | Verifier signs raw path while another layer routes on decoded path. |
| `/v1/a%2Fb` vs. `/v1/a/b` | `%2F` can become a segment delimiter `/`. | A single-segment ID can split into two segments. |
| `/v1/a%5Cb` | `%5C` can become `\`; some components treat backslash as delimiter. | Inconsistent routing and path-traversal checks. |
| `/v1/./orders` or `/v1/x/../orders` | Dot-segment resolution. | Security rule protects one path while handler executes another. |
| `/v1/%2e%2e/admin` | Percent-encoded `..` later normalized. | Blocking raw `..` is insufficient if decoded prior to routing. |
| `/v1/%252e%252e/admin` | `%25` decodes to `%`; second decode produces `..`. | **Double decoding** bypasses single-pass inspection checks. |
| `/v1//orders/42` | One layer collapses `//`, another keeps it. | Route aliasing, prefix-rule bypass, or HMAC mismatch. |
| `/v1/orders/42/` | Some layers equate trailing slash with slash-less path. | Same resource gets multiple byte-distinct spellings. |
| `/v1/orders/42;role=admin` | Frameworks with path/matrix parameter rules strip after `;`. | Checked path differs from handler path. |
| `/V1/orders/42` | Paths are usually case-sensitive; some routers/languages are not. | Inconsistent allowlist policies. |
| Multiple Unicode representations | Visually identical characters differ in bytes or normalization form. | Client/server canonical bytes diverge; logs and reviews mislead. |
| Repeated query parameters, e.g., `?role=user&role=admin` | Parsers pick first/last/all while verifier signs a map or raw query. | Value used by backend may differ from value checked. |

**Distinguish two failure modes:**

- **Signature mismatch (*false negative*):** client and server hold the same secret, yet HMAC is computed over two byte-different strings due to rewrites. This is an integration bug causing valid requests to fail.
- **Security semantic mismatch:** verifier approves/permits one resource, while the handler acts on another resource post-decoding/normalization. Even when HMAC verifies on the verifier's chosen string, the access decision can be wrong. This does not mean HMAC is cryptographically broken; **the signing contract or trust boundary is at fault**.

### 3.1. Encoded Slashes and Backslashes

`/files/team%2Fadmin` can be interpreted as a single ID `team/admin` in **one** path segment, or as two segments `team` and `admin` after decoding. If a system authorizes directory access by path segment, those two interpretations select different resources. Likewise, `%5C` is dangerous whenever a layer accepts `\` as a delimiter.

For APIs that do not need slashes inside IDs, the simplest policy is to **reject encoded slashes/backslashes in paths** and test to ensure rejection runs **before decoding erases the distinction**.

### 3.2. Dot-Segments and Double Decoding

Examples:

```text
/v1/orders/../admin
/v1/orders/%2e%2e/admin
/v1/orders/%252e%252e/admin
```

Passing through varying decode/normalize stages, these can reach routes other than what the verifier checked. Never handle this by "decoding again while `%` remains" or blindly calling `normalize()` and verifying the new path. For endpoints needing none of these forms, **reject immediately at a trusted point**—it is safe and easy to test.

### 3.3. Separators, Matrix Parameters, and Trailing Slashes

Some containers/frameworks optionally strip `;...` or merge `//`; some routers redirect trailing-slash paths to slash-less forms. If these mutations run **before** or **after** the HMAC verifier inconsistently, two distinct raw requests can map to the same resource or one request can switch routes. For signed endpoints, either permit strictly one representation or define a **versioned canonicalization** enforced uniformly across all layers.

### 3.4. Unicode and Encoding

Raw URIs typically percent-encode bytes outside the literal set. The same character can have multiple Unicode representations (e.g., precomposed vs. combining marks), and filesystems, databases, or frameworks may normalize them. Paths with lookalike characters **do not necessarily share bytes**. Never judge from log rendering that HMAC signed the same resource. When API IDs can be restricted to unaccented ASCII alphanumerics, **constraining IDs to a strict alphabet** drastically shrinks the ambiguity surface.

## 4. Defensive Strategy: One Contract, One Interpretation

No default `normalizePath()` function is safe for every route. Pick a **per-resource policy** and verify it end-to-end across infrastructure.

### Strategy A — Accept Strictly the API's Canonical Path Form

Suppose an API only updates orders via:

```text
PATCH /v1/orders/{positiveDecimalId}
```

Example **strict V1** policy:

- Raw origin-form path must match **`/v1/orders/[1-9][0-9]{0,11}`**; `42` is valid, while `042` or `0` is invalid under this sample ID policy.
- This endpoint **accepts no query**, not even an empty `?`; if queries are needed, design an endpoint/version with explicit rules.
- Forbid percent escapes in paths, double slashes, dot-segments, `;`, backslashes, trailing slashes, Unicode, or absolute-form.
- Accept only exact uppercase `PATCH` with the defined media type and signed headers.
- Router/backend must use the exact validated ID without applying another decode/route rule that shifts the resource.
- Valid-intent requests using alternate spellings are **rejected**, never silently rewritten to a canonical path and passed through.

Advantages: testable with regexes, minimizes parser disagreement. Trade-off: the policy is **very narrow**, fitting only structured path endpoints. Never copy this regex blindly to every API, particularly URLs needing Unicode slugs, queries, or varied segments.

### Strategy B — Versioned Canonicalization

For APIs that must support percent-encoding, specify a **byte-by-byte** canonicalization algorithm: parsing standard, percent-escape rules, Unicode, query ordering, allowed characters, duplicate parameters, slashes, dot-segments, host, and method. Client, verifier, gateway, and backend must share **the same algorithm and routing**. Signing documentation must state:

1. **Where** the raw target comes from—before or after rewrites?
2. Whether decoding occurs, how many passes, and under what rules?
3. Which parts are normalized, and which must keep original bytes?
4. When two raw paths yield the same canonical path, **does the backend truly treat them as the same resource with identical permissions**?
5. Are ambiguous forms rejected or normalized to one form? Are full test vectors available?
6. If a path is altered in transit, should the signature fail or is that transformation part of a controlled contract?

This is harder protocol engineering than Strategy A; without a clear need, prefer **narrow route allowlists**.

## 5. How Does HMAC Protect the Path?

Let us use an illustrative signing contract **HMAC-SHA256-V1** for endpoint `PATCH /v1/orders/42`. The signature uses a registered credential's shared secret and covers the path alongside method, headers, and body digest.

| Component | V1 Rule |
| --- | --- |
| Version/audience | Fixed two lines `HMAC-SHA256-V1` and `orders-api-prod`. |
| Method | Exact `PATCH`, no automatic case folding. |
| Raw request target | Single line `/v1/orders/42` matching strict path allowlist, no query. |
| Content type | `content-type:application/json-patch+json`, strictly single-valued. |
| Update precondition | `if-match:"order-42-v7"`, signed to protect precondition. |
| Key ID | `x-key-id:partner-a-202611` to look up the ACTIVE secret. |
| Timestamp | `x-timestamp:<RFC 3339 UTC per V1>`; signed and checked for freshness. |
| Nonce | `x-nonce:<Base64URL random 128-bit>`; signed and single-use. |
| Body | `sha256:<lowercase hex SHA-256(raw body bytes)>`. |
| MAC output | Full 32-byte HMAC-SHA256, padded standard Base64 in `X-Signature: v1=...`. |
| String encoding | UTF-8, LF between lines, no trailing LF. |

Request sent by client:

```http
PATCH /v1/orders/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json-patch+json
If-Match: "order-42-v7"
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_FULL_HMAC_SHA256>

[{"op":"replace","path":"/deliveryInstructions","value":"Leave at reception"}]
```

Canonical request:

```text
HMAC-SHA256-V1
orders-api-prod
PATCH
/v1/orders/42
content-type:application/json-patch+json
if-match:"order-42-v7"
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<LOWERCASE_HEX_OF_RAW_BODY_SHA256>
```

`<...>` are placeholders, not actual signatures/digests. The client computes SHA-256 over the raw JSON Patch body, fills in the last line, and computes:

\[
\mathrm{tag} = \operatorname{HMAC}_{\mathrm{SHA256}}
  (\mathrm{sharedSecret},\ \operatorname{UTF8}(\mathrm{canonicalRequest}))
\]

The server **independently constructs** the canonical request from fields received at the verification point, looks up the shared secret by key ID, and securely compares **raw MAC bytes**. Never let clients supply a precomputed "canonical path" to trust, and never treat external `X-Original-URI` headers as signed input.

### Path Ambiguity Can Defeat the Intended Meaning of a Signature

Suppose the verifier receives a valid signature for `/v1/orders/42`. If another layer executes on `/v1/orders/43` due to a rewrite or a client-controlled path parameter sitting **outside the signed data**, the verifier proved something different from the actual action. A valid MAC **never compensates** for resource-mapping bugs. Ensure the effective route and resource ID entering authorization **match the verified canonical path semantics**.

If the backend sees only the post-rewrite raw path, a **MAC mismatch** can occur even without an attacker: client signature and backend HMAC differ in bytes. Never fix this by "trying both pre- and post-rewrite URIs until one signature matches"; establish a clear verification point or a trusted transformation contract.

## 6. Java 17: Strict Path Validation Prior to HMAC Creation

The example below selects **Strategy A** to eliminate ambiguity: the endpoint accepts only `PATCH /v1/orders/{positiveDecimalId}` with no query and no percent-encoding. The contract also mandates exact `Content-Type` and strong ETag, though **shared preconditions with the HTTP adapter must be enforced outside this class**.

The class uses Java 17, `javax.crypto.Mac`, and `MessageDigest.isEqual`. Inputs arrive from a **trusted** HTTP listener layer; it never reads raw targets from client-supplied headers.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class StrictPathHmacV1 {
    private static final String HMAC_ALGO = "HmacSHA256";
    private static final String PREFIX = "v1=";
    private static final String AUDIENCE = "orders-api-prod";
    private static final String CONTENT_TYPE = "application/json-patch+json";
    private static final Pattern RAW_TARGET =
            Pattern.compile("/v1/orders/[1-9][0-9]{0,11}");
    private static final Pattern KEY_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,80}");
    private static final Pattern STRONG_ETAG =
            Pattern.compile("\"[A-Za-z0-9._-]{1,128}\"");
    private static final Pattern UTC_SECONDS =
            Pattern.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                    + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z");

    private StrictPathHmacV1() {}

    public record SignedRequest(
            String method,
            String rawTarget,
            String contentType,
            String ifMatch,
            String keyId,
            String timestamp,
            String nonce,
            byte[] rawBody) {}

    // Policy for a single route group. No decoding or normalization.
    public static void validateRawTarget(String target) {
        if (target == null || !RAW_TARGET.matcher(target).matches()) {
            throw new IllegalArgumentException(
                    "Raw target is not an allowed canonical order route");
        }
    }

    private static void validate(SignedRequest req) {
        if (req == null || !"PATCH".equals(req.method())
                || !CONTENT_TYPE.equals(req.contentType())
                || !STRONG_ETAG.matcher(
                        req.ifMatch() == null ? "" : req.ifMatch()).matches()
                || !KEY_ID.matcher(
                        req.keyId() == null ? "" : req.keyId()).matches()
                || !UTC_SECONDS.matcher(
                        req.timestamp() == null ? "" : req.timestamp()).matches()
                || req.nonce() == null
                || req.rawBody() == null
                || req.rawBody().length > 65536) {
            throw new IllegalArgumentException("Invalid signed fields");
        }
        validateRawTarget(req.rawTarget());
        try {
            Instant.parse(req.timestamp());
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("Invalid timestamp", ex);
        }
        // Validate canonical Base64URL of exactly 16 nonce bytes.
        try {
            byte[] nonce = Base64.getUrlDecoder().decode(req.nonce());
            if (nonce.length != 16
                    || !Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(nonce).equals(req.nonce())) {
                throw new IllegalArgumentException("Invalid nonce format");
            }
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid nonce format", ex);
        }
    }

    public static byte[] canonicalBytes(SignedRequest req)
            throws GeneralSecurityException {
        validate(req);
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(req.rawBody()));
        String canonical = String.join("\n",
                "HMAC-SHA256-V1",
                AUDIENCE,
                req.method(),
                req.rawTarget(),
                "content-type:" + req.contentType(),
                "if-match:" + req.ifMatch(),
                "x-key-id:" + req.keyId(),
                "x-timestamp:" + req.timestamp(),
                "x-nonce:" + req.nonce(),
                "sha256:" + bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] mac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        // Provisioning policy, not an HMAC/JCA limitation.
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException("Credential violates key policy");
        }
        Mac mac = Mac.getInstance(HMAC_ALGO);
        mac.init(new SecretKeySpec(secret, HMAC_ALGO));
        return mac.doFinal(canonical);
    }

    public static String sign(byte[] secret, SignedRequest request)
            throws GeneralSecurityException {
        return PREFIX + Base64.getEncoder().encodeToString(
                mac(secret, canonicalBytes(request)));
    }

    public static boolean verify(
            byte[] activeSecret, SignedRequest received, String signature)
            throws GeneralSecurityException {
        if (signature == null || !signature.startsWith(PREFIX)) {
            return false;
        }
        String encoded = signature.substring(PREFIX.length());
        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(encoded);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (supplied.length != 32
                || !Base64.getEncoder().encodeToString(supplied)
                        .equals(encoded)) {
            return false;
        }
        byte[] expected = mac(activeSecret, canonicalBytes(received));
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args) throws Exception {
        // Fixed test key; never use as a production credential.
        byte[] secret = new byte[32];
        Arrays.fill(secret, (byte) 0x4a);
        byte[] body = ("[{\"op\":\"replace\",\"path\":\"/deliveryInstructions\","
                + "\"value\":\"Leave at reception\"}]")
                .getBytes(StandardCharsets.UTF_8);

        SignedRequest valid = new SignedRequest(
                "PATCH", "/v1/orders/42", CONTENT_TYPE, "\"order-42-v7\"",
                "partner-a-202611", "2026-11-28T02:00:00Z",
                "Zq8DxKtUokcwPGNj3d_yvQ", body);
        String signature = sign(secret, valid);
        if (!verify(secret, valid, signature)) {
            throw new AssertionError("Valid signed request rejected");
        }

        List<String> ambiguous = List.of(
                "/v1/orders/%34%32",
                "/v1/orders/%2e%2e/42",
                "/v1/orders/%252e%252e/42",
                "/v1//orders/42",
                "/v1/orders/../42",
                "/v1/orders/042",
                "/v1/orders/42/",
                "/v1/orders/42?expand=items",
                "/v1/orders/42;role=admin",
                "https://api.example.test/v1/orders/42");
        for (String target : ambiguous) {
            try {
                validateRawTarget(target);
                throw new AssertionError("Ambiguous route accepted: " + target);
            } catch (IllegalArgumentException expected) {
                // V1 intentionally rejects representations outside allowlist.
            }
        }

        SignedRequest otherId = new SignedRequest(
                "PATCH", "/v1/orders/43", valid.contentType(),
                valid.ifMatch(), valid.keyId(), valid.timestamp(),
                valid.nonce(), valid.rawBody());
        if (verify(secret, otherId, signature)) {
            throw new AssertionError("Signature was reused on another ID");
        }
        System.out.println("Strict raw-path HMAC checks passed");
    }
}
```

### Why Does This Implementation Avoid Common Pitfalls?

- `RAW_TARGET.matcher(target).matches()` matches **the entire** path against the allowed pattern. There is no `%xx` decoding or `URI.normalize()` call; paths with `%2F`, `%2e`, `;`, queries, or absolute URLs are rejected per endpoint policy.
- The `PATCH` method is signed verbatim. `POST`, lowercase `patch`, or another request-target cannot reuse the same signed input.
- `If-Match` is included in the MAC so a sender cannot preserve the signature while changing the version precondition. Comparing the **current strong ETag** inside the transaction remains the backend's responsibility.
- Body hash is computed from **raw bytes**, not a re-serialized JSON object.
- The HMAC key is kept as `byte[]`; HMAC-SHA256 tags are compared via `MessageDigest.isEqual`. Base64 is strictly the wire encoding of the tag.
- `nonce` must be exactly 16 bytes upon canonical Base64URL decoding, though a single request alone cannot prove true entropy. **Clients must generate nonces using a CSPRNG**, and the server must claim nonces against replays.
- The code uses `Instant.parse` solely for timestamp syntax validation; **it does not compare against current time yet**. Clock checks and nonce storage belong to the full verifier layer.

**Limitations:** the regex is a policy for **numeric-ID endpoints** and does not solve path ambiguity across all routes. If an HTTP listener already decoded/normalized before supplying `rawTarget`, the regex checks only **post-mutation** data without knowing what the client sent. Always test ingress/proxies end-to-end and ensure the backend router applies no divergent rules. This is a cryptographic core example; it omits DB, JSON Patch engine, HTTP adapter, authorization, and replay storage.

## 7. Java Web Stack: Where Does the Raw Path Come From?

Not every Java HTTP framework exposes the exact **edge raw request target prior to proxy rewrites**.

| Layer | Commonly exposed value | What to verify before trusting |
| --- | --- | --- |
| **CDN/edge listener** | Request-target in HTTP/1.1, `:path` in HTTP/2/3. | Does it decode/normalize before the auth plugin runs? |
| **Reverse proxy** | Client-facing path vs. post-rewrite upstream path. | Do prefix stripping, rewrites, `%2F` decoding, or queries alter signed bytes? |
| **Servlet container** | `HttpServletRequest.getRequestURI()` and `getQueryString()`. | Do they preserve percent escapes and original prefix? Has the container/proxy converted them? |
| **Java `URI`** | `getRawPath()` vs. `getPath()`. | `getPath()` returns the decoded path; `getRawPath()` cannot recover bytes altered by a proxy. |
| **Spring MVC/router** | Path variables, matched routes, decoded parameter maps. | These are **already-parsed** data, not a trusted source to reconstruct the contract's raw target. |

Servlet usage example, **only once the deployment verifies the container's behavior**:

```java
// request is jakarta.servlet.http.HttpServletRequest at the proper layer.
String rawPath = request.getRequestURI();
String rawQuery = request.getQueryString();
String rawTarget = rawQuery == null ? rawPath : rawPath + "?" + rawQuery;
StrictPathHmacV1.validateRawTarget(rawTarget); // V1 forbids queries.
```

If the app is deployed under a context path or a proxy strips a prefix, `request.getRequestURI()` may not correspond to the route the client signed. If decoding already occurred earlier, validation no longer proves the original raw path was valid. The right condition **is not** "the Java API has Raw in its name", but **proving byte lineage and semantics** across every layer in the actual deployment.

### Never Trust Client-Sent "Original URL" Headers

Headers such as `X-Original-URI`, `X-Rewrite-URL`, or `X-Forwarded-*` are sometimes used by proxies to pass original request details. They **are not inherently trustworthy**. Internet clients can send headers with the exact same names. If the verified path must reach the backend:

1. Gateway strips caller-supplied internal headers.
2. Gateway generates metadata strictly from the ingress data it verified.
3. The gateway–backend link is secured, and the backend accepts metadata only across that trust boundary.
4. Backend ensures the executed resource/tenant/route matches the authenticated metadata.
5. Logs and monitoring never turn unverified URI strings into proof of identity.

For sensitive endpoints, place the HMAC verifier **before semantics-altering rewrites**, or design a trusted, end-to-end-audited routing mechanism.

## 8. Authorization Must Use the Resource Actually Processed by the Backend

Suppose a client validly signs:

```http
PATCH /v1/orders/42 HTTP/1.1
```

HMAC proves the request is valid under an active credential **for the canonical request containing path `/v1/orders/42`**. Whether the client may modify order 42 is an **authorization** question.

| Layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Did the client generate a MAC from the shared secret of the right key ID over the signed data? | Valid HMAC for `PATCH /v1/orders/42`. |
| **Routing consistency** | Do verifier, router, and backend agree on the resource ID? | Handler actually modifies order **42**, not another ID post-rewrite/decode. |
| **Authorization** | Does the client have permission to update order 42 of the corresponding tenant? | May lack `orders:update` or belong to another tenant. |
| **Business validation** | Can the record be modified under business rules? | Delivered orders or mismatched ETags may be rejected. |

Never base permissions on a loose check like `path.startsWith("/v1/orders")` while letting the router decode to `/v1/orders-admin` or another route. Authorize against the **resource ID and tenant resolved by a trusted router**, ensuring alignment with the verified canonical path.

For JSON Patch `PATCH` endpoints, authorization must also inspect **data paths inside the patch document**: `/deliveryInstructions` may be allowed while `/totalAmount` is forbidden. `path` and `from` inside the payload are JSON Pointers, not HTTP URL paths; they form **a distinct parsing layer** requiring dedicated authorization rules.

## 9. Path Ambiguity, Replay Protection, and Key Rotation

**An exact path alone is still insufficient for secure authentication.** HMAC-SHA256 is deterministic: resending an identical signed request yields the same MAC. The contract should include:

- A **signed** UTC timestamp, accepted only within a window such as ±300 seconds.
- A **signed** nonce with strong random entropy, single-use per credential.
- A shared nonce store across instances with an **atomic claim** (*insert if absent*) after HMAC passes and before side effects.
- Nonce TTL spanning until the timestamp is no longer valid, plus a safety margin. With a ±5-minute window, a timestamp 5 minutes ahead can remain valid up to ~10 minutes from earliest receipt; a 5-minute TTL from receipt can be too short.
- **Fail closed** if the nonce store fails on endpoints requiring replay protection.

Key rotation is also part of the contract:

| Key ID | Logical client | Secret | Status |
| --- | --- | --- | --- |
| `partner-a-202611` | `partner-a` | Secret A | ACTIVE during overlap window. |
| `partner-a-202702` | `partner-a` | Secret B distinct from A | New ACTIVE. |
| `partner-a-202608` | `partner-a` | Revoked | REVOKED, never accepted. |

The server uses **exactly one secret** per `keyId`, never trying multiple keys when a MAC fails. Once a key is revoked, gateways/caches must reflect that promptly. Never reuse a secret across environments/audiences hoping different paths will stop cross-service replays.

Legitimate retries must generate a fresh timestamp/nonce and re-sign. For mutations with side effects, use idempotency or versioning conditions like `If-Match`. HMAC, replay prevention, and idempotency serve **three distinct purposes**.

## 10. Testing Strategy Across Proxies and Gateways

Instead of only unit-testing HMAC over hardcoded strings, send requests through the **actual HTTP listener, proxy, security filter, router, and backend** of your deployment environment.

| Test category | Input / Variant | Expected result |
| --- | --- | --- |
| Positive | `PATCH /v1/orders/42` with valid key, signature, timestamp, nonce, ETag. | Verifier computes matching MAC; router handles resource 42; authorization proceeds. |
| Encoded digit | `/v1/orders/%34%32`. | Strict V1 policy rejects non-allowlisted raw spelling. |
| Encoded slash | `/v1/orders/4%2F2`. | Rejected; never interpreted as two path segments. |
| Encoded backslash | `/v1/orders/4%5C2`. | Rejected. |
| Encoded dot | `/v1/orders/%2e%2e/42`. | Rejected. |
| Double encoding | `/v1/orders/%252e%252e/42`. | Rejected; never decode multiple times to legitimize. |
| Dot-segment | `/v1/orders/../42`. | Rejected, even if a layer could normalize it elsewhere. |
| Repeated slash | `/v1//orders/42`. | Rejected, not silently merged. |
| Trailing slash | `/v1/orders/42/`. | Rejected per V1. |
| Semicolon parameter | `/v1/orders/42;role=admin`. | Rejected; never let framework strip post-verification. |
| Query | `/v1/orders/42?x=1` or `/v1/orders/42?`. | Rejected since sample endpoint disallows queries. |
| ID alias | `/v1/orders/042`. | Rejected per canonical ID policy. |
| Absolute-form | `https://api.example.test/v1/orders/42`. | Rejected on V1 origin-form-only endpoint. |
| Wrong signature | Sign `/v1/orders/42`, send `/v1/orders/43` with same tag. | MAC mismatch; order 43 untouched. |
| Altered signed field | Keep tag, change `If-Match`, method, Content-Type, or one body byte. | Rejected via MAC mismatch or validation failure. |
| Replay | Send same `(keyId, nonce)` concurrently to two instances. | At most one request claims successfully. |
| Credential | Key REVOKED or belongs to another audience. | Rejected prior to business execution. |
| Authorization | Valid signature on order 42 while client only has access to 43. | Denied by authorization; resource untouched. |
| Proxy rewrite | Client signs path with public prefix; backend sees stripped path. | Test verifies checkpoint and route mapping; never "try both paths". |

**Signing test vectors:** store test secret, raw method, raw target, signed headers, raw body bytes, body digest, UTF-8 canonical string, raw hex MAC, and wire Base64. Never store production secrets. **Routing tests:** log (in sanitized form) both the verified canonical path and the route/resource ID chosen by the backend to catch discrepancies; never emit raw secrets or sensitive bodies into logs.

## 11. Quick Fixes That Seem Right Yet Create Vulnerabilities

| Quick fix | Why it is unsafe | Better alternative |
| --- | --- | --- |
| `URLDecoder.decode(path)` before signing to "match easily". | Can alter `%2F`, `%2e`, or `+` outside contract rules; destroys raw path. | Sign per contract and validate representations at ingress. |
| Call `URI.normalize()` then sign the new path. | Can collapse dot-segments, causing verifier and backend to diverge. | Normalize only under a proven, router-aligned canonicalization contract; never ad-hoc. |
| Decode twice "to be sure". | Enables double-encoding bypasses, turning raw paths into unintended targets. | Reject ambiguous forms; never run arbitrary repeated decoding. |
| Allow `startsWith("/v1/orders")` to guard routes. | Shared prefix can cover unintended routes. | Match exact structured routes and explicit resource IDs. |
| Let backend trust `X-Original-URI`. | External callers can spoof the header. | Accept only metadata created and protected by a trusted gateway after stripping incoming headers. |
| On MAC failure, try raw path, decoded path, and normalized path. | Destroys a single invariant signing contract; risks accepting signatures under unintended interpretations. | Pick one versioned canonical representation; reject mismatches. |
| "Valid MAC means skip route authorization." | MAC proves possession of shared secret, not resource access rights. | Authorize by principal + effective resource consistent with signed path. |

## 12. Practice Exercises

### Exercise 1 — Encoded Slash

Client signs `GET /v1/files/team%2Fadmin`; gateway treats `team%2Fadmin` as one file ID, whereas backend splits it into two segments `team/admin`. Where is the flaw?

**Answer hint:** Gateway/verifier and backend interpret the path differently. A valid signature does not ensure both target the same resource. If the API does not need encoded slashes, reject them at the trusted boundary; if it must support them, define an exact contract and consistent routing.

### Exercise 2 — Double Decoding

A system checks only that the raw path does not contain `..`, and then a proxy decodes `%252e%252e` twice. Is the initial check enough?

**Answer hint:** No. After two decodes, the string becomes `..`. Raw substring scanning is insufficient; control permitted representations and align decode counts across layers. For numeric order routes, use a strict allowlist.

### Exercise 3 — Sign One Path, Process Another

The HMAC verifier accepts `PATCH /public/v1/orders/42`, then the proxy strips `/public` and the backend processes `/v1/orders/42`. Is this always a vulnerability?

**Answer hint:** Not necessarily. A rewrite can be a trusted, fixed configuration. However, you must verify the mapping is consistent, cannot be steered by clients to other resources, and applies authorization to the right resource. Verification should sit at a clear boundary (usually pre-rewrite), never relying on spoofable client headers.

### Exercise 4 — Is `getRawPath` Enough?

A developer calls `URI.getRawPath()` on a URL built by a framework **behind a proxy** and claims it is the original path sent by the client. Is that guaranteed?

**Answer hint:** No. `getRawPath()` preserves escapes in the **existing URI object**, without recovering data decoded/rewritten upstream. Identify the raw-target source at a trusted HTTP listener and run integration tests.

### Exercise 5 — HMAC and Tenant Permissions

A client holding a valid secret for tenant B sends a validly signed `PATCH /v1/orders/42`, while order 42 belongs to tenant A. May this be allowed?

**Answer hint:** No. HMAC authenticates the client request and protects the signed path; it does not grant permission to modify tenant A's data. The server must check the principal, tenant, and actual resource ID, never trusting an unverified key ID or route alias.

## 13. Deployment Checklist

Before shipping an HMAC-protected endpoint to production, confirm:

- [ ] A **versioned request target** is defined: origin-form or another form; path/query; percent-encoding, duplicate query, and Unicode rules.
- [ ] A unified **route allowlist or canonicalization contract** spans client, verifier, gateway, router, and backend.
- [ ] You know the exact **raw-target capture point before any impactful rewrites**, verified with real requests.
- [ ] Ambiguous representations (encoded slashes, backslashes, dot-segments, double encoding, semicolons, repeated slashes, etc.) are rejected or handled under proven rules.
- [ ] Client-sent `X-Original-URI`, `X-Forwarded-*`, or principal headers are never trusted.
- [ ] Canonical request signs method, raw target, impactful headers, body digest, audience, timestamp, and nonce under a single version.
- [ ] MAC is computed using the secret for an ACTIVE `keyId`; full-byte tag validated and compared safely.
- [ ] Shared nonce store uses atomic claims with retention spanning the timestamp window; nonce-store failures fail closed.
- [ ] Key rotation, revocation, and appropriate audit metadata exist without leaking shared secrets.
- [ ] Backend authorizes on the **executed resource/tenant aligned with the verified path** before running business logic.
- [ ] Tested simultaneously across HTTP/1.1, HTTP/2, gateway, reverse proxy, servlet/framework, router, and real backend.

## 14. Summary

**Avoiding path ambiguity does not mean normalizing URLs as aggressively as possible; it means never letting distinct security components interpret one path as multiple resources.** For HMAC HTTP request authentication, the safe design is to **specify exact signed bytes, accept one trusted representation or versioned canonicalization, and bind executed route semantics to the verified path**.

Examples like `/v1/orders/42` with numeric IDs can use strict allowlists to eliminate most ambiguous paths. More complex APIs need canonical URI contracts, cross-gateway tests, and explicit routing policies. Even when HMAC matches, systems still need timestamps/nonces against replays, key rotation for shared secrets, and **separate authorization** for the resolved resource.

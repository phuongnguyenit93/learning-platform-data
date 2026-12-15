# Trailing Slash

A **trailing slash** is a forward slash `/` appearing **at the very end of the path portion** of a URL, such as `/v1/orders/`. It may look minor, but in HMAC HTTP request authentication it can determine **which byte sequence is signed**, which handler the router maps the request to, and whether a gateway redirects or rewrites the request.

The following two URLs may be served identically by an application, or they may represent two different resources:

~~~text
https://api.example.test/v1/orders
https://api.example.test/v1/orders/
~~~

Never assume they are equivalent by default. In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client and server use a shared secret to generate and verify signatures over a **canonical request**, typically including method, URI/path, query, signed headers, and/or body digest. Therefore, how trailing slashes are handled is an explicit decision in the **signing contract**, directly tied to proxies/gateways, timestamps/nonces for replay protection, key rotation, and authorization checks.

> **Principle:** Treat `/orders` and `/orders/` as equivalent only when the entire system—from the signing/verification point to the router and authorizer—**genuinely defines them as the exact same resource and operation**. If you cannot guarantee that, preserve the slash in the signature or reject one form.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Identify a trailing slash in the **path**, distinguishing it from query strings, scheme, authority, and the root path.
2. Explain why `/v1/orders` and `/v1/orders/` can produce different HMAC signatures.
3. Compare three policies: **preserve exact**, **allow only one form**, and **normalize to one form**.
4. Design a versioned canonical path rule along with an acceptance/rejection table.
5. Analyze how redirects, HTTP methods, API gateways, and framework routing affect signed requests.
6. Write Java 17 code to validate paths and feed the result into an HMAC canonical request.
7. Design tests from client through gateway/verifier/router and distinguish signature failures, replay errors, and authorization failures.

## 2. Which Part of a URL Contains a Trailing Slash?

Consider:

~~~http
GET /v1/orders/?status=open HTTP/1.1
Host: api.example.test
~~~

Corresponding components:

| Component | Value | Contains a trailing slash? |
| --- | --- | --- |
| Method | `GET` | No |
| Authority | `api.example.test` | No |
| Path | `/v1/orders/` | **Yes**, the last character of the path is `/` |
| Query | `status=open` | No, separated after `?` |
| Fragment | Not present in request-target | No |

In `https://api.example.test/v1/orders/?status=open`, the `/` **preceding `?`** is the trailing slash. If the query contains a value like `next=/checkout/`, the final slash of that *query value* is not a trailing slash of the path.

### 2.1. The Root Path Is a Special Case

The root path `/` consists of a single slash:

~~~text
/               -> valid root path
/v1/orders      -> no trailing slash
/v1/orders/     -> has trailing slash
/v1/orders//    -> has repeated trailing slashes
~~~

Do not mechanically apply "strip trailing slash" to `/`, as that yields an empty string. An empty path and the root path must not be swapped arbitrarily without explicit rules at the HTTP boundary.

In HTTP, the request-target is commonly **origin-form** containing an absolute path plus query, e.g., `GET /v1/orders/?x=1 HTTP/1.1`. A proxy may receive absolute-form containing scheme and authority. HTTP/2 uses `:path`. All of these must map consistently to **separate path and query** components prior to HMAC.

### 2.2. One Slash Changes the Signed Bytes

If a canonical request signs the path directly, two messages containing:

~~~text
GET
/v1/orders
~~~

and:

~~~text
GET
/v1/orders/
~~~

differ by **one ASCII byte `0x2F`** at the end of the path line. With the same key, identical remaining data, and HMAC-SHA256, the expected tags differ completely. If a client signs a request with a trailing slash while the server strips it before verification, the signature usually fails.

The goal of canonicalization is not to force two tags to match at all costs, but to **specify unambiguously which bytes matter** to the protocol and router.

## 3. Why Can Two Paths Represent Different Resources?

URI syntax and routing rules are related yet distinct layers. URI standards do not compel every application to treat `/orders` and `/orders/` identically. Depending on the framework/configuration:

| Request path | How an application might handle it |
| --- | --- |
| `/v1/orders` | Orders collection handler |
| `/v1/orders/` | Same handler, a different handler, a redirect, or 404 |
| `/v1/orders/42` | Handler for order ID 42 |
| `/v1/orders/42/` | Same resource, 404, or a different route |
| `/v1/orders//` | Rejected, slashes collapsed, or matches a different path |

For example, a framework might route `/v1/orders` to the collection and `/v1/orders/` to another endpoint (or 404). If a verifier strips trailing slashes while the router distinguishes the two paths, a signature for `/v1/orders` could be accepted on a request targeting `/v1/orders/` when other fields match.

A critical risk is a **parser differential**: verifier and router operate on two different path representations. HMAC verification can succeed on the normalized representation while the handler executes against the raw path, causing unexpected behavior.

### 3.1. Do Not Rely on "Browsers Usually Auto-Fix It"

HTTP clients, frameworks, or reverse proxies sometimes add or strip slashes, issue redirects, or follow redirects automatically. That behavior is **not** a uniform cryptographic contract. When signing HTTP requests, automatic transformations can break HMAC or generate a new request with a different method or body.

Verify actual behavior on the **exact versions of gateway, HTTP client, and framework** your system uses.

## 4. Three Policies for Handling Trailing Slashes

### 4.1. Policy A: Preserve Exact and Distinguish

The contract states:

~~~text
canonicalPath("/v1/orders")  = "/v1/orders"
canonicalPath("/v1/orders/") = "/v1/orders/"
~~~

The trailing slash **is part of the signed bytes**. The two requests must be signed separately. This policy fits APIs that intentionally support both forms, provided the router and authorizer interpret them consistently with the contract.

Its strength is preserving paths unmodified prior to signing, minimizing divergence between sent and verified data. On the other hand, clients must sign the exact URL sent, and gateways cannot arbitrarily add or drop slashes.

### 4.2. Policy B: Allow Only One Form

The contract allows **root `/`**, while all other paths **must not end with `/`**:

~~~text
/v1/orders   -> accepted
/v1/orders/  -> rejected
/            -> accepted
~~~

Clients must call the canonical URL. The verifier **rejects** malformed input instead of fixing it. This is straightforward and easy to audit for server-to-server APIs where clients and endpoint documentation are well controlled.

You can pick the inverse convention—requiring a trailing slash on a set of routes—as long as root and resource/endpoint naming remain consistent.

### 4.3. Policy C: Controlled Equivalence Normalization

Another contract might declare:

~~~text
canonicalPath("/v1/orders")  = "/v1/orders"
canonicalPath("/v1/orders/") = "/v1/orders"
canonicalPath("/")           = "/"
~~~

This choice comes with a strict condition: **verifier, router, gateway, and authorizer must treat both requests as the same operation on the same resource**. No distinct endpoint or differing scope may exist based on the trailing slash.

Importantly, if both paths normalize to the same HMAC string, **a signature can be reused across both path representations**. This is safe only if treating them as equivalent is an intentional protocol decision honored by every layer.

### 4.4. Comparison Table

| Policy | `/orders` | `/orders/` | Risks to manage |
| --- | --- | --- | --- |
| A. Preserve exact | Signed verbatim | Signed verbatim, different tag | Client/gateway must preserve exact bytes |
| B. Reject trailing slash | Accepted | Rejected | Clients must call the exact canonical URL |
| C. Normalize equivalent | Signed as `/orders` | Signed as `/orders` | Must prove router/handler/permissions are genuinely equivalent |

**Practical recommendation for this lesson:** Choose policy **B**, rejecting trailing slashes except root, because it clearly demonstrates a validator that never mutates requests on the fly. If compatibility forces a project to support both forms, use A or C backed by tests confirming end-to-end behavior.

## 5. A Concrete Canonical Path Contract: NoTrailingSlashV1

To keep the Java example and tests clear, assume the API uses only technical IDs made of **unreserved** ASCII characters. Definition:

1. Path must begin with `/`; root `/` is accepted.
2. Segments must not be empty; reject `//`.
3. Whole segments `.` or `..` are rejected.
4. Segments contain only `A-Z`, `a-z`, `0-9`, `-`, `.`, `_`, `~`.
5. For **non-root** paths, if the final character is `/`, **reject**.
6. **Reject all percent escapes (`%HH`)** in V1. This API does not need encoded slashes, Unicode paths, or escaped dots; those requirements demand a separate contract.
7. Reject backslashes, `;`, spaces, control characters, query marker `?`, fragment marker `#`, and non-ASCII characters.
8. Preserve letter casing.
9. Example maximum path length is **2,048 bytes**, checked before signing.
10. Canonical path = **the exact validated path**, never running `stripTrailingSlash` and silently accepting.

### 5.1. Input Decision Table

| Raw path | V1 | Explanation |
| --- | --- | --- |
| `/` | Accepted | Root is the exception |
| `/v1/orders` | Accepted | Single slash separating segments |
| `/v1/orders/42` | Accepted | Valid structure |
| `/v1/files/report.v2` | Accepted | Dots inside a segment |
| `/v1/orders/` | **Rejected** | Contains trailing slash |
| `/v1/orders/42/` | **Rejected** | Contains trailing slash |
| `/v1/orders//` | **Rejected** | Repeated slashes |
| `//` | **Rejected** | Not a valid root |
| `/v1//orders` | Rejected | Empty segment |
| `/v1/./orders` | Rejected | Dot segment |
| `/v1/../admin` | Rejected | Parent segment |
| `/v1/%2Forders` | Rejected | Percent-encoding unsupported |
| `/v1/%2E%2E/admin` | Rejected | Encoded dot |
| `/v1/orders?x=1` | Rejected if entire string is passed to validator | Query must be split off separately |
| `/V1/Orders` | Syntactically accepted | Casing preserved untouched |
| `/v1/đơn-hàng` | Rejected | Unicode path outside V1 scope |

V1 is an **illustrative contract**, not a general Internet URL standard. An application needing Unicode, percent-encoding, or trailing-slash paths can adopt a different protocol version with matching tests.

## 6. Java 17: Validator That Never Auto-Strips Trailing Slashes

The Java example uses a regex to admit only one canonical path form. The regex allows only ASCII characters; segment checking rules out `.` and `..`.

~~~java
import java.util.regex.Pattern;

public final class NoTrailingSlashPathV1 {
    // "/" or unreserved ASCII segments separated by a single "/".
    private static final Pattern CANONICAL =
            Pattern.compile("/|/[A-Za-z0-9._~-]+(?:/[A-Za-z0-9._~-]+)*");

    private static final int MAX_PATH_BYTES = 2048;

    private NoTrailingSlashPathV1() {}

    /**
     * Input is raw path already split from query at a trusted HTTP adapter.
     * Never pass decoded/normalized route variables.
     */
    public static String validate(String rawPath) {
        if (rawPath == null
                || rawPath.length() > MAX_PATH_BYTES
                || !CANONICAL.matcher(rawPath).matches()) {
            throw new IllegalArgumentException("Invalid canonical path");
        }

        if (!rawPath.equals("/")) {
            String[] segments = rawPath.substring(1).split("/", -1);
            for (String segment : segments) {
                if (segment.equals(".") || segment.equals("..")) {
                    throw new IllegalArgumentException("Invalid canonical path");
                }
            }
        }

        // Because only ASCII is allowed, char count equals UTF-8 byte count.
        return rawPath;
    }
}
~~~

The following calls illustrate its behavior:

~~~java
NoTrailingSlashPathV1.validate("/");               // "/"
NoTrailingSlashPathV1.validate("/v1/orders");      // "/v1/orders"
NoTrailingSlashPathV1.validate("/files/report.v2"); // valid

// All throw IllegalArgumentException:
NoTrailingSlashPathV1.validate("/v1/orders/");
NoTrailingSlashPathV1.validate("/v1//orders");
NoTrailingSlashPathV1.validate("/v1/../admin");
NoTrailingSlashPathV1.validate("/v1/%2Forders");
NoTrailingSlashPathV1.validate("/v1/đơn-hàng");
~~~

Never replace validation with:

~~~java
// EXAMPLE TO AVOID FOR THIS CONTRACT:
String canonical = rawPath.endsWith("/")
        ? rawPath.substring(0, rawPath.length() - 1)
        : rawPath;
~~~

That truncation can turn root `/` into an empty string, mask out-of-contract client paths, and diverge from the router. Under Policy B, the right behavior is to **reject requests containing a trailing slash outside root**.

### 6.1. Java URI and Servlet Must Be Verified at the Boundary

On a URI object, `getRawPath()` differs from `getPath()`: the former preserves percent-encoding, while the latter returns the decoded form. With Servlets:

~~~java
// Illustrative, once the gateway is configured per contract.
String rawPath = request.getRequestURI();
String canonicalPath = NoTrailingSlashPathV1.validate(rawPath);
String rawQuery = request.getQueryString(); // canonicalize separately
~~~

`getRequestURI()` excludes the query, yet it may still reflect a **proxy-rewritten** path or include a context path. Before picking an API as the signature input source, test your actual gateway/container configuration.

If an HTTP adapter already stripped the trailing slash before the validator runs, the validator has no way to tell that the client originally sent `/orders/`. Move validation up to the gateway, or change how paths are forwarded so data at the verification boundary is explicitly defined.

## 7. Incorporating Trailing Slashes into the Canonical HMAC Request

Suppose the `HMAC-REQUEST-V1` signing contract uses HMAC-SHA256 with a shared secret and these lines:

~~~text
HMAC-REQUEST-V1
<HTTP_METHOD>
<CANONICAL_PATH>
<CANONICAL_QUERY>
audience:<SERVICE_ID>
content-type:<CONTENT_TYPE>
x-key-id:<KEY_ID>
x-timestamp:<UNIX_SECONDS>
x-nonce:<NONCE>
body-sha256:<LOWERCASE_SHA256_HEX>
~~~

Lines are joined with **LF** (`\n`), no trailing LF; everything is UTF-8 encoded. Inputs must be validated to contain no CR/LF breaking the structure. The `X-Signature` header is the HMAC output and is excluded from the canonical bytes.

### 7.1. Sample Request

~~~http
POST /v1/orders?source=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <base64url-hmac-sha256>

{"orderId":"order-42","status":"paid"}
~~~

Components:

~~~text
method:          POST
canonical path:  /v1/orders
canonical query: source=partner
audience:        orders-api
body digest:     SHA-256(raw JSON bytes)
~~~

Canonical request, after substituting the actual hash:

~~~text
HMAC-REQUEST-V1
POST
/v1/orders
source=partner
audience:orders-api
content-type:application/json
x-key-id:partner-a-k3
x-timestamp:1790000000
x-nonce:6bfb21974a08417199273b09ca49a3ec
body-sha256:<64-hex-characters>
~~~

`<64-hex-characters>` is a placeholder and must be replaced by the real digest of the **exact body bytes transmitted over HTTP**. The client computes:

~~~text
canonicalBytes = UTF8(canonicalRequest)
tag = HMAC-SHA256(K_mac_for_partner_a_k3, canonicalBytes)
X-Signature = Base64URLWithoutPadding(tag)
~~~

Under the **NoTrailingSlashV1** contract, `POST /v1/orders/` is rejected prior to signature verification. Do not silently rewrite it to `/v1/orders`.

### 7.2. If Choosing the Preserve Exact Policy

Another contract can permit both paths, preserving and signing them verbatim:

~~~text
POST
/v1/orders

POST
/v1/orders/
~~~

The two canonical requests differ in path and therefore cannot share a tag. If a client switches URLs from one form to the other, it must **generate a fresh signature** for the exact final path.

### 7.3. If Choosing the Normalize Equivalent Policy

If the system has verified that two paths are **completely equivalent in routing and permissions**, the contract may allow canonicalizing both to the same path. In that case, you must:

1. Document the exact scope considered equivalent.
2. Ensure verifier and router make identical equivalence decisions.
3. Never use this rule to mask `//`, `..`, or encoded slashes outside the contract.
4. Test that toggling the slash never directs requests to a different route, tenant, or handler.
5. Version the canonicalization in the protocol to avoid breaking changes unbeknownst to clients.

Never adopt normalization merely to "reduce signature errors" without verifying route semantics.

## 8. Java Example: Signing and Verifying with V1 Paths

The code below shows how to use a validated path to build canonical bytes and compute a tag. This is a **primitive helper**, not a complete HTTP security filter:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedOrderRequest {
    private SignedOrderRequest() {}

    public static byte[] canonicalBytes(
            String method,
            String rawPath,
            String canonicalQuery,
            String contentType,
            String keyId,
            long timestamp,
            String nonce,
            byte[] rawBody) throws GeneralSecurityException {

        String canonicalPath = NoTrailingSlashPathV1.validate(rawPath);
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(rawBody));

        // Parameters outside path must be validated/encoded in a separate layer.
        String canonical = String.join("\n",
                "HMAC-REQUEST-V1",
                method,
                canonicalPath,
                canonicalQuery,
                "audience:orders-api",
                "content-type:" + contentType,
                "x-key-id:" + keyId,
                "x-timestamp:" + timestamp,
                "x-nonce:" + nonce,
                "body-sha256:" + bodyHash);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static String sign(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));

        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(mac.doFinal(canonicalBytes));
    }

    public static boolean verify(
            byte[] secret, byte[] canonicalBytes, String signature)
            throws GeneralSecurityException {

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

**Intentional limitations of the example:**

- `canonicalQuery`, `method`, `contentType`, `keyId`, and `nonce` must already be validated/canonicalized without CR/LF or ambiguous bytes before concatenation.
- No key registry: the server must look up the secret by **the active key ID**, never accepting it from the HTTP request.
- No timestamp checks, nonce store, access control, body size limits, HTTP parser, or proxy handling yet.
- `verify` checks only the MAC; never allow business handlers to run until **freshness, replay, and authorization** complete.
- Body hashing must use the exact raw bytes sent/received at the defined signing boundary; never parse and re-serialize JSON arbitrarily.

## 9. Redirects and Trailing Slashes: A Common Failure Point

Many web frameworks and servers return redirects from `/orders` to `/orders/` or vice versa to standardize URLs. While convenient for browsers, this heavily impacts signed HTTP requests.

~~~mermaid
sequenceDiagram
    participant C as Signed HTTP Client
    participant G as Gateway / Router
    participant V as HMAC Verifier

    C->>G: POST /v1/orders/ + signature over path with slash
    G-->>C: Redirect to /v1/orders
    C->>V: New request to /v1/orders
    Note over C,V: Must re-sign with new method/path/body/metadata
    V->>V: HMAC + timestamp/nonce + authorization
~~~

### 9.1. A Redirect Creates a New Request

A client may automatically follow a redirect and send **a different HTTP request**. If the original request signed `/v1/orders/` while the new request targets `/v1/orders`, the old signature is no longer valid under preserve-exact policies.

If an application relies on redirects as part of its protocol, the client should **determine the final destination URL, generate fresh timestamp/nonce values, and re-sign the new request**. Never simply forward the old signature, especially when the request has a body or points to another authority.

### 9.2. HTTP Status Codes Can Affect Method/Body

| Redirect | Critical semantics for signed requests |
| --- | --- |
| `301` / `302` | Some clients change `POST` to `GET` when following; verify exact client behavior |
| `303` | Typically transitions to `GET` for the subsequent request |
| `307` / `308` | Defined to preserve the HTTP method on redirect; resending the body depends on client capability and policy |

Even when the method is preserved, the **changed URL path** still requires a valid signature for the destination request. For payment `POST` requests, automatically retrying after a redirect can even cause **duplicate business operations** if the initial request was already processed.

### 9.3. Never Forward Credentials Arbitrarily to Another Destination

If redirected to a different host/scheme, the client must control whether `Authorization`, `X-Key-Id`, and `X-Signature` are sent to the new target. Never follow redirects to an untrusted origin with credentials or sensitive payloads. HMAC does not encrypt the body; HTTPS/TLS is still required to protect the connection.

For server-to-server APIs, a clean practice is to **never rely on redirects to fix trailing slashes**. Clients call the canonical URL and sign that exact request. For out-of-contract requests, the verifier can reject explicitly instead of redirecting before/after authentication in hard-to-control ways.

## 10. Proxies/Gateways: Are the Signed and Processed Requests Identical?

~~~mermaid
flowchart LR
    C[Client] --> G[Reverse proxy / API gateway]
    G --> V[HMAC verifier]
    V --> R[Router]
    R --> H[Business handler]
~~~

Common transformations:

- Proxy automatically adds or strips a trailing slash.
- Proxy strips a `/public` or `/api` prefix.
- Framework redirects to a slashed route by default.
- Proxy collapses `//` or resolves dot segments.
- Load balancer routes to another instance with a different router configuration.
- Client auto-follows a redirect and sends a different method/body from the original request.

### 10.1. Verifying at the Gateway

The gateway can verify the **original path at the edge**, then perform a controlled rewrite before forwarding to the backend. This requires:

1. Verifying HMAC on the canonical path specified by the contract.
2. Ensuring the external path → internal route mapping is unique and cannot be manipulated by callers.
3. Passing the authenticated principal over a trusted internal connection; stripping caller-claimed principal headers.
4. Preventing direct access to the backend that bypasses gateway checks.
5. Testing method, body, query, path, and authorization with slash variants.

### 10.2. Verifying at the Backend

If the verifier lives in the backend, the proxy must preserve the contract representation or provide an unambiguous mapping. For example:

~~~text
Client calls:      /public/v1/orders/
Gateway forwards:  /v1/orders
Verifier receives: /v1/orders
~~~

If the contract requires signing the external path, the backend cannot deduce the original path from the rewritten path alone. Never trust `X-Original-URI` or `X-Forwarded-Prefix` from the Internet; use only metadata set by a trusted proxy after stripping caller-supplied values and securing the internal channel.

### 10.3. Risk of Divergence Between Verifier and Router

Suppose the verifier calls `removeTrailingSlash` before signing, while the router exposes:

~~~text
POST /v1/orders   -> create order
POST /v1/orders/  -> legacy admin endpoint
~~~

Then **the same canonical path can lead to two different actions**. If the second handler holds different privileges, this represents a broken authentication boundary. Fix the path policy, eliminate ambiguous routes, or verify against the exact form the router executes. Never choose normalization Policy C when two routes genuinely differ in semantics.

## 11. Trailing Slashes, Timestamp/Nonce, and Key Rotation

### 11.1. A Valid Signature Does Not Prevent Replay

Even with a spotless canonical path, an attacker can replay **the exact signed request**. Therefore, the HMAC contract should sign `X-Timestamp` and `X-Nonce`. The verifier:

1. Checks the timestamp against the permitted window.
2. Reconstructs the canonical request and compares HMAC with the right key.
3. **Only after the MAC is valid**, records the nonce via atomic put-if-absent in a store shared across instances.
4. Rejects previously seen nonces; the nonce TTL must span the entire period during which the timestamp remains acceptable.
5. Applies a fail-closed policy for sensitive APIs if the nonce store loses connectivity.

A client that hits a redirect and re-signs a new request must use a **fresh nonce**; if the earlier attempt already passed the replay gate, reusing the nonce will fail. For payments, business idempotency remains necessary even when the new request carries a fresh nonce.

### 11.2. Key Rotation and Protocol Version

A client might own:

~~~text
keyId: partner-a-k2 -> secret v2, RETIRING
keyId: partner-a-k3 -> secret v3, ACTIVE
~~~

Each request declares `keyId`, which is HMAC-signed alongside the other contract fields. The server looks up the key record, verifies status/algorithm/audience, and retrieves the right secret. Rotating secrets **does not alter how trailing slashes are handled**.

If the system changes canonicalization from Policy A to B or C, **version the signing contract** and track which key/protocol versions remain accepted. Never opportunistically try adding/removing slashes across multiple keys until a tag happens to match.

### 11.3. Authentication Does Not Replace Authorization

For example, client A validly signs:

~~~http
DELETE /v1/tenants/tenant-B/orders/42 HTTP/1.1
X-Key-Id: tenant-A-client-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <valid-hmac-tag>
~~~

The path lacks a trailing slash and the HMAC can verify cleanly. Yet a principal bound to tenant A does not automatically gain permission to delete an order owned by tenant B. **Authorization must check the principal, action, tenant, and actual resource selected by the router.**

Even if `/v1/tenants/tenant-B/orders/42/` is normalized to the slash-less form, that normalization does not change client A's permissions.

## 12. Trailing Slash Test Matrix

The test suite must inspect **the same set of paths at three points**: signer/client, verifier, and post-gateway router/handler.

| Test case | Request or scenario | Expected result under NoTrailingSlashV1 |
| --- | --- | --- |
| Root | `GET /` | Syntactically valid path |
| Standard collection | `GET /v1/orders` | Syntactically valid |
| Standard item | `GET /v1/orders/42` | Syntactically valid |
| Collection trailing slash | `GET /v1/orders/` | Rejected |
| Item trailing slash | `GET /v1/orders/42/` | Rejected |
| Repeated trailing slash | `GET /v1/orders//` | Rejected |
| Repeated middle slash | `GET /v1//orders` | Rejected |
| Double slash as root | `GET //` | Rejected |
| Empty path | Missing path per app format | Adapter handles/rejects per contract before HMAC |
| Dot segment | `/v1/./orders` | Rejected |
| Parent segment | `/v1/../admin` | Rejected |
| Encoded slash | `/v1/files/a%2Fb` | Rejected in V1 |
| Unicode | `/v1/đơn-hàng` | Rejected in V1 |
| Different casing | `/V1/Orders` | Preserved verbatim; router resolves route |
| Long path | Over 2,048 ASCII bytes | Rejected before HMAC |
| Separate query | `/v1/orders?status=open` | Valid canonical path is `/v1/orders`; query signed separately |
| Query with trailing slash | `/v1/orders?next=/done/` | Path has no trailing slash; slash belongs to query value |
| Alter slash after signing | Sign `/v1/orders`, send `/v1/orders/` | Rejected under V1; preserve-exact yields wrong HMAC |
| Alter method | Sign `POST`, send `GET` | Wrong HMAC if method is signed |
| Alter body | Keep tag, change raw JSON body | Wrong HMAC if body digest is signed |
| Bad signature header | Empty tag or invalid Base64URL | Rejected |
| Stale timestamp | Valid signature but expired | Rejected on freshness |
| Replay | Two requests with same nonce | Subsequent request rejected |
| Concurrent replay | Two nodes receive same nonce | At most one request passes atomic replay gate |
| Revoked key | Valid signature under revoked old secret | Rejected |
| Gateway strips slash | Client sends `/orders/`, backend gets `/orders` | Test verifies boundary rejected invalid form or new contract maps clearly |
| Redirect 301/302 | `POST /orders/` auto-followed | Check whether method/body changed and require re-signing |
| Redirect 307/308 | Redirect preserves method | Even if method stays, new target path must be properly signed |
| Cross-origin redirect | Client sent to another host | Do not forward credentials to untrusted origin |
| Verifier/router divergence | Verifier strips slash while router distinguishes | Must detect and fix; never allow two meanings under one MAC |
| Valid MAC, wrong tenant | Client A accesses tenant B resource | Rejected by authorization |

### 12.1. Pairwise Differential Tests

Run these pairs:

~~~text
/a/b   vs /a/b/
/a/b   vs /a//b
/      vs //
/a     vs /a/.
/a     vs /a/%2E
/a/b   vs /a%2Fb
/a/b   vs /A/b
~~~

For V1, variants with non-root trailing slashes, repeated slashes, or `%` must be rejected. For preserve-exact or normalize-equivalent, each pair needs explicit rules and verification of **the path reaching the final handler**.

### 12.2. Do Not Rely Only on Canonicalizer Unit Tests

A Java unit test sees only the `rawPath` string passed into it. Integration tests must send HTTP requests through:

~~~text
Client -> WAF -> Gateway -> HTTP parser -> Verifier -> Router -> Handler
~~~

In a controlled test environment, compare the **raw request-target**, post-gateway path, canonical bytes at the verifier, selected handler, and actual resource ID. Never log shared secrets or sensitive data to debug HMAC.

## 13. Real-World Scenario: Order Creation and Automatic Redirect

A partner calls:

~~~http
POST /partner/orders/ HTTP/1.1
Host: api.example.test
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <hmac-over-path-with-slash>
Content-Type: application/json

{"orderId":"order-42"}
~~~

The gateway has a rule that redirects to `/partner/orders`. The HTTP client automatically follows the redirect and **reuses the old signature**.

When the backend verifies, the canonical path string is `/partner/orders` whereas the signature was computed over `/partner/orders/`: the tags do not match. If the client also changes the method due to the redirect, the canonical method differs too.

Systematic fix:

1. Publish `/partner/orders` as the official URL in client documentation.
2. Enforce NoTrailingSlashV1 at the boundary before requests are auto-normalized.
3. Clients sign the **URL that will actually be transmitted**, disabling uncontrolled automatic redirects on signed requests.
4. If redirects must be supported, clients handle the redirect as a **new request**, verify origin/method/body, generate a fresh timestamp/nonce, and re-sign.
5. Backend enforces replay protection, principal checks, order-creation authorization, and idempotency on `orderId`.

Not all signature errors stem from wrong secrets or HMAC algorithms. In this case, the root cause lies in the **URL/path protocol between client and gateway**.

## 14. Common Mistakes

### 14.1. "Trailing slashes are just a URL cosmetic detail"

In HTTP request signing, a slash is a path byte; if signed, altering it changes the tag. **An explicit byte contract is required.**

### 14.2. "Just trim slashes before computing HMAC"

This works only if the server **intentionally defines the two paths as equivalent** and the router/authorizer treats them identically. If the two paths map to different handlers, normalization introduces security ambiguity.

### 14.3. "Automatic redirects solve canonicalization"

Redirects spawn new requests; method, body, authority, and URL can all change. For signed requests, re-signing, nonces, idempotency, and credential forwarding must all be controlled.

### 14.4. "The gateway fixed the path so the backend doesn't need to know"

If the backend verifies HMAC over a different path than the client signed, the signature fails. If the gateway verifies before rewriting, the backend must trust the principal over a protected internal channel and route mappings must be tested.

### 14.5. "Once the path is signed, query/body don't need signing"

If a query determines filtering, tenant, or action, it also belongs in the canonical request. Body digests and critical headers must be bound per contract.

### 14.6. "A valid HMAC grants permission to act"

HMAC proves the caller holds the secret, not that they are permitted to modify a specific resource. Authorization by principal/action/resource/tenant is a separate mandatory layer.

## 15. Self-Practice Exercises

1. **Input classification.** Under NoTrailingSlashV1, explain the acceptance/rejection of `/`, `/a`, `/a/`, `/a//`, `/a/b`, `/a/b/`, and `/a?next=/b/`.
2. **Java unit tests.** Write tests for `NoTrailingSlashPathV1.validate()` covering root, repeated slashes, encoded slashes, dot segments, Unicode, and oversized paths.
3. **Golden canonical request.** From the request in Section 7, compute the body SHA-256, build the UTF-8 canonical bytes, and compute HMAC-SHA256. Change a single byte of the path and prove the old tag fails.
4. **Redirect test.** Using an HTTP client configured to auto-follow 301/302/307/308, compare final method/body/path and identify when re-signing is required.
5. **Gateway test.** Send `/orders` and `/orders/` through a real proxy, recording raw path, canonical path, matched route, and permission check. Prove verifier and router do not diverge.
6. **Authorization.** Given a V1-valid path and a valid tenant-A HMAC targeting a resource owned by tenant B, explain why the request must still be denied.

## 16. Trailing Slash Implementation Checklist

- [ ] Explicit decision made: preserve exact, reject trailing slash, or normalize equivalent.
- [ ] Root path `/` handled properly without accidentally trimming to an empty path.
- [ ] Versioned path contract specifying casing, repeated slashes, dot segments, and percent-encoding.
- [ ] Canonical path captured at a trusted HTTP boundary prior to uncontrolled rewrites.
- [ ] HMAC signs path alongside method, query, audience, key ID, timestamp/nonce, and key headers/body.
- [ ] Redirects never blindly reuse old signatures on another URL; method/body, re-signing, and credential forwarding handled explicitly.
- [ ] Gateway and backend share a deterministic rewrite/mapping contract; never trust caller-sent `X-Original-URI`.
- [ ] Verifier and router agree on resource, handler, and permissions with or without a trailing slash.
- [ ] Key ID maps to an active secret; key rotation and algorithm policy controlled by the server.
- [ ] Timestamp and nonce are signed; shared nonce store uses atomic operations and appropriate TTL.
- [ ] Retries and idempotency handled independently to prevent duplicate business effects.
- [ ] TLS protects the transport; never log shared secrets or full sensitive signed requests.
- [ ] Authorization verifies principal, action, resource, and tenant after authentication.
- [ ] Differential/integration tests run through real proxies and frameworks, not just unit tests.

## 17. Self-Check Questions

1. **Are `/v1/orders` and `/v1/orders/` inherently the same resource?** No; that is decided by the contract and router.
2. **Does a trailing slash change the HMAC tag?** It can, if the canonical request preserves the path verbatim and signs it.
3. **Why must root `/` be an exception when stripping trailing slashes?** Because removing its sole character leaves an empty path.
4. **Why not normalize every path to a slash-less form?** Because doing so can collapse two routes/permissions with distinct meanings under one signature.
5. **When a client follows a redirect, can the old signature be reused?** If signed method/path/body/metadata change, a new signature must be generated for the new request.
6. **Do 307/308 redirects solve the signing issue?** No. They preserve the method, but the destination path or authority can still change.
7. **Why must a backend verifier care about gateway rewrites?** Because the canonical path it receives may differ from the path signed by the client.
8. **Is a trailing slash part of the query?** No, unless the slash lies inside a query value; path and query are separate components.
9. **Does a valid HMAC prevent replay?** No; timestamp, nonce, and a replay store are required.
10. **Are a contract-valid path and valid HMAC enough to delete another tenant's data?** No; authorization by principal and resource is required.

**Conclusion:** A trailing slash is a single small byte that can determine **the meaning of an HTTP path and the data signed by HMAC**. Pick a clear policy, version canonicalization, keep client–gateway–verifier–router aligned, and test redirects/rewrites using real requests. Request authentication also requires key management, replay protection, and authorization before executing business logic.

# Dot Segments in URLs and Paths for HMAC Request Authentication

## Learning Objectives

In the **URLs and paths** chapter, a *dot segment* is a path segment with the value `.` or `..`. In URI syntax, `.` denotes the current directory level, whereas `..` relates to moving up one level during path resolution. These seemingly simple tokens heavily affect the **canonical request**, routing, resource authorization, and consistency across clients, proxies/gateways, and HTTP servers.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module designs HTTP request authentication using **HMAC with a shared secret**, signing components such as method, URI, headers, or body per contract; verifying signatures, preventing replay with timestamps/nonces, performing key rotation, testing through proxies/gateways, and distinguishing **authentication** from **authorization**.

After this lesson, you will be able to:

- Recognize dot segments in literal form (`.`, `..`) and encoded variants that other processing layers might interpret as dots.
- Distinguish **raw URI/path**, **path after dot-segment removal**, **path after percent-decoding**, and the **actual route/resource** processed by the backend.
- Explain how dot segments break HMAC signatures or introduce vulnerabilities where **one path is verified while another is executed**.
- Choose a clear policy: sign the raw target and reject ambiguous paths, or define a strict, ordered normalization.
- Write a Java 17 example computing HMAC over a raw target with a restricted path grammar; test valid paths, resource tampering, `..`, and `%2e%2e`.
- Combine path validation with timestamp/nonce checks, credential management, proxies/gateways, permission checks on the resolved resource, and end-to-end testing.

## 1. What Is a Dot Segment?

A URI contains a **path** made of segments separated by `/`. Two segments carry special semantics when executing the URI *remove dot segments* algorithm:

- `.`: a segment containing only **a single dot**.
- `..`: a segment containing only **two dots**.

Examples:

```text
/v1/files/./report-17
/v1/files/archive/../report-17
```

When dot-segment removal is applied to those paths, the respective results are:

```text
/v1/files/report-17
/v1/files/report-17
```

Illustrative table:

| Input path | Path after dot-segment removal | Interpretation |
| --- | --- | --- |
| `/a/./b` | `/a/b` | Segment `.` does not change the target location. |
| `/a/x/../b` | `/a/b` | `x/..` is removed by path resolution rules. |
| `/a/b/.` | `/a/b/` | Trailing slash may be preserved; do not assume it equals `/a/b`. |
| `/a/b/..` | `/a/` | Steps back out of `b`, keeping trailing-slash semantics. |
| `/a//b` | `/a//b` | **Consecutive slashes are not dot segments**; removing dot segments does not imply merging slashes. |
| `/a/b?x=../c` | `/a/b?x=../c` | `../` inside the **query** is not a dot segment of the **path**. |

The *remove_dot_segments* algorithm is specified in RFC 3986, Section 5.2.4, primarily for resolving URI references. Never assume that **every HTTP intermediary** applies the exact same algorithm, the exact same ordering relative to percent-decoding, or the exact same application routing rules.

### 1.1. Only `.` or `..` Segments Are Dot Segments

```text
/a/.                # contains a dot segment
/a/..               # contains a dot segment
/a/.hidden           # normal segment name
/a/file..txt         # normal segment name
/a/...               # three dots, not a ".." segment
```

Never strip all dots from a path. Files named `.hidden` or `report.v2` do not become dot segments merely because they contain `.`.

For **sensitive APIs**, a route policy may restrict the allowed character set in IDs/paths to reduce risk. That is an **API policy**, not a redefinition of dot segments.

### 1.2. A Path Is Not a Full URL

Example URL:

```text
https://files.example.test/v1/files/./report-17?tenant=merchant-42#details
```

It has distinct parts:

- `https` is the scheme; `files.example.test` is the authority/host.
- `/v1/files/./report-17` is the **path** containing a dot segment.
- `tenant=merchant-42` is the **query**, excluded from path dot-segment removal.
- `#details` is a client-side **fragment**; fragments are absent from HTTP request targets sent to origin servers.

In HTTP/1.1, origin-form typically uses a request-target of **path + `?` and query**; HTTP/2/HTTP/3 typically carry the corresponding value in the `:path` pseudo-header. When signing HMAC, publish **exactly which portion is taken**, rather than having one SDK call `uri.toString()` and another call `getPath()`.

## 2. Why Do Dot Segments Matter for HMAC?

An HMAC signature is computed over **selected bytes of the request**, without understanding routing or HTTP semantics.

```text
signature = HMAC-SHA256(sharedSecret, canonicalRequestBytes)
```

If the canonical request signs the **raw path**:

```text
POST /v1/files/./report-17
POST /v1/files/report-17
```

those two inputs differ in bytes and **must produce different MACs** (under standard HMAC security assumptions), even if a router handles them as the same resource.

This creates two distinct goals:

1. **Avoid false rejections:** Client and verifier must use the exact same byte/path representation. If the client signs the raw target while a proxy strips `.` before the verifier sees the request, HMAC fails even though the client holds the right secret.
2. **Avoid authenticating the wrong resource:** The verifier and the execution layer must agree on the **effective target**. If the verifier checks permissions on a string containing `..` while a downstream router removes dot segments and hits another resource, a valid HMAC **still fails to guarantee proper access control**.

Notable example:

```text
Raw target:       /v1/public/../admin/export
Normalized path:  /v1/admin/export
```

If a client **signs** that raw target itself, the HMAC check can pass completely. Yet if a gateway authorizes via `startsWith("/v1/public/")` while the backend processes the normalized path `/v1/admin/export`, the system risks a **privilege boundary bypass**. That is not a flaw in SHA-256; the flaw is inconsistent target interpretation across components.

**Principle:** HMAC proves the signed fields were not altered without the key. It **does not grant** the client permission to call arbitrary paths, nor does it fix route/path traversal flaws or authorization checks run against the wrong representation.

## 3. Confusing Representations

### 3.1. Literal Dots

```text
/v1/files/./report-17
/v1/files/../admin/export
/v1/files/section/../../admin/export
```

These are the easiest to spot. If an API signs the raw target, the safest implementation typically **rejects** dot segments at the chosen ingress boundary so you never have to guess which component normalizes the path later.

### 3.2. Percent-Encoded Dots

The `.` character has ASCII hex code `2E`. These strings can carry equivalent meaning **after appropriate percent-decoding**:

```text
/v1/files/%2e/report-17
/v1/files/%2E%2E/admin
/v1/files/.%2e/admin
/v1/files/%2e./admin
```

RFC 3986 permits percent-encoding **unreserved** characters, including dots. Some normalizers turn `%2e` into `.` before resolving dot segments; other routing layers behave differently.

**Ordering warning:** the remove-dot-segments algorithm operates on **path segments in the form handed to it**; never assume a percent-encoded sequence is handled identically by every library. If one layer **decodes first** and then removes `..`, while another **removes first** and then decodes, the two layers can see different paths.

Example:

```text
Input:  /v1/files/%2e%2e/admin
After one decode: /v1/files/../admin
After remove dot segments: /v1/admin
```

In a raw-target signing model, `%2e%2e` and `..` remain **two distinct signed strings**. If the application does not need complex encoded paths, rejecting both minimizes ambiguity.

### 3.3. Double Encoding and Encoded Separators

```text
%252e%252e   -> after one decode:  %2e%2e
%2e%2e       -> after next decode: ..
%2f          -> after decode:      /
%5c          -> after decode:      \  (backslash)
```

**Double decoding** occurs when two consecutive components each decode what was already decoded earlier. This can turn an input lacking literal `..` into an upward path traversal.

Encoded slashes (`%2F`) or backslashes (`%5C`) can **alter segment boundaries** downstream. A backslash is not a standard URI path delimiter, yet certain components or filesystems treat it as one. Test your specific proxy–backend–filesystem stack rather than assuming uniformity.

Indicators to inspect:

| Raw path | Risk when layers process differently |
| --- | --- |
| `/a/../b` | One layer preserves it; another removes dot segments. |
| `/a/%2e%2e/b` | One layer sees encoded bytes; another decodes to `..`. |
| `/a/%252e%252e/b` | One layer decodes once; a downstream layer decodes a second time. |
| `/a/..%2fb` | Encoded slash can turn into a path delimiter. |
| `/a/..%5cb` | Backslash may be treated as a delimiter at another layer. |
| `/a/..;v=1/b` | Matrix/path-parameter parser may strip `;v=1` before matching routes. |
| `/a//b` | One layer preserves two slashes; another merges to one slash. |
| `/a/%GG/b` | Malformed percent-encoding should be rejected, not auto-fixed. |

Signing the raw path **does not neutralize** these scenarios if a client holding a secret signs the request or if verifier and business router interpret the raw path differently. Decoding and target validation must be aligned **prior to business execution**.

### 3.4. Does Unicode Normalization Apply?

The standard ASCII dot is one specific character. In certain ecosystems, Unicode characters resembling dots can be transformed by Unicode normalization or custom filters. Never assume a "dot-looking" character will be treated as a dot by every stack, nor assume every stack leaves it untouched.

For routes/APIs needing only ASCII IDs, a strong risk-reduction tactic is to **restrict route segments to safe ASCII**, avoiding arbitrary Unicode paths flowing through diverse decoders. If an API must support Unicode names in paths, establish a clear contract covering UTF-8, percent-encoding, normalization, and the resolved resource.

## 4. Two Canonicalization Strategies and Security Choices

### 4.1. Strategy A: Sign the Raw Target, Reject Invalid Paths

The client signs the published method and **raw path + query**; the server captures the raw target at **the exact same trust boundary** and rebuilds canonical bytes.

```text
Client: POST /v1/files/file-123/actions/archive?tenant=tenant-42
                    |
                    v
        HMAC(raw path+query)
                    |
                    v
Verifier: validate strict route + compute HMAC
                    |
                    v
Backend: execute same resolved resource
```

For an API exposing only `/v1/files/{fileId}/actions/archive` where `fileId` is an ASCII identifier, the contract can:

- Accept only paths matching `/v1/files/[A-Za-z0-9_-]+/actions/archive`, with a bounded ID length.
- Disallow percent-encoded path segments, literal dot segments, double slashes, backslashes, or `;` on this route.
- Accept only a single `tenant` query parameter matching a strict grammar; reject duplicate keys or undeclared parameters.
- Sign **the entire accepted raw target**, without attempting to reconstruct the original target from a post-router URL.
- Authorize using **the `fileId` and `tenant` parsed from the valid target**, checking permissions against the registry/server rather than treating HMAC as blanket authorization.

This strategy **deliberately constrains representations**, fitting M2M APIs with few endpoint variations. It does not imply every HTTP API must forbid `.` in filenames.

### 4.2. Strategy B: Normalize Before Signing and Processing

Another API might want `/a/./b` and `/a/b` to count as the same target. In that case, a more detailed canonicalization contract is required:

1. Lock down the raw-path source, permitted percent-decoding steps, processing order, and maximum decode count.
2. Define algorithms for dot-segment removal, double slashes, encoded separators, Unicode, queries, and repeated parameters.
3. Bind the **normalized target verified by HMAC** to the exact route/resource processed by the backend; never allow the backend to decode or normalize further in semantics-changing ways.
4. Ensure proxies and frameworks preserve data or verify prior to transformation; maintain shared test vectors.
5. Whenever the normalization algorithm changes, publish a **new contract version** instead of trying multiple normalizations until a signature matches.

Option B is more complex. Never call `URI.normalize()` on one side and assume the remote HTTP server, reverse proxy, or filesystem path resolver runs in the same order. Java's `java.net.URI` has `getRawPath()` and `getPath()` with different escaping semantics; constructing a `URI` **after a proxy rewrite** can also mean "raw" is no longer the client's raw input.

### 4.3. The Invariant to Prove

Whichever strategy you pick, the security model must ensure:

> What the verifier **authenticates and authorizes** is bound to the exact method, endpoint, tenant, and resource that the handler **actually executes**.

For paths mapping to physical files, enforce permissions against the **safely resolved path/object**, not merely the URL string; prevent traversal escaping the root directory and account for symlinks. HMAC does not replace filesystem path containment checks or object-level authorization.

## 5. Illustrative `path-v1` Signing Contract

To keep testing straightforward, this lesson uses **Strategy A**: sign the raw target and accept only paths matching a strict route. There is no universal canonical HMAC format across all APIs: all rules below form an **educational example contract**, not an HTTP default.

### 5.1. HTTP Request

```http
POST /v1/files/file-123/actions/archive?tenant=tenant-42 HTTP/1.1
Host: files.example.test
Content-Type: application/json
X-Client-Id: archiver-service-prod
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: 7UbTspe51LAZgMk9IQLDFg
X-Content-SHA256: <base64url-sha256-body>
X-Signature: <base64url-hmac-sha256>

{"reason":"expired"}
```

The fixed timestamp is for illustration only; real requests must use current epoch seconds and a fresh nonce. Both `<...>` strings are placeholders and must be computed from the body bytes and secret prior to sending.

### 5.2. 11-Line Canonical Request

The contract specifies **11 UTF-8 fields**, joined by a single LF (`\n`), **with no trailing LF**:

```text
HMAC-SHA256
path-v1
files-api-prod
archiver-service-prod
key-2026-11
POST
/v1/files/file-123/actions/archive?tenant=tenant-42
application/json
<base64url-sha256-body>
1795800000
7UbTspe51LAZgMk9IQLDFg
```

| Line | Field | Rule |
| --- | --- | --- |
| 1 | `HMAC-SHA256` | Contract algorithm label; Java uses `HmacSHA256`. |
| 2 | `path-v1` | Fixed version of the signing rules; never downgrade silently. |
| 3 | `files-api-prod` | Trusted server-configured audience permitted for the credential. |
| 4 | Client ID | `X-Client-Id` is signed, serving only as a lookup hint before verification. |
| 5 | Key ID | `X-Key-Id` is signed and must belong to the client ID. |
| 6 | `POST` | Exact received method; no method overrides allowed. |
| 7 | Raw target | `/v1/files/{fileId}/actions/archive?tenant={tenantId}` with strict ASCII grammar. |
| 8 | `application/json` | Exact Content-Type in the sample contract. |
| 9 | Body SHA-256 | Unpadded Base64URL over the **exact body bytes**. |
| 10 | Epoch seconds | Decimal timestamp, HMAC-protected. |
| 11 | Nonce | Unpadded Base64URL of 16 CSPRNG bytes, HMAC-protected. |

Acceptance rules:

1. **Path grammar:** `/v1/files/[A-Za-z0-9_-]{1,64}/actions/archive`. Disallow encoded paths, literal `.`/`..`, extra slashes, semicolons, or backslashes. Chosen so no decoding/normalization is needed after verification on this sample route.
2. **Query grammar:** strictly `tenant=[A-Za-z0-9_-]{1,64}`, a single parameter. The query is part of the signed raw target. Other routes need their own query contracts; do not apply this rigid rule to every URL.
3. **Method and headers:** `POST` only, exact `application/json` Content-Type. HMAC-related headers must be **single-valued**, never duplicate/ambiguous. Under this contract, `Content-Encoding` may only be absent or `identity`.
4. **Body:** SHA-256 of the **actually received body bytes**, before JSON parsing or re-serialization. Sign the unpadded Base64URL digest. Enforce body size limits at ingress.
5. **Encoding:** every canonical field is UTF-8, forbidding CR/LF; IDs, path, and query must satisfy the defined syntax. Never use `System.lineSeparator()` or the default platform charset.
6. **Credentials:** client/server are provisioned strong shared secrets isolated per client and environment. `clientId`, `keyId`, and audience are included in the MAC; the registry enforces their binding and key status.
7. **Replay:** timestamp is Unix epoch **seconds**, nonce is randomly generated with sufficient entropy; server enforces the time window and stores used nonces atomically.

This contract **excludes `Host` from the signed data**, signing the server-configured audience instead, and must ensure the gateway path cannot route the request to an out-of-policy operation/audience.

### 5.3. Why Bind Both Path and Query?

Suppose a client has permission to archive `file-123` but not `file-999`. If an attacker alters the raw target after signing:

```text
Signed:   /v1/files/file-123/actions/archive?tenant=tenant-42
Tampered: /v1/files/file-999/actions/archive?tenant=tenant-42
```

The two canonical requests differ on line 7, so the MAC no longer matches. However, when a legitimate client **itself signs** a request targeting `file-999`, the HMAC can still be valid. The server must check **authorization for `fileId` and `tenant`**; a valid signature does not grant unrestricted permissions.

## 6. Java 17: Rejecting Dot Segments Before HMAC Verification

The example below uses JDK 17+, focusing on **accepted path rules** and raw-target integrity. The program enforces the fixed route of the `path-v1` contract and therefore rejects any percent sign (`%`) in the path, including `%2e` and `%252e`. This is a deliberate choice to eliminate ambiguity on this endpoint, not a general percent-decoding algorithm.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.Objects;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class DotSegmentHmacDemo {
    private static final String AUDIENCE = "files-api-prod";

    private static final Pattern ROUTE = Pattern.compile(
            "/v1/files/[A-Za-z0-9_-]{1,64}/actions/archive");
    private static final Pattern TENANT_QUERY = Pattern.compile(
            "tenant=[A-Za-z0-9_-]{1,64}");
    private static final Pattern ID = Pattern.compile(
            "[A-Za-z0-9_-]{1,64}");
    private static final Pattern TIMESTAMP = Pattern.compile(
            "[1-9][0-9]{0,18}");
    private static final Pattern NONCE = Pattern.compile(
            "[A-Za-z0-9_-]{22}");
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64_DECODER =
            Base64.getUrlDecoder();

    private DotSegmentHmacDemo() {}

    record RequestData(
            String method, String rawTarget, String contentType,
            byte[] body, String clientId, String keyId,
            String timestamp, String nonce) {
        RequestData {
            body = Objects.requireNonNull(body, "body").clone();
        }
        @Override public byte[] body() {
            return body.clone();
        }
    }

    record SignedHeaders(String contentSha256, String signature) {}

    static void validate(RequestData r) {
        if (!"POST".equals(r.method())
                || !"application/json".equals(r.contentType())) {
            throw new IllegalArgumentException("Invalid method/content-type");
        }
        String rawTarget = r.rawTarget();
        if (rawTarget == null || rawTarget.length() > 2048) {
            throw new IllegalArgumentException("Invalid request target");
        }
        // Require exactly one '?' between path and query.
        int q = rawTarget.indexOf('?');
        if (q < 0 || q != rawTarget.lastIndexOf('?')) {
            throw new IllegalArgumentException("Expected one query separator");
        }
        String path = rawTarget.substring(0, q);
        String query = rawTarget.substring(q + 1);

        // This grammar intentionally forbids '.', '..', '%2e', '%252e',
        // encoded slashes, and extra slashes in the path.
        if (!ROUTE.matcher(path).matches()
                || !TENANT_QUERY.matcher(query).matches()) {
            throw new IllegalArgumentException("Ambiguous/unsupported path");
        }
        if (r.body().length > 1_048_576) {
            throw new IllegalArgumentException("Body too large");
        }
        if (r.clientId() == null || !ID.matcher(r.clientId()).matches()
                || r.keyId() == null || !ID.matcher(r.keyId()).matches()) {
            throw new IllegalArgumentException("Invalid client/key ID");
        }
        if (r.timestamp() == null
                || !TIMESTAMP.matcher(r.timestamp()).matches()) {
            throw new IllegalArgumentException("Invalid timestamp format");
        }
        String nonce = r.nonce();
        if (nonce == null || !NONCE.matcher(nonce).matches()) {
            throw new IllegalArgumentException("Invalid nonce format");
        }
        byte[] decoded = B64_DECODER.decode(nonce);
        if (decoded.length != 16 ||
                !B64.encodeToString(decoded).equals(nonce)) {
            throw new IllegalArgumentException("Non-canonical nonce");
        }
    }

    static String bodyHash(byte[] body) throws GeneralSecurityException {
        return B64.encodeToString(
                MessageDigest.getInstance("SHA-256").digest(body));
    }

    static String canonical(RequestData r, String hash) {
        validate(r);
        // Exactly 11 fields; signs validated raw target without normalizing.
        return String.join("\n",
                "HMAC-SHA256", "path-v1", AUDIENCE,
                r.clientId(), r.keyId(), r.method(), r.rawTarget(),
                r.contentType(), hash, r.timestamp(), r.nonce());
    }

    static byte[] mac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac engine = Mac.getInstance("HmacSHA256");
        engine.init(new SecretKeySpec(secret, "HmacSHA256"));
        return engine.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static SignedHeaders sign(RequestData r, byte[] secret)
            throws GeneralSecurityException {
        String hash = bodyHash(r.body());
        return new SignedHeaders(
                hash, B64.encodeToString(mac(secret, canonical(r, hash))));
    }

    static boolean verifyMac(RequestData r, SignedHeaders headers, byte[] secret)
            throws GeneralSecurityException {
        if (headers == null || headers.contentSha256() == null
                || headers.signature() == null) {
            return false;
        }
        try {
            String actualHash = bodyHash(r.body());
            if (!actualHash.equals(headers.contentSha256())) {
                return false;
            }
            String sig = headers.signature();
            if (!sig.matches("[A-Za-z0-9_-]{43}")) {
                return false;
            }
            byte[] supplied = B64_DECODER.decode(sig);
            if (supplied.length != 32
                    || !B64.encodeToString(supplied).equals(sig)) {
                return false;
            }
            byte[] expected = mac(secret, canonical(r, actualHash));
            return MessageDigest.isEqual(expected, supplied);
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }

    static RequestData withTarget(RequestData r, String target) {
        return new RequestData(r.method(), target, r.contentType(),
                r.body(), r.clientId(), r.keyId(), r.timestamp(), r.nonce());
    }

    static boolean signerRejects(RequestData r, byte[] secret)
            throws GeneralSecurityException {
        try {
            sign(r, secret);
            return false;
        } catch (IllegalArgumentException expected) {
            return true;
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom random = new SecureRandom();
        byte[] secret = new byte[32]; // Simulates secure provisioning only.
        random.nextBytes(secret);
        byte[] nonce = new byte[16];
        random.nextBytes(nonce);

        RequestData original = new RequestData(
                "POST",
                "/v1/files/file-123/actions/archive?tenant=tenant-42",
                "application/json",
                "{\"reason\":\"expired\"}".getBytes(StandardCharsets.UTF_8),
                "archiver-service-prod", "key-2026-11",
                Long.toString(Instant.now().getEpochSecond()),
                B64.encodeToString(nonce));

        SignedHeaders signed = sign(original, secret);
        System.out.println("Original valid: " +
                verifyMac(original, signed, secret));

        // Change resource while keeping old signature: valid grammar, wrong MAC.
        RequestData otherFile = withTarget(original,
                "/v1/files/file-999/actions/archive?tenant=tenant-42");
        System.out.println("Changed file accepted: " +
                verifyMac(otherFile, signed, secret));

        // Dangerous paths must be rejected even if the caller holds the secret.
        RequestData literalDotDot = withTarget(original,
                "/v1/files/../actions/archive?tenant=tenant-42");
        RequestData encodedDotDot = withTarget(original,
                "/v1/files/%2e%2e/actions/archive?tenant=tenant-42");
        RequestData doubleEncoded = withTarget(original,
                "/v1/files/%252e%252e/actions/archive?tenant=tenant-42");

        System.out.println("Literal dot segment rejected: " +
                signerRejects(literalDotDot, secret));
        System.out.println("Encoded dot segment rejected: " +
                signerRejects(encodedDotDot, secret));
        System.out.println("Double-encoded path rejected: " +
                signerRejects(doubleEncoded, secret));

        Arrays.fill(secret, (byte) 0);
    }
}
```

Expected output:

```text
Original valid: true
Changed file accepted: false
Literal dot segment rejected: true
Encoded dot segment rejected: true
Double-encoded path rejected: true
```

**Why does the code not call `URI.normalize()`?** Because the sample contract defines no path-normalization step: it **accepts only one raw path grammar** and signs the raw target verbatim. Silently calling normalize before signing can leave client and server out of sync on whether `..` was resolved and what the final resource is.

**Demo limitations:** `verifyMac` checks path/canonical syntax, body hash, and HMAC on an already-constructed `RequestData`. It is **not** a full HTTP server implementation: it does not verify duplicate headers, received `Content-Encoding`, timestamp freshness window, nonce store, client/key registry, key status, or authorization. A production HTTP adapter must capture the raw target from a trusted boundary and ensure the router never reinterprets the path differently after verification.

### 6.1. What If an API Must Support Percent-Encoding in Paths?

Do not simply replace the route regex with `.*`. Instead:

1. Specify valid percent-encoded UTF-8, permitted characters, decode count, and canonicalization order.
2. Reject invalid percent sequences and delimiters or sequences that can become dot segments after decoding if outside allowed semantics.
3. Decouple path-segment parsing from filesystem paths; avoid feeding a path parameter directly into a file path.
4. Ensure gateway, framework, and handler share **the exact same effective target**. If a normalized target must be signed, publish a **separate contract version** with test vectors.
5. On routes with sensitive data, authorize after resolving the resource ID. Never treat single-pass decoding as sufficient if downstream layers might decode again.

No naive string filter like `path.contains("..")` covers every case. It misses `%2e%2e` or double encoding while falsely blocking legitimate filenames containing dots.

## 7. Proxies, Gateways, and "Whose Raw Path Is It?"

A path string can change across multiple hops:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant P as CDN / reverse proxy
    participant G as API gateway
    participant V as HMAC verifier
    participant B as Backend router
    C->>P: POST /v1/files/../admin?...
    Note over P: May normalize, decode, or reject
    P->>G: Transformed request-target (if any)
    Note over G: May rewrite prefix or alter path
    G->>V: Method + raw target at trust boundary
    V->>V: Validate grammar + HMAC
    alt Invalid path
        V-->>C: 400/401 per policy
    else Valid
        V->>B: Authenticated identity and aligned target
        B->>B: Check permissions on effective resource
    end
```

There are two clear deployment models:

**Model A — verify at the edge/gateway before rewriting.** The checkpoint captures the path and method as signed at the designed boundary; after successful verification, the gateway forwards the **authenticated client principal** and verified target/operation to the backend over an internal channel with proper identity, integrity, and trust policies. The gateway must strip principal headers sent by external Internet callers.

**Model B — verify at the backend.** The proxy/gateway must preserve the signed raw target, or forward trusted original metadata **re-established by the gateway**, never accepting origin metadata from caller-supplied headers. The backend must bind the verified metadata to the target executed by the handler.

If the gateway already removed dot segments **before the verification point**, the backend cannot recover the original raw target merely via `HttpServletRequest.getRequestURI()`. The word "raw" in a framework API means raw **relative to what that layer received**, not proof that an upstream hop never altered the request.

### 7.1. Path-Based Authorization and Prefix-Check Bugs

The following is **unsafe** if routes can contain dot segments normalized after the check:

```java
if (rawPath.startsWith("/v1/public/")) {
    allowRequest();
}
// Another layer converts /v1/public/../admin to /v1/admin.
```

A string-prefix check run prior to determining the effective target may not match the actual action. Remediation:

- Reject dot segments and encoding variants at the edge for routes that do not need them.
- Perform authorization on the **reliably resolved route, resource ID, tenant, and action**.
- Keep resolution consistent across verifier, router, and business handler; prevent requests verified under one route from executing another via rewrites/overrides.

### 7.2. Body and Headers Can Also Break HMAC

Although this lesson focuses on dot segments, the path is only **one of the signed fields**. A gateway might:

- Add or modify `Content-Type`.
- Decompress `Content-Encoding`, re-serialize JSON, or alter body bytes.
- Change the method or process method-override headers.
- Reorder queries or decode `+`/`%20`.
- Inject `X-Forwarded-*`/`X-Original-URI`, introducing untrusted origins if trust boundaries are unlocked.

All canonical request fields must stay aligned. Never "fix" a path mismatch by dropping the URI from the signature; verify at the right point and prevent out-of-contract mutations.

## 8. Authentication, Replay Protection, Key Rotation, and Authorization

A valid canonical path means only that **the path syntax satisfies the contract**; it does not prove the request was signed properly or that the client has access to that file.

A secure server flow includes:

1. **Parse and bound the request:** reject invalid raw targets, duplicate headers, oversized bodies, and unsupported methods/encodings. Read the exact bytes/path per trust boundary.
2. **Look up the key:** use the request's `clientId` and `keyId` to query the registry; verify the key belongs to that client, is active, and is permitted for the audience. Never read shared secrets from request headers.
3. **Check timestamp:** e.g., allow **±300 seconds** skew relative to a synchronized server clock; the timestamp remains untrusted until the MAC verifies.
4. **Build canonical request and compute HMAC:** from the actual received method/raw target/headers/body, using `Mac.getInstance("HmacSHA256")` and the provisioned raw secret. Base64URL-decode the signature and compare MAC bytes with `MessageDigest.isEqual`.
5. **Claim nonce after MAC:** perform an **atomic** single-write operation in a shared store keyed by `(audience, clientId, keyId, nonce)`. Reject already-used nonces or fail closed per security policy if the store is unavailable. With a ±300-second window, a TTL of roughly **610 seconds from claim time** illustrates a margin covering the maximum 600-second replay span.
6. **Establish authenticated client principal:** retrieve scopes, tenants, and policies from the trusted registry, not from caller-supplied `X-Role`/`X-Scope` headers.
7. **Authorize on the effective resource:** verify the client holds `files:archive` scope, belongs to the right tenant, and is actually permitted on the resolved file ID before executing business logic.

### 8.1. Replay Without Changing the Path

An attacker can replay **the exact signed request**, keeping the dot-segment-free path intact. The MAC will still match. Therefore:

- Timestamp and nonce must reside in the **HMAC-signed data**.
- Nonces must be recorded via an atomic claim shared across instances.
- Business idempotency (e.g., archiving a file only once) is a separate mechanism; a request with a **fresh nonce** can still repeat an action without business-level controls.

### 8.2. Rotation and the Path Contract Are Independent

- **Key rotation:** swap secret/key ID for the same client identity, with a finite overlap followed by revocation of the old key. Once `REVOKED`, the server rejects requests even if HMAC still mathematically verifies under the old data.
- **Contract migration:** moving from `path-v1` (strict ASCII routes only) to a contract permitting percent-encoding/normalization changes signed-path semantics and requires a **new version, new test vectors, and strict policy**, never probing multiple normalizations until the MAC matches.
- **Authorization:** a valid HMAC over `file-999` does not automatically authorize archiving that file. Access decisions rely on the principal and effective resource.

In particular, never treat self-asserted `X-Client-Id`, `X-Tenant-Id`, or raw prefixes as sufficient proof to authorize an operation.

## 9. Testing Dot Segments Across the Entire Request Path

To test thoroughly, observe **the raw target at signing**, **the target at the verifier**, **the route/effective resource at the handler**, and the authorization result. Checking only for HTTP `401` cannot reveal whether a failure came from dot segments, secrets, timestamps, or routing.

| Test case | Variant | Expected under `path-v1` |
| --- | --- | --- |
| Valid | `/v1/files/file-123/actions/archive?tenant=tenant-42` | Path passes grammar; MAC verifies if all other checks pass. |
| Single-dot segment | `/v1/files/./file-123/actions/archive?tenant=tenant-42` | Reject path; do not normalize and sign. |
| Parent segment | `/v1/files/../admin/actions/archive?tenant=tenant-42` | Reject; do not run another route. |
| Encoded dot | `/v1/files/%2e/actions/archive?tenant=tenant-42` | Reject per endpoint ASCII grammar. |
| Encoded parent | `/v1/files/%2e%2e/actions/archive?tenant=tenant-42` | Reject; never let backend auto-decode post-verify. |
| Uppercase encoded dot | `/v1/files/%2E%2E/actions/archive?tenant=tenant-42` | Reject regardless of hex casing. |
| Mixed encoding | `/v1/files/.%2e/actions/archive?tenant=tenant-42` | Reject. |
| Double encoding | `/v1/files/%252e%252e/actions/archive?tenant=tenant-42` | Reject before downstream layers can decode a second time. |
| Encoded slash | `/v1/files/file%2f999/actions/archive?tenant=tenant-42` | Reject because path grammar forbids `%`. |
| Backslash | `/v1/files/file\123/actions/archive?tenant=tenant-42` | Reject. |
| Repeated slash | `/v1/files//file-123/actions/archive?tenant=tenant-42` | Reject per route grammar. |
| Matrix parameter | `/v1/files/file-123;v=1/actions/archive?tenant=tenant-42` | Reject if framework might strip `;v=1`. |
| Query violates grammar | `?tenant=tenant-42&tenant=tenant-99` | Reject repeated parameters and avoid ambiguous parsing. |
| Swap file ID after signing | Change `file-123` to `file-999`, keep MAC | Valid grammar but wrong HMAC; other file untouched. |
| Swap query after signing | Change `tenant-42` to `tenant-99`, keep MAC | Wrong HMAC. |
| Client signs unauthorized path | Use real secret to sign `file-999` | HMAC can pass; **authorization** must deny if unpermitted. |
| Proxy normalizes before verify | Client signs path with `./`, gateway strips `./` | Detect mismatch or block at edge; never try both paths until MAC matches. |
| Gateway rewrites after verify | External `/external/...` mapped to `/internal/...` | Backend executes only the effective resource bound to the verified request. |
| Nonce replay | Resend exact signed request | Subsequent request blocked at nonce store. |
| Revoked key | Use revoked key ID | Rejected even when MAC is mathematically valid. |
| Valid MAC, unauthorized tenant | Archive another tenant's file | Authorization denies, e.g., `403 Forbidden`. |

**Cross-SDK testing:** Use dummy secrets and publish test vectors with method, raw target, raw body bytes, signed headers, timestamp, nonce, canonical bytes (optionally hex-encoded), body hash, and MAC. Java/Go/Node SDKs must generate identical canonical bytes. Include vectors differing solely in `/./`, `/../`, and `%2e` to catch frameworks silently rewriting paths prior to signing.

### 9.1. Diagnosing Path-Related Signature Errors

| Symptom | Hypothesis | How to verify |
| --- | --- | --- |
| Fails only when path contains `%2e` or `%2f` | Proxy/router decode differently. | Record raw targets at signer and verifier using test data; inspect decode ordering. |
| Fails only behind gateway | Prefix rewrite or dot-segment removal before verify. | Re-verify trust boundary; compare exact paths at each hop with test inputs. |
| Valid HMAC yet wrong resource read/deleted | Verifier and business handler resolve differently. | Inspect path → resource ID mapping and authorization on effective resource. |
| `/a//b` behaves inconsistently | Different proxies/routers merge slashes differently. | Compare behavior across ingress instances and route configs. |
| Valid HMAC yet API returns `403` | Credential lacks permission on effective file/tenant. | Inspect scopes, tenant, and ownership; do not change signing algorithm. |
| Valid HMAC yet returns `401` | Replay, timestamp, or expired/revoked key. | Check internal reason codes without leaking secrets. |

Never log shared secrets or sensitive raw bodies just to debug canonicalization. Use dummy test vectors, digests of canonical bytes, sanitized path metadata, or correlation IDs to isolate mismatches.

## 10. Practice Exercise

Build endpoint `POST /v1/files/{fileId}/actions/archive?tenant={tenantId}` protected with HMAC-SHA256:

1. **Provision credentials:** generate a random 32-byte secret with `SecureRandom` and register `clientId`, `keyId`, audience `files-api-prod`, scopes, and tenants. Store the secret securely, never in HTTP headers.
2. **Define path grammar:** ASCII IDs `[A-Za-z0-9_-]{1,64}` only, exact path `/v1/files/{fileId}/actions/archive`, query restricted to a single `tenant`. Reject `.`, `..`, percent-encoded paths, repeated slashes, and semicolons on this route.
3. **Construct canonical request:** 11 lines including algorithm, `path-v1`, audience, client/key ID, method, raw target, Content-Type, body hash, timestamp, and nonce; UTF-8, LF, no trailing LF.
4. **Build Java signer:** use `MessageDigest("SHA-256")` to hash JSON bytes and `Mac("HmacSHA256")` with `SecretKeySpec` to compute the unpadded Base64URL signature.
5. **Build verifier:** capture raw method/target/body at a trusted boundary, validate grammar **before** putting them into the canonical request, look up the secret from the registry by client/key pair, and compare HMAC bytes.
6. **Attempt bypasses:** `/v1/files/../admin`, `%2e%2e`, `.%2E`, `%252e%252e`, `%2f`, `..;x`, repeated slashes, and duplicate query keys. Ensure they are rejected **before business execution**, rather than decoded or normalized into another route.
7. **Test proxy/gateway:** configure a prefix rewrite and a layer capable of URI decoding; decide pre- vs. post-transformation verification. Verify which file the request was authenticated for and which file the handler executed on.
8. **Add replay protection:** ±300-second timestamp and 128-bit nonce stored atomically in a shared store; send the same nonce concurrently to two instances to verify at most one claims it.
9. **Add key rotation and authorization:** test overlapping new key then revoking old key; send a validly signed request for a file in an unauthorized tenant to verify `403` despite a valid HMAC.

**Self-assessment questions:** Why can `/a/../b` and `/b` reach the same resource yet have different signatures when signing the raw path? Is `%2e%2e` a literal dot segment before percent-decoding? Why is checking `rawPath.contains("..")` alone insufficient? A client holding a secret can sign `/v1/public/../admin`: does a valid HMAC allow it to access admin? Why can calling `URI.normalize()` on the client break signatures if the backend signs the raw target? Once a gateway normalizes before the verifier, can the verifier reliably recover the original path? What threat do timestamps/nonces prevent that dot-segment rules do not?

## 11. References

- **RFC 3986 — Uniform Resource Identifier: Generic Syntax**, especially Section **5.2.4 Remove Dot Segments** and URI percent-encoding rules.
- **RFC 9110 — HTTP Semantics:** methods, target URI, HTTP semantics, and request processing boundaries.
- **RFC 9112 / RFC 9113 / RFC 9114:** representation and framing of HTTP/1.1, HTTP/2, and HTTP/3, including request targets and pseudo-headers.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** how HMAC binds a secret and message bytes.
- **RFC 4648 — Base Encodings:** Base64URL encoding of hashes and MACs.
- **Java SE API — `java.net.URI`, `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`:** working with URIs, keys, and HMAC in Java.

**Conclusion:** Dot segments are not merely a URL formatting detail. In HMAC request authentication, they expose the core question: **which path did the client sign, which path did the verifier check, and which resource did the backend actually act on**. A versioned canonical request contract, unambiguous path policy, consistent trust boundaries, and authorization on the effective resource are all required to prevent both false MAC rejections and unauthorized resource execution.

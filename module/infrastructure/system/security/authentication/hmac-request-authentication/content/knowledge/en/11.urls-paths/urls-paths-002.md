# Path Normalization in HMAC HTTP Request Authentication

## 1. The Problem: One Resource Can Have Multiple Path Spellings

**Path normalization** is the set of rules for transforming path representations into a standardized form—for example, resolving dot segments (`.`, `..`), repeated slashes, percent-encoding, or Unicode characters. In HTTP request authentication, a mismatch between the **path the client signed**, the **path the server verifies**, and the **path the router actually handles** can break HMAC verification or introduce a security vulnerability.

This is the **Path normalization** lesson in the **URLs and paths** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module's goal is to design HTTP request authentication using HMAC with a **shared secret** and a **canonical request** containing the method, URI, headers, or body per contract; verifying signatures, preventing replay with timestamps/nonces, managing key rotation, testing proxies/gateways, and separating authentication from authorization. Within that scope, the path is not merely a routing string: it is **part of the data protected by the signature**.

Consider a document-reading API:

```http
GET /v1/accounts/A123/documents/2026 HTTP/1.1
Host: api.example.test
```

Several confusing representations:

```text
/v1/accounts/A123/documents/2026
/v1/accounts/A123/./documents/2026
/v1/accounts/B999/../A123/documents/2026
/v1/accounts/A123//documents/2026
/v1/accounts/A123%2Fdocuments/2026
```

These strings **differ at the byte level**. Some components may interpret several of them as the same logical path, while others treat them as distinct routes or reject them. In particular, `%2F` is the percent-encoded representation of `/`, yet it **must not be arbitrarily** decoded into a path delimiter: doing so can alter segment structure, access rights, and how the router matches routes.

**Core principle:** HMAC authenticates the **canonical bytes that were signed**; it does not prove that every proxy, web server, and framework interprets them identically. The design must ensure that **the verified path is the exact path governing business logic after verification**.

## 2. Distinguishing URL, Path, Query, and Request Target

A URL consists of the following components:

```text
https://api.example.test:443/v1/accounts/A123/documents?limit=20#section
|scheme|       authority     |           path           | query  |fragment
```

In a standard HTTP request to an origin server:

- **Scheme/authority** identifies the target origin or service, e.g., `https://api.example.test`; it can come from trusted configuration or authenticated ingress metadata.
- **Path** is the hierarchical portion, e.g., `/v1/accounts/A123/documents`, containing segments separated by `/`.
- **Query** is the portion after `?`, e.g., `limit=20`; the query **is not part of the path**, even though some APIs sign path + query together as the *request target*.
- **Fragment** after `#` is client-side, **is not sent in the HTTP request target**, and is excluded from the signature of the transmitted request.
- **Request target** in HTTP/1.1 origin-form is typically path plus query; in HTTP/2, the adapter may obtain it from the `:path` pseudo-header. Regardless of the HTTP version, construct **one canonical representation per contract**, rather than signing per-hop framing bytes.

Example:

```http
GET /v1/accounts/A123/documents?limit=20 HTTP/1.1
Host: api.example.test
```

Here:

```text
rawPath  = /v1/accounts/A123/documents
rawQuery = limit=20
rawTarget = /v1/accounts/A123/documents?limit=20
```

If the contract signs two separate lines for `rawPath` and `rawQuery`, both sides must preserve **that exact boundary**. If the contract signs a single `rawTarget` line, it must specify how empty queries, `?` characters in queries, and parameter ordering are handled. Never allow one side to sign the path without the query while the other signs path + query.

## 3. Path Transformations and Risk Levels

| Transformation | Example | Why strict rules are required |
| --- | --- | --- |
| **Dot segments** | `/a/./b`, `/a/x/../b` | Routers or proxies may remove `.` and `..`; if verification occurs before vs. after, the signed path differs from the processed path. |
| **Repeated slash** | `/a//b` vs `/a/b` | One component merges slashes while another preserves them; may match different routes. |
| **Trailing slash** | `/users` vs `/users/` | Some systems treat them identically, others treat them as distinct or issue redirects. |
| **Percent-encoding** | `/a/%62` vs `/a/b` | Percent-encoding creates different byte representations; inconsistent decoding causes mismatches or check bypasses. |
| **Encoded separators** | `%2F`, `%5C` | Encoded slashes/backslashes can become path delimiters in another layer. |
| **Double encoding** | `%252F` → `%2F` → `/` | If multiple layers decode, the path structure can change after verification. |
| **Percent-encoded dots** | `%2e`, `%2e%2e` | A decoding step can produce `.`/`..` unseen by earlier checks. |
| **Unicode normalization** | Unicode NFC and NFD look alike | UTF-8 bytes and URL encodings can differ; a consistent policy is required. |
| **Case sensitivity** | `/Users` vs `/users` | URL paths are typically treated as case-sensitive by applications; do not lowercase unless the router does so. |
| **Path parameters** | `/users;active=true/42` | Some frameworks handle `;`/matrix parameters differently; filters may see the raw string while routers strip parameters. |
| **Proxy path rewrite** | `/public/v1/a` → `/v1/a` | Gateway and backend observe two different paths; the verification point and trusted routing must be defined. |

**There is no single `normalize()` function that fits every API.** RFC 3986 URI rules, web server configurations, percent-decoders, and framework routers differ in scope. A path can be "valid" according to URI syntax yet **invalid under the API's signing contract**.

### Bypass Example When Verification and Processing Use Different Paths

An anti-pattern:

```text
1. Security filter checks that the raw path string does not start with /admin.
2. Filter verifies HMAC on the raw path.
3. Downstream router decodes %2F or removes dot segments.
4. Router executes on a different path than the one checked for permissions.
```

In this case, the HMAC can be completely valid over the raw path, yet the system may still process **a resource outside the checked scope**. The security condition must simultaneously satisfy:

```text
signed-path identity == verified-route identity == authorized-resource identity
```

The `==` sign here denotes **equivalence of semantics and policy binding**, not necessarily literal string equality in every system. Under a strict raw-path signing contract, the simplest approach is to ensure the router **never reinterprets** the raw path into a different resource.

## 4. Two Design Strategies: Deterministic Normalization or Rejecting Ambiguity

### Strategy A: Accept Only One Canonical Form

This is the easiest choice to implement and test for many internal APIs with ASCII paths:

1. Define a **path grammar per endpoint**; e.g., paths contain only `/` and unreserved ASCII characters `A–Z a–z 0–9 - . _ ~`.
2. **Reject** dot segments `.`/`..`, repeated slashes, unsupported trailing slashes, backslashes, `;`, `%`, spaces, control characters, and paths not matching a route.
3. Do not "auto-fix" requests by decoding, collapsing slashes, or stripping `..`; noncanonical requests are **rejected before authorization**.
4. The canonical HMAC signs **the exact accepted raw path**; the request router/handler must also follow the corresponding grammar.

Advantages: reduces ambiguity, easy to test with golden fixtures. Drawback: unsuitable if the API must support paths containing spaces, Unicode characters, encoded slashes, or complex resource identifiers. In those cases, Strategy B can be chosen.

### Strategy B: Define a Versioned, Fully Deterministic Normalization

If an API must support multilingual paths or percent-encoding:

1. Specify the normalization version **precisely**, including percent-encoding rules per character, hex case in `%XX`, Unicode normalization, dot segments, and slashes.
2. Fix the **processing order**: validate bytes/syntax, decode within strict bounds, canonicalize via a standardized function, then generate bytes to sign. Never allow a second layer to decode again after verification.
3. Explicitly distinguish whether **encoded slashes** are segment data or segment delimiters; if consistency cannot be guaranteed, reject `%2F` and `%5C`.
4. The router and authorizer must use the **same resource identity** computed by the verifier; behind a gateway, trusted route metadata or boundary-aligned verification is required.
5. Tie the normalization version to the **signature version**, because changing canonicalization changes HMAC bytes. Do not change it silently after publishing SDKs.

**Do not simply use `URLDecoder.decode(path)` to "normalize a path".** `URLDecoder` is meant for `application/x-www-form-urlencoded` syntax (for instance, `+` is interpreted as a space) and is not a general HTTP path canonicalizer. Repeated decoding is even more dangerous.

## 5. Illustrative Signing Contract: Signing the Raw Path While Accepting Only Canonical Paths

To focus on path normalization, let us define a transaction-reading API:

```http
GET /v1/accounts/A123/transactions?limit=20 HTTP/1.1
Host: api.example.test
Accept: application/json
X-Key-Id: client-a-2026-11
X-Signature-Version: hmac-path-v1
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: zX6rA3wyTFv2P9uLk0nD7g
X-Signature: <64 lowercase hex characters>
```

The `hmac-path-v1` contract is a **custom illustrative example**, not a universal HTTP standard. Specific rules:

- **Method:** strictly `GET`.
- **Origin/audience:** `https://api.example.test`, sourced from trusted configuration and routing; never blindly taken from caller-supplied `Host` or `X-Forwarded-Host`.
- **Path:** raw path starting with `/`, segments consisting solely of unreserved ASCII; no `.`, `..`, `//`, trailing slash, percent-encoding, backslash, control characters, path parameters, or empty segments outside the root path. The sample route requires `/v1/accounts/{accountId}/transactions`, where `accountId` matches `[A-Za-z0-9_-]{1,64}`.
- **Query:** this example permits only the exact raw query string `limit=20`; real systems may design their own complex query grammar with ordering, duplicate, and percent-encoding rules. Queries are not merged into the path.
- **Body:** GET has no body; sign `SHA-256` over an empty byte array.
- **Signed headers:** `Accept` accepts only `application/json`; key ID, signature version, timestamp, and nonce are all syntax-checked single-valued headers. `X-Signature` is the output MAC and is excluded from the signed message.
- **Canonical bytes:** lines joined by `LF` (`0A`), UTF-8, **no trailing LF**; no field may contain CR/LF. MAC = `HMAC-SHA256(secret, canonicalBytes)`, represented as **64 lowercase hex characters**.

Canonical message to sign:

```text
HMAC-PATH-V1
GET
https://api.example.test
/v1/accounts/A123/transactions
limit=20
accept:application/json
x-key-id:client-a-2026-11
x-signature-version:hmac-path-v1
x-timestamp:2026-11-28T02:05:00Z
x-nonce:zX6rA3wyTFv2P9uLk0nD7g
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Benefit of separating `rawPath` and `rawQuery` into two lines: the contract clearly separates the resource identifier from query parameters. When a query is empty, an **empty line must still be kept in position** if the schema permits empty queries; omitting a line would shift field positions. In this example, the query `limit=20` is mandatory, so an empty query is rejected.

### Reject Noncanonical Paths Rather Than Auto-Fixing

| Raw path arriving at server | Result under illustrative contract | Reason |
| --- | --- | --- |
| `/v1/accounts/A123/transactions` | Accepted if credentials, HMAC, replay, and permissions are valid. | Only supported canonical form. |
| `/v1/accounts/A123/./transactions` | **Rejected**. | Dot segment `.`. |
| `/v1/accounts/B999/../A123/transactions` | **Rejected**. | Dot segment `..`, potential traversal risk. |
| `/v1//accounts/A123/transactions` | **Rejected**. | Repeated slash creating an empty segment. |
| `/v1/accounts/A123/transactions/` | **Rejected**. | Trailing slash does not match published route. |
| `/v1/accounts/A%3123/transactions` | **Rejected**. | Percent-encoding disallowed by profile. |
| `/v1/accounts/A123%2Ftransactions` | **Rejected**. | Encoded slash can alter segment structure. |
| `/v1/accounts/%252e%252e/transactions` | **Rejected**. | Contains percent-encoding / double encoding. |
| `/v1/accounts/A123;role=admin/transactions` | **Rejected**. | `;` / matrix parameter unsupported by profile. |
| `/v1/Accounts/A123/transactions` | **Rejected** if route only supports lowercase `accounts`. | Do not lowercase paths arbitrarily. |

A rejected path **must never be auto-corrected and verified against the old signature**. If the client intends to call a different canonical path, it must construct a new request and re-sign that exact path.

## 6. Java 17+: Validating Canonical Paths Before HMAC Verification

The code below **deliberately adopts Strategy A**: accepting only unreserved ASCII in the path, forbidding ambiguous forms, and requiring explicit routes. It focuses on illustrating the principle of "signing the exact path used by the router", not a complete HTTP framework. The outer HTTP adapter must supply the **raw path and raw query prior to decoding/rewriting**, detect duplicate headers and CR-LF, enforce request size limits, forbid GET bodies, and ensure the post-verification router does not alter path semantics.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.HexFormat;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class StrictHmacPathVerifier {
    private static final String ORIGIN = "https://api.example.test";
    private static final String VERSION = "hmac-path-v1";
    private static final String QUERY = "limit=20";
    private static final String PREFIX = "HMAC-PATH-V1";
    private static final HexFormat HEX = HexFormat.of();
    private static final Duration ALLOWED_SKEW = Duration.ofMinutes(5);
    private static final Duration NONCE_TTL = Duration.ofMinutes(11);

    // Adapter provides raw path/query, not decoded and normalized.
    public record Request(
            String method, String rawPath, String rawQuery,
            String trustedOrigin, String accept, String keyId,
            String signatureVersion, String timestamp, String nonce,
            byte[] body, String signatureHex) {}

    public record Credential(
            byte[] secret, boolean active, String origin,
            Set<String> permittedVersions) {}

    public interface CredentialStore {
        Credential find(String keyId);
    }

    public interface NonceStore {
        // Shared across instances; atomic insert-if-absent with TTL.
        boolean claim(String keyId, String nonce, Duration ttl);
    }

    // Never silently remove dot-segments or percent-decode.
    public static boolean isCanonicalPath(String rawPath) {
        if (rawPath == null || !rawPath.startsWith("/")) return false;
        if ("/".equals(rawPath)) return true; // Root if permitted by another route.
        if (rawPath.endsWith("/")) return false;
        String[] segments = rawPath.substring(1).split("/", -1);
        for (String segment : segments) {
            if (segment.isEmpty()
                    || ".".equals(segment) || "..".equals(segment)) {
                return false;
            }
            for (int i = 0; i < segment.length(); i++) {
                char c = segment.charAt(i);
                boolean unreserved = (c >= 'A' && c <= 'Z')
                        || (c >= 'a' && c <= 'z')
                        || (c >= '0' && c <= '9')
                        || c == '-' || c == '.' || c == '_'
                        || c == '~';
                if (!unreserved) return false;
            }
        }
        return true;
    }

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        String digest = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        String canonical = String.join("\n",
                PREFIX,
                r.method(),
                ORIGIN,
                r.rawPath(),
                r.rawQuery(),
                "accept:" + r.accept(),
                "x-key-id:" + r.keyId(),
                "x-signature-version:" + r.signatureVersion(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                digest);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmacSha256(byte[] key, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(message);
    }

    public static boolean verify(
            Request r, CredentialStore credentials,
            NonceStore nonces, Clock clock)
            throws GeneralSecurityException {
        if (r == null || r.method() == null || r.rawPath() == null
                || r.rawQuery() == null || r.trustedOrigin() == null
                || r.accept() == null || r.keyId() == null
                || r.signatureVersion() == null || r.timestamp() == null
                || r.nonce() == null || r.body() == null
                || r.signatureHex() == null) return false;

        // Reject ambiguous paths before canonicalization/HMAC.
        if (!isCanonicalPath(r.rawPath())
                || !r.rawPath().matches(
                    "/v1/accounts/[A-Za-z0-9_-]{1,64}/transactions")
                || !QUERY.equals(r.rawQuery())
                || !"GET".equals(r.method())
                || !ORIGIN.equals(r.trustedOrigin())
                || !"application/json".equals(r.accept())
                || !VERSION.equals(r.signatureVersion())
                || !r.keyId().matches("[A-Za-z0-9._-]{1,128}")
                || !r.nonce().matches("[A-Za-z0-9_-]{16,128}")
                || r.body().length != 0
                || !r.signatureHex().matches("[0-9a-f]{64}")) {
            return false;
        }

        Instant timestamp;
        try {
            timestamp = Instant.parse(r.timestamp());
        } catch (DateTimeParseException ex) {
            return false;
        }
        if (timestamp.getNano() != 0
                || !timestamp.toString().equals(r.timestamp())
                || Duration.between(clock.instant(), timestamp)
                    .abs().compareTo(ALLOWED_SKEW) > 0) {
            return false;
        }

        Credential credential = credentials.find(r.keyId());
        if (credential == null || !credential.active()
                || credential.secret() == null
                || credential.secret().length == 0
                || !ORIGIN.equals(credential.origin())
                || credential.permittedVersions() == null
                || !credential.permittedVersions().contains(VERSION)) {
            return false;
        }

        byte[] expected = hmacSha256(
                credential.secret(), canonicalBytes(r));
        byte[] supplied = HEX.parseHex(r.signatureHex());
        if (!MessageDigest.isEqual(expected, supplied)) return false;

        // Claim nonce only after MAC matches; authorization still follows.
        return nonces.claim(r.keyId(), r.nonce(), NONCE_TTL);
    }
}
```

In this example, **`isCanonicalPath` does not transform the path**—it only accepts or rejects. A path like `/v1/accounts/A123/./transactions` cannot "accidentally" become a valid signed path after `normalize()`. However, the verifier must still enforce **route** and **account read authorization**: a request to `/v1/accounts/B999/transactions` with a valid HMAC computed by some credential does not prove the caller has permission to view `B999`.

### Inspecting `java.net.URI` APIs Without Misusing Them in Security Steps

When writing a Java client:

```java
import java.net.URI;

URI uri = URI.create(
        "https://api.example.test/v1/accounts/A123/transactions?limit=20");
String rawPath = uri.getRawPath();   // Encoded/raw path of the URI object
String path = uri.getPath();         // Percent-decoded path
String rawQuery = uri.getRawQuery(); // Raw query in the URI object
```

`getRawPath()` and `getPath()` **are not interchangeable** in a signing contract. When a URI contains `%2F`, the decoded path value may contain a new `/` character, altering the segments the caller intended to sign. `URI.normalize()` provides syntactic dot-segment handling, but **is not a complete security normalization function** for an HMAC API: it does not align how proxies/frameworks percent-decode, handle encoded slashes, or perform routing.

On a Java server, never assume `getRequestURI()`, `getPathInfo()`, or framework API variants always return the same **raw target**. Some servers/proxies decode or strip dot segments before the application reads them. Test your exact framework, define the ingress boundary, and reject raw path forms that cannot be preserved end-to-end.

## 7. Proxy/Gateway: Where Should Normalization Happen?

A common deployment topology:

```mermaid
sequenceDiagram
    participant C as HMAC Client
    participant G as API Gateway
    participant V as HMAC Verifier
    participant R as Router / Handler

    C->>C: Sign canonical containing rawPath
    C->>G: HTTPS request raw path + signature
    Note over G: Path rewrite? decode %XX? strip prefix?
    G->>V: Forward request with trusted route metadata
    V->>V: Validate canonical path and reconstruct message
    V->>V: Verify HMAC + timestamp/nonce
    alt Invalid path or HMAC
        V-->>C: Reject
    else Verified
        V->>R: Pass verified path/identity
        R->>R: Authorize against verified resource
        R-->>C: Response
    end
```

There are two common layouts:

**Option 1 — Gateway verifies HMAC before rewriting.** The gateway receives the client-sent raw path; it verifies it per contract, checks key scope/audience, and enforces replay protection. The gateway then forwards the authenticated request to the backend over TLS/mTLS or an equivalent trusted channel. The backend trusts caller identity metadata only from the **authenticated gateway**, must block network bypasses, and must ensure the post-rewrite route still matches the authorized resource.

**Option 2 — Backend verifies HMAC behind the gateway.** The gateway must forward equivalent canonical data and a **trusted source for the raw path** required by the contract. If the gateway rewrites before backend verification, you may need a contract signing a **logical target** understood identically by both sides; never trust client-supplied `X-Original-URI`. The gateway must strip spoofable incoming headers, attach protected metadata over the upstream channel, and the backend must accept it only from a valid gateway.

**There is no "naturally right" choice for every gateway.** You must explicitly decide **which request is signed**, **at which boundary it is verified**, **which request the router executes**, and **how those three entities are bound together**.

### Edge Cases

- **Prefix stripping:** client signs `/public/v1/accounts/A123`, backend sees `/v1/accounts/A123`; if the verifier uses only the post-rewrite backend path, the MAC fails. Removing the prefix from signing altogether can weaken public route binding; an intentional contract is required.
- **Double decoding:** gateway decodes `%252F` to `%2F`; backend framework decodes a second time to `/`. An intermediate inspection filter may miss the resulting encoded separator.
- **Dot-segment removal:** gateway strips `..` before the verifier logs/checks. Raw request tracing should happen at ingress, though avoid logging full paths/queries containing sensitive data unnecessarily.
- **HTTP/2 → HTTP/1.1:** adapters must keep the canonical target value consistent and must not arbitrarily sign framing bytes or pseudo-headers that downstream hops do not preserve.
- **Redirects:** a redirect from `/v1/a` to `/v1/a/` creates a **new request target**; a client resending must verify the destination and **re-sign**, never reuse the old signature.

## 8. Path Normalization, Replay, and Authorization

Path normalization is part of integrity protection; it **does not replace** other controls:

1. **HMAC:** binds the canonical path/URI, method, and signed fields to the credential's secret.
2. **Timestamp + nonce:** both must appear in the canonical request, checked by the server against a time window, with nonces claimed atomically in a store shared across instances. Replaying the exact request yields a matching HMAC, yet the reused nonce must be rejected.
3. **Key scope and rotation:** `X-Key-Id` looks up an active credential bound to tenant/service/audience and signature version. Rotating keys does not fix inconsistent path canonicalization; changing the contract requires a new version.
4. **Authorization:** once you have caller identity and the **verified resource route**, verify the caller's permissions against the account ID, file ID, or corresponding resource.
5. **Transport identity:** the client must verify the server's TLS certificate/hostname; HMAC requests neither replace HTTPS nor encrypt data.

A signature on `/v1/accounts/B999/transactions` can be valid if the caller holds their own shared secret. The server must still reject it if the caller **is not authorized** to view `B999`. Conversely, noncanonical paths must be rejected even if the credential has permission to read the resource that some layer would produce after normalization.

## 9. Path Normalization Test Matrix

Maintain **golden fixtures** containing method, origin, raw path, raw query, signed headers, body bytes/digest, canonical UTF-8 bytes, expected MAC, and the route executed by the backend. Run the same fixtures across the client SDK, gateway, and server.

| Test | Expected result under illustrative contract |
| --- | --- |
| `/v1/accounts/A123/transactions`, query `limit=20`, valid HMAC. | Path accepted; nonce check and authorization proceed. |
| Insert `/./` or `/../` into path. | Reject noncanonical path; do not normalize and reuse old MAC. |
| Insert double slash `//` or trailing slash. | Reject per path grammar. |
| Change route segment casing: `/Accounts/`. | Route mismatch; do not silently lowercase. |
| Insert `%2F`, `%5C`, `%2e`, `%252F`. | Reject because the profile forbids percent-encoding. |
| Add `;`/matrix parameter to a segment. | Reject; prevent the framework from stripping parameters and routing elsewhere. |
| Insert backslash, space, control characters, or raw Unicode. | Reject under strict ASCII path policy. |
| Replace `A123` with `B999` while keeping old signature. | Signature mismatch; even if validly re-signed, authorization for B999 is required. |
| Keep path, change `limit=20` to `limit=200`. | Rejected by query contract; do not omit query from signature. |
| Client signs decoded `getPath()` while server signs `getRawPath()`. | Mismatch detected; client and server must follow one canonical profile. |
| Gateway strips prefix or rewrites encoded path. | Differential identified per hop; contract specifies pre- vs. post-rewrite verification. |
| Client injects `X-Original-URI` directly. | Strip/ignore untrusted header; backend never treats it as a trusted raw path. |
| HTTP/1.1 and HTTP/2 on the same logical request. | Identical canonical target if adapters satisfy the contract. |
| Valid MAC but expired timestamp or reused nonce. | Rejected by replay layer. |
| Revoked key, disallowed version, wrong route or audience. | Rejected by key policy; no fallback. |
| Valid MAC, valid path, but caller lacks account read permission. | Rejected by authorization. |

### Practice Exercises

1. Construct the request `GET /v1/accounts/A123/transactions?limit=20`, compute canonical UTF-8 bytes and HMAC-SHA256 per Section 5's profile; print the MAC in lowercase hex.
2. Keeping the original MAC, replace the path in turn with `/./`, `//`, `%2F`, and `%252F` variants; note whether the failure occurs at **path validation**, **route check**, or **HMAC**.
3. Call `URI.getRawPath()` and `URI.getPath()` on a URI containing `%2F`; observe the two different strings and explain why picking the wrong API can break the contract.
4. Configure a gateway rewriting `/public/v1` to `/v1`; inspect the raw path at each hop and choose a verification point ensuring route semantics cannot drift.
5. Change account ID `A123` to `B999` and re-sign with the client's own valid key; verify that **authorization** still checks permission to read `B999`.
6. Replay the exact request twice within the timestamp window; distinguish the HMAC outcome from the nonce-store outcome.

## 10. Implementation Checklist

- [ ] A published **signature version** specifies the raw/canonical path format, encoding, delimiters, and path/query boundary.
- [ ] Ambiguous paths are rejected, or normalized via **a single deterministic versioned algorithm** before signing/processing.
- [ ] Dot segments, encoded slashes/backslashes, double encoding, double slashes, trailing slashes, matrix parameters, Unicode, and casing follow explicit policy.
- [ ] Neither `URLDecoder` nor repeated decoding is used to "fix paths"; `URI.normalize()` is never assumed to solve security issues.
- [ ] Method, origin/audience, path, query, signed headers, and body/digest are signed or equivalently bound per contract.
- [ ] The HTTP adapter supplies the **actually received raw path** or a reliably canonicalized logical target; the router handles **the exact verified resource**.
- [ ] Gateways/proxies strip spoofable forwarding headers and have explicit rewrite policies; tested end-to-end from client to backend.
- [ ] The server looks up the key ID from a trusted store, checks key scope/version/rotation, and compares formatted HMACs using an appropriate constant-time function.
- [ ] Timestamps/nonces are signed and checked for replay using an atomic nonce store across instances.
- [ ] Account/resource authorization runs after authentication; HTTPS/TLS verifies the server and protects transport.
- [ ] Golden fixtures and negative tests exist for path encoding, proxy rewrites, route ambiguity, and access permissions.

**Key takeaway:** *Path normalization* in HMAC HTTP requests is not just about making URLs look tidy. The overriding requirement is that **the client signs, the verifier checks, and the router/authorizer processes the exact same resource identity**. A strict profile can reject ambiguous paths rather than auto-correcting them; a more flexible profile must publish a versioned normalization algorithm, apply it consistently at every hop, and guarantee no subsequent decoding or rewrite alters the target after signature verification.

# Path Parameters in HMAC Authentication for HTTP Requests

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **path parameters** from route templates, query parameters, the HTTP method, and the HTTP body.
- Explain why a path parameter value **must be bound to the signed data** whenever it determines which resource an API reads or updates.
- Identify the exact **raw path/request-target** used by both the client and the verifier in the `canonical request`.
- Recognize bugs caused by percent-encoding, encoded slashes, dot segments, double slashes, Unicode, route normalization, and reverse proxy/API gateway rewrites.
- Design an HMAC-SHA256 signing contract for an endpoint with a path parameter, verify the signature in Java/JCA, and pass the authenticated identity to the backend.
- Distinguish **HMAC authentication** from **authorization on the resource in the path**, while enforcing timestamp/nonce replay protection and secret lifecycle/key rotation.
- Build an end-to-end test suite that catches mismatches among the **signed** path, **verified** path, and **actually processed** resource.

> **Scope:** This lesson belongs to the **URLs and paths** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module covers HTTP authentication using a shared secret and a canonical request containing method, URI, headers, or body, combined with signature verification, replay protection, key rotation, and gateway testing. The direct topic here is **path parameters**; the remaining concepts clarify how to protect them. The signing contract in the examples is a convention for this lesson, not a universal standard across all APIs.

## 1. What Is a Path Parameter?

A **path parameter** is a dynamic value embedded **inside the URL path**, commonly used to identify a specific resource. When designing routes, developers write a **route template**; when sending a request, the client uses the **actual path with placeholders substituted**.

Example:

```text
Route template: PUT /v1/warehouses/{warehouseId}/settings
Actual request: PUT /v1/warehouses/WH-17/settings
Path parameter: warehouseId = WH-17
```

In the template, `{warehouseId}` marks a dynamic slot. It is **not** the literal string sent by the client. If the client updates a different warehouse, the request-target changes:

```text
PUT /v1/warehouses/WH-17/settings
PUT /v1/warehouses/WH-99/settings
```

These two requests address **two different resources**. If the server signs only the body, the signature cannot tell warehouse `WH-17` apart from `WH-99`. In an HMAC system, this is a critical security boundary.

### How Does a Path Parameter Differ from a Query Parameter?

```http
PUT /v1/warehouses/WH-17/settings?mode=replace HTTP/1.1
Host: api.example.test
```

| Component | Value | Role |
|---|---|---|
| HTTP method | `PUT` | Action to perform |
| Path | `/v1/warehouses/WH-17/settings` | Locates the endpoint and resource |
| Path parameter | `warehouseId = WH-17` | Resource identifier extracted from a path segment |
| Query string | `mode=replace` | Parameters after `?`, not part of path segments |
| Route template | `/v1/warehouses/{warehouseId}/settings` | Pattern used by the router to match routes; **not the request-target sent on the wire** |
| Body | e.g., JSON settings | Representation or business payload sent along |

**There is no rule saying only path parameters need signing while queries do not.** If a query affects the action, resource, permissions, filter, or business outcome, the query must also be bound by HMAC or an equivalent control.

## 2. Why Are Path Parameters Security-Sensitive Data?

Consider the API:

```http
PUT /v1/warehouses/WH-17/settings HTTP/1.1
Content-Type: application/json

{"allowBackorder":false}
```

The client is authorized to update warehouse `WH-17`. Suppose the client only computes:

```text
signature = HMAC-SHA256(K, SHA256(rawBody))
```

A party able to modify requests **without knowing `K`** can keep the body and signature intact while swapping the path:

```text
/v1/warehouses/WH-17/settings
        to
/v1/warehouses/WH-99/settings
```

Because the path was not signed, the body's HMAC stays unchanged. If the backend trusts that "the signature is valid, so go ahead and update the target warehouse", an attacker can affect an unintended resource.

**Fix:** sign the HTTP method, **the request-target containing the actual path parameter**, significant headers/fields, and the body digest:

```text
signature = HMAC-SHA256(K, canonical(
    method, actualRequestTarget, signedHeaders, bodyDigest, timestamp, nonce
))
```

When `WH-17` is replaced with `WH-99`, `actualRequestTarget` changes and the old signature no longer matches. However, this **protects only the integrity of the signed path**. If a client possessing its own secret intentionally signs a request targeting another warehouse, the HMAC can still be valid; the backend **must verify permissions on the specified warehouse**.

### Two Invariants to Keep Separate

1. **Cryptographic invariant:** the path containing `warehouseId` fed into HMAC by the verifier must represent the exact target the client signed; any out-of-contract change invalidates the signature.
2. **Authorization invariant:** the authenticated principal must hold permission to perform that method on **the resource identified by the executed path**.

A system can satisfy invariant (1) while still violating (2). That is why authentication and authorization must remain two distinct steps.

## 3. Route Template, Raw Path, Decoded Path, and Request-Target

In practice, a request has multiple **path representations**. Mixing them up during canonicalization is a common source of mismatches or bypasses.

| Representation | Example | Notes |
|---|---|---|
| **Route template** | `/v1/warehouses/{warehouseId}/settings` | Pattern in router code; holds no specific warehouse value |
| **Raw path / encoded path** | `/v1/warehouses/WH-17/settings` | Path representation before contract URL-decoding |
| **Raw path with percent-encoding** | `/v1/warehouses/%57H-17/settings` | `%57` decodes to `W`, but **the raw bytes differ** |
| **Decoded path** | `/v1/warehouses/WH-17/settings` | May already be decoded by a library/proxy; never substitute blindly for raw path |
| **Origin-form request-target** | `/v1/warehouses/WH-17/settings?mode=replace` | Includes **path + query**; excludes scheme/host/fragment |
| **Full URI/URL** | `https://api.example.test/v1/warehouses/WH-17/settings` | Includes scheme and authority; differs from origin-form request-target |

HTTP/1.1 has multiple request-target forms depending on context (such as origin-form and absolute-form), while HTTP/2 uses corresponding pseudo-headers, including `:path`. The signing contract must specify how **data received in each protocol version** maps to a common signing representation. Do not assume `request.getPathInfo()`, `request.getRequestURI()`, `URI.getPath()`, and `URI.getRawPath()` are always equivalent across containers and proxies.

### Sign the Template or Sign the Actual Path?

Never sign:

```text
PUT
/v1/warehouses/{warehouseId}/settings
```

Because every warehouse shares the same template, the signed path **does not bind the `warehouseId` value**.

Sign the agreed **actual request path** representation:

```text
PUT
/v1/warehouses/WH-17/settings
```

If a contract normalizes path parameters to decoded values instead of the raw path, it must specify byte-level normalization **precisely**, ensuring router and handler interpret identically. For high-security endpoints, choosing IDs composed purely of URL-safe characters and **forbidding ambiguous encodings** is usually simpler.

## 4. Percent-Encoding and Error-Prone Variants

Percent-encoding represents a byte in a URI as `%HH`, where `HH` are two hex digits. In paths, discrepancies between **signed bytes** and the **executed route** can create security bugs.

| Caller-sent variant | Risk if layers interpret differently | Defensive option |
|---|---|---|
| `WH-17` vs. `%57H-17` | Same ID after decode, different raw path; signed one way, routed another | Specify signing the raw path or a single normalization rule |
| `A%2FB` | `%2F` becomes `/`, potentially splitting **one segment into two** | Reject encoded slashes or specify/verify consistent handling |
| `%252F` | First decode yields `%2F`, second decode yields `/` | Never double-decode; reject ambiguous/double encoding |
| `.%2E` or `..` | Creates dot-segment after decode, potentially changing path upon normalization | Reject dot-segments if disallowed by endpoint |
| `//` or trailing slash | Proxies/routers may collapse slashes or redirect | Specify trailing/multiple slash rules; reject if outside grammar |
| `%5C` or `\` | Framework or proxy may treat backslash as delimiter | Reject in IDs if unneeded |
| `;` in path | Some frameworks parse matrix/path parameters after `;` | Specify upfront; reject if unsupported |
| Plain vs. combining Unicode | May render identically yet have different UTF-8 bytes | Unicode normalization contract or opaque URL-safe IDs |
| Casing in `WH-17` | Router, DB, or client may treat casing differently | Fix case sensitivity and enforce consistently |

**There is no universal "safely normalize any URI" function suitable for every API.** Automatically sorting queries, decoding `%2F`, replacing slashes, or normalizing Unicode can change resource meaning. A system must select **one concrete policy**, publish it as part of the contract, and test it across real infrastructure.

### Simple Profile for This Practice Lesson

To eliminate most ambiguity, we define our illustrative endpoint to accept only:

```text
/v1/warehouses/{warehouseId}/settings
warehouseId = [A-Za-z0-9][A-Za-z0-9_-]{0,63}
```

This means IDs are **1–64 ASCII characters** long, containing no slashes, percent signs, dots, or spaces. This contract **does not accept query strings** on the `PUT` endpoint under discussion. The raw path must match the pattern exactly, so `%57H-17`, `WH%2D17`, `WH%2F17`, extra slashes, or `?mode=...` are all rejected.

This is a **deliberate choice** for an illustrative endpoint, not a mandatory rule for all URLs. If an application needs UUIDs with dots, Unicode, or queries, define and test a broader contract version instead of "quietly" loosening the parser.

## 5. HMAC-SHA256 Contract for a Path Parameter

Example: partner `partner-17` updates settings for warehouse `WH-17` via `PUT`. Client and server hold the secret associated with `(clientId=partner-17, keyId=k2, environment=production)`.

To keep focus on the path parameter, the `hmac-warehouse-v1` contract specifies:

| Position | Canonical line | Data source |
|---|---|---|
| 1 | `PUT` | Actual method; forbid method overrides on the endpoint |
| 2 | `/v1/warehouses/WH-17/settings` | **Actual raw request-target**, matching route grammar; no query |
| 3 | `host:api.example.test` | Trusted public host; canonicalized per contract |
| 4 | `content-type:application/json` | Required media type, single-valued |
| 5 | `x-client-id:partner-17` | Client ID, with format/length bounds |
| 6 | `x-key-id:k2` | Key version, signed |
| 7 | `x-timestamp:<unix-seconds>` | Decimal Unix timestamp, signed |
| 8 | `x-nonce:<random-nonce>` | Random nonce, signed |
| 9 | `body-sha256:<base64url-digest>` | Unpadded Base64URL of SHA-256 over raw body bytes |

Byte-level rules:

- Lines are separated by **LF** (byte `0x0a`), with no trailing newline after the last line.
- Encode the canonical string in **UTF-8** before computing HMAC.
- Method is always `PUT` in this profile; the raw request-target must match the route grammar exactly and **preserve every character of `warehouseId`**.
- Required headers are verified **single-valued**, with no CR/LF or ambiguous values. Never blindly trust client headers before verification.
- Body digest uses `SHA-256` over the **exact raw body bytes** the client sends; never parse and re-serialize JSON.
- The tag is the 32-byte `HMAC-SHA256(secret, canonicalBytes)`, encoded as **unpadded Base64URL** in `X-Signature`. The `X-Signature` header itself is excluded from the signed string.
- Because method, path, query profile, content type, and metadata are fixed, if the system later adds `If-Match`, `Idempotency-Key`, or permission-affecting headers, the contract must be **versioned up and sign those new fields** or bind them through another trusted context.

### Signed Request

```http
PUT /v1/warehouses/WH-17/settings HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: <current-unix-seconds>
X-Nonce: <128-bit-nonce>
X-Signature: <base64url-hmac-tag>

{"allowBackorder":false,"reorderThreshold":20}
```

Items inside `<...>` are **placeholders** and must be replaced with real data before sending. With the UTF-8 body above and **no trailing newline**, the canonical string is:

```text
PUT
/v1/warehouses/WH-17/settings
host:api.example.test
content-type:application/json
x-client-id:partner-17
x-key-id:k2
x-timestamp:<current-unix-seconds>
x-nonce:<128-bit-nonce>
body-sha256:<base64url-sha256-of-exact-raw-body>
```

**Key point:** the signed string contains the real `WH-17`, not `{warehouseId}`. Changing the path to `/v1/warehouses/WH-99/settings` after signing changes the canonical request and invalidates the old signature.

## 6. Processing Flow Across Client, Gateway, Verifier, and Backend

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / reverse proxy
    participant V as HMAC verifier
    participant K as Key store
    participant N as Shared nonce store
    participant A as Backend
    C->>C: Select warehouseId=WH-17, build rawTarget matching grammar
    C->>C: Finalize method, headers, raw body; fresh timestamp and nonce
    C->>C: HMAC-SHA256 over canonical bytes containing rawTarget
    C->>G: HTTPS PUT /v1/warehouses/WH-17/settings + signature
    G->>V: Forward request per contract without altering signed fields
    V->>V: Validate rawTarget/headers/format/timestamp
    V->>K: Look up (environment, clientId, keyId)
    K-->>V: Secret and owner principal, still active
    V->>V: Build canonical from actual request; compare HMAC
    alt Invalid key or signature
        V-->>G: Authentication failure
        G-->>C: Reject
    else Valid HMAC
        V->>N: Atomic insert-if-absent(clientId, nonce)
        alt Duplicate nonce or store unavailable
            V-->>G: Replay rejection / fail closed
            G-->>C: Reject
        else Fresh nonce
            N-->>V: Inserted
            V->>A: Authenticated principal and request/route target
            A->>A: Extract warehouseId=WH-17, check resource permission
            A->>A: Validation, concurrency, transaction
            A-->>G: Business response
            G-->>C: HTTPS response
        end
    end
```

There are **three boundaries to control**:

1. **Client → verifier:** the real path signed by the client must match what the verifier receives and canonicalizes. Never use a route template as the signed message.
2. **Verifier → router/backend:** the path/resource handled by the backend must carry the **same semantics** as the verified path. If a gateway rewrites or the backend decodes differently, fail closed or establish a protected transformation contract.
3. **Authentication → authorization:** the verifier confirms the request used the right key; the backend confirms the principal has permissions on the **selected `warehouseId`**.

If the backend receives a client-supplied header like `X-Warehouse-Id` or `X-Authenticated-Principal`, never use it to override verified route/identity data. The gateway must strip/overwrite internal headers from public requests and block direct backend access bypassing the verifier.

## 7. Java 17+: Binding `warehouseId` to the HMAC Signature

This self-contained example intentionally uses a **narrow path profile**: a single endpoint, no query, ASCII URL-safe ID. The class illustrates extracting the path parameter from the **actual request-target** and placing that exact value into the canonical request before calling `javax.crypto.Mac`. It **does not perform full HTTP parsing itself**.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.Locale;
import java.util.Objects;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedWarehousePathV1 {
    // Contract allows only /v1/warehouses/{id}/settings, no query.
    private static final Pattern TARGET = Pattern.compile(
            "^/v1/warehouses/([A-Za-z0-9][A-Za-z0-9_-]{0,63})/settings$");
    private static final Pattern SIGNATURE =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();

    private SignedWarehousePathV1() {}

    public record RequestParts(
            String method, String rawTarget, String publicHost,
            String contentType, String clientId, String keyId,
            String timestamp, String nonce, byte[] rawBody) {}

    /** Extract path param only if rawTarget matches the full route grammar. */
    public static String warehouseId(String rawTarget) {
        Matcher m = TARGET.matcher(Objects.requireNonNull(rawTarget));
        if (!m.matches()) {
            throw new IllegalArgumentException("Unsupported request-target");
        }
        return m.group(1);
    }

    /** Canonical request following published order and LF delimiters. */
    public static String canonical(RequestParts r)
            throws GeneralSecurityException {
        Objects.requireNonNull(r);
        if (!"PUT".equals(r.method())) {
            throw new IllegalArgumentException("Expected PUT");
        }
        warehouseId(r.rawTarget()); // Reject encoded slash, query, dot, ...
        if (!"application/json".equals(r.contentType())) {
            throw new IllegalArgumentException("Invalid content type");
        }

        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(Objects.requireNonNull(r.rawBody()));
        String bodyHash = B64.encodeToString(digest);

        return String.join("\n",
                "PUT",
                r.rawTarget(),  // RAW target containing the chosen warehouseId!
                "host:" + r.publicHost().toLowerCase(Locale.ROOT),
                "content-type:" + r.contentType(),
                "x-client-id:" + r.clientId(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "body-sha256:" + bodyHash);
    }

    private static byte[] mac(byte[] secret, RequestParts r)
            throws GeneralSecurityException {
        Mac instance = Mac.getInstance("HmacSHA256");
        instance.init(new SecretKeySpec(secret, "HmacSHA256"));
        return instance.doFinal(
                canonical(r).getBytes(StandardCharsets.UTF_8));
    }

    public static String sign(byte[] secret, RequestParts r)
            throws GeneralSecurityException {
        return B64.encodeToString(mac(secret, r));
    }

    public static boolean verify(
            byte[] secret, RequestParts received, String signature)
            throws GeneralSecurityException {

        if (signature == null ||
                !SIGNATURE.matcher(signature).matches()) {
            return false;
        }
        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (supplied.length != 32 ||
                !B64.encodeToString(supplied).equals(signature)) {
            return false;
        }

        byte[] expected = mac(secret, received);
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        // Simulation only: real provisioning must store/issue secrets
        // securely; the verifier never generates a new key per request.
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);
        byte[] nonceBytes = new byte[16];
        new SecureRandom().nextBytes(nonceBytes);
        String nonce = B64.encodeToString(nonceBytes);

        RequestParts original = new RequestParts(
                "PUT", "/v1/warehouses/WH-17/settings",
                "api.example.test", "application/json",
                "partner-17", "k2",
                Long.toString(Instant.now().getEpochSecond()),
                nonce,
                "{\"allowBackorder\":false,\"reorderThreshold\":20}"
                        .getBytes(StandardCharsets.UTF_8));

        String signature = sign(secret, original);
        if (!verify(secret, original, signature)) {
            throw new AssertionError("Valid request rejected");
        }

        RequestParts changedPath = new RequestParts(
                original.method(),
                "/v1/warehouses/WH-99/settings",
                original.publicHost(), original.contentType(),
                original.clientId(), original.keyId(),
                original.timestamp(), original.nonce(),
                original.rawBody());

        if (verify(secret, changedPath, signature)) {
            throw new AssertionError("Changed path accepted!");
        }
        System.out.println("Path-bound HMAC checks: PASS");
    }
}
```

### What Does This Example Guarantee?

- `warehouseId()` accepts only a single **unambiguous** route form. `WH-17` and `WH-99` are distinct targets; `%57H-17`, `WH%2F17`, and `?mode=replace` are rejected in this profile.
- `canonical()` includes **rawTarget containing the real path parameter value** in the HMAC alongside method, content type, client ID, key ID, timestamp, nonce, and body digest.
- `verify()` requires an **unpadded Base64URL 43-character** HMAC-SHA256 tag; after decoding, it must be **32 bytes**, re-encode identically, and match via `MessageDigest.isEqual`.
- The client demonstrates that merely changing `WH-17` to `WH-99` cannot reuse the old signature under the same secret.

### What the Code Does Not Yet Do

The code above illustrates **cryptography and a route grammar**. A production verifier must also check: strictly single-valued headers, timestamp format and window, a shared/atomic nonce store, key lookup by `(environment, clientId, keyId)`, revocation status, trusted public host, payload size limits, executed method/URI, tenant authorization, and transactions. Never build `RequestParts` from a client-supplied canonical string; the server must construct it from the **actual received HTTP request** and ingress-authenticated metadata.

The `warehouseId()` method extracts the ID strictly from the representation used in the signing contract. The backend should not re-parse the same URI with a different decoding rule and pick a new resource. You can pass the **resource ID resolved by the trusted parser**, paired with the authenticated principal, over a protected internal context.

## 8. Gateways and Routers: Where Path Meaning Can Shift

In production, a client may send:

```text
PUT https://api.example.test/public/v1/warehouses/WH-17/settings
```

Yet the reverse proxy forwards to the backend:

```text
PUT /v1/warehouses/WH-17/settings
```

If the client signs `/public/v1/warehouses/WH-17/settings` while the post-proxy verifier signs `/v1/warehouses/WH-17/settings`, the HMACs differ. If the verifier takes an "original path" from an unprotected header while the router uses the rewritten path, a **semantic mismatch** can occur rather than just a signature error.

### Two Common Designs

**A. Verify at the edge before rewriting.** The edge verifier uses the public request-target per contract; upon verification, it forwards the verified principal and resource identity over a trusted internal channel. The backend must not accept traffic bypassing the edge and must never trust client-injected identity headers.

**B. Verify at the service after rewriting.** The ingress must supply the signed representation matching the public request via a trusted mechanism **that clients cannot spoof**. The contract must bind the original path to the actual route executed by the backend; every transformation must be specified and tested consistently.

Never blindly use `X-Original-URI`, `X-Rewrite-URL`, or `X-Forwarded-*` from Internet requests: clients can inject those headers. If required, the authorized ingress must strip/overwrite them, secure the internal hop, and pass only contract-canonicalized values.

### Essential Proxy Tests

- Requests with double `//`, trailing slashes, and `.`/`..` in the path.
- `%2F`, `%2f`, `%252F`, `%5C`, and invalid percent-encoded sequences.
- Case-sensitive path parameters: `WH-17` vs. `wh-17`.
- Public vs. internal `Host` headers, HTTP/2 `:authority`, and paths through CDNs/LBs.
- Prefix rewrites, path normalization, and whether the router executes a resource different from the verified `warehouseId`.
- Requests hitting the backend directly bypassing the verifier; forged identity headers sent by clients.

**General expectation:** requests are rejected if outside the contract, or pass through every layer with **the exact same resource identifier**. Never accept a state where "the signature is valid for ID A, yet the backend updates ID B".

## 9. Authentication, Authorization, and Path Resource Ownership

Suppose `partner-17` holds a valid secret and sends:

```http
PUT /v1/warehouses/WH-99/settings HTTP/1.1
X-Client-Id: partner-17
X-Key-Id: k2
X-Signature: <valid-hmac-created-by-partner-17>
```

If `WH-99` belongs to another partner, the HMAC **can still be valid**: `partner-17` genuinely created the request using its own key. Therefore the backend must verify:

```text
principal = partner-17       // Established after valid HMAC
warehouseId = WH-99         // From verified path and consistent route

authorization.canUpdateSettings(principal, warehouseId) == false
=> 403 Forbidden (or response per API's public policy)
```

This is an instance of **object-level authorization**: per-object access rights must be checked against the *principal–resource relationship*. Having `warehouseId` in a route does not prove the caller owns that warehouse.

When `warehouseId` is a guessable identifier, a legitimate client acting maliciously can probe IDs sequentially. Therefore:

- Use the **server-established principal after HMAC**, not an unverified `X-Client-Id` or client-sent `X-Authenticated-User` header.
- Map the warehouse ID to its tenant/owner on the backend and check permissions for the method/operation **before mutating state**.
- Do not rely solely on hard-to-guess IDs in place of authorization; random IDs do not grant permissions.
- For concurrent `PUT` updates, use `ETag/If-Match` to prevent lost updates. If `If-Match` affects business logic, **sign it in a dedicated contract**; this `hmac-warehouse-v1` example omits it and must not silently add it while accepting old signatures.
- Apply appropriate rate limiting and auditing while avoiding leaking ID lists or tenant details in public errors.

## 10. Replay Protection and Key Rotation Are Independent of Path Spelling

Even when the path is signed, an attacker can **replay the identical request with unchanged path, body, and signature** if replay protection is absent. HMAC binds data; it does not prove a request is being sent for the first time.

### Timestamp and Nonce

- Sign `x-timestamp` (e.g., Unix seconds) and `x-nonce` in the canonical request.
- The verifier checks the acceptance window, e.g., ±300 seconds per policy against a synchronized clock.
- **After HMAC succeeds**, record `(clientId, nonce)` in a store shared across all replicas using **atomic insert-if-absent**; do not use separate `GET` then `SET` or per-pod RAM caches.
- Retain the nonce until the request's timestamp is no longer acceptable, including requests arriving very early in the window.
- When the nonce store fails, sensitive endpoints need a safe policy; **fail closed** is the sensible default.

If a client retries the same operation while generating a new timestamp/nonce/signature, the replay gate treats it as a fresh request. For `PUT`, idempotency **does not** resolve all side effects, concurrency races, or retries after timeouts; conditional updates and business-level idempotency are still needed where appropriate.

### Key ID and Rotation

The client includes `x-key-id=k2` in the signed data. The verifier looks up the **exact key by `(environment, clientId, keyId)`**, optionally accepting `k1` and `k2` during a bounded transition window. Once `k1` is revoked, requests using it must be rejected immediately per policy even if a replica still holds an old cache entry.

**Key ID is not a secret**; the secret is the actual HMAC key. If a secret leaks, an attacker can sign **new request paths with fresh nonces**, and replay protection will not stop them. Key revocation, rotation, tenant isolation, and auditing are required.

## 11. Path Parameter Testing Matrix in HMAC

| Test case | Action | Expected result |
|---|---|---|
| Happy path | `PUT /v1/warehouses/WH-17/settings`, valid signature, active key, fresh nonce | Authn passes; if authorized, handler updates `WH-17` |
| Modify path parameter after signing | Sign `WH-17`, then swap target to `WH-99` | HMAC mismatch; handler does not execute |
| Switch method | Sign `PUT` but send `POST` with same target and body | Rejected per contract |
| Sign route template | HMAC over `/v1/warehouses/{warehouseId}/settings` | Tests must detect and forbid this design |
| Percent-encoded ID | `%57H-17`, `WH%2D17` | Rejected in unencoded ASCII profile |
| Encoded slash | `WH%2F17` or `WH%2f17` | Rejected; must not split into two segments |
| Double encoding | `WH%252F17` | Rejected; never double-decode |
| Dot-segment / double slash | `../`, `./`, `//` in raw path | Rejected or handled under one consistent contract across verifier/router |
| Out-of-contract query string | Append `?mode=replace` | Rejected under query-less `hmac-warehouse-v1` profile |
| Duplicate header | Two `X-Key-Id` or `X-Signature` headers | Rejected at ingress/verifier |
| Body altered after signing | Change `reorderThreshold` or add whitespace | HMAC mismatch due to signed raw-body hash |
| Wrong client/key scope | Send client A's key with `clientId` B | Does not authenticate as B |
| Revoked key | HMAC might verify under old secret | Rejected per key state |
| Second-time replay | Resend identical path/nonce/tag already used | Blocked before business logic |
| Multi-replica replay | Send two concurrent requests with same nonce | At most one request passes the nonce gate |
| Valid signature, wrong warehouse owner | Client A signs request targeting warehouse B | Authentication may pass; authorization must deny |
| Proxy rewrite | Prefix/`Host` changed or path decoded at gateway | Either matches contract for the same resource, or rejects |
| Backend receives spoofed header | Client sends `X-Authenticated-Principal: admin` | Has no effect on internal identity/permissions |

The matrix must run both **unit tests** for HMAC/route grammar and **integration tests** across the actual CDN, proxy, gateway, HTTP framework, and backend setup. Testing the Java helper alone cannot prove there is no mismatch between raw path and executed route.

## 12. Practice Exercise

An API exposes the endpoint:

```text
PUT /v1/teams/{teamId}/projects/{projectId}/settings
```

Clients sign requests with HMAC-SHA256 and send them through a reverse proxy. The backend serves multiple tenants; the verifier runs two replicas; keys rotate from `k1` to `k2`.

Design:

1. **Path parameter grammar:** specify allowed characters, length, case sensitivity, and handling of slashes/percent-encoding and Unicode for `teamId` and `projectId`.
2. **Canonical contract:** `PUT` method, **actual raw path** containing both real values, relevant headers, timestamp/nonce, and raw body digest, plus UTF-8/LF rules.
3. **Proxy handling:** state whether the verifier receives the public or internal path, and how to prove the handler uses the exact `teamId/projectId` checked by the verifier.
4. **Java verifier:** reject ambiguous paths, look up the key by `(env, clientId, keyId)`, recompute HMAC, compare tag bytes, check the shared nonce store, and construct the principal.
5. **Authorization:** the principal must hold permission to update a project belonging to that team; ownership relationships for both `teamId` and `projectId` must be checked, not just signature validity.
6. **Negative tests:** swap team/project ID after signing; inject `%2F` or `%252F`; flip method; prefix rewrite; replay across two replicas; use a revoked key; call backend directly.
7. **Retries and concurrency:** explain why an idempotent `PUT` still needs ETag/conditional updates or separate idempotency mechanisms where appropriate.

**Completion criteria:** You must demonstrate alignment among three things: **the path the client signed**, **the path the verifier checked**, and **the resource the backend actually modified**. Furthermore, a valid signature must never bypass **the principal's per-resource permissions**.

---

## Key Takeaways

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, **a path parameter is part of the concrete path identifying a resource**, not a placeholder name in a route template. When authenticating with HMAC, bind the **method and actual request-target containing the path parameter** into the canonical request, align percent-encoding/normalization across proxies, block ambiguous interpretations, and enforce permissions on the **resource after authentication**. Timestamps/nonces, key rotation, TLS, and gateway testing remain essential components of complete HTTP request protection.

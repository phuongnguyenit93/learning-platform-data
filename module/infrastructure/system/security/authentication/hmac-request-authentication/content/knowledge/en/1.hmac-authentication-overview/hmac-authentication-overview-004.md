# Server Verification of Requests with HMAC

## 1. What Does the Server Actually Need to Verify?

In **HTTP request authentication using HMAC (Hash-based Message Authentication Code)**, client and server are provisioned a **shared secret**. The client computes a signature from agreed HTTP request components; the server recomputes the signature with the matching secret and compares them. This lesson focuses on the **server verifying requests**: extracting the exact signed data, verifying the signature, bounding validity time, and preventing request replay.

After this lesson, you should be able to:

- Design a clear signing contract and reconstruct the **canonical request** on the server without depending on how JSON is parsed or framework processing order.
- Validate `keyId`, `timestamp`, `nonce`, signature, and request content in a safe order; reject invalid inputs.
- Explain why timing-leak-resistant signature comparison, **atomic** nonce storage, secret management during key rotation, and testing through proxies/API gateways are required.
- Distinguish **authentication** (the request came from a party holding the secret) from **authorization** (what that party is allowed to do), while recognizing the limits of HMAC.

> Scope: HMAC confirms the integrity of **fields included in the signing contract** and proves the sender knows the secret. HMAC does not encrypt the body, does not prevent replay on its own, does not replace TLS, and does not grant access permissions.

## 2. Starting from the Client–Server Signing Contract

Suppose a partner sends a transaction creation request:

```http
POST /v1/payments?expand=detail HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: merchant-42:v3
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: f4c390ac128d4f1b9af23496e67b0d2c
X-HMAC-Signature: <base64-of-32-byte-hmac>

{"amount":125000,"currency":"VND"}
```

The numbers and strings in the request are purely illustrative; this timestamp is not valid by default at test runtime. Client and server must agree on **every single byte** of the data to be signed. The example uses contract version `HMAC-SHA256` with the following rules:

| Component | Rule in example |
| --- | --- |
| Algorithm | `HmacSHA256`; signature transmitted in `X-HMAC-Signature` as standard Base64 (not Base64URL). |
| Method | Uppercase HTTP method name received by the server, e.g., `POST`. |
| Request target | Raw path plus raw query if present, in the exact order and percent-encoding received by the verifying component: `/v1/payments?expand=detail`. Do not auto-sort query parameters. |
| `Content-Type` | Example applies only to requests with `Content-Type: application/json`; server trims ASCII whitespace on both ends of the header value before signing. Do not alter value content. |
| `X-HMAC-Key-Id` | Key identifier used to look up the secret. Key ID is **not a secret**, yet is part of the signed string. |
| `X-HMAC-Timestamp` | Unix time in **seconds**, written in decimal digits, without signs or spaces. |
| `X-HMAC-Nonce` | Unique random string per request, e.g., 128 bits generated from a cryptographic random source and hex-encoded. |
| Body | SHA-256 of the **actual body bytes received**, prior to JSON parsing; result is a 64-character lowercase hex string. An empty body still has its own SHA-256. |
| Encoding | Canonical string UTF-8 encoded; lines separated by `LF` (`\n`), **no trailing LF**. |

The canonical request for the example has **exactly eight lines**, in order:

```text
HMAC-SHA256
POST
/v1/payments?expand=detail
content-type:application/json
x-hmac-key-id:merchant-42:v3
x-hmac-timestamp:1795838400
x-hmac-nonce:f4c390ac128d4f1b9af23496e67b0d2c
body-sha256:<hex-sha256-of-raw-body>
```

The last line above is a descriptive placeholder; when computing the signature, substitute the **actual hex hash value** without keeping `<...>`. Add no blank lines or whitespace. Formula:

```text
bodyHash    = lowercase_hex(SHA256(rawBodyBytes))
canonical   = join_with_LF(8_lines_without_final_LF)
expectedMac = HMAC_SHA256(sharedSecretBytes, UTF8(canonical))
signature   = Base64(expectedMac)
```

In real systems, the contract may additionally sign `Host`/authority, `Content-Encoding`, a specific header set, or use query-sorting rules. **The server cannot unilaterally change the contract**: adding/removing fields or normalizing differently from the client will cause signature failures or leave critical components unprotected. If the same secret is used across multiple services or tenants, bind audience/host or split keys by scope so a valid request cannot be accepted at the wrong destination.

## 3. Verification Flow on the Server

```mermaid
flowchart TD
    A[HTTP request reaches server or gateway] --> B[Validate syntax, size limits, and headers]
    B --> C[Extract raw target, raw body, and signed fields]
    C --> D[Check timestamp and key status]
    D --> E[Reconstruct canonical request, compute HMAC]
    E --> F{Signature valid?}
    F -- No --> X[Reject request]
    F -- Yes --> G{Atomic nonce insert into store succeeds?}
    G -- No, already exists --> X
    G -- Yes --> H[Bind authenticated principal]
    H --> I{Authorized to perform action?}
    I -- No --> J[403 Forbidden]
    I -- Yes --> K[Controller and business logic]
```

### Step 1 — Validate Input Before Computing HMAC

The server only accepts requests within published limits (e.g., body size, header size, and body read timeout). For this example, require `Content-Type`, `X-HMAC-Key-Id`, `X-HMAC-Timestamp`, `X-HMAC-Nonce`, and `X-HMAC-Signature` headers, with **each header appearing only once**. Reject duplicate values of the same name, comma-merged headers, line breaks inside values, or multiple ambiguous signature encodings.

Capture `method`, raw path/query, and raw body at the exact network layer chosen for verification. Do not use a decoded-and-re-encoded URL; do not serialize JSON from an object to compute the hash. The two bodies below carry the same JSON meaning yet **differ in bytes**, and therefore yield different signatures:

```json
{"amount":125000,"currency":"VND"}
```

```json
{ "currency": "VND", "amount": 125000 }
```

Reading the body in a filter must allow the controller layer to re-read the body afterward (e.g., a request wrapper capable of replaying bytes). For streaming frameworks, bound the buffer and choose a verification point so the stream is not inadvertently consumed leaving the controller with an empty body.

### Step 2 — Check Timestamp and Key Identifier

The server reads the timestamp in **seconds** and compares it with the server clock. For example, accept at most `±300` seconds skew:

```text
abs(serverEpochSeconds - requestEpochSeconds) <= 300
```

Missing, malformed, out-of-window, or far-future timestamps are all rejected. Servers must synchronize clocks (e.g., NTP), without excessively widening the window to mask clock drift.

`keyId` is used to look up the secret from the key store scoped to partner/tenant and check key status: allowed to verify, in transition period, expired, or revoked. **Do not trust `keyId` as an authenticated identity** before the signature verifies. Never take the secret from the request, URL, or a client-supplied value. Every secret must have a clear scope of use and lifecycle policy.

### Step 3 — Reconstruct Canonical String and Verify Signature

The server computes SHA-256 on the body bytes, assembles the canonical string per contract, and computes HMAC with the retrieved secret. Strictly Base64-decode the signature, require a **32-byte** result for HMAC-SHA256, and compare in a timing-leak-resistant manner, such as `MessageDigest.isEqual(expected, received)` in Java.

Do not compare Base64 signature strings using `String.equals(...)` and do not write a manual loop that exits at the first differing byte. Do not log secrets, full signatures, or sensitive bodies for troubleshooting. The server can log request ID, controlled key ID, internal error reason, and aggregate metrics; external responses should remain uniform to hinder key enumeration or state probing.

### Step 4 — Block Replay with Nonce

**A valid signature does not mean the request is fresh.** Someone who observes a signed request can replay that exact request within the timestamp window. After signature verification succeeds, the server must **insert the nonce into a shared store using an atomic put-if-absent operation**; if the nonce key already exists, reject.

Example with Redis (illustrative operation):

```redis
SET hmac:nonce:merchant-42:v3:f4c390ac128d4f1b9af23496e67b0d2c 1 NX EX 630
```

Here `NX` ensures only the first request claims the nonce, and `EX 630` sets expiration. With a `±300` second window, a timestamp can remain acceptable for up to **600 seconds**; a `630`-second TTL from first acceptance adds a 30-second buffer. Choose TTL based on the **full remaining time the timestamp can stay valid**, plus practical latency and skew, rather than half the window. Nonce keys must be namespaced by key ID/principal with appropriate scope, and all replicas must share the store.

If Redis or the nonce service fails, do not continue business processing as if the nonce were confirmed; return a temporary dependency error (such as `503`) or follow a designed fail-closed strategy. HMAC plus nonce only protects against **replaying a request with the same nonce**; two validly signed requests with different nonces can still execute the same business operation. For payment or order creation transactions, add an **idempotency key** and persist business outcomes to prevent duplicate execution.

### Step 5 — Authorize After Authentication

Only after both HMAC and nonce validate should you build an internal principal representing the partner/application and attach permissions/scopes from server configuration. Then check whether that principal is allowed to call the specific endpoint, tenant, or resource. For instance, `merchant-42` with a valid signature **still cannot** refund `merchant-99` without permission. An HMAC signature proves the sender holds the secret; it does not prove ownership of every resource ID in the body.

## 4. Java Example: Core Verifier

The following snippet illustrates **the verification core of the stated JSON request contract**, decoupled from any HTTP framework. The HTTP ingestion layer is responsible for checking duplicate headers, size limits, capturing exact raw target/raw body, and building `SignedRequest`. `KeyProvider` and `NonceStore` are interfaces for integrating secret manager/KMS and Redis or an equivalent store; **never** use an in-process `HashMap` as a nonce store in a multi-server environment.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

record SignedRequest(
        String method, String rawTarget, String contentType,
        String keyId, String timestamp, String nonce,
        String signatureBase64, byte[] rawBody) {}

interface KeyProvider {
    // Returns secret only if key is allowed to VERIFY at time now.
    Optional<byte[]> findVerificationSecret(String keyId, Instant now);
}

interface NonceStore {
    // Must be a system-wide atomic put-if-absent + TTL operation.
    // false: nonce already exists. Infrastructure failure: throw exception to fail-closed.
    boolean reserve(String keyId, String nonce, Duration ttl);
}

final class HmacRequestVerifier {
    private static final long ALLOWED_SKEW_SECONDS = 300;
    private static final Duration NONCE_TTL = Duration.ofSeconds(630);

    private final KeyProvider keys;
    private final NonceStore nonces;

    HmacRequestVerifier(KeyProvider keys, NonceStore nonces) {
        this.keys = keys;
        this.nonces = nonces;
    }

    boolean verify(SignedRequest r, Instant now) {
        if (!validSyntax(r)) return false;

        final long sentAt;
        try {
            sentAt = Long.parseLong(r.timestamp());
        } catch (NumberFormatException e) {
            return false;
        }

        long deltaSeconds = now.getEpochSecond() - sentAt;
        if (deltaSeconds < -ALLOWED_SKEW_SECONDS
                || deltaSeconds > ALLOWED_SKEW_SECONDS) return false;

        Optional<byte[]> secret = keys.findVerificationSecret(r.keyId(), now);
        if (secret.isEmpty()) return false;

        byte[] receivedMac;
        try {
            receivedMac = Base64.getDecoder().decode(r.signatureBase64());
        } catch (IllegalArgumentException e) {
            return false;
        }
        if (receivedMac.length != 32) return false;

        byte[] expectedMac = calculateMac(secret.get(), canonical(r));
        if (!MessageDigest.isEqual(expectedMac, receivedMac)) return false;

        // Reserve ONLY AFTER valid signature; same nonce is accepted at most once.
        // Connection errors from NonceStore must fail the request (fail-closed).
        return nonces.reserve(r.keyId(), r.nonce(), NONCE_TTL);
    }

    private static boolean validSyntax(SignedRequest r) {
        return r != null
                && r.method() != null && r.method().matches("[A-Z]{3,10}")
                && r.rawTarget() != null && r.rawTarget().startsWith("/")
                && !containsLineBreak(r.rawTarget())
                && "application/json".equals(r.contentType())
                && r.keyId() != null
                && r.keyId().matches("[A-Za-z0-9._:-]{1,80}")
                && r.timestamp() != null
                && r.timestamp().matches("[0-9]{10,11}")
                && r.nonce() != null
                && r.nonce().matches("[A-Za-z0-9_-]{22,128}")
                && r.signatureBase64() != null
                && r.signatureBase64().length() <= 128
                && r.rawBody() != null;
    }

    private static boolean containsLineBreak(String s) {
        return s.indexOf('\r') >= 0 || s.indexOf('\n') >= 0;
    }

    private static String canonical(SignedRequest r) {
        byte[] sha256;
        try {
            sha256 = MessageDigest.getInstance("SHA-256").digest(r.rawBody());
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
        return String.join("\n",
                "HMAC-SHA256",
                r.method(),
                r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-hmac-key-id:" + r.keyId(),
                "x-hmac-timestamp:" + r.timestamp(),
                "x-hmac-nonce:" + r.nonce(),
                "body-sha256:" + HexFormat.of().formatHex(sha256));
    }

    private static byte[] calculateMac(byte[] secret, String canonical) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HMAC-SHA256 unavailable", e);
        }
    }
}
```

In the HTTP adapter layer, trim both ends of `Content-Type` per contract **before** creating `SignedRequest`, and accept only a single header value. In this example, after trimming, the value must equal `application/json`. The adapter must also enforce request size limits and validate the raw target before calling the verifier; the regexes in the example represent only a minimal set of checks. The caller of `verify` handles `NonceStore` errors under a fail-closed policy and **only** constructs a principal when `verify(...)` returns `true`.

Production considerations: key lookup must validate **tenant, status, and key version**; secrets should be sufficiently strong random bytes (e.g., 256 bits) stored in a secret management system rather than hardcoded in source. Additionally, rate-limit requests and bound input data, URL length, and concurrent requests before hashing/HMAC computation to prevent resource abuse.

## 5. Proxies, Gateways, and Canonicalization: Where Bugs Hide Best

Suppose the client signs `/v1/items/%2F?tag=a&tag=b`, but the proxy decodes `%2F` to `/`, collapses slashes, or sorts query parameters. The signature will no longer match even though the business intent appears identical. Depending on design, two patterns are common:

1. **Verify at the API gateway** before rewrite/decode steps; then forward the authenticated identity to the backend over a trusted internal channel while stripping any internal identity headers sent by the client.
2. **Verify at the backend**, with the gateway preserving or reliably forwarding the original request target per contract. The backend trusts original-target metadata only when set by an authenticated gateway; the gateway must strip identically named headers submitted by clients.

Never blindly trust `X-Forwarded-*`, `X-Original-URI`, or `Host` from the Internet. Header names are case-insensitive, yet header **values**, multi-value joining, and trimming must be defined by the contract. With HTTP/2, `:path` translation to HTTP/1.1, percent-encoding normalization, and repeated queries also require real testing. If a proxy decompresses bodies, mutates JSON, or alters `Content-Encoding`, clearly specify whether components sign **bytes before or after transformation**; best is to avoid mutating signed bodies in transit.

In Java servlets, `getRequestURI()` and `getQueryString()` can serve as a starting point for capturing the target, but you must confirm the actual behavior of the server and gateway in use; never reconstruct the target from `getParameterMap()` or a decoded URL. If you choose to sign `Host` as well, account for aliases and reverse proxies; if you do not sign `Host`, bind the secret or access permissions to the target destination by other means.

## 6. Key Rotation, Error Handling, and Observability

Each key has its own `keyId`/version and state. A typical key rotation workflow: generate a new key, distribute it to the client over a secure channel, temporarily allow the server to **verify with both old and new keys** during a transition window, ask the client to switch to signing with the new key, then stop verifying with the old key and revoke it. The old key's expiration must be clearly bounded; never fall back to a weaker algorithm simply because a new signature mismatches. When a key is compromised, revoke immediately, inspect logs, and rotate secrets; a replay cache cannot rescue a leaked secret.

| Situation | Outcome and meaning |
| --- | --- |
| Missing/duplicate header, undecodable signature | Reject before business logic; log enough to diagnose without exposing secret data. |
| Key not found, revoked key, invalid signature | Unauthenticated (`401` is a common choice); external responses may share a generic message. |
| Timestamp too old/too far in future, used nonce | Reject authentication; do not invoke controller. |
| Nonce store unreachable | Halt replay-protected processing (e.g., `503`), raise operational alert; do not allow by default. |
| Authenticated but lacking resource permission | Return `403` per authorization policy; do not treat HMAC as unlimited authority. |
| Oversized body or malformed HTTP request | Block early per policy, e.g., `413` for oversized body. |

Metrics should track rates of `invalid_signature`, `timestamp_out_of_window`, `replayed_nonce`, `unknown_or_inactive_key`, nonce store connection errors, verification latency, and discrepancy incidents across gateways/replicas. Avoid returning overly specific messages to clients if they could aid key ID enumeration or signature guessing. Never put shared secrets or raw Authorization/signature values into logs, traces, or metric labels.

## 7. Required Test Matrix

| Test | Expectation |
| --- | --- |
| Valid signature, valid key, in-window timestamp, fresh nonce | Authentication succeeds, correct principal, nonce recorded once. |
| Modify method, path, query order, or one body byte after signing | Signature fails; request blocked. |
| Semantically identical JSON with altered key order/whitespace | If body bytes change, signature fails. |
| Modify `Content-Type`, `keyId`, timestamp, or nonce without re-signing | Signature fails, or input rejected on syntax check. |
| Timestamp at `-300`, `+300` boundaries, and outside `±301` seconds | Per contract, both boundary values pass; out-of-window fails. |
| Concurrent submission of same nonce to two replicas | At most one request acquires the nonce; the other is blocked. |
| Replay valid request within timestamp window | Blocked because nonce already exists. |
| Wrong secret, revoked old key, malformed Base64, or duplicated header | Rejected; business logic does not run. |
| Nonce store error or disconnection | Request is not accepted; alert and clear dependency error status. |
| Request through gateway with `%2F`, `%20`, repeated query, HTTP/2, and gzip body | Signature stays stable **only when** the verifying layer receives exact bytes/target per contract; document all rewrites. |
| Valid HMAC but principal forbidden from accessing another tenant | Authenticated, then rejected by authorization (`403`). |

To write client/server interoperability tests, share **test vectors** containing test `secretBytes`, raw HTTP method/target/headers/body bytes, exact canonical string, and expected Base64 signature. Compare the canonical string byte-for-byte before concluding the HMAC implementation is wrong. Test vectors must cover empty bodies, UTF-8 Unicode, duplicate query keys, percent-encoding, and special characters. When testing replay, verify nonce store atomicity across multiple instances, not only against a map in a unit test.

## 8. Common Pitfalls

- **Signing a JSON object** after deserialization: serializers on both ends may alter field order, whitespace, or number formatting. Sign the hash of raw body bytes per contract.
- **Checking HMAC only**: valid requests remain replayable while the signature stays valid. A timestamp and shared nonce store are mandatory for anti-replay.
- **Using Redis `GET` then `SET`**: two concurrent requests can both slip through. Use `SET ... NX EX ...` or an equivalent primitive with atomic TTL.
- **Taking path from a normalized URL**: proxies and frameworks can alter `%2F`, `+`, and duplicate queries. Clearly pick the verification point and stabilize canonicalization from client to that point.
- **Treating key ID as full authority**: a signature only proves permission to use the secret. You must still map principal, scopes, tenant, and check permissions on the specific resource.
- **Embedding secrets in public web/mobile clients**: user applications can be reverse-engineered to extract secrets. Shared-secret HMAC fits server-to-server or secret-capable environments; public clients require different authentication designs.

### Self-Check Questions

1. Why must the server hash `rawBodyBytes` instead of a parsed JSON object?
2. With a `±5`-minute timestamp window, why might the nonce TTL need to exceed 5 minutes?
3. If the HMAC is valid but Redis fails to record the nonce, how should the server respond?
4. When a gateway rewrites paths, at which layer should HMAC be verified, and which metadata may the backend trust?
5. Why might an authenticated request still receive `403 Forbidden`?

**Takeaway:** A proper HMAC-verifying server must identify *the exact bytes signed*, validate the secret/signature, check freshness with timestamps and atomic nonces, and only then apply authorization policies. The canonicalization contract, verification placement across proxies, and key lifecycle determine the overall security of the mechanism.

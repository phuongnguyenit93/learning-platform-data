# What is HMAC request authentication?

> **Chapter:** HMAC Request Auth Overview  
> **Scope:** Authenticating HTTP requests between systems using a shared secret, an HMAC signature, and a canonical request contract. The content focuses on authenticity, integrity, anti-replay, key operations, and the boundary with authorization.

## 1. The Problem to Solve

Suppose a sales system calls another service's payment creation API:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.payment.example
Content-Type: application/json

{"orderId":"o-123","amount":150000}
~~~

The server needs to answer at least three questions:

1. **Who sent the request?** Did the request genuinely come from a registered partner or merely someone claiming a partner's name?
2. **Has the data been modified?** Are critical fields such as the method, path, query parameters, and amount still exact to when the partner signed them?
3. **Is the request still fresh?** Is a previously valid request being replayed to cause a second side effect?

Sending a `clientId` in a header does not prove identity: any party can copy that string. Sending a SHA-256 hash of the body is also insufficient: an attacker can alter the body and recompute the hash. HMAC combines a **secret key known only to both parties** with **a consistently represented request payload** to produce proof of authenticity and integrity for the signed components.

This authentication style commonly appears in server-to-server APIs, webhooks, payment gateways, partner systems, and services using a shared secret. It fits when both parties can securely provision, store, and rotate keys.

## 2. Definition and Cryptographic Principles

**HMAC request authentication** is a mechanism in which the caller (client) generates a message authentication code using HMAC over a deterministic representation of an HTTP request; the receiver (server) uses the same shared secret to recompute the code and compare them. When the signature matches, the server has grounds to confirm that the sender **possesses the corresponding key** and that **the signed components have not been altered** since signing.

With HMAC-SHA-256:

~~~text
canonicalRequest = Canonicalize(method, target, headers, body, metadata)
macBytes         = HMAC-SHA256(sharedSecret, UTF8(canonicalRequest))
signature        = Base64URL-NoPadding(macBytes)
~~~

Standard HMAC is constructed from a cryptographic hash function and a secret key; conceptually:

\[
\operatorname{HMAC}_{K}(m)
=H\big((K'\oplus opad)\,\Vert\,H((K'\oplus ipad)\,\Vert\,m)\big)
\]

Where `K` is the shared key; `m` is the canonical message; `H` is the hash function (here SHA-256); `ipad` and `opad` are the algorithm's padding constants. **Do not implement this formula yourself in applications**; use a standard HMAC library, such as Java's `javax.crypto.Mac`.

It is important to distinguish:

| Component | Purpose | Uses a secret key? |
|---|---|---|
| SHA-256(body) | Detects differences between two byte sequences of the body; serves as input to the canonical request | No |
| HMAC-SHA256(secret, canonicalRequest) | Authenticates and protects the integrity of the signed components | Yes |
| TLS/HTTPS | Encrypts the transport channel, verifies the server certificate, and protects messages in transit | Has TLS's own key mechanism |
| Authorization | Decides whether an authenticated client has permission to perform an operation on a specific resource | Based on policies, permissions, and context |

HMAC **does not encrypt data** and does not prevent replay on its own. Because both client and server know the shared secret, HMAC also **does not provide non-repudiation** in the sense of asymmetric digital signatures.

## 3. How Is a Request Signed?

An HMAC protocol requires a **signing contract** agreed upon in advance by both parties. The contract must specify the exact algorithm, key format, version, which fields are signed, ordering and canonicalization rules, signature encoding, time tolerance, nonce rules, and key distribution/rotation procedures.

The following example is an **illustrative contract `hmac-v1`**, not a mandatory HTTP HMAC format for all products:

| Item | Rule of `hmac-v1` |
|---|---|
| Algorithm | `HmacSHA256`; random secret of at least 32 bytes |
| Version | Fixed string `hmac-v1`, as the first line of the canonical request |
| Method | Preserve the exact HTTP token, e.g., `POST`; the adapter only accepts methods per contract |
| Request target | Use the exact **encoded path + raw query** string in transmitted order, e.g., `/v1/payments?currency=VND&orderId=o-123` |
| `Content-Type` header | Trim leading and trailing whitespace and lowercase using `Locale.ROOT`; use an empty string if the header is absent |
| Identity | `X-Client-Id` and `X-Key-Id` are included in the signed content |
| Timestamp | `X-Timestamp`: Unix seconds in decimal, unsigned and without leading `0`s |
| Nonce | `X-Nonce`: 16–32 bytes generated using a cryptographic random number generator, encoded in Base64URL without padding |
| Body | SHA-256 of the **exact body byte sequence sent**, represented in lowercase hex; an empty body uses an empty byte array |
| Transmitted signature | `X-Signature` = Base64URL without padding of the 32-byte HMAC, 43 characters long |
| Delimiter | Each canonical component is on one line, joined by LF (`\n`), **with no trailing LF**; CR/LF inside field values are forbidden |

Example HTTP request:

~~~http
POST /v1/payments?currency=VND&orderId=o-123 HTTP/1.1
Host: api.payment.example
Content-Type: application/json
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <base64url-of-hmac-sha256>

{"orderId":"o-123","amount":150000}
~~~

For that exact request, the HMAC input string has **nine lines**:

~~~text
hmac-v1
POST
/v1/payments?currency=VND&orderId=o-123
application/json
merchant-17
key-2026-11
1795824000
b75sZVQmhTBcfnX-bNbGqw
<sha256-hex-of-exact-body-bytes>
~~~

The two strings inside `<...>` are only **placeholders**, not an actual signature or digest. In a real implementation, the digest must be computed from the UTF-8 byte sequence of the body in the example, then substituted into the last line before running HMAC. The secret is **not** sent in the request. The server looks up the secret by the previously provisioned `(clientId, keyId)` pair; `keyId` is an identifier for selecting the key, not a secret.

### 3.1. Why Must the Canonical Request Be Deterministic?

HMAC takes **bytes**; it does not understand HTTP or JSON semantics. Representations can be business-equivalent yet differ at the byte level:

~~~text
/v1/items?a=1&b=2      != /v1/items?b=2&a=1
/v1/a%2Fb               != /v1/a/b
{"a":1,"b":2}            != {"b":2,"a":1}
Content-Type: application/json
                            != Content-Type: application/json; charset=utf-8
~~~

In `hmac-v1`, query order, percent-encoding form, JSON key order, body whitespace, and `Content-Type` parameters can all change the signature. **Do not parse and re-sort query parameters, and do not deserialize and re-serialize JSON** if the contract only signs the raw target and raw body. The client must sign **the exact bytes it will send**; the server must verify **the bytes actually received** at the verification point.

Another system may choose query-sorting rules, percent-encoding normalization, a different set of headers, or signing a `Digest` header; all are valid if precisely specified and uniformly implemented. Never silently switch between two contracts.

### 3.2. What Should Be Signed?

At a minimum, protect **method, path, security-relevant query parameters, body/digest, client identity, version, timestamp, and nonce**. Also sign `Content-Type` to prevent altering how the body is interpreted. If the same key might be used across multiple hosts or services, bind an **audience/target host or service identifier** stably defined in the contract; better yet, use separate keys per environment and service.

Avoid signing fields that easily mutate while traversing infrastructure, such as `Content-Length`, `Transfer-Encoding`, `Connection`, or proxy-added headers, unless all parties normalize and control them. For headers included in the contract, define handling for whitespace, casing, and duplicate values; a safe, easily testable approach is to **reject duplicate or malformed signature headers**.

## 4. Server-Side Verification Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy / Gateway
    participant A as API verifier
    participant K as Key store
    participant N as Nonce store
    C->>C: Canonicalize request + HMAC(secret)
    C->>P: HTTPS request + signature/timestamp/nonce
    P->>A: Forward request per contract
    A->>K: Look up key by clientId, keyId
    K-->>A: Valid key for verification step
    A->>A: Validate structure, timestamp, signature
    A->>N: Atomically reserve nonce with TTL
    N-->>A: Success / already exists
    A->>A: Establish authenticated identity
    A->>A: Check permissions on resource
    A-->>C: HTTP response via proxy
~~~

The implementation flow should consist of these steps:

1. **Ingestion and structural validation:** enforce request/header/body size limits; require all signed headers; reject duplicate headers, invalid signature encoding, invalid timestamps, and CR/LF injection. Start from the raw target and body at the exact layer performing HMAC verification.
2. **Key identification:** extract `clientId` and `keyId` solely to look up the server-managed key record; verify the key belongs to the client, matches the service/environment, and is in a state allowing **verify**. Never trust any secret supplied by the request.
3. **Timestamp validation:** compare the signed timestamp against the server clock; for example, accept `|now - timestamp| ≤ 300 seconds`. Server clocks must be time-synchronized. This bound only narrows the replay window.
4. **Reconstruct canonical request and HMAC:** apply the exact contract and retrieved key; decode the signature; compare bytes using a timing-safe comparison function such as `MessageDigest.isEqual`. Do not compare HMACs via `String.equals` as a default choice.
5. **Anti-replay:** after verifying the MAC, record the nonce scoped to client/key using an **atomic insert-if-absent** operation; if the nonce already exists, reject. The nonce store must be shared across all verifier instances.
6. **Establish principal and authorize:** bind the authenticated client identity to the security context; check permissions for the operation and resource (e.g., is that merchant allowed to create a payment for this `orderId`?).
7. **Return controlled responses:** typically use `400` for malformed requests, `401` for invalid/missing/expired credentials, and `403` for a valid client lacking permissions. External responses must not leak secrets, expected signatures, or detailed key status.

A valid signature only proves possession of the secret at signing time; **it does not prove the client is permitted to invoke every API**. Skipping step 6 can create an authorization vulnerability even when the cryptography is completely sound.

## 5. Replay Prevention with Timestamp and Nonce

If only HMAC is verified, a byte-for-byte copy of a valid request will still produce a valid signature. For transaction-creating APIs, uncontrolled retries or replays can cause duplicate requests.

**Timestamp** bounds the acceptance window; **nonce** (number used once) lets the server distinguish a single submission from copies of it. Clients must generate nonces using `SecureRandom` (or an equivalent CSPRNG), **never** using an easily reset local counter, the current time as a nonce, or `java.util.Random`.

Example ±5-minute window policy:

~~~text
timestamp valid if:    serverNow - 300 <= signedTimestamp <= serverNow + 300
nonce key:             namespace(clientId, keyId) + nonce
store nonce:           only after valid MAC; atomic insert-if-absent
example TTL:           600 seconds from recording time (2 × 300-second window)
~~~

Why the TTL may need to be **double** the tolerance: at the moment of receipt, a valid timestamp can be nearly 5 minutes ahead of the server clock; a signature carrying that timestamp remains within the acceptance window for almost 10 minutes from first receipt. An exact policy can set the nonce expiration to `signedTimestamp + window` plus a safety margin.

In a multi-node system, a shared Redis instance can be used with an equivalent operation:

~~~text
SET hmac:nonce:<scope-and-nonce> 1 NX EX 600
~~~

Only a **successful SET** allows proceeding. Do not use a "GET then SET" pattern because two concurrent requests can both pass through. If the nonce store fails, the verifier must **fail closed** according to operational policy (e.g., return a temporary error), never skipping the replay check to continue the transaction.

**Nonce differs from an idempotency key.** Suppose a validly signed request is processed by the server, but the client loses the response: when retrying, the client needs a new timestamp/nonce and a new signature. To avoid creating duplicate transactions, the API still requires a business-layer **idempotency** mechanism, such as an `Idempotency-Key` bound to the principal and request payload. If this value governs business behavior, include it in the signing contract.

## 6. Java Implementation Example: Signing and Verifying Signatures

The following snippet uses Java 17+ and the JDK standard library; it illustrates **the same canonical format for both client and server**. Adapting from an HTTP framework to `Request`, looking up the secret by `(clientId, keyId)`, managing key lifecycle, and providing the actual nonce store belong in the integration layer.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacV1 {
    private static final long WINDOW_SECONDS = 300;

    private HmacV1() {}

    public record Request(
            String method, String rawTarget, String contentType,
            String clientId, String keyId, String timestamp,
            String nonce, byte[] body) {}

    // reserve returns true exactly once; implement with Redis SET ... NX EX
    // or another store supporting atomic insert-if-absent and TTL.
    public interface NonceStore {
        boolean reserve(String namespace, String nonce, Duration ttl);
    }

    public static String sign(Request r, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(mac(r, secret));
    }

    public static boolean verify(Request r, String signature, byte[] secret,
                                 long nowSeconds, NonceStore nonces)
            throws GeneralSecurityException {
        if (r == null || r.body() == null || signature == null
                || nonces == null || signature.length() != 43) {
            return false;
        }
        try {
            // Canonical decimal string; reject signs, whitespace, leading zeros.
            if (!line(r.timestamp()).matches("[1-9][0-9]{0,18}")) {
                return false;
            }
            long sentAt = Long.parseLong(r.timestamp());
            if (sentAt < nowSeconds - WINDOW_SECONDS
                    || sentAt > nowSeconds + WINDOW_SECONDS) {
                return false;
            }
            if (!validNonce(line(r.nonce()))) {
                return false;
            }

            byte[] received = Base64.getUrlDecoder().decode(signature);
            if (received.length != 32
                    || !Base64.getUrlEncoder().withoutPadding()
                              .encodeToString(received).equals(signature)) {
                return false;
            }

            byte[] expected = mac(r, secret);
            if (!MessageDigest.isEqual(expected, received)) {
                return false;
            }

            // Reserve the nonce only after the MAC has been verified.
            String namespace = r.clientId().length() + ":" 
                    + r.clientId() + ":" + r.keyId();
            return nonces.reserve(namespace, r.nonce(),
                    Duration.ofSeconds(2 * WINDOW_SECONDS));
        } catch (IllegalArgumentException ex) {
            return false; // Invalid input field, fail closed.
        }
    }

    private static boolean validNonce(String value) {
        if (value.length() < 22 || value.length() > 43) return false;
        byte[] bytes = Base64.getUrlDecoder().decode(value);
        return bytes.length >= 16 && bytes.length <= 32
                && Base64.getUrlEncoder().withoutPadding()
                         .encodeToString(bytes).equals(value);
    }

    private static byte[] mac(Request r, byte[] secret)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Secret must be >= 32 bytes");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical(r).getBytes(StandardCharsets.UTF_8));
    }

    private static String canonical(Request r)
            throws GeneralSecurityException {
        byte[] bodyHash = MessageDigest.getInstance("SHA-256")
                .digest(r.body());
        String bodyHex = HexFormat.of().formatHex(bodyHash);
        return String.join("\n",
                "hmac-v1",
                line(r.method()),
                line(r.rawTarget()),
                line(r.contentType()).trim().toLowerCase(Locale.ROOT),
                line(r.clientId()),
                line(r.keyId()),
                line(r.timestamp()),
                line(r.nonce()),
                bodyHex);
    }

    private static String line(String value) {
        if (value == null || value.indexOf('\r') >= 0
                || value.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid canonical value");
        }
        return value;
    }
}
~~~

The client generates a new nonce and timestamp for each request:

~~~java
byte[] randomBytes = new byte[16];
new java.security.SecureRandom().nextBytes(randomBytes);
String nonce = Base64.getUrlEncoder().withoutPadding()
        .encodeToString(randomBytes);
String timestamp = Long.toString(java.time.Instant.now().getEpochSecond());

byte[] body = "{\"orderId\":\"o-123\",\"amount\":150000}"
        .getBytes(StandardCharsets.UTF_8);
HmacV1.Request request = new HmacV1.Request(
        "POST", "/v1/payments?currency=VND&orderId=o-123",
        "application/json", "merchant-17", "key-2026-11",
        timestamp, nonce, body);
String signature = HmacV1.sign(request, secret);
// Send the exact request target, headers, and body used when computing the signature.
~~~

`secret` above is a key byte array provisioned and kept securely **outside source code**. The example uses `byte[] body` to emphasize the immutability of the signed data; a real application must enforce size limits, manage buffers/streams safely, and avoid having the framework read and alter the body before verification.

On the server, **never extract the secret directly from the request**. The server looks up the valid key from the key store by the registered client/key identifiers, then invokes `HmacV1.verify(...)`. The service provides a distributed `NonceStore` and maps the principal to authorization policies. These integration steps determine real-world security; the illustrative snippet is not complete production middleware.

## 7. Shared Secret Management and Key Rotation

A valid signature is only as trustworthy as the protection of the key. Generate **independent random keys** per client, environment, and service scope; store them in a secret manager/KMS or access-controlled store with provisioning and revocation workflows. Never place keys in source code, URLs, logs, public documentation, browsers, or untrusted mobile apps.

Example key lifecycle:

| State | Can client sign new requests? | Can server verify old requests? |
|---|---|---|
| `ACTIVE` | Yes | Yes |
| `VERIFY_ONLY` | Not used for new signatures | Yes, during a bounded transition period |
| `REVOKED` | No | No |

A typical rotation process is: (1) issue a new key with a new `keyId`; (2) have the server accept both the new and old keys concurrently during the transition; (3) switch the client to sign with the new key; (4) move the old key to `VERIFY_ONLY` for a defined short period; (5) revoke the old key; (6) check logs/metrics to confirm the client has migrated. The overlap window must account for in-flight requests, queues, and clock skew. When key compromise is suspected, **revoke immediately** and coordinate re-issuance without maintaining the normal overlap.

`keyId` helps the server select the right key record; including both `clientId` and `keyId` in the signed payload prevents swapping these identifiers while keeping the MAC valid. Keys must be bound to the proper principal and audience; do not share a single secret across all partners.

## 8. Behind Reverse Proxies, API Gateways, and Service Meshes

The deployment path might be `Client → CDN/WAF → API Gateway → Service`. HTTP traversing these layers can change without business logic noticing:

| Infrastructure transformation | Risk during HMAC verification | Design / testing approach |
|---|---|---|
| Path rewrite (`/public/v1` to `/v1`) | Raw target seen by verifier differs from the string signed by the client | Verify at the edge before rewrite, or pass the **original request target over a trusted channel** between layers |
| URI decode/re-encode, query reordering | Canonical bytes change | Lock down the representation and verifier placement; test `%2F`, `%20`, `+`, and duplicate query keys |
| Add/modify headers, normalize `Content-Type` | Signed headers change | Only select stable headers; lock down trim/case rules and reject duplicate headers |
| Decompress/re-encode/transform JSON | Body digest differs | Sign the exact bytes at the verification layer or design a consistent content digest before and after transformation |
| TLS termination, HTTP/2 → HTTP/1.1 | Host, pseudo-headers, scheme/port may differ | Define trusted audience/authority; test on both HTTP/1.1 and HTTP/2 |
| Multiple verifier instances | Locally stored nonces allow replay across other nodes | Use a shared nonce store and atomic writes |

Do not trust `X-Original-URI`, `X-Forwarded-*`, or similar headers if external clients can supply them: trusted proxies must **strip client-supplied values** and set them as needed. Every component affecting a signed request must be tested on both direct paths and production gateway paths.

The HMAC signature may be verified at the **gateway** or the **application**, but there must be a single consistent contract for raw target/body and a clear trust boundary. If the gateway authenticates and forwards an internal identity, the application must only trust that identity over a protected connection or internal authentication mechanism.

## 9. Minimum Required Tests

| Scenario | Expected result |
|---|---|
| Valid secret, valid canonical request, valid timestamp, unused nonce | Authentication succeeds; proceed to authorization check |
| Modify amount/body after signing | Invalid MAC, reject |
| Change `POST` to `GET` or modify path/query after signing | Invalid MAC, reject |
| Swap query order under raw target contract | Invalid MAC, unless client re-signs the new order |
| Change `X-Client-Id` or `X-Key-Id` | Matching key not found or invalid MAC |
| Timestamp outside ±5-minute limit | Reject even if HMAC is valid |
| Replay the exact request within the time window | Only the first request reserves the nonce; subsequent request is rejected |
| Send two simultaneous copies to two nodes | Atomic nonce store allows at most one copy |
| Duplicate signature header, invalid Base64URL nonce/signature | Reject due to invalid input |
| Old key during `VERIFY_ONLY` phase and after `REVOKED` | Verified during overlap; rejected after revocation |
| Gateway rewrites URI or mutates body | Test detects canonical mismatch; adjust verification point/contract |
| Valid HMAC but client lacks resource permission | Authentication succeeds, authorization returns `403` |
| Replay store disconnected | Do not authorize by skipping nonce check |

For the pure cryptography portion, cross-check against **RFC 4231 HMAC-SHA-256 test vectors** to catch key/message encoding bugs. Split testing into three layers: (1) building the canonical string with fixed bytes; (2) computing the MAC and comparing bytes; (3) integration tests through the proxy/gateway, clock skew, rotation, concurrency, and backend failures.

## 10. Common Pitfalls and Operational Principles

- **Signing only the body:** an attacker can alter the method, path, or query when those fields affect business logic. All security-critical components must be signed.
- **Computing `SHA256(secret + body)` instead of HMAC:** non-standard design and error-prone. Use `Mac.getInstance("HmacSHA256")`.
- **Signing parsed JSON:** both sides may serialize with different key order, whitespace, or encoding. Sign the actual body bytes or apply a specified canonical JSON standard.
- **Relying on timestamp alone:** requests can be replayed multiple times within the valid window. Add a nonce store and idempotency for create/modify operations.
- **Ignoring nonce store errors:** failing open makes anti-replay infrastructure optional; enforce a fail-closed policy and monitoring.
- **Careless signature comparison:** use byte comparison with timing-leak resistance; validate length and encoding before comparing.
- **Using a single long-lived static key:** hard to contain incidents. Apply key IDs, rotation, revocation, environment isolation, and secret access control.
- **Not testing proxies:** request target, headers, or body can differ between dev and production environments.
- **Confusing authentication with authorization:** successful authentication does not grant all permissions. Always check permissions against action, resource, and principal.

In operations, monitor signature failure rates by `clientId/keyId`, timestamp skew, replay rejections, secret lookup errors, nonce store errors, usage of expiring keys, and sudden shifts by gateway. Logs should retain only **minimal sanitized metadata** (request ID, permitted client ID, key ID, categorized reason); never log shared secrets, expected MACs, or sensitive payloads. Rate limits, body size limits, and HTTPS remain necessary even with HMAC.

## 11. Summary and Self-Check Questions

A secure HMAC request authentication system is built from multiple links: **strong shared secret → consistent canonical contract → proper HMAC verification → timestamp/nonce anti-replay → key management → separate authorization → end-to-end gateway testing**. Missing one link can allow forged, tampered, or replayed requests even when HMAC uses the right algorithm.

Self-check:

1. Why can `SHA-256(body)` not replace `HMAC-SHA256(secret, canonicalRequest)`?
2. Which kind of system will accept two JSON payloads with the same semantic content but different key order, and what rule does that depend on?
3. With a ±300-second timestamp tolerance, why might a 300-second nonce TTL be insufficient?
4. When a gateway rewrites `/external/payments` to `/payments`, where should the signature be verified, or how must the contract change?
5. When a request has a valid signature but the client tries to create a payment for another merchant's order, which checking layer must reject it?

**References:** [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104), [RFC 4231 — Identifiers and Test Vectors for HMAC-SHA-224/256/384/512](https://www.rfc-editor.org/rfc/rfc4231), [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986), [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421). RFC 9421 is a standardized approach to HTTP message signatures with its own terminology and component choices; the `hmac-v1` example in this article is an illustrative application contract, not an RFC 9421 implementation.

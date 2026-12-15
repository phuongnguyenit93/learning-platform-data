# The Shared Secret Model in HMAC Request Authentication

## Learning Objectives

After this lesson, you can:

- Explain why both the sender and verifier of an HTTP request must possess the same **secret key** (shared secret) in an HMAC mechanism.
- Distinguish `client ID`, `key ID`, secret, and signature; identify trust boundaries among the client, API gateway, target service, and key storage.
- Describe key provisioning, usage, rotation, and revocation processes; assess the impact if either side leaks the secret.
- Outline an HTTP request signing contract and describe how to prevent content tampering, request replay, and proxy-induced failures.
- Distinguish the result of **authenticating the key holder** from the **authorization** decision for a business operation.

## 1. What Is a Shared Secret?

In an HTTP request authentication system using **HMAC (Hash-based Message Authentication Code)**, the client and the signature-verifying component are both provisioned with a secret random value `K`. The client uses `K` to compute an authentication tag over a message representing the request under agreed rules. The server uses **the same `K`** to recompute the tag and compare it against the received signature.

With the algorithm fixed to HMAC-SHA256:

```text
signature = Base64URL-NoPadding(HMAC-SHA256(K, UTF8(canonicalRequest)))
```

- `K`: secret key bytes, accessible only to trusted components.
- `canonicalRequest`: a stable representation of the HTTP request parts both sides agreed to sign (e.g., method, URI, headers, body hash).
- `signature`: the output sent with the request; **not a secret**, and cannot be used to derive `K` if the key is sufficiently strong.
- `Base64URL-NoPadding`: an encoding convention for turning HMAC bytes into an HTTP-transmissible string; both sides must use the same convention.

HMAC is based on a keyed hash function; it **does not encrypt** the request. A valid signature shows that the signer knew the matching key, and that the parts of the request in the signing contract have not changed since signing. Because the sender **and** the verifier both know the key, HMAC does not provide non-repudiation like digital signatures with private/public keys.

### Diagram of Roles

```mermaid
flowchart LR
    S["Key Management<br/>Secret manager / KMS"] -->|"Grant access to K"| C["Client / sending service"]
    S -->|"Grant access to K"| V["Verifier at API gateway<br/>or target service"]
    C -->|"Request + clientId + keyId<br/>timestamp + nonce + signature"| V
    V -->|"Authenticated identity<br/>and request"| A["Check permissions<br/>business processing"]
```

This is a **logical trust model**: client and server do not necessarily pull raw keys from the same KMS. In practice, you may use a secret manager, encrypted keys at rest (wrapped keys), or a KMS service performing MAC operations. The essence is that both parties can generate/verify HMACs using the same **logical key material**.

| Component | Role | Is it secret? |
|---|---|---|
| `clientId` | Indicates the sending application/partner to look up identity info | No; untrusted until the signature is valid |
| `keyId` (e.g., `k2`) | Indicates which **key version** to use, enabling key rotation | No; must verify the key belongs to the right client |
| `K` (shared secret) | Random bytes provisioned only to parties authorized to sign/verify | **Yes; never send in the request** |
| `timestamp` and `nonce` | Bind time and request uniqueness to prevent replay | No; must be covered by the signature |
| `signature` | Authentication tag computed from the key and canonical request | No; while public, it must be verified accurately |

**Example:** `billing-service` calls the order creation API of `order-service`. The system provisions an HMAC key for identity `merchant-17`. Each request is signed with that key. The signature verifier maps the key back to identity `merchant-17`; the authorization layer then decides whether this identity is permitted to create orders for the corresponding merchant.

## 2. Who Holds the Key and Who Trusts Whom?

HMAC is a **symmetric-key** mechanism. When a key `K` is shared among multiple parties, every party knowing `K` can create valid signatures. Hence the key-sharing scope defines the trust scope itself.

A suitable design for service-to-service communication or partner integration:

1. **Each client has its own key**; ideally, isolate keys by environment (dev, staging, production), tenant, or usage purpose. Never use one "global secret" for all clients.
2. **The verifier maintains a controlled mapping** from `(clientId, keyId, environment)` to keys, key status, and allowed identities/attributes. Request fields serve only as *untrusted lookup hints* until verification succeeds.
3. **The client stores the secret in a secret manager or suitable protection mechanism**, granting read/use access only to the process that signs requests. The server side likewise restricts key access to the verifier component.
4. **The key never leaves the trust boundary** as URL parameters, logs, HTTP headers, source code, repositories, or error messages. The signature is transmitted; the secret is not.
5. **Communicate over HTTPS/TLS** to protect payload, headers, and other sensitive data in transit while authenticating the transport endpoint. HMAC itself provides neither payload confidentiality nor eavesdropping protection.

Sharing one secret between two services is acceptable only when both genuinely sit within the same trust domain and accept that compromise of either side enables forging that identity. When accountability between mutually untrusted organizations is needed, or proving specifically who signed is required, consider asymmetric signatures such as HTTP Message Signatures, mTLS, or other appropriate authentication models.

### What If a Secret Is Compromised?

Anyone possessing `K` can sign new valid requests, including new bodies and fresh timestamps/nonces; anti-replay mechanisms **cannot** stop forgery using a leaked key. Therefore, you must revoke/rotate the key, review audit trails, and inspect permissions of the affected identity. Weak keys or broad reuse allow an incident to spread across multiple clients/environments.

## 3. Lifecycle of a Shared Secret

| Stage | Actions required | Common mistakes |
|---|---|---|
| Generation | Use a CSPRNG to generate random keys; e.g., 32 bytes (256 bits) for HMAC-SHA256 | Using guessable passwords or hashes of service names |
| Provisioning | Bind key to `clientId`, `keyId`, environment, and permissions; transfer over secure channel | Copying secrets in chat, tickets, or committing to Git |
| Storage | Secret manager/KMS, protected config, least privilege, and access auditing | Hard-coding secrets or printing them in startup logs |
| Usage | Sign and verify with fixed algorithm and signing contract version | Letting clients pick weak algorithms or trying every key |
| Rotation | Issue new key, let verifier temporarily accept old and new; migrate client to new key | Switching keys abruptly and breaking valid requests en masse |
| Revocation | Disable old/compromised key, remove unneeded copies, monitor anomalies | Leaving old keys valid for verification indefinitely |

**Note:** 32 bytes is a practical recommended choice for HMAC-SHA256 keys; key length does not substitute for entropy from a secure random source. `keyId` may be public for accurate key lookup, but must never act as a "password" for authentication.

## 4. How Is an HTTP Request Signed?

Both sides must have a clear, versioned **canonical request contract** tested together. Saying "sign the body" or "sign the whole request" is insufficient: HTTP permits changing header formatting, query parameter ordering, encoding, and JSON layout while preserving business semantics.

The version 1 contract example below is **illustrative**, not a universal HMAC standard:

- Algorithm: `HMAC-SHA256`; output `Base64URL` without padding.
- Canonical string consists of lines in the exact order shown in the example, separated by LF (`\n`), **with no trailing LF**, UTF-8 encoded.
- Method is uppercase; path + query is the request-target representation agreed between client and verifier; do not auto-sort query parameters.
- `host` comes from the controlled public host at ingress and is lowercased; `content-type` has leading/trailing whitespace trimmed and is lowercased per this contract.
- `x-client-id`, `x-key-id`, `x-timestamp`, and `x-nonce` are taken verbatim after trimming boundary whitespace; all these fields must appear **exactly once**. Reject if missing, duplicated, or containing invalid newline characters.
- The last line is `Base64URL-NoPadding(SHA-256(rawBodyBytes))`; an empty body must still hash the empty byte sequence. Never parse and re-serialize JSON before hashing.

Hypothetical request:

```http
POST /v1/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-17
X-Key-Id: k2
X-Timestamp: 1700000000
X-Nonce: 0a78dd46c425eb2fe3415b329d684caa
X-Signature: <base64url-hmac-sha256>
 
{"orderId":"O-42","amount":120000}
```

With the exact body bytes `{"orderId":"O-42","amount":120000}` (UTF-8, no trailing newline), the string to sign has the form:

```text
POST
/v1/orders?currency=VND
host:api.example.test
content-type:application/json
x-client-id:merchant-17
x-key-id:k2
x-timestamp:1700000000
x-nonce:0a78dd46c425eb2fe3415b329d684caa
<BASE64URL_SHA256_OF_EXACT_BODY_BYTES>
```

The line in `<...>` is a **placeholder** for the real hash value; `X-Signature` is also a placeholder. The timestamp above only serves to explain signing; sending that sample request to a live system enforcing time checks would be rejected as too old.

When signing, the client computes `HMAC-SHA256(K, UTF8(canonicalRequest))`; the server reconstructs the same string from the received request and recomputes HMAC. Changing `amount` from `120000` to `900000`, altering `merchant-17`, the URI, or a signed header must cause the signature to mismatch.

**Protection scope equals signed scope.** If business logic relies on a security-relevant header or query parameter omitted from the contract, an intermediary can alter that field while keeping the signature valid. Do not sign the `X-Signature` header itself; sign an allowlisted set of fields and hardcode canonicalization rules.

## 5. Server-Side Verification Pipeline

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / Verifier
    participant K as Key Store
    participant R as Nonce Store
    participant A as Business API
    C->>G: Request + clientId, keyId, timestamp, nonce, signature
    G->>G: Validate syntax, signing contract, time bounds
    G->>K: Look up key by clientId + keyId + environment
    K-->>G: Valid key and associated policies
    G->>G: Build canonical request, verify HMAC
    G->>R: Record nonce if absent (atomic, TTL)
    R-->>G: Fresh / already exists
    alt Valid signature and fresh nonce
        G->>A: Request + authenticated identity
        A-->>C: Result after permission checks
    else Invalid signature, invalid key, or replay
        G-->>C: Reject per API policy
    end
```

Implementation steps:

1. Limit sizes of request, signature, and relevant headers; validate exact format, reject ambiguous duplicate headers; use a fixed signing contract version.
2. Validate `timestamp` as Unix seconds within the allowed time window, e.g., ±300 seconds relative to a synchronized clock. This value must lie **inside the signed data**.
3. Look up exact `(clientId, keyId, environment)`, ensuring the key is active for verification. Never accept a key belonging to another client/tenant and never let the client choose the algorithm arbitrarily.
4. Recompute the hash of the body's **raw bytes**, build the canonical request, decode the signature per specified encoding, and compare HMAC bytes using a timing-leak-resistant function such as `MessageDigest.isEqual`.
5. **Only after signature verification succeeds**, write the nonce into a shared store keyed by e.g. `(clientId, nonce)` using an atomic *insert-if-absent* operation. Existing nonces must be rejected. Use a store shared across replicas, not per-server memory.
6. Attach the authenticated identity to a trusted internal context; only then perform **authorization** by endpoint, tenant, resource, and business logic.

If a `±Δ` window is chosen, the nonce must remain remembered until a request carrying that timestamp can no longer be accepted; in the worst case nearly `2Δ` from the earliest receipt, plus clock-skew margin. Expiration can be set to `timestamp + Δ + margin` instead of a short fixed TTL. Nonces should be unpredictable values (e.g., 128 random bits); caching must prevent races between concurrent requests.

### Core HMAC Logic in Java

The following example uses the Java standard library, demonstrating signing and verification over a **canonical string already built per contract**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSignature {
    private HmacSignature() {}

    public static String sign(String canonical, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(mac(canonical, secret));
    }

    public static boolean verify(
            String canonical, byte[] secret, String receivedSignature)
            throws GeneralSecurityException {

        // 32 bytes HMAC-SHA256 => 43 Base64URL characters without padding.
        if (receivedSignature == null || receivedSignature.length() != 43) {
            return false;
        }

        final byte[] received;
        try {
            received = Base64.getUrlDecoder().decode(receivedSignature);
        } catch (IllegalArgumentException invalidEncoding) {
            return false;
        }

        if (received.length != 32) {
            return false;
        }

        byte[] expected = mac(canonical, secret);
        return MessageDigest.isEqual(expected, received);
    }

    private static byte[] mac(String canonical, byte[] secret)
            throws GeneralSecurityException {
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return hmac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }
}
```

This is **not yet a complete HTTP authentication filter**: the code intentionally illustrates only the HMAC calculation. A real application needs a consistent parser/canonicalizer, timestamp and nonce validation, properly scoped key lookup, size limits, exception handling, authorization, and gateway testing. Never generate a new key per request: keys must be provisioned and maintained consistently under the designed lifecycle.

## 6. Rotation: Multiple Active Key Versions Simultaneously

You cannot simply swap a secret on the server and expect all clients to switch at the exact same instant. Real-world models support **multiple key versions per client**, each with its own validity window and status:

```text
k1: verify-only  ──────┐
                       ├─ Server accepts signatures during transition window
k2: active       ──────┘
                ↓
k1: disabled      k2: active
```

A controlled rotation workflow:

1. Generate `k2` dedicated to the same client, store it in the key store, and distribute it via a secure channel; keep `k1` active.
2. The verifier accepts both `k1` and `k2` during the transition period, while new clients switch to **signing with `k2`**.
3. Monitor `keyId` usage via metrics/audits (without logging secrets), confirming clients have migrated and in-flight requests have expired.
4. Set `k1` to disabled and delete/revoke copies per policy. If a key leak occurs, **revoke immediately** without waiting out the transition period.

Each request carries the corresponding `keyId`, and `keyId` is signed in the canonical request to avoid version ambiguity. The server never silently tries every key of every client. Permission policies remain bound to the **verified client identity**, not automatically expanded just because a new key exists.

## 7. Replay, Idempotency, and Operational Security

**The replay problem:** an attacker can capture a valid request and resend the exact signature while it remains inside the timestamp window. The HMAC still matches because the bytes did not change. Timestamp alone only limits *how long* replay is possible; nonces stored and checked atomically detect **reuse within that window**.

**The retry problem:** legitimate clients sometimes must retry due to network timeouts. Resending the exact same timestamp/nonce makes the verifier treat it as a replay. Generating a new timestamp/nonce and signature might execute an operation twice. For commands like payment creation, include an `Idempotency-Key` and implement idempotent business handling; if requests use this field, it should also be part of the signed payload. **Replay protection** and **idempotency** solve two distinct problems.

**Logging/observability issues:** log authentication events (client/key ID, outcome, generic failure category, trace ID, replay/clock skew rates) without logging secrets, full Authorization headers, signatures, or sensitive bodies. Client error messages should avoid leaking key lookup details; internal systems still need sufficient metrics to detect clock drift, abnormal replays, and rotation errors.

**Performance/resource-exhaustion issues:** bound body and header sizes before hashing, rate-limit by source/candidate client, and control key lookup frequency and nonce store capacity. Never treat HMAC as a replacement for DDoS protection, TLS, or authorization.

## 8. API Gateways, Reverse Proxies, and Canonicalization

When a request traverses load balancers, reverse proxies, or API gateways, intermediary components can alter `Host`, scheme, path prefix, percent-encoding, query, headers, or body (e.g., decompression or transcoding). Client and verifier may then compute HMACs over **two different representations** and reject requests even with no attacker present.

To avoid mismatches:

- **Choose a clear verification point**, preferably at a controlled point before rewrites drop signed data. If verifying after rewrites, define and reliably preserve a trusted request-target representation that the client signed.
- **Specify path/query rules explicitly:** parameter order, duplicate parameters, `%2F`, `+`, trailing slashes, and percent-encoding hex case. Either sign the exact transmitted representation or canonicalize identically on both sides; never leave it to library defaults.
- **Specify header rules:** whitespace, multi-value headers, duplicate headers, case-insensitive header names; accept only an unambiguous form. If using `Forwarded` / `X-Forwarded-*`, trust only values created or overwritten by a trusted proxy.
- **Verify body over actual bytes at the verification point.** Proxy-initiated gzip conversion, JSON formatting, newline alteration, or charset changes can alter the hash; transport settings must match the contract.
- **Prevent clients from injecting internal identity headers downstream of the verifier.** The gateway must strip/overwrite externally supplied identity headers, forwarding authenticated identity only over a trusted channel to the backend.

Systems behind multiple proxies need end-to-end tests from **real client → ingress → verifier → backend**; standalone HMAC unit tests will miss path/header mutations in transit.

## 9. Test Scenario Matrix

| Scenario | Expected result | What to confirm |
|---|---|---|
| Valid key, canonical request, timestamp, and nonce | Authentication succeeds | Identity matches owner of the corresponding key |
| Modify one byte in body or URI after signing | Reject | Modified part is covered by signing contract |
| Modify `clientId` or `keyId` | Reject | Wrong key scope is never accepted |
| Correct secret but expired/future timestamp | Reject | Time policy is enforced on server |
| Replay exact accepted request | Reject subsequent attempts | Nonce store uses atomic insert-if-absent across replicas |
| Two valid concurrent requests with same `(clientId, nonce)` | Only one proceeds | No race condition in replay protection |
| Keys `k1` and `k2` both in transition window | Both verify under their respective `keyId` | Never accidentally use another client's key |
| `k1` revoked | Signatures with `k1` rejected | Key cache has proper invalidation/TTL |
| Duplicate signed header or invalid newline | Reject before verification | Parser does not pick different values across client/proxy/server |
| Proxy rewrites path, host, query, or body | Result matches published contract | Client and verifier use identical canonical form |
| Valid signature but client lacks permission to create order for another tenant | Rejected at authorization layer | Authentication does not auto-grant authorization |

## 10. Limitations to Remember

1. **HMAC verifies possession of a secret**, not human user identity, and does not prove uniquely which party created a request when multiple parties know the same key.
2. **HMAC protects signed fields**; a field omitted from the canonical request can be modified without affecting the signature.
3. **Timestamp/nonce prevents replay within policy and storage bounds**; it cannot rescue a leaked secret and does not handle business retries.
4. **A valid signature does not imply access permission.** After binding the principal, the service must still check permissions by action, resource, and tenant.
5. **Only a testable canonicalization contract is genuinely implementable.** Two systems both using HMAC-SHA256 yet differing by a single byte in the canonical request remain incompatible.

### Self-Check Exercise

Design an integration between `inventory-client` and `order-api` with two independent tenants. Propose `clientId`, two `keyId`s for rotation, key storage scoping, mandatory fields to sign for `POST /v1/orders`, anti-replay policy when running three verifier replicas, and retry handling for order creation requests.

A satisfactory answer should explain: (a) tenant A's key cannot sign on behalf of tenant B; (b) all three replicas share the same nonce store with atomic writes; (c) the verifier captures the exact request representation through the proxy; (d) `Idempotency-Key` is protected by the signature and the backend prevents duplicate order creation; (e) after authentication, order creation permissions are still checked separately.

---

**Takeaway:** In module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, the *shared secret model* is the foundation of HTTP request signing and verification. Secure design starts with **secret distribution and isolation**, followed by a **consistent canonical request contract**, **anti-replay**, **rotation**, and a **clear boundary between authentication and authorization**.

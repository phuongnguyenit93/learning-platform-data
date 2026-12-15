# Message Integrity in HMAC Authentication for HTTP Requests

## 1. What Does Message Integrity Mean?

**Message integrity** is the ability to detect whether the protected content of an HTTP request has been modified since the sender generated the signature. In **HMAC request authentication**, client and server know the same **shared secret**; the client computes an HMAC over a standard representation of the request (**canonical request**), while the server independently reconstructs that representation and computes the HMAC to compare.

This topic belongs to the **HMAC Request Auth Overview** of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`: designing HTTP request authentication with shared secrets, specifying which method/URI/headers/body are signed, preventing replay with timestamps/nonces, managing key rotation, and testing proxy/gateway interactions. The goal here is to understand precisely **which bytes integrity protects**, how to verify it, and the limits of that protection.

Suppose a client sends a payment instruction:

```http
POST /v1/payments?currency=VND HTTP/1.1
Content-Type: application/json

{"account":"A123","amount":100000}
```

If `amount` is changed to `900000` or the URI is changed to another resource **and those values are included in the signed data**, the HMAC recomputed by the server will differ from the client's signature. The server must reject the request. If the system signs only the body while omitting the method or URI, HMAC **cannot** detect tampering with those omitted parts.

Distinguishing related concepts:

| Concept | What does HMAC request authentication provide? |
| --- | --- |
| **Integrity** | Detects tampering with **signed components**; does not automatically protect fields outside the signing contract. |
| **Authentication** | A valid signature proves the signer knows the shared secret for the key ID; binding that key to a client identity is managed by the server. |
| **Confidentiality** | **None**: HMAC does not encrypt the request. HTTPS/TLS is still required to protect data in transit. |
| **Replay protection** | **Not provided automatically**: a valid request and signature can be replayed unless timestamp, nonce, or an equivalent check is enforced. |
| **Authorization** | **Does not determine permissions**: a validly signed request must still be checked to verify whether the client may act on the resource. |
| **Non-repudiation** | Not guaranteed in the sense of asymmetric digital signatures: both parties knowing the shared secret can compute the HMAC. |

### Why Is Plain `SHA-256(body)` Not Enough?

A plain hash detects changes **when the expected hash value is trusted**, yet if an attacker can alter both the body and the accompanying hash, they merely recompute the hash. HMAC uses a secret key:

```text
bodyDigest = SHA-256(bodyBytes)
canonical  = canonicalize(method, target, selectedHeaders, bodyDigest)
signature  = HMAC-SHA256(sharedSecret, UTF8(canonical))
```

Without knowing `sharedSecret`, an attacker cannot forge a valid signature for modified content with any practical probability, assuming the algorithm and key are used securely. This strength cannot compensate for a signing contract missing critical fields, a leaked key, or improper server-side reuse of data.

## 2. Protection Boundary: Sign Exactly What the Server Will Process

A request travels from client through load balancers, reverse proxies, or API gateways before reaching the application. These components may rewrite paths, queries, headers, or bodies. Both sides must agree on the **request observation point** and **byte representation** being signed.

| Component | How should it be protected? | What happens if omitted? |
| --- | --- | --- |
| HTTP method | Sign values like `POST`, `PUT`, `DELETE`. | Signature may be reused on a different operation if other conditions align. |
| Request target | Sign raw path and raw query under explicit rules. | Attacker can swap resource IDs, filter parameters, or operation targets. |
| Headers affecting interpretation | Sign contract-defined headers, e.g., `Content-Type` and key ID. | Alters body handling or authentication context undetected by signature. |
| Body | Sign body bytes directly or a hash computed from **actually received body bytes**. | Payload can be modified while server still accepts the signature on remaining parts. |
| Timestamp and nonce | Include in canonical request **and** validate freshness/uniqueness on server. | Allows altering metadata or replaying signed requests. |
| Unsigned headers | Use only for information not affecting security/business decisions, or protect via a separate layer. | These headers can change without HMAC detecting it. |

**Design rule:** values the server uses to decide *what to do, on which resource, with what data, under which identity* must be covered by the signature or an equivalent security binding. Specifically, never sign only JSON `amount` while omitting `account`, `currency`, or endpoint.

## 3. Example HMAC-SHA256 Signing Contract Version 1

Consider **an illustrative contract** for a client calling `POST /v1/payments`. This is a convention agreed upon by two systems, not the sole HTTP HMAC format or a universal standard supported by all gateways.

**Outgoing request:**

```http
POST /v1/payments?currency=VND&mode=instant HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-2026-11
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: x3V89b7mT2k5pQ8z
X-Signature: <64 lowercase hex chars>

{"account":"A123","amount":100000}
```

In this example, the signing contract defines:

1. Algorithm `HmacSHA256`; signature transmitted as **64 lowercase hex characters**.
2. `method` is permitted in uppercase; `rawTarget` is **raw path + `?` + raw query** if query exists, preserving order and percent-encoding. No fragment.
3. Accept exactly one `Content-Type: application/json`; this value is signed. `X-Key-Id`, `X-Timestamp` in UTC ISO-8601 seconds, and `X-Nonce` are also signed; multi-valued headers or invalid CR/LF must be rejected.
4. `bodyBytes` are the HTTP body bytes actually processed by the application after stripping HTTP transfer framing, **before JSON parsing/editing**. Hash uses SHA-256, represented as 64 lowercase hex characters. The server **independently computes the hash from the received body**.
5. Canonical string consists of UTF-8 lines joined by one LF byte (`0A`), in the exact order below, **with no trailing LF**; header names are lowercase. `HMAC-SHA256-V1` fixes the contract version.

```text
HMAC-SHA256-V1
POST
/v1/payments?currency=VND&mode=instant
content-type:application/json
x-key-id:merchant-2026-11
x-timestamp:2026-11-28T02:05:00Z
x-nonce:x3V89b7mT2k5pQ8z
<SHA-256(bodyBytes) in lowercase hex>
```

The last line is a **placeholder** for the actual 64-character digest; do not put `<...>` literally into the signed string. `Host` is absent from this illustrative contract: if the backend routes/authorizes by host, tenant, or authority, **you must sign and validate that information**, or bind it to the key/route via a separate trust policy.

Client computes `X-Signature = hex(HMAC-SHA256(secret, UTF8(canonicalString)))`. Server looks up the secret by `X-Key-Id` from a trusted key store, reconstructs the canonical string from the **server-observed request**, and computes HMAC. Never use a client-supplied canonical string or body hash as source of truth: doing so could validate a message different from what the application actually processes.

### Why Must Canonicalization Be Strict?

The following pairs may be equivalent to an HTTP handler yet **differ at the byte level**:

- `?a=1&b=2` and `?b=2&a=1`;
- `/files/a%2Fb` and `/files/a%2fb`;
- JSON `{"amount":100000}` and `{ "amount": 100000 }`;
- `application/json` and `application/json; charset=utf-8`.

The illustrative contract **does not auto-normalize** these cases. If the client signs one variant while the server processes or verifies another, valid requests may be rejected; worse, verifying one URI while routing by another interpreted URI can create vulnerabilities. If multiple variants must be supported, specify and test a concrete normalization algorithm on both ends rather than relying on implicit framework rules.

Specifically with proxies/gateways:

- A proxy may drop/keep trailing `/`, decode `%2F`, reorder query parameters, merge headers, or alter `Content-Type`.
- `Content-Length`, `Transfer-Encoding`, and hop-by-hop headers often change per hop; sign them only when end-to-end representation is strictly controlled.
- HTTP/2 uses pseudo-headers such as `:path`, while HTTP/1.1 has a request-target; the adapter must supply the same `rawTarget` expected by the contract.
- If the gateway decompresses/transcodes the body, choose the signing point after that step or disallow transformations. Both sides must sign the same **body bytes consumed by business logic**.

## 4. Verifying Integrity in Java 17+

The example below decouples cryptography from any HTTP framework to clarify verification order. The request adapter must supply `rawTarget`, **snapshot body bytes**, and validated single-value headers. It assumes the adapter has rejected duplicate headers, newline injection, and inconsistent request parsing; real applications must also bound body size and lock algorithm configuration.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.HexFormat;
import java.util.function.Function;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestIntegrity {
    private static final Duration CLOCK_SKEW = Duration.ofMinutes(5);
    private static final Duration NONCE_TTL = Duration.ofMinutes(11);

    // body is a byte snapshot of the payload, not parsed-and-reserialized JSON.
    public record SignedRequest(
            String method, String rawTarget, String contentType,
            String keyId, String timestamp, String nonce,
            byte[] body, String signatureHex) {}

    // Implementation must perform atomic insert-if-absent on a shared store.
    public interface NonceStore {
        boolean claim(String keyId, String nonce, Duration ttl);
    }

    public static String canonical(SignedRequest r)
            throws NoSuchAlgorithmException {
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(r.body());
        String bodyHash = HexFormat.of().formatHex(digest);
        return String.join("\n",
                "HMAC-SHA256-V1",
                r.method(),
                r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                bodyHash);
    }

    public static byte[] mac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return hmac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    public static boolean verify(
            SignedRequest r,
            Function<String, byte[]> lookupSecret,
            NonceStore nonces,
            Clock clock) throws GeneralSecurityException {
        if (r == null || r.body() == null || r.method() == null
                || r.rawTarget() == null || r.contentType() == null
                || r.keyId() == null || r.timestamp() == null
                || r.nonce() == null || r.signatureHex() == null) {
            return false;
        }
        if (!r.method().matches("[A-Z]+")
                || !r.rawTarget().startsWith("/")
                || r.rawTarget().contains("\r")
                || r.rawTarget().contains("\n")
                || !"application/json".equals(r.contentType())
                || !r.keyId().matches("[A-Za-z0-9._-]{1,128}")
                || !r.nonce().matches("[A-Za-z0-9_-]{16,128}")
                || !r.signatureHex().matches("[0-9a-f]{64}")) {
            return false;
        }

        Instant issuedAt;
        try {
            issuedAt = Instant.parse(r.timestamp());
        } catch (DateTimeParseException ex) {
            return false;
        }
        // Require a single canonical UTC representation of the timestamp.
        if (issuedAt.getNano() != 0
                || !issuedAt.toString().equals(r.timestamp())
                || Duration.between(clock.instant(), issuedAt)
                        .abs().compareTo(CLOCK_SKEW) > 0) {
            return false;
        }

        byte[] secret = lookupSecret.apply(r.keyId());
        if (secret == null || secret.length == 0) {
            return false;
        }

        byte[] expected = mac(secret, canonical(r));
        byte[] actual = HexFormat.of().parseHex(r.signatureHex());
        if (!MessageDigest.isEqual(expected, actual)) {
            return false;
        }

        // Record nonce only after HMAC is valid; return false if nonce already exists.
        return nonces.claim(r.keyId(), r.nonce(), NONCE_TTL);
    }
}
```

**Integration approach:** The client uses equivalent `canonical` and `mac` functions, then sends the hex signature. The server maps `X-Key-Id` to the secret in a secret manager, invokes `verify`, and forwards to the business handler only when the result is `true`. In practice, ensure `body` data remains immutable between verification and processing, or pass the exact verified snapshot to the handler. The adapter must also validate raw target and enforce method, route, size, and header constraints per contract before use.

`MessageDigest.isEqual` is a signature byte comparison method more resistant to timing attacks than regular string comparison. Validating `signatureHex` beforehand ensures the input has the exact length and encoding. Internal errors accessing the secret manager or Redis must follow the system's error policy; **never** let a request pass by default if verification fails.

To test the HMAC-SHA256 primitive in isolation, you can use the public RFC 4231 test vector (test case 1): a 20-byte key of `0x0b`, ASCII message `Hi There`, expected HMAC:

```text
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

This vector verifies the **HMAC algorithm**, not HTTP canonical request construction.

## 5. How Does Integrity Differ from Anti-Replay?

HMAC ensures signed content was not modified without knowing the key. However, an attacker can resend an **intact** `method + URI + headers + body + signature`: the signature remains valid. Therefore, you need:

1. **Signed timestamp:** reject timestamps outside the window, e.g., skewed more than 5 minutes from server clock; use UTC and synchronize clocks across nodes.
2. **Signed nonce:** each request picks an unpredictable, sufficiently long nonce; once the signature validates, the server atomically stores `(keyId, nonce)` with a TTL spanning the full period the request could remain valid. In the example, a ±5-minute skew window justifies an 11-minute TTL for a small safety margin.
3. **Shared nonce store:** application instances must share a store with atomic insert-if-absent (e.g., Redis `SET key value NX EX <ttl>`) so two concurrent requests cannot both pass.
4. **Separate business idempotency:** handling duplicate requests from retries or unstable networks is a distinct problem. An idempotency key can be signed as well, but does not replace anti-replay.

An unseen nonce **is not enough** to replace signature verification; an unexpired timestamp **is not enough** to stop replaying the same request inside the window. Record the nonce only after HMAC verification succeeds to keep attackers from exhausting slots with forged requests.

## 6. Key Rotation and Its Implications for Integrity

`X-Key-Id` is a **key identifier**, not a secret key. The server retrieves secrets solely from a trusted key management source and accepts only active key IDs. During rotation:

- Issue a new key with a new key ID; the client switches to signing with the new key.
- During a transition period, both old and new keys may be accepted within a clear timeframe.
- Revoke the old key once the transition ends; requests signed with a revoked key must fail.
- Never blindly try all secrets, never let clients select a weaker algorithm, and never put secrets into logs or source code.

Because `X-Key-Id` is in the canonical request, modifying the key ID alters the signed input. Mapping key IDs to client identities and active/revoked status belongs in key management; HMAC verification must still be followed by API **authorization**.

## 7. Critical Test Cases

Maintain at least one fixed fixture containing raw HTTP request, body bytes, canonical string, and expected signature. Run that exact fixture across client, gateway, and server to expose normalization discrepancies. These test cases are especially important:

| Scenario | Expected result |
| --- | --- |
| Intact request, valid secret, valid timestamp, fresh nonce | **Accept** after business permission checks. |
| Modify `amount`, add whitespace to JSON, or change a body byte | **Reject** because body digest and HMAC change. |
| Change `POST` to `PUT`, alter path, change query value/order | **Reject** under raw target contract. |
| Alter `Content-Type`, key ID, timestamp, or nonce while keeping old signature | **Reject** because these fields are signed. |
| Wrong signature, invalid hex/length, missing key ID, revoked key | **Reject**. |
| Timestamp outside window; replayed nonce or concurrent submission to two nodes | **Reject** per anti-replay rules. |
| Reverse proxy alters percent-encoding, path, query, or body after client signs | Verification **fails**; realign boundary and signing rules. |
| Rotation: old key still in grace period, new key active | Accept valid signatures strictly for valid active key IDs. |
| Modify a header **omitted from the signing contract** | HMAC may **still verify**; audit whether that header affects security. |
| Request with duplicate signed headers, CR/LF, or ambiguous representation | **Reject** at parse/adapter layer rather than guessing one value to sign. |

Real-world failure example: client signs `/v1/files/a%2Fb`, yet the proxy decodes it to `/v1/files/a/b` before the server reads the path. If the server builds the canonical string from the decoded path, the signature fails. If the server verifies against the raw path while the router dispatches on the decoded path, inspect the **mismatch between the signed resource and the executed resource**. Both cases show integrity must be verified over a representation tightly bound to business decisions.

## 8. Design and Operations Checklist

- [ ] Publish a versioned signing contract: algorithm, encoding, LF byte, field order, URI/header normalization, raw body, and signature format.
- [ ] Enforce a single source of truth per signed field; reject ambiguous headers, inputs containing delimiters, or requests that cannot be uniquely canonicalized.
- [ ] Server recomputes hash over the body **consumed by the application**; key, body, and target must be captured and held consistent from verification through execution.
- [ ] Use strong random secrets, store securely, support key ID/rotation/revocation, compare MACs with timing-safe functions, and always require HTTPS.
- [ ] Sign timestamp + nonce and verify both time window and atomic nonce uniqueness; keep verification errors *fail closed*.
- [ ] Test through gateway, reverse proxy, and HTTP versions with fixed byte fixtures; monitor signature error rates without logging secrets or full sensitive payloads.
- [ ] Enforce business-layer authorization and idempotency controls even when the signature is valid.

**Key point:** HMAC proves that **the bytes chosen for signing** match a signature created by a holder of the shared secret. Actual protection depends largely on an unambiguous canonical request contract, the boundary between proxy and application, key management, anti-replay checks, and handling the verified data properly.

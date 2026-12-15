# Eavesdropping Attacker

## 1. Context and Objectives

In the **HMAC HTTP request authentication with a shared secret** model, the client and server share a secret key. The client computes an HMAC over an agreed **canonical request**; the server reconstructs the same canonical string and verifies the signature before executing business logic.

This lesson focuses on the **eavesdropper**: an actor capable of observing network traffic or copies of requests, without initially knowing the shared secret. After this lesson, you should be able to explain:

- What an eavesdropper can obtain over HTTP, HTTPS, and at a TLS-terminating proxy/gateway.
- Why HMAC proves integrity and possession of the key, yet **does not encrypt** request contents.
- Why a validly signed request can still be **replayed** without time and nonce controls.
- Which components must be signed, where to verify them, and what to test when the system includes a proxy/gateway.
- Why authenticating a client via HMAC does not equate to authorization to perform a business action.

The running example is a partner client calling `POST /v1/transfers` on a money transfer API. The same model applies to webhooks, server-to-server APIs, data synchronization, and requests traversing a gateway.

## 2. Eavesdropper Capabilities and Trust Boundaries

**Passive eavesdropping** means observing and recording data without modifying packets in transit. Visibility depends on position:

| Observation Point | Data Visible | Security Concern |
| --- | --- | --- |
| Over **unencrypted HTTP without TLS** (public Wi-Fi, intermediate routers, internal networks) | Method, URI/query, headers, body, timestamp, nonce, and HMAC signature if these fields are sent in the request | Exposure of business data; sufficient material to resend the exact request |
| Over **properly configured HTTPS/TLS** | Typically only connection metadata such as IP, timing, and traffic volume; some domain metadata depending on DNS/TLS mechanisms | Cannot read HTTP payload or signature solely via packet capture; metadata can still reveal activity patterns |
| At a **gateway/reverse proxy after TLS decryption** | Cleartext HTTP request, depending on middleware configuration and access controls | Anyone permitted to view traces, logs, or traffic mirrors can obtain signed requests |
| In **access logs, APM, message queues, or debug traffic captures** | Any headers/body logged by the system | Risk of data exposure and creating a source of valid requests for replay, even when external connections use HTTPS |

Baseline assumptions of the lesson: the secret is sufficiently random and properly protected; the algorithm is HMAC-SHA256; the eavesdropper **has not stolen the secret** and cannot arbitrarily compute new signatures. If the secret is exposed, that is a more severe scenario: the attacker can sign forged requests themselves and must be handled via key revocation/rotation.

```mermaid
flowchart LR
    C["Client holding shared secret"] -->|"HTTPS + HMAC-signed request"| G["TLS-terminating gateway"]
    G -->|"Protected internal channel"| V["Application verifying HMAC"]
    V --> B["Business logic and authorization"]
    E1["Packet sniffer outside TLS"] -. "Sees connection metadata" .-> C
    E2["Actor with access to logs / post-TLS traffic"] -. "May see cleartext request" .-> G
```

The diagram illustrates **two distinct boundaries**: TLS protects data in transit; HMAC enables the verifier to detect modification of signed content and authenticate the party holding the key. The connection from the gateway to the application must also be protected using TLS/mTLS or an equivalent controlled internal channel.

### Eavesdropping vs. Spoofing, Tampering, and Replay

An actor who only eavesdrops cannot automatically modify a request. However, once a request is recorded, they can shift to **actively resending** a copy at another time if they can reach the API. Distinguish three cases:

1. **Reading contents:** HMAC does not prevent reading body/headers over cleartext HTTP; HTTPS protects confidentiality in transit.
2. **Modifying signed contents:** For example, changing `"amount":250000` to `"amount":900000`. If the body is part of the signing contract, the old signature will no longer match; without the secret, the attacker cannot produce a new valid signature.
3. **Resending the exact request verbatim:** Body, method, URI, timestamp, nonce, and signature all remain unchanged; the HMAC remains mathematically valid. The server must enforce **freshness and replay** checks beyond the HMAC comparison step.

**Threat model conclusion:** a valid signature only proves that a message matches the key and the canonical request that was signed. It does not by itself prove that the message is being sent for the **first time**, nor does it guarantee **confidentiality**.

## 3. Captured Request: What Does the Signature Protect?

Suppose the application receives the following request (the timestamp and signature values are illustrative only; this is not a live valid request at runtime):

```http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-11
X-Timestamp: 1790000000
X-Nonce: q1V7rK4Z0pT8nC2y
X-Signature: <base64url-hmac-sha256>

{"transferId":"tr-19","amount":250000}
```

The client uses the secret corresponding to the pair `(X-Client-Id, X-Key-Id)` and computes:

```text
signature = BASE64URL_NO_PADDING(
    HMAC_SHA256(secret_bytes, UTF8(canonical_request))
)
```

The **example canonicalization contract of this lesson** specifies the exact order and representation:

1. HTTP method in uppercase, e.g., `POST`.
2. Raw URI path at the **verification boundary** (without scheme/host), e.g., `/v1/transfers`.
3. Raw query string at the same boundary, preserving order and percent-encoding, e.g., `currency=VND`; if there is no query, use an empty line.
4. `Content-Type` value formatted as `content-type:<value>`; lowercase header name, trimming only leading/trailing whitespace per the contract.
5. Similarly, sign `x-client-id`, `x-key-id`, `x-timestamp`, and `x-nonce` in order.
6. The final line is the lowercase hex SHA-256 of the **exact received body bytes** after HTTP transfer decoding; do not parse JSON and re-serialize it.
7. Join the lines with LF (`\n`), encode the entire string as UTF-8; **do not append a trailing LF**.

The corresponding canonical request looks like:

```text
POST
/v1/transfers
currency=VND
content-type:application/json
x-client-id:merchant-42
x-key-id:key-2026-11
x-timestamp:1790000000
x-nonce:q1V7rK4Z0pT8nC2y
<sha256-hex-of-exact-body-bytes>
```

The last line must be replaced with the actual hash value; this is a descriptive placeholder, not a literal hash value. **The SHA-256 of the body does not encrypt the body**: if cleartext HTTP is captured, the attacker can still read the original JSON.

In implementation, you must clearly define handling for duplicate headers, missing headers, control characters, whitespace, encoding, duplicate query parameter names, paths containing `%2F` or `..`, and proxy transformations. A safe approach is to **reject** duplicate/invalid signed headers and perform canonicalization according to a single contract tested across client, gateway, and application. If resource routing or authorization depends on `Host`/authority, include the normalized authority in the signing contract.

### From the Eavesdropper's Perspective

| Action After Capturing a Cleartext HTTP Request | Expected Outcome |
| --- | --- |
| Read `transferId` and `amount` | **Possible**: HMAC does not provide confidentiality |
| Change `amount` while keeping the signature | **Blocked** if body bytes are signed and the server verifies properly |
| Change `currency=VND` to `currency=USD` | **Blocked** if query is signed accurately |
| Resend the entire request unchanged | **Passes the HMAC step alone**; must be blocked by timestamp + nonce |
| Forge a new request with a different amount and valid signature | **Infeasible under assumptions** that the secret is strong, uncompromised, and HMAC-SHA256 is used properly |
| Extract `X-Key-Id` or `X-Client-Id` from the request | These are identifiers, **not secrets**; insufficient to forge signatures |

Note: if a field affects behavior yet is omitted from the canonical request, an attacker can modify that field while the signature remains valid. For example, signing the body while omitting the query when the server uses the query to select the currency is a signing contract flaw.

## 4. Replay: A Critical Vulnerability Even When HMAC Matches

Suppose the API accepts a request as long as the HMAC matches. An attacker pulls a valid transfer request from internal logs, waits a few seconds, and resends the exact bytes. Because the signature is computed over the same canonical request, the server verifies it successfully again. If business logic executes the transfer again, HMAC alone is **not sufficient**.

Two controls must be combined:

- **Signed timestamp:** `X-Timestamp` represents Unix epoch seconds; the server checks it against an allowed time window, e.g., `server_now - 300 <= timestamp <= server_now + 300`. Because the timestamp is included in the signed string, an attacker cannot alter it to extend validity while keeping the signature.
- **Signed, single-use nonce:** `X-Nonce` is sufficiently unpredictable and unique per client within the validity window. **After the signature is verified**, the server performs an **atomic write-if-absent** operation for the nonce, e.g., `SET key value NX EX ttl` in Redis. Any subsequent use is rejected, even if two requests arrive concurrently on two instances.

The nonce storage key should be partitioned by client, e.g., `hmac-nonce:{clientId}:{nonce}`, so different clients cannot accidentally collide. The TTL must cover the **entire period during which the request could still be accepted**, accounting for clock skew and inter-node latency. With a ±5-minute window and allowance for future-dated timestamps, a TTL of around 11 minutes from first receipt is an illustrative value; tune it to your actual clocks and architecture.

A sound verification order:

```mermaid
flowchart TD
    A["Receive request, enforce size limits and format checks"] --> B["Look up key by client ID and key ID"]
    B --> C["Construct canonical request and compute HMAC"]
    C --> D{"Signature valid?"}
    D -- "No" --> R["Reject"]
    D -- "Yes" --> E{"Timestamp within window?"}
    E -- "No" --> R
    E -- "Yes" --> F{"Atomic nonce write succeeds?"}
    F -- "No: already used or store error" --> R
    F -- "Yes" --> G["Client authentication succeeded"]
    G --> H["Check authorization and execute business logic"]
```

**Do not mark a nonce as used before checking the HMAC**: an unauthenticated actor without the key could send forged requests with predictable nonces to disrupt legitimate requests. If the distributed nonce store fails or cannot guarantee atomicity, **reject sensitive requests** rather than bypassing replay checks.

The nonce prevents signature reuse at the authentication layer; business logic should still use an **idempotency key, unique transaction identifier, or state constraint**. For instance, `transferId=tr-19` must be processed exactly once at the business layer even if a newly signed valid request arrives due to retries, network issues, or race conditions.

## 5. Java Example: Verifying a Signed Request

The sample below uses Java 17 and illustrates the main verification path. HTTP request parsing, duplicate header rejection, and nonce persistence in Redis/database are implemented by the gateway/application adapter layer. `Request` must contain the **intact body bytes** read at the verification boundary. Both sides must adhere to the same canonical contract from Section 3.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestVerifier {
    private static final long WINDOW_SECONDS = 300;

    public record Request(
        String method, String rawPath, String rawQuery, String contentType,
        String clientId, String keyId, String timestamp, String nonce,
        byte[] body, String signature
    ) {}

    public interface SecretStore {
        byte[] find(String clientId, String keyId);
    }

    public interface NonceStore {
        // Must be an atomic "claim if absent" operation with a TTL.
        boolean claim(String clientId, String nonce, Duration ttl);
    }

    public static boolean verify(
        Request r, SecretStore secrets, NonceStore nonces, Clock clock
    ) throws GeneralSecurityException {
        if (r == null || r.body() == null || !"POST".equals(r.method())
                || !validId(r.clientId()) || !validId(r.keyId())
                || !validNonce(r.nonce())
                || !safe(r.rawPath()) || !r.rawPath().startsWith("/")
                || (r.rawQuery() != null && !safe(r.rawQuery()))
                || !safe(r.contentType())
                || !safe(r.timestamp()) || r.signature() == null) {
            return false;
        }

        byte[] secret = secrets.find(r.clientId(), r.keyId());
        if (secret == null || secret.length < 32) return false;

        long issuedAt;
        try {
            issuedAt = Long.parseLong(r.timestamp());
        } catch (NumberFormatException ex) {
            return false;
        }

        String bodyHash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(r.body())
        );
        String canonical = String.join("\n",
            r.method(),
            r.rawPath(),
            r.rawQuery() == null ? "" : r.rawQuery(),
            "content-type:" + r.contentType().trim(),
            "x-client-id:" + r.clientId(),
            "x-key-id:" + r.keyId(),
            "x-timestamp:" + r.timestamp(),
            "x-nonce:" + r.nonce(),
            bodyHash
        );

        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(r.signature());
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (supplied.length != 32) return false;

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] expected = mac.doFinal(
            canonical.getBytes(StandardCharsets.UTF_8)
        );
        if (!MessageDigest.isEqual(expected, supplied)) return false;

        long now = clock.instant().getEpochSecond();
        if (issuedAt < now - WINDOW_SECONDS
                || issuedAt > now + WINDOW_SECONDS) {
            return false;
        }

        // TTL must exceed the maximum possible replay window, including clock skew.
        return nonces.claim(r.clientId(), r.nonce(), Duration.ofMinutes(11));
    }

    private static boolean validId(String s) {
        return s != null && s.matches("[A-Za-z0-9._-]{1,64}");
    }

    private static boolean validNonce(String s) {
        return s != null && s.matches("[A-Za-z0-9_-]{16,128}");
    }

    private static boolean safe(String s) {
        return s != null && !s.contains("\r") && !s.contains("\n");
    }
}
```

In this example, `safe` and the regexes are only **basic validation checks**. A production HTTP adapter must reject duplicate/invalid headers, enforce body size limits, apply full canonicalization rules, and prevent divergent URI decoding between the gateway and backend. The verifier also needs a clear failure policy; for example, a Redis nonce store error must never silently fail open. Never hardcode keys in source code; retrieve secrets from a secret manager, restrict access, and never log them. Compare signatures with `MessageDigest.isEqual` to avoid timing leaks present in naive comparisons.

Verifying the HMAC before the timestamp in the example makes it clear that the timestamp is also part of the signed data. In production, you can reject malformed or expired timestamps early to save compute, provided you **never claim the nonce** before the signature is verified.

## 6. Proxy/Gateway, TLS, and Common Pitfalls

When requests traverse a gateway, the question to answer is: **in what form does the client sign the request, and which component is responsible for verifying that exact form?**

- **TLS termination:** HTTPS from client to gateway does not automatically protect the gateway → service hop. Secure the internal hop, and restrict access to cleartext traffic as well as log/trace viewing permissions.
- **Path/query rewrite:** A gateway might rewrite `/external/v1/transfers` to `/v1/transfers`, alter percent-encoding, sort query parameters, or merge values. If the client signs one form while the service verifies another, valid requests fail; if each layer interprets the URI differently, vulnerabilities can arise. Either verify at ingress before rewriting or maintain an explicit canonical contract across layers.
- **Header normalization:** A proxy may overwrite `Host`, add `X-Forwarded-*`, normalize `Content-Type`, or fold duplicate headers. Trust only headers **overwritten and managed** by a trusted proxy; do not accept self-asserted `X-Forwarded-*` values from clients as identifiers or authentication inputs without source control.
- **Body transformation:** Middleware compression/decompression, parsing and re-serializing JSON, or altering newlines or charsets changes the body bytes. Hashing must operate on the same body representation on both sides; do not hash a parsed JSON object if the contract specifies signing raw bytes.
- **Operational observability:** Avoid logging full `Authorization`/`X-Signature` headers, nonces, or sensitive bodies; apply masking, strict access controls, and appropriate retention periods. A signature is not a secret, yet **a signature bundled with the full request** provides material for replay if other defenses are weak.
- **Key rotation:** The client sends a public key ID; the server selects the corresponding secret. Accept only the active key and the prior key during a bounded transition period. If a key is compromised, revoke/rotate it immediately; HTTPS, nonces, and timestamps cannot compensate for a stolen secret.

HMAC authenticates **which client knows the secret**; it does not by itself answer whether that client is allowed to transfer funds for a specific account. After authentication, authorization must still check the principal, resource, action, scope, and business rules.

## 7. Lab Exercise and Test Matrix

Set up two test endpoints running the same HMAC logic: one accessed through HTTPS/gateway and one in a simulated cleartext HTTP lab environment (without real data). Use test accounts and random secrets, then generate a valid request, record the result, and vary one aspect at a time.

| Test | Action | Expected Result to Verify |
| --- | --- | --- |
| Network observation | Capture packets on HTTP lab and HTTPS | HTTP lab exposes payload; HTTPS does not expose headers/body in packet capture outside TLS |
| Body integrity | Change `amount`, keep signature | Rejected due to HMAC mismatch |
| URI integrity | Change query or path, keep signature | Rejected if these fields are covered by the signing contract |
| Timestamp | Send out-of-window timestamp, even with a valid HMAC computed over that timestamp | Rejected as expired or too far in the future |
| Sequential replay | Send the same valid request twice | First is authenticated, second is rejected due to used nonce |
| Concurrent replay | Send the same request to two instances in parallel | **At most one** request claims the nonce; verifies atomicity of the shared store |
| Proxy rewrite | Send path with percent-encoding, duplicate query keys, or duplicate headers | Consistent outcome per contract; ambiguous inputs rejected |
| Rotation | Test requests signed with new key, old key in grace period, and revoked key | Only keys permitted at verification time succeed |
| Authorization | Client with valid HMAC calls an unauthorized resource | Still receives `403 Forbidden` after authentication |

### Reasoning Scenarios

**Scenario A.** A system uses only HMAC-SHA256 without TLS. Someone on the same Wi-Fi captures a request whose body contains an address and amount. Can they read the information? Can they alter the amount while keeping the signature valid?

**Answer:** They can read the cleartext body because HMAC does not encrypt. They cannot alter the amount and keep the old signature if the body is signed; however, they can attempt to replay the original request if the API is reachable.

**Scenario B.** A system signs method, URI, body, and timestamp, uses HTTPS, accepts timestamps within ±5 minutes, but does not store nonces. A copy of a request leaks from post-TLS logs.

**Answer:** Anyone with the copy can replay the request within the active time window. A timestamp bounds the **duration** of replayability, not **repetition within the window**. A one-time nonce and business-layer idempotency are required.

**Scenario C.** The client signs `/api/v1/transfers?currency=VND`, the gateway strips the `/api` prefix before forwarding to the service, and the service verifies HMAC on `/v1/transfers?currency=VND`.

**Answer:** Both sides construct different canonical requests, causing valid client signatures to fail. Resolve this by verifying at ingress prior to rewriting or agreeing on the signed URI form and passing it securely across the trust boundary.

## 8. Checklist Before Considering Eavesdropping Defenses Complete

- Use HTTPS/TLS on every hop requiring confidentiality, including the gateway–service link; govern cleartext data in logs/traces.
- HMAC-SHA256 uses sufficiently random secrets provisioned per client/environment and stored in a secret manager; secrets are **never sent with requests**.
- Canonical request covers all security- and business-significant fields: method, URI/query, signed headers, and body; document exact normalization rules.
- Both timestamp and nonce are included in the signed data; timestamp has a bounded window, and nonce is claimed **atomically** with an appropriate TTL across all instances.
- Compare signatures securely, rejecting ambiguous inputs, invalid keys, replays, and nonce store failures.
- Enforce authorization and business idempotency after authentication; maintain key rotation/revocation procedures and an integration test suite through the proxy/gateway.

**Core takeaway:** Against an eavesdropper, TLS protects **confidentiality in transit**; HMAC protects **integrity and authenticates the party holding the shared secret**; timestamp + nonce protect **freshness and single use within the allowed window**. These three layers answer three distinct questions and must be designed together.

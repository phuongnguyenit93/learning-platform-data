# Client Authenticity — Authenticating Client Applications with HMAC

In the **HMAC Request Auth Overview** chapter, *client authenticity* is the server's ability to verify whether an HTTP request was produced by an entity possessing the **shared secret** registered to a client application. With HMAC, client and server use the same secret key to compute and verify an authentication tag based on a consistent representation of the request (*canonical request*).

This authenticates the **calling application/system** (machine-to-machine), not automatically the end user. The lesson moves from the meaning of client identity, signing contracts, and verification flow to anti-replay, key rotation, proxy/gateway traversal, and the boundary with authorization.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain accurately what HMAC proves about the client, and what HMAC **does not** prove.
2. Design a unified signing contract for HTTP method, URI, selected headers, and body; explain why all parties must construct the exact same canonical request.
3. Describe the signature verification process using HMAC-SHA256, safe comparison, and mapping `keyId` to an application identity.
4. Combine timestamps and nonces to prevent request replay, even when multiple servers handle requests.
5. State how to rotate/revoke keys, test through proxies or gateways, and separate authentication from authorization.

## 2. What Is "Authenticity" in HMAC Actually?

Suppose an ordering system provisions partner A with a dedicated `keyId` and shared secret. When A sends a request, A generates a signature:

\[
\text{signature} = \operatorname{HMAC}_{\mathrm{SHA256}}(\text{secret},\ \text{UTF8}(\text{canonicalRequest}))
\]

The server looks up the secret by `keyId`, reconstructs the **exact** canonical request from the received request, independently computes HMAC, and compares it with the client-supplied signature. If the results match and all other checks pass, the server has grounds to bind the request to the application identity provisioned with that key.

Example: a partner calls `POST /v1/orders`, and the server verifies successfully using `keyId=partner-a:2026-11`. The authenticated identity is **partner A's application owning this key**, not automatically "end user Nguyen Van B placed an order." To identify an end user, the system needs a corresponding authentication and authorization mechanism, optionally attaching an independently verified user context.

| What HMAC can help confirm | What HMAC does not guarantee on its own |
| --- | --- |
| Sender knows the secret matching an active `keyId`. | Who actually used the secret if it was shared or stolen. |
| Parts **included in the signed input** were not altered while keeping a valid signature. | Unsigned headers, parameters, or fields remain intact. |
| Request is bound to a registered client, if each client has a distinct key and the server looks it up properly. | Client has permission to execute every business operation or access every resource. |
| Signature can be verified without sending the secret over the network. | Payload confidentiality, eavesdropping protection, server authentication, or anti-replay unless separately designed. |

HMAC is a **symmetric MAC**: the server also knows the secret and can generate the same signatures as the client. Therefore, HMAC **does not provide non-repudiation** like asymmetric digital signatures. Even a valid signature cannot distinguish a legitimate client from someone who stole the secret.

**HTTPS/TLS remains mandatory** to encrypt the transport channel and authenticate the server. Application-layer HMAC adds client authentication and integrity for signed data; it does not replace TLS.

## 3. Authentication Flow for an HTTP Request

```mermaid
sequenceDiagram
    participant C as Partner Client
    participant V as Verifying API / Gateway
    participant K as Key Store
    participant N as Shared Nonce Store
    participant B as Business Service
    C->>C: Canonicalize request, compute HMAC
    C->>V: HTTPS + keyId + timestamp + nonce + signature
    V->>K: Look up secret and keyId status
    K-->>V: Secret + client identity + key policy
    V->>V: Check syntax, time, canonical request, HMAC
    V->>N: Atomically record (keyId, nonce) if absent
    N-->>V: Accept or reject replay
    V->>B: Request + authenticated client principal
    B->>B: Check permissions for action/resource
    B-->>C: Business response
```

The core takeaway is that **a valid signature is only one condition**. The request must also arrive within the permitted time window, carry an unused nonce, use an active key, match the target API, and satisfy authorization conditions before executing business logic.

If a gateway authenticates on behalf of the backend, the backend must trust the gateway-forwarded identity only when the gateway → backend channel is protected and the backend cannot be called directly to spoof identity headers. The gateway must strip client-supplied identity headers before adding verified context.

## 4. Designing the Signing Contract: All Parties Must Agree

No single HTTP canonicalization method fits every HMAC system. Client and server **must jointly publish, implement, and test one contract version**. The `HMAC-SHA256-V1` contract example below targets an ordering service's JSON API; this is an illustrative design, not a mandatory standard for all APIs.

| Component | Illustrative V1 convention | Why it is needed |
| --- | --- | --- |
| Algorithm | HMAC-SHA256; standard Base64-encoded signature; never truncate MAC. | Eliminates ambiguity in algorithm and output byte format. |
| `X-Key-Id` | Public key ID, e.g., `partner-a:2026-11`; maps to exactly one key and one client. | Identifies secret and principal; the ID itself is not secret. |
| `X-Timestamp` | UTC ISO-8601 string, e.g., `2026-11-28T02:00:00Z`. | Bounds the time window during which a request can be accepted. |
| `X-Nonce` | Random unpadded Base64URL string from at least 128 random bits. | Detects replayed requests inside the time window. |
| `X-Signature` | `v1=<Base64(HMAC-SHA256)>`. | Signature carried in the request; do not include this header inside the signed input. |
| Method | Uppercase such as `POST`, `PUT`; server rejects out-of-contract methods. | Prevents switching actions while reusing a signature. |
| Request target | `raw path` + `?raw query` if present, in exact order and encoding sent; excludes scheme, host, and fragment. | Binds path and query parameters. |
| `Content-Type` | For this example, accept strictly `application/json`. | Binds how the body is interpreted. |
| Body | SHA-256 of **actual body bytes**, in lowercase hex. Empty body still has its own SHA-256. | Detects payload tampering independent of JSON parser behavior. |
| Audience | Fixed configured value `orders-api-prod` included in canonical request. | Prevents reusing signatures against another service/environment if keys are reused. |
| Delimiter | UTF-8; lines joined by LF (`\n`); **no** trailing LF. | Client and server compute over identical byte arrays. |

Example client submission:

```http
POST /v1/orders?currency=VND&sort=asc HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a:2026-11
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: F4tbYLaDqKcm2-Cv37XBHg
X-Signature: v1=<BASE64_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

With the exact body shown (no trailing newline), the V1 canonical content is:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?currency=VND&sort=asc
content-type:application/json
x-key-id:partner-a:2026-11
x-timestamp:2026-11-28T02:00:00Z
x-nonce:F4tbYLaDqKcm2-Cv37XBHg
sha256:<LOWERCASE_HEX_SHA256_OF_RAW_BODY>
```

The two strings in `<...>` are **illustrative placeholders**, not usable hashes or signatures. The client replaces the last line with `sha256:` concatenated with the hex SHA-256 of the body bytes, then computes HMAC over the **entire** canonical string and Base64-encodes the result into `X-Signature`.

Never sign only the body or only the URI: if method, tenant, path, or query parameters affect the action yet are unbound by the signature, an attacker can alter those fields while keeping a matching signature. Conversely, if a header is signed yet a proxy mutates its value, valid requests will fail. Sign only components requiring protection that have stable transmission rules; for sensitive routing fields like host, tenant, or audience, bind them by policy or include them directly in the signing contract.

### Why Is Canonicalization Error-Prone?

- `/v1/items?a=1&b=2` differs at the byte level from `/v1/items?b=2&a=1` under a raw-query contract; never auto-sort query parameters on the server unless the client does the exact same thing.
- `%2F`, `%2f`, and `/` may be handled differently by frameworks or proxies; never decode and re-encode the request target. Define a single source for the **original request target**.
- JSON `{"a":1,"b":2}` and `{"b":2,"a":1}` may be data-equivalent yet **differ in bytes**; never parse and re-serialize before hashing.
- Duplicate headers of the same name, whitespace, illegal newlines, multi-valued `Content-Type`, or case-insensitive header names must be specified clearly. In illustrative V1, reject requests with duplicate signed headers or malformed values instead of guessing how to join them.
- Never use the machine's default charset when computing HMAC over strings: explicitly mandate UTF-8, LF, line order, and presence/absence of trailing LF.

## 5. Verifying and Binding Client Identity in Java

The Java 17 snippet below shows the verification core for the V1 contract targeting a JSON-body API. It accepts `rawTarget` and `body` preserved **verbatim** by the HTTP adapter layer, assuming the adapter ensures each signed header appears only once. Key registry and nonce store are interfaces for the application to implement against real infrastructure.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestVerifier {
    private static final Duration WINDOW = Duration.ofMinutes(5);
    private static final String AUDIENCE = "orders-api-prod";

    public record SignedRequest(
            String method, String rawTarget, String contentType,
            String keyId, String timestamp, String nonce,
            String signature, byte[] rawBody) {}

    // One keyId maps to one client, one secret, and validity status.
    public record Credential(String clientId, byte[] secret) {}
    public record AuthenticatedClient(String clientId, String keyId) {}

    public interface KeyRegistry {
        Credential findActive(String keyId);
    }

    public interface NonceStore {
        // Atomic insert-if-absent; all instances must share the same store.
        boolean claim(String keyId, String nonce, Instant expiresAt);
    }

    public static AuthenticatedClient verify(
            SignedRequest req, Instant now,
            KeyRegistry keys, NonceStore nonces)
            throws GeneralSecurityException {

        if (req == null || req.rawBody() == null
                || req.method() == null || req.rawTarget() == null
                || req.contentType() == null || req.keyId() == null
                || req.timestamp() == null || req.nonce() == null
                || req.signature() == null) {
            throw denied();
        }
        if (!req.method().matches("POST|PUT|PATCH")
                || !"application/json".equals(req.contentType())
                || !req.rawTarget().startsWith("/")
                || req.rawTarget().contains("#")
                || req.rawTarget().contains("\r")
                || req.rawTarget().contains("\n")
                || !req.keyId().matches("[A-Za-z0-9:_-]{1,80}")
                || !req.nonce().matches("[A-Za-z0-9_-]{22,128}")) {
            throw denied();
        }

        Instant sentAt;
        try {
            sentAt = Instant.parse(req.timestamp());
        } catch (DateTimeParseException ex) {
            throw denied();
        }
        if (Duration.between(sentAt, now).abs().compareTo(WINDOW) > 0) {
            throw denied();
        }

        Credential credential = keys.findActive(req.keyId());
        if (credential == null) {
            throw denied();
        }

        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(req.rawBody()));
        String canonical = String.join("\n",
                "HMAC-SHA256-V1",
                AUDIENCE,
                req.method(),
                req.rawTarget(),
                "content-type:" + req.contentType(),
                "x-key-id:" + req.keyId(),
                "x-timestamp:" + req.timestamp(),
                "x-nonce:" + req.nonce(),
                "sha256:" + bodyHash);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(credential.secret(), "HmacSHA256"));
        byte[] expected = mac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));

        if (!req.signature().startsWith("v1=")) {
            throw denied();
        }
        byte[] supplied;
        String encoded = req.signature().substring(3);
        try {
            supplied = Base64.getDecoder().decode(encoded);
        } catch (IllegalArgumentException ex) {
            throw denied();
        }
        if (supplied.length != 32
                || !Base64.getEncoder().encodeToString(supplied).equals(encoded)
                || !MessageDigest.isEqual(expected, supplied)) {
            throw denied();
        }

        // Claim nonce only after valid signature, before producing side effects.
        // Add safety margin so the nonce does not expire right at the window edge.
        if (!nonces.claim(req.keyId(), req.nonce(),
                sentAt.plus(WINDOW).plusSeconds(30))) {
            throw denied();
        }
        return new AuthenticatedClient(
                credential.clientId(), req.keyId());
    }

    private static SecurityException denied() {
        return new SecurityException("Invalid HMAC request");
    }
}
```

Integration notes for this core snippet:

1. `rawTarget` must be captured at a trusted HTTP point before any rewrite altering signed data; `rawBody` is the actually received body bytes. If reading the body in a filter, store/wrap it so handlers can still read it; simultaneously enforce body size limits to prevent resource abuse.
2. The adapter must validate required headers, duplicate headers, control characters in values, and invalid request targets before constructing `SignedRequest`. If supporting GET or empty bodies, explicitly specify and test the corresponding contract.
3. `KeyRegistry.findActive` must also check that the key belongs to this environment, audience, tenant, and API scope; secrets must come from a secret management system, never hardcoded. Real applications should also rate-limit requests, bound header/query lengths, and limit failed verifications.
4. `NonceStore.claim` must be **atomic** (e.g., Redis `SET key value NX EX` with matching expiry), shared across all instances/regions. Never replace it with separate `contains` then `put` calls because two concurrent requests could both pass.
5. `MessageDigest.isEqual` performs byte comparison more resistant to timing leaks than standard string comparison. After verification, pass `AuthenticatedClient` into the security context for the backend to make authorization decisions.

This is a core authentication example, not complete HTTP middleware. Production deployment requires handling nonce store failures, standardizing error responses, audit tracking, hardening the HTTP adapter, and testing across the full request path.

## 6. Anti-Replay: Timestamp and Nonce Solve Two Different Problems

A valid signature can be copied verbatim with the entire request and replayed. If the server checks only HMAC, a request signed yesterday could still be accepted. Two mechanisms work together:

- **Timestamp:** accept only requests signed within a window, e.g., at most ±5 minutes off the server clock. Nodes must synchronize time; clients must also use a trusted time source.
- **Nonce:** an unpredictable random value used once per request. The server stores the combined key `(keyId, nonce)` and rejects any subsequent use during the validity period.

Recommended order: validate format and timestamp → look up active key → recompute HMAC, compare securely → **atomically claim nonce** → execute business logic. Do not claim the nonce before verifying HMAC; otherwise an attacker can fill memory or burn legitimate requests' nonces with forged requests.

Suppose the window is ±300 seconds. A request with a timestamp **300 seconds in the future** can still be accepted immediately; theoretically that timestamp remains valid for up to **600 additional seconds** from the time the server first accepts it. Therefore, the nonce TTL must extend past timestamp expiration (`timestamp + 300 seconds`, plus infrastructure safety margin), or use a TTL of at least `2 × window` from claim time. A TTL of only 300 seconds from first receipt **can** permit replays with future timestamps.

If the nonce store is unavailable, an API requiring anti-replay must **fail closed** (reject or temporarily stop accepting requests) rather than skipping checks. Every region/instance accepting requests for the same key set must have consistent anti-replay; per-pod local memory does not satisfy this requirement.

**Replay differs from retry and idempotency:** After a network error, a client must sign retry requests with a fresh nonce/timestamp. Even though the retry passes HMAC and nonce checks, the same order could still be created twice. Add a business-layer `Idempotency-Key` bound to client and request content for safe retries; HMAC does not replace idempotency.

## 7. Client Identity Lifecycle and Key Rotation

Authenticated identities should be managed separately per **integrating application and environment**. Never share one secret across all partners: when a secret leaks, you cannot identify which client was affected, and selective revocation becomes difficult.

Typical key management lifecycle:

1. **Provision:** generate a sufficiently strong random secret (e.g., at least 256 bits), assign a unique `keyId`, `clientId`, audience/environment, status, and permitted scope; deliver the secret to the client via a secure channel. Never put secrets in Git, logs, URLs, or error messages.
2. **Activate:** client uses the new `keyId` for signing. Server looks up the secret through a protected registry, applying least-privilege access to secrets.
3. **Controlled overlap:** during key changeover, the server allows both old and new keys **with distinct keyIds** concurrently; each request is verified only with the key matching its declared keyId—strictly avoid "trying every key until one matches."
4. **Retire/revoke:** once all clients have migrated and the acceptance window for old requests has elapsed, disable the old key; if key compromise is suspected, revoke immediately while monitoring, investigating, and mitigating downstream impact.

For example, `partner-a:2026-11` is active while `partner-a:2027-02` is pre-provisioned. The client switches to signing with the new key while the server temporarily accepts the old key during the transition window. Both keys map to the same `clientId=partner-a` yet can be revoked independently. Align validity periods, registry cache TTLs, and revocation propagation; overly long caching can leave a server accepting a locked key.

Do not log secrets, canonical requests containing sensitive data, or full signatures. When auditing is required, store `clientId`, `keyId`, timestamp, request ID, outcome, and sanitized failure reasons; minimize PII and protect observability systems.

## 8. Proxies, API Gateways, and Canonical Request Errors

Real-world paths are often client → CDN/WAF → reverse proxy → gateway → backend. Intermediaries may:

- Alter `Host`, internal HTTP/HTTPS scheme, or URL prefix; normalize paths, percent-encoding (`%2F`), query ordering, or query format.
- Add/remove/reorder headers, merge duplicate headers, or modify `Content-Type`.
- Decompress, re-encode, transform, or buffer bodies so the body bytes at the verifier differ from what the client signed.

If the client signs edge data while the backend computes over a rewritten request, HMAC fails even when both hold the right secret. The common solution is to **verify right at the gateway before rewrites**, then pass the authenticated principal to the backend over a trusted channel. If backend verification is unavoidable, establish a safe contract preserving original data and test end-to-end across every intermediary layer.

Never treat externally supplied `X-Forwarded-Host`, `X-Original-URI`, or "original request" headers as trusted signing inputs. Use only metadata written by a **trusted proxy** that blocks client spoofing. If host/tenant determines where a request executes, validate host/tenant against trusted configuration and bind the proper audience so a signature valid for one service cannot be replayed against another.

## 9. Authentication vs. Authorization

Once HMAC is verified, the API knows **which client** sent the request. The next step is deciding **what that client may do**.

| Step | Question | Example |
| --- | --- | --- |
| Authentication | "Was this request validly signed with the secret provisioned to client A?" | `keyId=partner-a:2026-11` → principal `partner-a`. |
| Authorization | "Is client A allowed to cancel order 42?" | Only holds `orders:create`, lacks `orders:cancel` → deny. |
| Business validation | "Can order 42 currently be canceled?" | Order already shipped → deny even if client has cancel permission. |

Typically, missing header/bad signature/expired timestamp/replayed nonce is an **authentication failure** (usually returning `401 Unauthorized` with a generic message). An authenticated request lacking permission is **`403 Forbidden`**. Structurally malformed requests may be `400 Bad Request`. Never return details like "this key exists but the secret is wrong" to clients, avoiding credential probing; the server may still log safe internal error codes.

Never use the pre-verification `X-Key-Id` value directly as a principal or tenant; it is merely an **identity claim** until secret ownership is proven.

## 10. Mandatory Test Scenarios

| Scenario | Expectation |
| --- | --- |
| Valid request with active key, matching audience, body, and time | Authentication succeeds, proper principal bound. |
| Modify one byte in body, method, raw path, query, or signed header | Signature invalid, reject. |
| Two JSON writings with same semantics but different order/spaces | Cannot share signatures if body bytes differ. |
| Timestamp too old or too far in future | Reject, even if signature is valid. |
| Replay same `keyId + nonce` within window | At most one request succeeds in claiming, even when sent concurrently to two instances. |
| Re-sign same business operation with new nonce | HMAC may pass; business idempotency must handle duplicates. |
| Wrong `keyId`, revoked key, key from another environment | Reject despite valid syntax. |
| Rotation phase with both old and new keys | Accept each valid active key, reject expired ones. |
| Duplicate signed header, control characters, invalid Base64 | Reject safely without concatenating/guessing values. |
| Request traverses CDN/gateway with path, query, header, or body rewrites | Accept only if verifier sees contract-compliant data; verify proxy config too. |
| Spoofed principal header from external client | Gateway strips it; backend trusts principal only from protected internal channel. |
| Valid request yet client lacks resource permission | Authentication succeeds; authorization returns `403`. |
| Nonce store unavailable | Do not skip anti-replay; fail closed per policy. |

Maintain **shared test vectors** across languages (method, raw URI, each header, body bytes, hash, canonical string, expected Base64 signature) to catch newline, Unicode, query encoding, and string-building discrepancies. Beyond unit tests on the HMAC function, run integration tests through the exact gateway/proxy deployed by the system.

## 11. Misconceptions to Avoid

- **"Having a keyId is enough to trust the client."** No: keyId is a public identifier for locating the secret, not proof of holding the secret.
- **"A valid signature means the user/partner can do anything."** No: scopes, tenants, resources, and business rules must still be checked.
- **"HMAC prevents replay automatically."** No: identical requests have identical signatures; timestamps, nonces, shared stores, and idempotency (if needed by business logic) are required.
- **"Same JSON means same signature."** No, if the contract hashes raw body bytes.
- **"HTTPS or HMAC can replace each other."** No: TLS protects the channel and server identity; HMAC authenticates the client at the application layer using a shared secret.
- **"Key rotation just means changing the secret in one place."** No: you need keyIds/versions, a transition plan, revocation, monitoring, and coordination between clients and servers.

**Self-check:** If an incoming request has a valid signature and a timestamp within 5 minutes, yet the nonce was already recorded, should it proceed? **No**; that is a replay under the contract. If a request uses a fresh nonce and valid signature, yet the client lacks the `orders:cancel` permission, should cancellation run? **No**; successful authentication does not equate to authorization.

Key point to remember: **client authenticity** in HMAC is a bounded, conditional conclusion about **the entity holding the secret associated with a client**. It is only secure when the canonical request binds exactly what gets executed, secrets follow a sound lifecycle, replays are blocked, and business permissions are checked independently.

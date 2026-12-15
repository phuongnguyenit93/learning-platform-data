# Request Receiver in the HMAC Authentication Model

> **Chapter:** Client–Server Model  
> **Lesson Scope:** Role, design, and implementation of the **request receiver** (HTTP request receiving side) in an authentication model using HMAC, shared secrets, and canonical requests. The receiver verifies signatures, timestamps/nonces, key state, interacts with proxies/gateways, and hands off the authenticated identity to the authorization step.

## 1. What Is a Request Receiver?

In an HMAC request authentication protocol, the **request sender** constructs the request and signature; the **request receiver** is the entry point that receives the request, reconstructs the signed data, and decides whether to accept the claimed identity. The receiver may reside at an API gateway, a dedicated service, or a filter/middleware layer ahead of business controllers.

Suppose a partner sends a payment creation command:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: xzTWlHvMPAj9xQlDQTxcDw
X-Signature: <base64url-of-hmac>

{"orderId":"order-123","amount":150000}
~~~

The receiver cannot simply trust `X-Client-Id: merchant-17`: an attacker can populate that header too. Instead, the receiver looks up the secret key provisioned for that merchant and key ID, reconstructs the **canonical request** from the received request, computes the HMAC per contract, and compares against the signature. After that step, the receiver has verified **possession of the key** bound to the client; the controller or policy layer then decides whether the client has **permission** to create a payment for that specific order.

### Learning Objectives

After this lesson, learners can:

1. Identify the receiver's responsibilities relative to the sender, proxy, key store, nonce store, and authorization service.
2. Design the verification pipeline for an HMAC-signed request from receiving HTTP bytes to creating an authenticated principal.
3. Determine precisely which data is **raw** and which data may be normalized under the signing contract.
4. Design key checks, signature verification, timestamp/nonce validation, key rotation, and safe error handling.
5. Write the verifier core in Java and integrate it cleanly with an HTTP framework via a trusted adapter.
6. Design integration tests across gateways/proxies, multiple instances, and ambiguous header/URI/body cases.

## 2. Where Does the Receiver Sit in the Architecture?

~~~mermaid
sequenceDiagram
    participant C as HTTP client / Sender
    participant G as Gateway / Reverse proxy
    participant R as Request receiver
    participant K as Key store
    participant N as Shared nonce store
    participant A as Authorization / Business API
    C->>C: Build body, timestamp, nonce, canonical request
    C->>C: HMAC-SHA-256(secret, canonical request)
    C->>G: HTTPS request + signature headers
    G->>R: Forward request per signing contract
    R->>R: Validate framing, headers, size, raw bytes
    R->>K: Lookup clientId + keyId + audience
    K-->>R: Valid key for verification
    R->>R: Canonicalize + check timestamp + HMAC
    R->>N: Mark nonce atomically with TTL
    N-->>R: Fresh / duplicate nonce
    alt Authentication succeeds
        R->>A: Authenticated principal + request
        A->>A: Check action/resource/tenant
        A-->>C: Business response via gateway
    else Any required check fails
        R-->>C: Controlled rejection
    end
~~~

**Trust boundaries** are critical:

- **External networks and client-sent HTTP headers are untrusted.** The receiver must validate header values, lengths, and counts regardless of who the client claims to be.
- **Gateways are trusted only within controlled bounds:** if a proxy authenticates internally, strips spoofed external headers, and forwards exact raw target/body per contract, the receiver may use proxy metadata. Without those guarantees, `X-Original-URI` or `X-Forwarded-*` must be treated as client-controlled data.
- **The key store is authoritative for identity:** requests must never specify the secret or dictate their own key status.
- **The nonce store determines freshness:** all receiver instances must share consistent nonce state, never keeping local per-node caches that permit cross-node replay.
- **Authorization holds independent responsibility:** a valid HMAC does not mean the client has permission for every resource.

The receiver may verify at the **edge** before the gateway rewrites URIs/bodies, or behind the gateway if the contract clearly defines what data is protected and how original data is transmitted over a trusted channel. Placement must be decided upfront; never let the gateway and service infer two different canonical strings.

## 3. Contract Between Sender and Receiver

HMAC operates on byte sequences. Both sides must agree on a **signing contract**: selecting request components to sign, encoding rules, normalization, header names, and time policies. Otherwise, both sides could receive the same HTTP request semantically yet compute different tags.

### 3.1. Illustrative Contract `hmac-v1`

In this lesson, we use the concrete contract below for coding and testing. **This is an application example, not a mandatory HMAC HTTP format or an RFC 9421 implementation.**

| Component | Rule the Receiver Must Enforce |
|---|---|
| Version | First line literal `hmac-v1`; never auto-downgrade to older versions |
| Algorithm | HMAC-SHA-256 with a pre-provisioned **32-byte random** shared secret |
| Method | Exact uppercase HTTP method token sent by request, e.g., `POST` |
| Raw request target | **Encoded path + raw query** in verified order and bytes; e.g., `/v1/payments?currency=VND`, without scheme/fragment |
| `Content-Type` | Single header if present; trimmed at both ends and lowercased with `Locale.ROOT`; absent header represented as empty string |
| `X-Client-Id` | Client identifier, single unique value, signed |
| `X-Key-Id` | Client key version identifier, single unique value, signed |
| `X-Timestamp` | Unix epoch **seconds** as canonical decimal integer, signed |
| `X-Nonce` | Unpadded Base64URL of **16–32 CSPRNG bytes**, signed |
| Body | Hash **exact received raw body bytes** with SHA-256; put lowercase hexadecimal digest into canonical request |
| `X-Signature` | Unpadded Base64URL of full HMAC-SHA-256 (32 bytes, 43 characters); never include the signature itself in the signed string |
| Delimiter | Each component on one line, joined by LF (`\n`); no LF after the final line, no CR/LF allowed inside values |

The receiver must also bind **audience/service/environment** in the key record. If the same secret is shared across multiple hosts/services, the contract should also sign audience or trusted authority, or better yet use separate secrets per audience. The example signs only the fields in the table assuming secrets are already isolated by service and environment.

For the example request at the top of the lesson, the receiver reconstructs:

~~~text
hmac-v1
POST
/v1/payments?currency=VND
application/json
merchant-17
key-2026-11
1795824000
xzTWlHvMPAj9xQlDQTxcDw
<sha256-hex-of-raw-body>
~~~

The last line is the 64-character hex string computed from the received JSON's UTF-8 bytes. `<sha256-hex-of-raw-body>` in the example is a placeholder; the real receiver computes the digest and substitutes the real value before running HMAC. The `X-Signature` header likewise carries the real Base64URL tag, not the literal `<...>` text.

### 3.2. Raw Bytes vs. Normalized Representations

Several representations look equivalent yet **differ when computing HMAC**:

~~~text
/v1/items?a=1&b=2   != /v1/items?b=2&a=1
/v1/a%2Fb            != /v1/a/b
{"x":1,"y":2}         != {"y":2,"x":1}
{"amount":150000}    != { "amount": 150000 }
~~~

In this lesson's contract, the receiver **does not parse and re-sort queries**, does not decode and re-encode paths, and does not parse/re-serialize JSON before hashing. If JSON is gzipped, transcoded across charsets, or transformed at a proxy, specify precisely **which bytes** the receiver verifies and test against the real configuration; both parties calling data “JSON” does not guarantee identical bytes.

HTTP header names are case-insensitive, but that does not mean transforming every header **value** automatically is safe. Only fields explicitly specified by the contract (such as `Content-Type` in this contract) are normalized accordingly. The receiver must reject duplicate signed headers, ambiguous values, or values containing control characters; never silently pick “the first value” or concatenate two values using an implicit framework rule.

## 4. What Data Must the Receiver Capture?

A receiver typically needs a logically immutable **request envelope** at the authentication boundary, containing:

~~~text
RequestEnvelope
  method              HTTP method per signing contract
  rawTarget           encoded path + raw query, unreconstructed
  contentType         header with at most one value or absent
  clientId            identifier from X-Client-Id
  keyId               key version from X-Key-Id
  timestamp           original timestamp string
  nonce               original nonce string
  signature           original Base64URL string
  body                byte[]/buffer of received body
  resolvedAudience    internal API identifier from config/trusted routing
~~~

`resolvedAudience` must come from a trusted service route, **never** solely from an arbitrary external header. Client-asserted fields like `clientId` and `keyId` become trusted identity only after the tag validates and the key is confirmed bound to the right client/audience.

### 4.1. When to Read the Body

Frameworks often expose the body as a **single-read** stream. If a filter reads the entire stream to hash it, downstream controllers may find an empty body; conversely, if a controller parses JSON first, re-serialized bytes may differ from the original bytes. Therefore:

1. Capture **raw body bytes before request binders/JSON serializers intervene**.
2. Enforce size limits before or while buffering, such as 1 MiB for small-payload business endpoints; never read unbounded data into RAM.
3. Pass the same verified digest buffer/stream down to the controller, or place the verifier where body replay is safe.
4. For large uploads, design streaming digests and bounded replay/forwarding; do not default to copying entire files onto the heap.
5. Reject ambiguous `Content-Length`/`Transfer-Encoding` framing by relying on protocol-compliant HTTP parsers/gateways, preventing framing desynchronization between proxy and backend.

**Example consequence of reading at the wrong time:** the sender signs raw body `{"a":1,"b":2}`; the receiver binds a DTO and re-serializes it to `{"b":2,"a":1}`. Both payloads may be equivalent at the JSON layer, yet their SHA-256 digests differ so the MAC fails. The receiver must verify the exact bytes transmitted per contract.

### 4.2. Input Limits and Validation

A receiver should validate before expensive HMAC computations and before querying the key store:

| Input | Example Validation Rules |
|---|---|
| Method | Only endpoint-supported methods; signed with exact token per contract |
| Raw target | Must have valid encoded path; bounded length; reject CR/LF/control chars/fragments and malformed encoding |
| Body | Byte size limit; reject ambiguous framing; null body normalized to empty array if contract allows |
| Signed headers | Each required header single-valued, valid ASCII/UTF-8 per contract, no CR/LF |
| `clientId/keyId` | Non-empty, bounded length, allowed character set |
| Timestamp | Check canonical decimal format; reject overflow/negative values if forbidden by contract |
| Nonce | Check unpadded Base64URL, byte length 16–32; generated by sender's CSPRNG |
| Signature | Unpadded Base64URL, exact 32 bytes; avoid accepting other encodings and “fixing” them |

Exact limits depend on the API, gateway, and SLA. The receiver cannot prove a nonce is random merely by inspecting one request; the receiver checks only **format, length, and uniqueness**; CSPRNG generation is the sender's responsibility.

## 5. Authentication Pipeline: From Untrusted Request to Principal

~~~mermaid
flowchart TD
    A["HTTP request arrives at receiver"] --> B["Validate framing, size, headers, raw target/body"]
    B --> C{"Valid input?"}
    C -- No --> R400["400 Bad Request"]
    C -- Yes --> D["Lookup key by clientId + keyId + audience"]
    D --> E{"Key allowed to verify?"}
    E -- No --> R401["401 Unauthorized"]
    E -- Yes --> F["Check timestamp within window"]
    F --> G{"Valid time?"}
    G -- No --> R401
    G -- Yes --> H["Rebuild canonical request, compute HMAC, compare tag"]
    H --> I{"MAC matches?"}
    I -- No --> R401
    I -- Yes --> J["Atomically reserve nonce with TTL"]
    J --> K{"Fresh nonce?"}
    K -- No --> R401
    K -- Yes --> L["Create authenticated principal"]
    L --> M["Authorization by action + resource + tenant"]
    M --> N{"Authorized?"}
    N -- No --> R403["403 Forbidden"]
    N -- Yes --> O["Execute business logic, with idempotency as needed"]
    J -. "Nonce store failure" .-> R503["503: temporary rejection; fail closed"]
~~~

Ordering can be tuned for performance or to avoid information leakage, but all mandatory checks must hold together. **Never record a nonce before verifying the signature**: an attacker could submit a bogus MAC carrying a nonce copied from a legitimate request to occupy the slot and cause denial of service against the real request.

### 5.1. Key Lookup and Key Rotation Checks

The receiver uses `(clientId, keyId)` to find a previously provisioned key record, then checks:

- The key belongs to the **right client**, service/audience, environment, and algorithm.
- Status permits **VERIFY** (`ACTIVE` or `VERIFY_ONLY` during a bounded transition period).
- Validity dates conform to policy. A `REVOKED` key must be rejected immediately even if the HMAC matches.
- No “if key ID is missing, try a default key” fallback, and never brute-force through every client's keys.

For rotation, the server can keep two **different key IDs** during a short overlap window, permitting verification of both within authorized bounds; the client switches to the new key and the old key is then revoked. `keyId` is a non-secret selector; the secret must never be transmitted in HTTP requests.

### 5.2. Recomputing and Comparing the MAC

The receiver normalizes fields **strictly per contract**, computes SHA-256 of the raw body, builds the canonical string, and runs HMAC-SHA-256 with the retrieved secret. After decoding `X-Signature` into 32 bytes, compare using a timing-leak-resistant function like `MessageDigest.isEqual`. Never hand-roll HMAC by concatenating secret and body and hashing; never compare tags in a way that leaks per-byte mismatch info.

Avoid revealing in responses that “secret is wrong,” “client ID exists but key ID does not,” or the expected tag; internal classification is recorded via safe error codes for operations.

### 5.3. Timestamp and Nonce Replay Protection

Suppose the contract permits `±300` seconds clock skew:

~~~text
nowSeconds - 300 <= signedTimestamp <= nowSeconds + 300
nonceScope = namespace(clientId, keyId) + nonce
reserve nonce atomically: SET nonceKey 1 NX EX 600
~~~

Timestamps that are too old or too far ahead are rejected. Even with a valid timestamp, a request carrying the same nonce in the same scope must not pass a second time. Nonce writes must be **atomic** and shared across all verifier nodes. With ±5 minutes skew, a ~10-minute TTL from initial receipt is a simple example keeping the nonce until the timestamp can no longer be accepted; real policies must factor in clock skew, queue delays, and storage time.

If the nonce store loses connectivity, the receiver must **fail closed** per policy—possibly returning temporary service error `503`—rather than skipping replay checks and processing payments. Nonces prevent **replaying an already-signed request**; someone knowing the secret can still craft new requests with fresh timestamps and nonces.

### 5.4. Building the Authenticated Principal

Only when all authentication checks pass does the receiver construct a security principal or attach an authenticated identity (e.g., `partner-17`), along with trusted scopes/audience, authentication method, and required metadata. Next comes **authorization**:

~~~text
principal = partner-17 authenticated via HMAC
action    = payments:create
resource  = order-123
tenant    = merchant-17

authorization = policy(principal, action, resource, tenant)
~~~

If a request is validly signed yet the merchant attempts to create a payment for an order it does not own, the authorization layer must deny it. For transaction-creating endpoints, a separate idempotency key is also needed to prevent duplicate execution from valid retries with fresh nonces; if the idempotency header affects behavior, include it in the signed components.

## 6. Java 17+ Example: Request Receiver Core

The example below is an **HTTP-framework-independent verifier core** highlighting the boundary between raw request, key lookup, HMAC verification, anti-replay, and principal. The outer adapter must guarantee **no duplicate signed headers**, unambiguous non-rewritten raw target, bounded body, and a truly atomic nonce store. This is illustrative code for `hmac-v1`, not complete production middleware.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Locale;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestReceiver {
    private static final long WINDOW_SECONDS = 300;
    private static final Duration NONCE_TTL = Duration.ofSeconds(600);

    public record Envelope(
            String method,
            String rawTarget,
            String contentType,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            String signature,
            byte[] rawBody,
            String audience) {}

    public record Principal(String clientId, String audience, String keyId) {}

    // Secret fetched from key store; adapter ensures record belongs to client/audience.
    public record KeyRecord(byte[] secret, boolean verifyAllowed) {}

    public interface KeyStore {
        Optional<KeyRecord> findForVerify(
                String clientId, String keyId, String audience);
    }

    public interface NonceStore {
        // Must be an insert-if-absent with TTL, atomic across all nodes.
        boolean reserve(String namespace, String nonce, Duration ttl);
    }

    public static final class Unauthorized extends RuntimeException {
        public Unauthorized() { super("Invalid request authentication"); }
    }

    private final KeyStore keys;
    private final NonceStore nonces;

    public HmacRequestReceiver(KeyStore keys, NonceStore nonces) {
        this.keys = keys;
        this.nonces = nonces;
    }

    public Principal authenticate(Envelope request, long nowSeconds)
            throws GeneralSecurityException {
        validate(request);

        // clientId/keyId are untrusted until HMAC succeeds.
        KeyRecord key = keys.findForVerify(
                request.clientId(), request.keyId(), request.audience())
                .filter(KeyRecord::verifyAllowed)
                .orElseThrow(Unauthorized::new);
        if (key.secret() == null || key.secret().length != 32) {
            throw new Unauthorized();
        }

        final long sentAt;
        try {
            sentAt = Long.parseLong(request.timestamp());
        } catch (NumberFormatException ex) {
            throw new Unauthorized();
        }
        if (sentAt < nowSeconds - WINDOW_SECONDS
                || sentAt > nowSeconds + WINDOW_SECONDS) {
            throw new Unauthorized();
        }

        byte[] receivedTag;
        try {
            receivedTag = Base64.getUrlDecoder()
                    .decode(request.signature());
        } catch (IllegalArgumentException ex) {
            throw new Unauthorized();
        }
        if (receivedTag.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(receivedTag)
                        .equals(request.signature())) {
            throw new Unauthorized();
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key.secret(), "HmacSHA256"));
        byte[] expectedTag = mac.doFinal(
                canonical(request).getBytes(StandardCharsets.UTF_8));
        if (!MessageDigest.isEqual(expectedTag, receivedTag)) {
            throw new Unauthorized();
        }

        // Only record nonce after signature succeeds.
        // Use length prefix so namespace cannot become ambiguous.
        String scope = request.clientId().length() + ":"
                + request.clientId() + ":" + request.keyId()
                + ":" + request.audience();
        if (!nonces.reserve(scope, request.nonce(), NONCE_TTL)) {
            throw new Unauthorized();
        }
        return new Principal(request.clientId(),
                request.audience(), request.keyId());
    }

    private static String canonical(Envelope r)
            throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(r.rawBody());
        return String.join("\n",
                "hmac-v1",
                r.method(),
                r.rawTarget(),
                r.contentType() == null ? ""
                        : r.contentType().trim().toLowerCase(Locale.ROOT),
                r.clientId(),
                r.keyId(),
                r.timestamp(),
                r.nonce(),
                HexFormat.of().formatHex(digest));
    }

    private static void validate(Envelope r) {
        if (r == null || r.rawBody() == null
                || r.rawBody().length > 1024 * 1024
                || !safe(r.method(), 16)
                || !r.method().matches("[A-Z]+")
                || !safe(r.rawTarget(), 8192)
                || !r.rawTarget().startsWith("/")
                || r.rawTarget().contains("#")
                || !optionalSafe(r.contentType(), 256)
                || !safe(r.clientId(), 64)
                || !r.clientId().matches("[A-Za-z0-9._-]+")
                || !safe(r.keyId(), 64)
                || !r.keyId().matches("[A-Za-z0-9._-]+")
                || !safe(r.audience(), 128)
                || !safe(r.timestamp(), 20)
                || !r.timestamp().matches("[1-9][0-9]{0,18}")
                || !safe(r.nonce(), 43)
                || !safe(r.signature(), 43)
                || r.signature().length() != 43) {
            throw new Unauthorized();
        }
        try {
            byte[] nonceBytes = Base64.getUrlDecoder().decode(r.nonce());
            if (nonceBytes.length < 16 || nonceBytes.length > 32
                    || !Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(nonceBytes).equals(r.nonce())) {
                throw new Unauthorized();
            }
        } catch (IllegalArgumentException ex) {
            throw new Unauthorized();
        }
    }

    private static boolean safe(String value, int maxLen) {
        if (value == null || value.isEmpty() || value.length() > maxLen) {
            return false;
        }
        // Disallow control characters that could break canonical lines.
        return value.chars().noneMatch(c -> c < 0x20 || c == 0x7F);
    }

    private static boolean optionalSafe(String value, int maxLen) {
        return value == null || value.isEmpty() || safe(value, maxLen);
    }
}
~~~

**How to read this example:**

- `Envelope` merely represents data the receiver must check; `byte[]` fields can mutate if callers retain references, so the adapter must **copy or freeze buffers** before verification and before handing off downstream.
- `KeyStore.findForVerify` must check status, validity period, identity, audience, algorithm, and key rotation; `verifyAllowed` reflects that policy. Misconfigured key records must be rejected or raise infrastructure errors, never falling back to a default secret.
- `NonceStore.reserve` must use a shared store with atomic primitives; if the store fails, throw an infrastructure error so the caller **does not proceed with the request**. The code never continues when `reserve` fails.
- The adapter must **reject duplicate signed headers**, invalid percent-encoding, invalid raw targets, and body/URI modified outside the contract; the core above cannot tell whether a proxy rewrote the URI or a framework merged headers.
- `nowSeconds` must come from a synchronized server clock, never from an unsigned request value; the ±300-second bound is an example configuration.
- The example uses a fixed 32-byte tag and exact 32-byte secret for simplicity; other systems may define different algorithm/length policies, provided **both sides match**.

### 6.1. What Should the HTTP Adapter Do?

Before calling `authenticate`, an adapter in Spring MVC, Jakarta Servlet, Micronaut, or another framework must handle these HTTP-boundary steps:

~~~text
onHttpRequest(exchange):
    enforceTrustedHTTPFraming(exchange)
    enforceBodyAndHeaderSizeLimits(exchange)
    rejectDuplicateSignedHeaders(exchange)
    rawTarget = getOriginalEncodedPathAndQueryAtVerificationPoint(exchange)
    rawBody   = captureBodyBytesOnceWithLimit(exchange)
    audience  = resolveAudienceFromTrustedRoutingConfig(exchange)

    envelope = new Envelope(
        methodFromRequest,
        rawTarget,
        singleValueOrEmpty("Content-Type"),
        singleRequiredValue("X-Client-Id"),
        singleRequiredValue("X-Key-Id"),
        singleRequiredValue("X-Timestamp"),
        singleRequiredValue("X-Nonce"),
        singleRequiredValue("X-Signature"),
        rawBody,
        audience)

    principal = receiver.authenticate(envelope, trustedClock.epochSeconds())
    securityContext.setAuthenticatedPrincipal(principal)
    forwardRequestWithSameBodyBytesToAuthorizedBusinessHandler()
~~~

**This is adapter pseudocode**, not built-in Servlet API methods. In Servlets, `getRequestURI()` and `getQueryString()` are candidates for building the target at the application boundary, yet you must test the actual servlet container and gateway to verify whether they preserve raw percent-encoding, delimiters, query ordering, and path rewrites. With HTTP/2, the path typically originates from the `:path` pseudo-header at the edge; containers may translate it to a different representation before passing it into the app.

If a filter has already read the body, use a request wrapper with a cached/re-readable body stream, or place verification at a gateway component that can verify and forward exact bytes. For large uploads, design streaming digests and body forwarding instead of unbounded caching.

## 7. Operability Behind Reverse Proxies / API Gateways

Actual traffic path:

~~~text
Sender
  -> TLS edge / WAF
  -> API Gateway (routing, rewrite, auth metadata)
  -> Request receiver
  -> Service authorization
  -> Business handler
~~~

At every hop, know precisely **which request components remain intact**:

| Gateway/Proxy Impact | Risk to Receiver | Intentional Mitigation |
|---|---|---|
| Rewrite `/public/v1/payments` to `/v1/payments` | Raw path differs from bytes signed by sender | Verify before rewrite or forward original target over trusted internal channel |
| Normalize `%2F` to `/`; sort query | Canonical request changes | Fix verification placement and representation; test encoded URIs and duplicate queries |
| Insert/modify `Content-Type` | Signed header differs from contract | Never sign headers altered by middleware, or strictly control forwarding |
| Gzip/ungzip, JSON re-serialization | Raw body digest differs | Verify before transformation or establish unified content digest rules |
| TLS termination or HTTP/2→HTTP/1.1 | `Host`, scheme, authority, framing may change | Never blindly sign hop-specific fields; resolve audience from trusted routing |
| Gateway injects `X-Client-Id` | App might trust spoofed external data | Strip client-sent headers; attach verified identity only over trusted internal channel |
| Load balancing across verifier nodes | Replayed duplicate requests hit two nodes and both pass | Shared nonce store with atomic writes |

Never allow clients to set internal headers that downstream services treat as verified identity; the gateway must strip or overwrite them. Downstream services must authenticate the gateway source, e.g., via mTLS or an internal channel with proper network policies and authentication. If the receiver verifies directly at the backend, the backend still needs raw target/body per contract.

### Scenario: “Signature Passes in Dev, Fails in Production”

The sender signs `/external/payments?x=1&y=2`. In dev, the app receives the unmodified request target; in production, the gateway strips `/external` and re-encodes the query. The backend then computes the MAC from `/payments?x=1&y=2`, causing a signature failure even though the secret is right and no attacker tampered with the request.

To fix this, **never disable signature checking**. Choose one of two options:

1. Place the receiver at the edge before the rewrite step, verifying the canonical request on the exact target the sender transmitted.
2. Define a canonical target per contract that can be **safely** recovered from metadata forwarded by an authenticated gateway, then test both sender and receiver against that exact target.

Avoid trusting `X-Original-URI` supplied by internet clients as proof of the original path; if a proxy-added header is needed, the proxy must strip inbound values and the backend must accept connections only from the trusted proxy.

## 8. Errors, Responses, and System Observability

A receiver must not return detailed errors allowing attackers to deduce valid key IDs, key status, or which byte of the HMAC failed. Separate **internal** errors from publicly exposed responses:

| Situation | Reference Response | What to Log Safely |
|---|---|---|
| Missing/multi-valued headers, malformed data, oversized request | `400 Bad Request` or `413 Content Too Large` | Classification reason, request ID, exceeded limit |
| Invalid client/key ID or MAC mismatch | `401 Unauthorized` | Auth failure category; never log secret or expected MAC |
| Timestamp too old/too new, duplicate nonce | Usually `401 Unauthorized` or uniform public error per API | Clock skew, rejection type, sanitized client ID |
| Principal authenticated but lacks permission | `403 Forbidden` | Principal, action, sanitized resource, policy ID |
| Key store / nonce store unavailable | `503 Service Unavailable` or equivalent transient error | Dependency status, error metric; never bypass verification |
| Business handler fails after auth | Appropriate business error code | Correlation ID, idempotency key, allowed metadata |

Exact HTTP codes depend on the contract and anti-enumeration model; authentication errors must stay consistent with policy without leaking client or key existence. On the sender side, `401` must not trigger “infinite retries with the same nonce.” When retrying a new request, the sender must create a fresh timestamp/nonce and signature, while the business layer uses idempotency to avoid duplicate transactions.

**Useful metrics:** signature failure rate by version, timestamp skew, replay rejections, key lookup latency, key/nonce store errors, usage of retiring key IDs, rejections for canonical/duplicate headers, error rate by gateway route. Logs **must not contain** shared secrets, expected HMAC tags, sensitive bodies, unlogged identifiers, or information sufficient to reconstruct secrets.

### A Note on Nonce Recording Order

The nonce is reserved once the tag validates and before the business handler. A request that passes auth yet is denied by authorization or fails in business logic still consumes its nonce. This is safe and easy to reason about: a single nonce must not be reused to probe different behaviors. If the client needs to retry, it must **re-sign with a fresh nonce**, while using business-layer idempotency per policy.

## 9. Testing the Receiver Across Every Boundary

| Test Case | Input or Action | Expected Outcome |
|---|---|---|
| Happy path | Valid MAC, ACTIVE key, valid timestamp, fresh nonce | Principal created; proceeds to authorization |
| Modify method | `POST` signed, `PUT` received | Signature invalid, rejected |
| Modify target | Alter path/query or query order after signing | Signature invalid per raw-target contract |
| Alter body | Change `amount` or body whitespace | Digest/MAC changes, rejected |
| Duplicate signed header | Two `X-Client-Id` or `X-Signature` headers | Rejected before verification |
| Bad signature encoding | Standard Base64, extra padding, or non-32 bytes | Format/MAC rejected |
| Client/key mismatch | Merchant A's ID, merchant B's key | No matching key found or MAC mismatch |
| Key rotation | Key `VERIFY_ONLY` then `REVOKED` | Verifies during overlap window, rejects after revoke |
| Skewed timestamp | Outside ±300-second window | Rejected even if MAC is valid |
| Replay | Resend identical signed request | Second attempt rejected |
| Replay race | Two requests with same nonce hit two nodes concurrently | At most one `reserve` succeeds |
| Nonce store outage | Connection lost during reserve | Fail closed; business handler never invoked |
| Gateway rewrite | Proxy alters path/percent-encoding/body | Tests catch mismatch; fix contract/receiver placement |
| Request body read twice | Filter verifies and controller parses | Controller receives the exact same body bytes |
| Authentication vs. authorization | Valid principal calls another tenant's resource | Receiver authenticates; policy returns `403` |
| Signed idempotency | Client retries with fresh nonce, same idempotency key | Transaction not executed twice per policy |

### Test Example Distinguishing Two Easily Confused Failures

**Authentication failure:**

~~~text
clientId = merchant-17
method = POST
body = {"amount":150000}
signature = HMAC(secretOfMerchant17, canonicalBodyAmount150000)

Attacker modifies body to {"amount":900000}
=> receiver builds new canonical bytes; MAC mismatches; rejected.
~~~

**Authorization failure:**

~~~text
clientId = merchant-17
body = {"orderId":"order-owned-by-merchant-42"}
signature = HMAC(secretOfMerchant17, canonicalRequest)

=> MAC valid, principal = merchant-17
=> authorization checks order ownership
=> denied because order does not belong to merchant-17.
~~~

The difference lies in the **security question**: “Which key holder sent the request and was it tampered with?” belongs to receiver authentication; “Is that holder allowed to perform this action?” belongs to authorization.

### 9.1. Why Does Cross-Gateway Testing Matter?

HMAC unit tests can pass while production fails if proxies transform requests. Integration tests must therefore traverse the **same gateway, WAF, protocol conversion, and backend configuration** as production, verifying consistency of raw target, signed headers, and body digest across sender/receiver using non-sensitive test data.

At minimum, test `/a%2Fb`, `/a/b`, reordered queries, duplicate query keys, whitespace and charsets in `Content-Type`, JSON bodies with different spacing, empty-body requests, HTTP/2 requests, oversized bodies, duplicate headers, and multiple receiver nodes.

## 10. Design Exercises

**Exercise 1 — Sketch the receiver pipeline:** Redraw the flow from incoming request to authorization. Explain why `X-Client-Id` must not be placed directly into the security context before HMAC verification, and why nonces must not be reserved when the MAC is invalid.

**Exercise 2 — Gateway discrepancy:** The sender signs `POST /api/payments?a=1&b=2`, while the backend sees `POST /payments?b=2&a=1`. Identify the differing bytes, propose verifier placement or a trusted way to forward the original target, and write three integration tests confirming the fix.

**Exercise 3 — Rotation and replay:** Two key IDs for a client are both valid for verification for 15 minutes. A request using the old key and nonce `N` was accepted; the sender re-signs using the new key with nonce `N`. Analyze how nonce-key scoping affects acceptance behavior and which policy decision must be explicitly documented in the contract.

**Exercise 4 — Multi-node backend:** An instance in AZ1 cannot reach the nonce store yet still returns “authenticated” because the MAC matched. Identify the security flaw and propose tests for fail-closed behavior, alerts, and retry responses.

**Exercise 5 — HMAC and permissions:** A partner validly signs a request changing the payout account for a resource owned by another tenant. Describe the principal state right after verification and the policy checks required before updating data.

## 11. Key Takeaways

The **request receiver** is the component that turns an untrusted HTTP request into a request with an authenticated identity. It must capture the exact bytes per the signing contract, validate format and limits, look up the secret for the right principal/audience, reconstruct the canonical request, verify the HMAC, check distributed timestamp/nonce freshness, and enforce key state. Only then does the receiver pass the principal to **authorization and business execution**. With proxies/gateways present, raw target, header, and body rules must be locked down and tested at the exact verification point.

**References:** [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104), [RFC 4231 — HMAC test vectors](https://www.rfc-editor.org/rfc/rfc4231), [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986), [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421). The `hmac-v1` contract above is an educational example; if a system uses RFC 9421 or a vendor-specific standard, the receiver must implement that exact standard/contract.

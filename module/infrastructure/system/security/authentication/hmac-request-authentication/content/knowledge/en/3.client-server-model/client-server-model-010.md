# End-to-End Processing Flow in the Client–Server HMAC Request Authentication Model

## Learning Objectives

After this lesson, you will be able to:

- Describe the complete lifecycle of **an HMAC-signed HTTP request**, from the moment the client prepares the request until the backend returns a response.
- Separate responsibilities among client, HTTPS ingress/API gateway, HMAC verifier, key store, nonce store, and business layer.
- Explain why client and verifier must adhere to **the exact same canonical request contract** for method, URI, headers, and body.
- Pinpoint where timestamps, nonces, key versions, signatures, and access permissions are verified, and handle success/failure branches.
- Design retries, key rotation, proxy/gateway testing, and system observability without confusing **authentication** with **authorization**.

**Context:** This lesson belongs to the **Client–Server Model** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The system uses HMAC with a shared secret key between the HTTP request sender and the verifier. Most examples use HMAC-SHA256; the illustrative canonical contract below is an **example-specific convention**, not inherently compatible with other APIs.

## 1. The Big Picture: Who Does What?

Suppose partner `partner-17` calls the `POST /v1/orders` API of a commerce platform. The partner is provisioned with `clientId=partner-17` and a secret corresponding to `keyId=k2`. The client builds the request, signs the agreed fields, and sends it over HTTPS. The verifier looks up the right key version, validates the signature, and prevents replay. The backend processes the order only when **the principal is authenticated** and **authorized** for order creation.

```mermaid
flowchart LR
    C["Client / partner<br/>Build request, compute HMAC"]
    G["HTTPS ingress / API gateway<br/>Receive, limit, and forward"]
    V["HMAC verifier<br/>Key lookup, signature, timestamp, nonce"]
    K[("Secret store<br/>clientId + keyId → key")]
    N[("Shared nonce store<br/>Atomic insert-if-absent")]
    A["Backend<br/>Authorization, business logic, idempotency"]
    C -->|"HTTP request + metadata + signature"| G
    G -->|"Request per canonical contract"| V
    V <-->|"Lookup key and status"| K
    V <-->|"Record nonce if unused"| N
    V -->|"Authenticated principal<br/>+ request"| A
    A -->|"Response via gateway"| G
    G -->|"HTTP response"| C
```

| Component | Primary Responsibilities | What Not to Do |
|---|---|---|
| **Client** | Hold provisioned secret, generate timestamp/nonce, sign exact outbound request | Send secret in headers, pick unapproved algorithms |
| **Ingress / gateway** | Enforce TLS, size/rate limits, preserve signed info, route | Rewrite URI/headers/body without mutual agreement; trust client-injected identity headers |
| **Verifier** | Reconstruct canonical request, lookup key, check HMAC and replay, create principal | Treat self-claimed `clientId` as verified identity; grant business permissions itself |
| **Secret store** | Store or provide key-usage capability per client, key ID, and environment; support revocation | Use one global secret for all tenants; log secrets |
| **Nonce store** | Detect reused nonces within validity window; share state across replicas | Use node-local memory across multiple verifiers; check-then-write non-atomically |
| **Backend** | Enforce permissions by principal, tenant, resource; execute and ensure idempotency | Accept requests solely for valid signatures, or trust external identity headers |

**Key point:** the verifier can run directly inside the API gateway or in a separate service. The diagram separates **logical responsibilities**; physical deployment must also protect the path **after** verification.

## 2. Prerequisites Before the Client Sends a Request

The HMAC flow does not begin at `Mac.doFinal`; it begins with both sides sharing aligned configuration:

1. **Key provisioning:** the system generates secrets via a cryptographically secure random number generator (CSPRNG), e.g., 32 random bytes for HMAC-SHA256, delivered over a protected channel. The client stores secrets only in approved secret management systems.
2. **Identity registration:** the verifier maps `(clientId, keyId, environment)` to the secret, key status, and principal. `keyId` selects the **key version**, not a password.
3. **Lock down versioned signing contract:** algorithm, signature encoding, mandatory signed fields, ordering, line delimiters, header/URI rules, empty-body handling, and proxy traversal must all be defined.
4. **Clock sync and replay policy:** the server sets a timestamp window, e.g., ±300 seconds, and deploys a concurrency-safe nonce store.
5. **TLS and authorization setup:** the client trusts the right HTTPS endpoint; the backend defines who may call which endpoints on which resources.

If any prerequisite is unclear, both parties may use HMAC-SHA256 yet **produce different signatures** or inadvertently accept unsafe requests.

## 3. Illustrative Canonical Request Contract Version 1

To trace a concrete request, suppose an API publishes the contract below. This convention is intentionally concise so learners can follow the entire pipeline.

| Signed Item | Value Included in Canonical Request | Notes |
|---|---|---|
| Method | Uppercase, e.g., `POST` | Disallow method override via out-of-contract headers |
| URI | Exact path and query representation `/v1/orders?currency=VND` | Do not unilaterally sort/normalize queries on one side; specify duplicate/percent-encoding handling |
| `host` | Trusted public host, lowercase | Watch HTTP/1.1 `Host` vs. HTTP/2 `:authority`; proxies must not blindly trust client-spoofed values |
| `content-type` | Trimmed and lowercased value | Accept only a single valid value per specification |
| `x-client-id` | Client-sent ID, included in signature | Claimed header is untrusted prior to verification |
| `x-key-id` | Key version, included in signature | Looks up the right key belonging to that client |
| `x-timestamp` | Unix time in seconds as decimal digits | Mandatory to sign so time window cannot be altered |
| `x-nonce` | Unique random string per signing attempt | Mandatory to sign for replay prevention |
| `body-sha256` | Unpadded Base64URL of SHA-256 over **raw body bytes** | Never parse and re-serialize JSON |

**Joining rules:** one item per line in the exact table order; each header line formatted as `lowercase-name:value`. Use LF (`\n`) as line separator, **no trailing LF after the last line**, UTF-8 encoding, `HMAC-SHA256`, and unpadded `Base64URL` output. `X-Signature` carries the signature and **never signs itself**. Required headers must appear exactly once; reject if missing, duplicated, or containing unexpected newline characters.

In production, also specify path normalization, encoded slashes, duplicate query parameters, charsets, multi-valued headers, and application fields. Any field affecting routing, tenant, or access permissions must be bound by signature or derived from an equivalent verified/controlled context.

### Client's Outbound Request

```http
POST /v1/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: <current-unix-time>
X-Nonce: <128-bit-random-nonce>
X-Signature: <base64url-hmac-sha256>

{"orderId":"O-42","tenantId":"partner-17","amount":120000}
```

Values inside `<...>` are **explanatory placeholders**; real HTTP requests must contain properly formatted Unix timestamps, nonces, and signatures. The outbound body consists of the UTF-8 bytes of the illustrative JSON, **with no trailing newline**.

For this example, the canonical request looks like:

```text
POST
/v1/orders?currency=VND
host:api.example.test
content-type:application/json
x-client-id:partner-17
x-key-id:k2
x-timestamp:<current-unix-time>
x-nonce:<128-bit-random-nonce>
body-sha256:<base64url-sha256-of-exact-body-bytes>
```

Both client and verifier must feed in the exact same byte sequence after substituting real values for placeholders. Then:

```text
bodyDigest = Base64URL_NoPadding(SHA256(rawBodyBytes))
signature  = Base64URL_NoPadding(HMAC_SHA256(secretK, UTF8(canonicalRequest)))
```

`signature` is an authentication code, **not body encryption**. Use HTTPS/TLS to keep payloads confidential in transit.

## 4. Client-Side Flow: From Business Request to Signed Request

The client-side sequence should be deterministic and testable:

1. **Prepare business data:** determine method, URL, query, meaningful headers, and serialize the body once into `rawBodyBytes`. Never sign one JSON representation and let the HTTP client serialize another.
2. **Retrieve key identifiers:** select active `clientId=partner-17` and `keyId=k2`; load or invoke the matching secret from an approved key store.
3. **Create anti-replay inputs:** capture current Unix seconds timestamp and generate an unpredictable unique nonce (e.g., 128-bit CSPRNG). Every **new signing attempt** uses fresh metadata.
4. **Construct canonical request:** apply the signing contract strictly, hash `rawBodyBytes`, and include timestamp/nonce and required fields.
5. **Compute signature:** generate HMAC-SHA256 from the secret and UTF-8 canonical request; encode as unpadded Base64URL.
6. **Attach headers and send via HTTPS:** transmit the exact method, target, headers, and body used for signing. Prevent middleware from altering signed data after this step.
7. **Handle response:** distinguish authentication errors, permission errors, expired timestamps, replays, rate limiting, and business errors to decide whether to retry or refresh keys/config.

Sending `X-Client-Id` does not turn the client into a principal. A client can even claim `partner-99` in the header; only the verifier checks the **ID ↔ key version ↔ signature** binding.

## 5. Server-Side Flow: Ordered Verification Gates

A typical ingress and verifier pipeline can be split into ordered gates:

| Order | Gate | Action | On Failure |
|---|---|---|---|
| 1 | Receive request | TLS, size limits, header/body limits, overload protection, capture raw target/body | Reject early; do not run business logic |
| 2 | Syntax validation | Valid method/URI; required HMAC headers appear once; valid signature encoding and timestamp format | Reject invalid request |
| 3 | Time bounds | Check timestamp within acceptance window, e.g., `abs(serverNow − timestamp) ≤ 300s` | Reject if too old or too far in future |
| 4 | Key version lookup | Lookup `(clientId, keyId, env)`; verify key is permitted to verify and matches owner | Reject if nonexistent/revoked |
| 5 | HMAC verification | Rebuild canonical request from **actually received** request, compute HMAC, compare in constant time | Reject bad signature |
| 6 | Replay protection | For valid signatures, record `(clientId, nonce)` in shared store via atomic *insert-if-absent* with sufficient TTL | Reject reused nonce or fail closed on store error |
| 7 | Principal creation | Map verified key lookup result to a trusted internal identity | Never take principal directly from client header |
| 8 | Authorization | Check principal, scope, tenant, endpoint, and resource | Deny access if unauthorized |
| 9 | Business processing | Check idempotency, validation, transactions, create order or update state | Return business result/error per contract |

**Order matters:** never route requests into the backend before verification; never record nonces for invalid signatures (preventing attackers from reserving nonces to block legitimate requests); never check authorization using an unauthenticated principal.

Early timestamp checks discard many useless requests cheaply, yet only a valid HMAC proves the timestamp truly came from the key holder. For nonce checks, writes must be atomic across all replicas. Use insert-if-absent in Redis or a database with a unique constraint; separate `GET` then `SET` fails under races.

### Complete Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / Ingress
    participant V as HMAC verifier
    participant K as Secret store
    participant N as Shared nonce store
    participant A as Backend API
    C->>C: Freeze raw body, URI, headers, timestamp, nonce
    C->>C: Canonicalize and compute HMAC(secretK)
    C->>G: HTTPS request + clientId/keyId + signature
    G->>G: TLS, limits, preserve exact signed fields
    G->>V: Forward request per contract
    V->>V: Validate format + timestamp window
    V->>K: Lookup (clientId, keyId, env)
    K-->>V: Secret + status for the right client
    V->>V: Compute HMAC and match signature
    alt Bad signature or invalid key
        V-->>G: Authentication failure
        G-->>C: Authentication error
    else Valid HMAC
        V->>N: Atomic insert-if-absent(clientId, nonce)
        N-->>V: Inserted / already exists
        alt Duplicate nonce or store failure
            V-->>G: Replay / verification unavailable
            G-->>C: Reject per policy
        else Fresh nonce
            V->>A: Request + authenticated principal
            A->>A: Authorization and idempotency
            A-->>G: Business response or forbidden
            G-->>C: HTTPS response
        end
    end
```

Succeeding at the HMAC step proves the client used the right secret accepted by the verifier, and **only fields covered by the signing contract** are protected. It does not by itself prove the sender is allowed to create orders for another tenant.

## 6. Two-Sided Java Illustration

The snippet below shows the shared core both client and verifier must agree upon: **constructing the canonical request over validated inputs**, computing HMAC, and comparing signatures. This is a cryptographic core example for learning, not a complete HTTP filter.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestV1 {
    private HmacRequestV1() {}

    public record Input(
            String method, String rawTarget, String publicHost,
            String contentType, String clientId, String keyId,
            String timestamp, String nonce, byte[] rawBody) {}

    // Call only after validating format, single-valued headers, and raw target.
    public static String canonical(Input p) throws GeneralSecurityException {
        String digest = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(MessageDigest.getInstance("SHA-256")
                .digest(p.rawBody()));

        return String.join("\n",
            p.method().toUpperCase(Locale.ROOT),
            p.rawTarget(),
            "host:" + p.publicHost().trim().toLowerCase(Locale.ROOT),
            "content-type:" + p.contentType().trim().toLowerCase(Locale.ROOT),
            "x-client-id:" + p.clientId().trim(),
            "x-key-id:" + p.keyId().trim(),
            "x-timestamp:" + p.timestamp().trim(),
            "x-nonce:" + p.nonce().trim(),
            "body-sha256:" + digest);
    }

    private static byte[] mac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return hmac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    // Client signs using the exact rawBody and rawTarget to be sent.
    public static String sign(byte[] secret, Input input)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(mac(secret, canonical(input)));
    }

    // Verifier looks up secret by (clientId, keyId, environment) beforehand.
    public static boolean verify(byte[] secret, Input received,
                                 String signature)
            throws GeneralSecurityException {
        if (signature == null || !signature.matches("[A-Za-z0-9_-]{43}")) {
            return false; // HMAC-SHA256: 32 bytes -> 43 Base64URL chars.
        }
        byte[] actual;
        try {
            actual = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException invalidEncoding) {
            return false;
        }
        if (actual.length != 32) {
            return false;
        }
        byte[] expected = mac(secret, canonical(received));
        return MessageDigest.isEqual(expected, actual);
    }
}
```

Client and server can use the exact same `canonical` computation yet draw **inputs from different sources**: the client reads from the frozen outbound request, while the verifier reads from the request received at the verification boundary. If both compute `rawTarget` or `rawBody` differently, signatures will diverge even though cryptography is completely sound.

The snippet intentionally omits key management, format/timestamp/nonce validation, replay state storage, API gateway handling, authorization, and DoS protection. In production, the verifier must enforce these checks and bound inputs **before** calling `canonical`. Never log secrets or full bodies for debugging.

### Server Flow Control Pseudocode

```text
verifyAndDispatch(request):
    enforceTlsIngressAndSizeLimits(request)
    metadata = parseAndValidateRequiredFields(request)
    checkTimestampWindow(metadata.timestamp)

    keyRecord = secretStore.find(
        metadata.clientId, metadata.keyId, environment)
    require keyRecord exists and keyRecord.canVerify

    canonical = canonicalizeExactlyAsContract(request)
    require constantTimeCompare(
        HMAC_SHA256(keyRecord.secret, canonical),
        decode(metadata.signature))

    require nonceStore.atomicInsertIfAbsent(
        metadata.clientId, metadata.nonce, expiryCoveringTimestampWindow)

    principal = keyRecord.ownerPrincipal
    require authorization.canPerform(
        principal, request.operation, request.tenant, request.resource)

    return businessHandler.executeWithIdempotency(request, principal)
```

This is sequencing pseudocode, not a runnable library. The verifier must handle key/nonce lookup exceptions under a **fail-safe security policy**; the API backend must receive the principal over a protected internal context, never accepting caller-supplied principals.

## 7. What Can Gateways and Proxies Alter?

A request may traverse CDNs, reverse proxies, load balancers, service meshes, or API gateways. At each hop, risks arise:

- **Path/query rewritten:** gateway strips `/api` prefix, decodes `%2F`, reorders queries, or turns `+` into spaces; verifier and client end up signing different strings.
- **Host/scheme changed:** public `Host` differs from internal `Host`; HTTP/2 uses `:authority`; client-supplied `X-Forwarded-Host` is not inherently trustworthy.
- **Headers normalized:** header-name casing, whitespace, repeated headers, list merging; two frameworks may pick different values.
- **Body bytes altered:** gzip decompression, charset conversion, JSON parsed and re-serialized, newlines or transfer encoding changed.
- **Identity injected:** client attaches `X-Authenticated-Principal` and the backend mistakes it for a gateway-verified header.

A valid signing contract must specify **which representation the verifier sees**. Two fundamental choices: verify at ingress **before rewrites**, or verify behind the gateway using original/normalized data provided by a trusted proxy. In the second option, transport and original headers must be protected against spoofing. Once verified, the backend must also block direct calls bypassing the verifier and trust principals only from a controlled internal channel.

**Tests must run through the real gateway/proxy chain**, not merely invoke sign and verify functions directly. HMAC unit tests can pass 100% while production continuously fails signatures due to path rewrites.

## 8. Timestamp and Nonce: Stopping a Valid Signature from Multiple Uses

Consider two requests with identical method, URI, body, headers, timestamp, nonce, and signature. Without replay protection, **both have valid HMACs**. The system must also check:

- Timestamp must fall within the server-allowed window (e.g., ±300 seconds) and be a **signed** field.
- Each time the client creates a new signature, it needs a sufficiently random nonce unique within the client domain and acceptance window.
- The verifier records the nonce **only after the signature passes**, via an atomic insert-if-absent operation in a store shared by all replicas.
- The replay key should include at least principal/client ID and nonce; never keep it local to a single pod. Add environment scoping as designed.
- Nonce TTL must cover until the corresponding timestamp **can no longer be accepted**. With a ±Δ window, a request arriving earliest at `timestamp − Δ` requires retention approaching `2Δ` plus clock-skew margin.
- When the nonce store fails, sensitive APIs should **fail closed**: never forward requests without replay protection.

**The separate problem of retries:** an initial request may have already processed the order while the client timed out before receiving the response. Resending the exact same nonce causes the verifier to reject a replay. Re-signing with a fresh nonce may cause the backend to execute the business logic again. Therefore, order/payment creation endpoints need an **Idempotency-Key** and idempotent handling. If the application uses this header for business decisions, include it in the signing contract or bind it through an equivalent mechanism.

## 9. Key Rotation in the Client–Server Flow

Key rotation alters **key selection**, without changing verification principles.

```text
Time T1: client signs with k1; verifier accepts k1
Time T2: k2 provisioned; verifier accepts k1 and k2 during transition
Time T3: client switches to signing with k2
Time T4: verifier disables k1; only k2 remains
```

At every stage, requests carry the corresponding `clientId` and `keyId`; the server uses the **exact key set for that client and environment**. Never try every partner's keys or automatically substitute key IDs when a signature fails.

Distinguish two states:

- **Active signing key:** the client uses this version for new outbound requests.
- **Accepted verification key:** the server may temporarily accept both old and new keys during transition, or reject revoked keys immediately.

If a secret leaks, attackers can create new requests with fresh timestamps/nonces; timestamps/nonces do not save you here. You must **revoke the secret**, ensure verifier key caches pick up the change, provision a new key, and audit anomalous activity.

## 10. Handling Responses and Error Branches

APIs may choose HTTP status codes matching their service contract; do not assume every system uses the exact same code for replays or clock skew.

| Scenario | Detection Step | Expected Behavior |
|---|---|---|
| Malformed header/URI/signature | Parse/validate | Reject before business logic; return error without leaking secrets |
| Timestamp too old or too far in future | Time check | Reject; client checks clock and signs a fresh request when appropriate |
| Missing `clientId`/`keyId` or disabled key | Secret lookup | Reject authentication; never fall back to another key |
| Canonical request drift or wrong HMAC | Signature verification | Reject authentication; inspect contract and proxy when debugging |
| Duplicate nonce | Replay store | Reject replay; do not execute business logic again |
| Nonce store unavailable | Replay store | Fail closed for operations requiring replay defense; return infrastructure error per policy |
| Valid signature, missing tenant/resource rights | Authorization | Deny permission; do not treat this as an HMAC error |
| Valid signature/replay/authz, invalid business data | Handler | Return validation/transaction error per contract |
| Valid request executed, response lost | Client/network | Retry using idempotency and create a new signature if sending a new request |

For example, a design may return `400` for structurally invalid requests, `401` for authentication failures, and `403` for authorization failures. Duplicate nonces or dependency outages may use other codes per API policy. Limiting response detail prevents attackers from distinguishing “whether a key exists”; internal audit logs should still retain root-cause codes.

### Two Memorable Failure Flows

**Failure A — Request body modified:** The client signs a body with `amount=120000`, and an intermediary modifies it to `amount=900000`. Because the body digest is in the canonical request, the server's recomputed HMAC differs and the **handler must never run**.

**Failure B — Valid HMAC but overstepping permissions:** `partner-17` signs an order creation request for `tenantId=partner-99` using its own valid key. The verifier authenticates `partner-17`; the backend must **deny authorization** because that principal lacks rights for `partner-99`. A valid signature does not make cross-tenant access valid.

## 11. Observability: Monitoring the Flow Without Leaking Keys

For operations and debugging, collect selective logs and metrics:

- Request/trace ID, receive timestamp, route, environment, verified or policy-redacted `clientId`/`keyId`.
- Status at each gate: malformed, clock skew, key unavailable, bad signature, replay, authorization denied, business failure.
- Traffic share using old keys during rotation; secret store/nonce store latency; nonce conflicts; canonicalization failures by proxy route.
- Retry counts and idempotency hits, alongside latency/timeout metrics.

**Never log secrets or raw sensitive headers/bodies** while investigating signature mismatches. In multi-tenant systems, logs must also be access-controlled so business data is not inadvertently exposed.

## 12. Integration Test Suite for the End-to-End Flow

| Test Case | Execution | Expected Result |
|---|---|---|
| Happy path | Client signs properly with key `k2`, fresh timestamp, fresh nonce | Authn pass → authz pass → handler runs once |
| Modify one body byte after signing | Alter payload at test point | HMAC fails, handler does not run |
| Wrong method or URI | Sign `POST` but send `PUT` or different query | HMAC fails if fields are in contract |
| Missing/duplicate HMAC header | Send two `X-Client-Id` headers or omit required header | Rejected before selecting principal |
| Cross-tenant key | `clientId=B` but signed with A's key | Rejected; never try another owner's key |
| Bad timestamp | Send expired, far-future, or non-numeric timestamp | Rejected before business logic |
| Sequential replay | Resend exact succeeded request | Subsequent attempt never reaches handler |
| Concurrent replay across replicas | Two requests with same nonce hit two instances | At most one request accepted |
| Nonce store outage | Disable nonce store in test environment | Fail closed per policy |
| Rotation | Switch client from `k1` to `k2`, then disable `k1` | `k2` requests pass, `k1` rejected |
| Gateway rewrite | Test path prefix, Host, query, and body through real ingress | Contract handles consistently or request is rejected |
| Spoofed identity header | Send `X-Authenticated-Principal: admin` from internet | Header never causes backend to accept admin principal |
| Valid signature, wrong permissions | A's key signs request targeting tenant B | Authentication passes, authorization denies |
| Client timeout/retry | Resend same business op with fresh signature and same idempotency key | No duplicate order/payment created |

Run these tests through **real HTTP client → ingress/proxy → verifier → backend**, combining canonicalization unit tests with integration tests for replay state and authorization.

## 13. Common Pitfalls

1. **“Client ID is authentication proof.”** Client ID is self-declared lookup data. Only a valid signature with the client's key lets the verifier establish a principal.
2. **“Signing only the body is enough.”** If method, URI, tenant, or key headers are left outside the contract, they can be altered while the signature stays valid.
3. **“Both using HMAC-SHA256 guarantees compatibility.”** Even a single difference in bytes, newlines, host, query, or body digest produces a different signature.
4. **“Once the verifier finishes, the backend can trust all headers.”** The backend must trust only an authentication context propagated across a trusted boundary and must still authorize.
5. **“Timestamps solve replay.”** Timestamps only bound the replay window; nonces with shared/atomic state stop replays within that window.
6. **“Nonces solve duplicate business requests.”** Retries with fresh nonces can still repeat business actions; idempotency is required.
7. **“Rotation is just replacing the secret.”** It requires key IDs, transition windows, version states, revocation, cache invalidation, and auditing.

## 14. Hands-on Exercise

Describe and implement a simulated flow where `invoice-client` calls `POST /v1/invoices?tenant=acme` through a reverse proxy to a verifier with two replicas and a backend.

Design requirements:

1. Define `clientId`, `keyId`, shared secret storage location, and the exact method/URI/header/body components to sign.
2. Write a consistent canonical request builder for the Java client and verifier; compute HMAC-SHA256 using the published encoding.
3. Describe how the verifier obtains raw request bytes through the gateway, looks up keys, compares HMAC safely, and rejects expired requests.
4. Choose a shared nonce store and specify its key format, TTL, and atomic insert-if-absent operation.
5. Attach the principal upon successful authentication; verify permission to create invoices for tenant `acme`.
6. Simulate client timeout retries and implement idempotency so two invoices are never created.
7. Perform key rotation `k1 → k2` and prove `k1` is rejected after revocation.
8. Include at least five negative test cases: body tamper, path tamper, duplicate header, replay, and missing tenant permission.

**Completion criteria:** Clearly demonstrate **untrusted request → authenticated principal → authorized**, prove signed fields enforced by the backend match between client and verifier, and show replay test results across **multiple replicas**.

---

**Key Takeaway:** The client–server flow of `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` divides into three responsibility layers: **the client builds and signs the canonical request properly**, **the verifier checks key/signature/timestamp/nonce across trust boundaries**, and **the backend authorizes and executes idempotent business logic**. Signing contract consistency, proxy/gateway control, and key lifecycle management matter just as much as the HMAC computation itself.

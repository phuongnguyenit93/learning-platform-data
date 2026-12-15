# Request-Tampering Attacker

> **Chapter:** Threat Model  
> **Scope:** HTTP request authentication using HMAC with a shared secret and a §canonical request§ contract. This lesson focuses on scenarios where an attacker modifies the method, URI, headers, or body before the request is processed.

## 1. Scenario and Protection Goal

Suppose the §billing-worker§ service sends a money transfer request to §payments-api§:

```http
POST /v1/transfers?dryRun=false HTTP/1.1
Host: payments.example.vn
Content-Type: application/json
X-Client-Id: billing-worker
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: cNzDdJbKj6IVxaQKnwOcmg
X-Signature: <chu-ky-base64url>

{"toAccount":"A-200","amount":100000,"currency":"VND"}
```

In this example, the timestamp and signature values illustrate structure only; a real signature must be computed from the shared secret and the exact request bytes. If an attacker changes §"amount":100000§ to §"amount":900000§, or alters §dryRun=false§, the system's goal is to **detect that the request was tampered with before executing business logic**.

HMAC (Hash-based Message Authentication Code) allows the receiver to verify that the data included in the signing contract remains intact and that the MAC creator knows the corresponding shared secret. A successful authentication result **does not automatically authorize a money transfer**: after authentication, the system must still verify client identity, account permissions, limits, and business rules.

To determine whether an HMAC design resists request tampering, four questions must be answered:

1. Which parts of the HTTP request can an attacker touch?
2. Which parts actually enter the §canonical request§ used to generate the HMAC?
3. Do the signer and verifier observe the same representation of the request across a proxy/gateway?
4. Can an old request be replayed with a valid signature within the acceptance window?

## 2. Assets, Trust Boundaries, and Attacker Capabilities

| Component to Protect | Consequence if Tampered Undetected |
| --- | --- |
| HTTP method and path | Change the operation or target resource, e.g., from validation to execution |
| Query string | Alter the §dryRun§ flag, pagination parameters, filters, or processing parameters |
| Business-significant HTTP headers | Alter tenant, content format, client identifier, or routing context |
| Body | Alter recipient, amount, quantity, account, or state |
| Timestamp, nonce, key ID, and identity fields | Attempt to extend request lifetime, reuse a request, or swap authentication context |
| Shared secret and client–key mapping | Client spoofing if secret is exposed or a key is misassigned to a client |

```mermaid
flowchart LR
    A["Client holding shared secret"] -->|"Request + HMAC"| B["Network / TLS"]
    B --> C["Gateway / reverse proxy"]
    C --> D["HMAC verifier"]
    D --> E["Authorization check"]
    E --> F["Business processing"]
    X["Attacker"] -. "Inject, modify, replay request at controllable hops" .-> B
    X -. "Exploit inconsistent config/transformations" .-> C
```

**Core assumption of the request-tampering scenario:** the attacker controls part of the network path or an intermediate hop, or can resend captured requests; **they do not know the legitimate client's shared secret**. With properly verified TLS, an external network attacker typically cannot alter HTTPS contents in transit. However, at TLS termination points, gateways, internal networks, or misconfigured integrations, boundaries still exist that must be evaluated.

An attacker can:

- Alter bytes in the body, modify the query, change the method, add/remove headers, or replay the entire signed request.
- Send multiple variants that appear semantically equivalent yet have different encodings, e.g., §%2F§ vs. §/§, whitespace in JSON, query ordering, or header name casing.
- Exploit differences in how the gateway, framework, and service parse requests, such as duplicate header names or duplicate query parameter keys.
- Send arbitrary requests using their own key if they are a registered client; therefore, authentication must bind the right key to the right client and permission scope.

An attacker **cannot** produce a valid HMAC for new content without the matching secret when HMAC-SHA256 is used properly. If the shared secret is compromised, that security assumption breaks: key revocation/rotation and impact investigation are required. HMAC also does not guarantee confidentiality of request contents; HTTPS/TLS is still required.

## 3. Request-Tampering Vectors to Include in the Threat Model

| Attack Vector | Example | Condition for Proper Detection |
| --- | --- | --- |
| **Body tampering** | Change §amount§ or §toAccount§ | HMAC covers the hash of the **actual received body bytes** |
| **Method/path tampering** | Change §POST§ or switch from §/quote§ to §/transfer§ | Both method and path are signed |
| **Query tampering** | Change §dryRun=false§ to §true§; append §admin=true§ | Sign all meaningful query data, including repeated parameters under an explicit contract |
| **Header tampering** | Change §X-Tenant-Id§, §Content-Type§, or business-impacting metadata | Sign every header the server trusts for routing, decoding, identification, or decision-making |
| **Identity/key confusion** | Change §X-Client-Id§ or §X-Key-Id§ | Bind identity and key ID in the canonical request; resolver returns only keys permitted for that client |
| **Canonicalization mismatch** | Gateway decodes §%2F§, sorts query, normalizes path; service signs a different version | Consistent specification of the signed representation, verification point, and permitted transformations |
| **Replay** | Resend an old request without modifying the signature | Signed timestamp, single-use nonce with atomic storage, and bounded window |
| **Cross-service replay** | Take a request signed in environment A to environment B using the same key | Sign fixed §audience§/service/environment; isolate keys across environments |
| **Parser differential** | Send two §X-Client-Id§ headers or two §amount§ query params | Reject ambiguous structures and enforce uniform handling across gateway and application |

A fundamental flaw is **signing fewer fields than can alter the processing outcome**. For example, signing only the body without the query allows an attacker to change §?dryRun=true§ to §?dryRun=false§ while the body signature stays valid. Likewise, signing the body while reading §X-Tenant-Id§ outside signature coverage creates a bypass for tenant switching.

## 4. Illustrative Canonical Request Contract

To provide a verifiable example, assume the transfer API enforces the following **HMAC v1** contract:

- Accept only §POST§, §Content-Type: application/json§, and a UTF-8 JSON body; enforce a body size limit.
- §RAW_TARGET§ is the path plus query in the **exact request-target representation received by the verifier at the designated trust boundary**, starting with §/§; it contains no fragment (§#...§). Do not automatically decode, collapse slashes, sort query parameters, or parse and reconstruct the string for signing.
- §BODY_SHA256_HEX§ is the lowercase hex SHA-256 of the **actual payload bytes received after HTTP transfer framing is handled**; do not parse and re-serialize JSON before hashing. If §Content-Encoding§ or proxy decompression is used, include encoding in the contract and control transformations, or reject unsupported encodings.
- §CLIENT_ID§, §KEY_ID§, §TIMESTAMP§, and §NONCE§ come from exactly one corresponding header value each, matching fixed formats. Any duplicate or malformed authentication header is rejected.
- §AUDIENCE§ is the constant §payments-api-prod§ configured on both sides; it prevents carrying signatures across services or environments. When Host, tenant, or routing headers affect the processing destination, bind that context in the contract or ensure the gateway fixes it.

The canonical string is concatenated in **exact order**, separated by a single LF (§\n§), with no trailing LF:

```text
hmac-v1
payments-api-prod
METHOD
RAW_TARGET
CONTENT_TYPE
CLIENT_ID
KEY_ID
TIMESTAMP
NONCE
BODY_SHA256_HEX
```

For the request at the start of this lesson, the illustrative string is:

```text
hmac-v1
payments-api-prod
POST
/v1/transfers?dryRun=false
application/json
billing-worker
key-2026-11
1795800000
cNzDdJbKj6IVxaQKnwOcmg
<sha256-hex-of-body-bytes>
```

Both client and server compute:

```text
signature = BASE64URL_NO_PADDING(
    HMAC_SHA256(shared_secret, UTF8(canonical_request))
)
```

Newline characters inside a field would make the delimiter structure ambiguous; therefore, header/target fields must be restricted to valid characters and reject CR/LF. Even a single-byte change in any signed field alters the HMAC input. As long as the secret remains safe, an attacker cannot recompute a matching signature.

**Gateway note:** §RAW_TARGET§ here is what the **verification point** observes, not necessarily the initial value at the client. If a proxy rewrites §/api/v1/transfers§ to §/v1/transfers§, both sides must agree precisely whether signing occurs before or after rewriting, or place the verifier prior to the rewrite step. Do not trust client-supplied §X-Original-URI§/§X-Forwarded-*§ headers unless the gateway strips and regenerates them reliably.

### Comparing Three Requests

| Request Reaching the Server | Initial Signature | Expected Result |
| --- | --- | --- |
| Body and signed fields intact; unused nonce | Valid | Passes HMAC/anti-replay checks, proceeds to **authorization** |
| Body changes §amount§ from §100000§ to §900000§ | Unchanged | **Rejected:** body hash differs, MAC differs |
| Query changes §dryRun=false§ to §dryRun=true§ | Unchanged | **Rejected:** §RAW_TARGET§ differs, MAC differs |

Even when the request is unmodified, an attacker can still resend the entire body, headers, and signature. That is the **replay** problem, which HMAC alone does not solve.

## 5. Verification Flow and Java 17 Example

The receiver must verify before invoking business logic: validate structure, enforce data limits, check timestamp, select key by client and key ID, compute canonical bytes, compare the MAC in near-constant time, and then **claim the nonce atomically**. Across multiple instances, the nonce store must be shared among all instances.

The code below illustrates the verification core for a **JSON POST transfer endpoint**, not a complete HTTP middleware. The HTTP/gateway layer must reject duplicate or ambiguous headers before constructing §SignedRequest§; the key store returns only currently authorized secrets for the client; the nonce store executes an atomic insert-if-absent operation with a TTL in seconds.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestVerifier {
    private HmacRequestVerifier() {}

    // Returns only an active key belonging to clientId; null if none.
    public interface KeyStore {
        byte[] secretFor(String clientId, String keyId);
    }

    // Must be atomic and backed by a store shared across instances.
    // Returns false if nonce already exists or cannot be recorded safely.
    public interface NonceStore {
        boolean claimOnce(String clientId, String keyId,
                          String nonce, long ttlSeconds);
    }

    public record SignedRequest(
            String method,
            String rawTarget,
            String contentType,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            String signature,
            byte[] body) {

        // Keep a defensive copy of received bytes to prevent caller mutation during verification.
        public SignedRequest {
            body = body == null ? null : body.clone();
        }

        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    public static boolean verify(
            SignedRequest r, KeyStore keys, NonceStore nonces, Clock clock) {
        try {
            if (!valid(r)) return false;

            long sentAt = Long.parseLong(r.timestamp());
            long now = clock.instant().getEpochSecond();
            if (sentAt < now - 300 || sentAt > now + 300) return false;

            // Do not try keys in bulk, and never accept revoked keys.
            byte[] secret = keys.secretFor(r.clientId(), r.keyId());
            if (secret == null || secret.length != 32) return false;

            byte[] received = Base64.getUrlDecoder().decode(r.signature());
            if (received.length != 32) return false;
            String normalizedSignature = Base64.getUrlEncoder()
                    .withoutPadding().encodeToString(received);
            if (!normalizedSignature.equals(r.signature())) return false;

            byte[] bodyBytes = r.body(); // bytes snapshot to hash
            byte[] bodyHash = MessageDigest.getInstance("SHA-256")
                    .digest(bodyBytes);
            String canonical = String.join("\n",
                    "hmac-v1",
                    "payments-api-prod",
                    r.method(),
                    r.rawTarget(),
                    r.contentType(),
                    r.clientId(),
                    r.keyId(),
                    r.timestamp(),
                    r.nonce(),
                    HexFormat.of().formatHex(bodyHash));

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            byte[] expected = mac.doFinal(
                    canonical.getBytes(StandardCharsets.UTF_8));

            if (!MessageDigest.isEqual(expected, received)) return false;

            // 660s > 2 * 300s; prevents replay across the entire clock-skew window.
            return nonces.claimOnce(
                    r.clientId(), r.keyId(), r.nonce(), 660);
        } catch (IllegalArgumentException | GeneralSecurityException ex) {
            return false;
        }
    }

    private static boolean valid(SignedRequest r) {
        if (r == null || r.body() == null || r.body().length > 1_048_576)
            return false;
        if (!"POST".equals(r.method())
                || !"application/json".equals(r.contentType()))
            return false;
        if (r.rawTarget() == null || r.rawTarget().length() > 2048
                || !r.rawTarget().startsWith("/")
                || r.rawTarget().contains("#")
                || !r.rawTarget().chars()
                    .allMatch(c -> c >= 0x21 && c <= 0x7e))
            return false;
        return r.clientId() != null
                && r.clientId().matches("[A-Za-z0-9._-]{1,64}")
                && r.keyId() != null
                && r.keyId().matches("[A-Za-z0-9._-]{1,64}")
                && r.timestamp() != null
                && r.timestamp().matches("[0-9]{10,12}")
                && r.nonce() != null
                && r.nonce().matches("[A-Za-z0-9_-]{16,128}")
                && r.signature() != null
                && r.signature().matches("[A-Za-z0-9_-]{43}");
    }
}
```

In production environments, the gateway must extract §rawTarget§ via an API that preserves the exact agreed request-target; do not assume §getRequestURI()§, decoded routes, or framework-reparsed query parameters are always suitable. The verified §bodyBytes§ snapshot must also be the data source passed to subsequent parsing/processing, avoiding verifying one copy and processing another (TOCTOU). The example restricts to §POST§/JSON to make the contract clear; when supporting other methods, content types, encodings, or empty bodies, intentionally extend the specification and test both sides.

**Important note on nonces:** §claimOnce§ must be equivalent to an “insert if absent” operation with a TTL (for example, Redis §SET key value NX EX 660§). If two requests with the same nonce arrive concurrently, **only one** must be accepted. Do not perform a separate §exists§ check followed by §set§ because both could pass. Record the nonce **after** the MAC validates to reduce the risk of forged requests filling the store; if the nonce store errors, fail closed. The TTL must cover the accepted timestamp window, including inter-node clock skew and realistic network delays.

## 6. Analyzing Specific Protection Boundaries

### 6.1 Signing the Body Does Not Mean Protecting the Entire Request

The SHA-256 of the body only detects body changes; HMAC covers that hash and the fields listed in the canonical request. If you omit method, path, query, or logic-affecting headers, the request can still be modified in those fields. Every API development team must audit all inputs read after authentication, including headers injected by a gateway.

Omitting §Content-Length§ is often reasonable because it can change across HTTP framing while body bytes stay identical. Conversely, §Content-Type§ or §Content-Encoding§ governs body interpretation and must be protected or pinned. For JSON, §{"a":1,"b":2}§ and §{ "b": 2, "a": 1 }§ convey equivalent data yet have **different bytes**, so byte-level signatures must differ; do not silently normalize JSON on only one side.

### 6.2 Canonicalization Is Part of the Security Protocol

A common bug is when the client signs an unencoded path while the server signs a decoded path, or a proxy turns §%2F§ into §/§. For a query like §?role=user&role=admin§, frameworks may pick either the first or last value. Even if the HMAC is valid for the raw query string, business logic remains at risk if the gateway, WAF, and service interpret it differently. Define rules for percent-encoding, duplicate keys, whitespace, casing, trailing slashes, duplicate headers, and verification placement; reject ambiguous forms the application does not explicitly support.

HTTP/1.1 and HTTP/2 represent method/authority/path differently; when a gateway translates protocols, test §:path§, authority, query, and request-target at the exact trust boundary. HMAC cannot fix inconsistent parser bugs or request smuggling; HTTP parsers, gateways, and services must be configured compatibly.

### 6.3 Anti-Replay Differs from Anti-Tampering

A tampered request fails MAC verification; however, **replaying the exact original request** preserves a valid MAC. An HMAC-signed timestamp bounds the time window; a random single-use nonce (generated via a CSPRNG with sufficient length) prevents multiple uses within that window. Synchronize server clocks and distinguish internal error codes for expired timestamps, duplicate nonces, and invalid MACs for operational visibility.

For money transfers, a nonce does not replace §Idempotency-Key§ and idempotent design: network failures may require a client to resend a valid request with a new nonce/signature, yet the system must still avoid creating duplicate transactions for the same business key.

### 6.4 Key Rotation and Authorization

Each client has its own key ID and shared secret, managed via a suitable secret manager/KMS, never embedded in public frontend applications or written to logs. During rotation, both the current key and the previous key can be temporarily accepted **within a validity window and for the exact client**, after which the old key is revoked. The receiver should never brute-force every secret to find a match, nor let a client-supplied header downgrade to a weaker algorithm. §X-Key-Id§ is included in the canonical request to bind key identity.

A client holding its own secret can still sign whatever requests it chooses to send. Therefore, “valid MAC” only proves the request was signed with a registered secret; it does not prove the client is authorized to modify another tenant's resources, invoke administrative endpoints, or exceed limits. Authorization decisions belong to the layer after authentication.

## 7. Testing Attacks, Proxies, and Operations

Construct a valid baseline request using identical inputs on client and verifier, then mutate only **one** component at a time. The following cases need integration tests through the actual gateway, alongside unit tests for the HMAC function:

| Test Case | Action | Expectation |
| --- | --- | --- |
| Baseline | Fresh request, right key, exact bytes, new nonce | HMAC passes; authorization is evaluated next |
| Body tampering | Change one digit of §amount§, keep signature | MAC mismatch, business logic does not run |
| Method tampering | §POST§ to §GET§ | Rejected |
| Path/query tampering | Append §?admin=true§ or change §dryRun§ | MAC mismatch |
| Signed header tampering | Change §Content-Type§ or §X-Client-Id§ | Rejected |
| Timestamp tampering | Increment time while keeping signature | MAC mismatch; out-of-window timestamp is also rejected |
| Replay | Resend an identical already-accepted request | Duplicate nonce, rejected |
| Concurrency | Two instances receive the same nonce nearly simultaneously | Exactly one request claims the nonce |
| Wrong/revoked key | Use a key ID not belonging to the client or already expired | Rejected |
| Ambiguous request | Duplicate auth headers, unsupported repeated query params | Rejected before business logic |
| Proxy rewrite | Alter path, query encoding, body compression, HTTP/2 → HTTP/1.1 | Either both sign/verify identical bytes, or reject per contract |
| Unsigned business input | Attempt to alter host/tenant/forwarded headers used by business logic | Must be bound in the contract or locked down by the gateway |
| Unauthorized | Valid signature but client lacks permission for destination account | Rejected by the authorization layer |

Proxy tests should run both direct-to-service and through ingress/gateway; compare **redacted** canonical bytes/digests on both ends to isolate where rewrites occur. Do not log raw shared secrets, signatures, tokens, or transaction bodies. You may log client ID, key ID, timestamp, normalized internal error codes, correlation ID, and signed-request indicators for observability; external error responses should avoid leaking details that aid key probing or verification structure discovery.

Before going to production, verify:

- Signer and verifier use the same contract version; any canonical format change must introduce a new version and a clear migration path.
- Keys are scoped per client and environment; secrets can be rotated/revoked; HTTPS is enforced even with HMAC.
- Gateway handles duplicate headers, path/query encoding, body encoding, payload limits, and authority consistently; verification sits at the exact point in the transformation chain.
- Nonce store provides atomic operations, is shared across all instances, has an appropriate TTL, and fails closed; clocks are monitored and synchronized.
- HMAC executes **before** business logic; authorization and idempotency are still checked independently.

## 8. Self-Check Questions

1. If the backend only signs the JSON body, which fields can an attacker still modify to affect business behavior while keeping the MAC valid?
2. Why do two requests with equivalent JSON object content but different whitespace produce different signatures when hashing the raw body?
3. Is signing the timestamp enough to block two identical requests sent within the same 5 minutes? Which mechanism handles this?
4. When a proxy rewrites §/api/v1§ to §/v1§, what must client and server agree on to avoid canonical request mismatches?
5. Why can a client with a valid HMAC signature still be denied from transferring funds to a specific account?

**Key takeaway:** HMAC only prevents modification of **fields properly covered and interpreted identically by both sides**. To defend against a “request-tampering attacker”, start from the threat model, sign every input affecting processing decisions, handle canonicalization across proxies, block replays, and separate authentication from authorization.

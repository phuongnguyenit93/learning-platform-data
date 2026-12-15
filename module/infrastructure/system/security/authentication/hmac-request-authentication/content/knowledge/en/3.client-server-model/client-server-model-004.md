# Client Key Identifier

In the HMAC HTTP request authentication model, **the client and server share a shared secret** to generate and verify signatures. When a server serves multiple clients, each client may own multiple keys, or one key may be in the process of being replaced by a new key. The server needs to know **which key to use to verify the current request's signature**. The **key identifier** field (often called `keyId` or `kid`) solves this key-selection problem.

For the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, provisioning and using `keyId` is part of designing request authentication based on a **canonical request** (HTTP method, URI, headers, or body per the signing contract), combined with timestamp/nonce replay checks, key rotation, proxy/gateway behavior, and authorization. This lesson belongs to the **Client–Server Model** chapter and focuses on how the client presents a key identifier and how the server uses that identifier safely.

> **Main thesis:** `keyId` is only an **identifier used to look up a key**; it is **not the shared secret**, **not a signature**, and by itself **does not prove the client is authenticated**.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish `clientId`, `keyId`, shared secret, HMAC signature, and authenticated principal.
2. Describe how the client sends `keyId`, how the server looks up the key record, and how it verifies the signature using the **exact corresponding key**.
3. Design the `keyId` format, key metadata, and lifecycle across provisioning, activation, rotation, and revocation.
4. Explain why `keyId` is untrusted input data that must be bound into the signing contract and subject to lookup safeguards.
5. Avoid confusing key authentication with operation or resource authorization.
6. Test scenarios involving nonexistent key IDs, tampered key IDs, duplicate headers, expired keys, wrong audience, stale caches, and gateway traversal.

## 2. Role of the Key Identifier in the Client–Server Model

Imagine an order-processing API receiving requests from three partners A, B, and C. Each partner uses a different HMAC key:

| Authorized Client | Key Identifier | Server-Stored Secret | Used For |
| --- | --- | --- | --- |
| Partner A | `kid_A_2026_01` | `secret-A-1` | Verifying requests created by credential A-1 |
| Partner B | `kid_B_2026_01` | `secret-B-1` | Verifying requests created by credential B-1 |
| Partner C | `kid_C_2026_01` | `secret-C-1` | Verifying requests created by credential C-1 |

The values `secret-A-1`, `secret-B-1`, and `secret-C-1` are **illustrative names only**, not sufficiently strong secrets for production use. In real deployments, secrets must be generated with strong randomness and protected on both client and server.

If a request carries `X-Key-Id: kid_B_2026_01`, the server can use this value to **select key record B-1**, then compute the HMAC with secret B-1 and verify the signature.

Finding a key record **does not yet establish an authenticated identity**. A stranger can send the same `X-Key-Id` without knowing the secret; their signature will be invalid. Only after verifying the signature, request freshness, and other validity conditions does the server have grounds to construct the corresponding authenticated principal.

### 2.1. Easily Confused Concepts

| Concept | Definition | Is It Secret? | Role |
| --- | --- | --- | --- |
| `clientId` / consumer ID | Logical identifier of an authorized system or application | Usually no | Groups multiple credentials under one consumer |
| `keyId` / `kid` | Identifier of **one specific credential/key version** | Usually no | Selects the matching key at the verifier |
| Shared secret | Secret data known to both client and server | **Yes** | Input key to HMAC |
| HMAC signature | MAC computed from the secret and canonical request | Not a long-term secret | Proves the request matches the secret if verified |
| Authenticated principal | Trusted identity constructed by the server after full authentication | Not client-decided data | Input to authorization checks |
| Scope / permission | Permissions configured for the principal or credential | Server policy | Decides which operations/resources are allowed |

**Many-to-one relationship:** one `clientId` can own **multiple `keyId`s** simultaneously, such as during key rotation. Each `keyId` typically points to **one immutable secret over a key lifecycle**. Never reuse the same `keyId` for a new secret.

### 2.2. Component Diagram

~~~mermaid
flowchart LR
    C[Client A] -->|X-Key-Id and signature| API[HMAC verifier]
    API -->|Lookup keyId| KR[(Key metadata store)]
    KR -->|secret reference + owner + status| API
    API -->|Fetch matching secret| SM[(Secret manager)]
    API -->|Verify canonical HMAC| P[Authenticated principal]
    P --> AUTH[Authorization]
    AUTH --> HANDLER[Business handler]
~~~

In the diagram, `KR` stores or points to key metadata; `SM` protects secrets. Both components may be combined, yet the logical distinction remains: **key ID is a public lookup key, while the secret is confidential material for computing HMAC**.

## 3. Who Creates and Manages Key Identifiers?

Typically, a **credential issuance system** (API provider, IAM/credential service, or controlled onboarding workflow) generates `keyId` and the secret, then delivers them to the consumer over a secure channel. The consumer configures them in its application.

A provisioning workflow might look like:

1. Register an authorized **consumer/principal** allowed to call the API, e.g., `partner-orders-A`.
2. Select the audience/service, environment, and permission scopes to grant, e.g., creating orders only in tenant A.
3. Generate a **random secret via CSPRNG** (e.g., 256 bits) and a unique `keyId` within the lookup namespace.
4. Record the key entry along with `principalId`, status, validity window, supported algorithm, and secret reference.
5. Deliver `keyId` and secret to the consumer over a secure provisioning channel; restrict secret visibility per policy.
6. The client stores the secret securely, configures `keyId`, signs requests, and sends `keyId` on every request.
7. The server tracks credential status, audits usage, rotates, and revokes when necessary.

### 3.1. What Format Should Key IDs Have?

A practical choice is an **opaque** identifier (carrying no business meaning in the string), such as:

~~~text
kid_y7QgB0Xvsd4pK2mn
~~~

Establish clear conventions:

- Allowed character set, e.g., ASCII `[A-Za-z0-9_-]`; bounded length; reject CR/LF, control characters, Unicode equivalents, or unspecified whitespace.
- Case sensitivity: usually **preserve exact case** because a key ID is an exact identifier.
- Uniqueness scope: globally unique or unique within a namespace selected by a trust boundary such as service/environment. If multiple services share a store, consider global uniqueness to prevent confusion.
- Generation process: prefer a generator with high uniqueness; a random UUID or suitable random string are common implementation choices.
- Do not embed secrets, passwords, sensitive identifying info, or permissions that the server would infer directly from the string.
- Never base authorization logic on a client sending a prefix like `admin_` or `tenant-A_`. Permissions must come from **server-side records**.

**`keyId` does not have to be secret.** Even so, avoid exposing it unnecessarily in URLs, public analytics, or broadly shared logs; a key ID can correlate requests to a partner and make it a target for credential probing. Security strength must rest on the **secret**, not on the unpredictability of `keyId`.

### 3.2. Why Not Use Client ID as Key ID?

If `clientId` were used as the sole key identifier, changing the secret while keeping the same ID could force the verifier to try multiple secrets for one client, or leave stale caches unsure which version is active. This complicates rotation and degrades auditing.

Separate them:

~~~text
clientId = partner-orders-A

keyId = kid_A_v1  ---> secret version 1
keyId = kid_A_v2  ---> secret version 2

Both key records map to clientId = partner-orders-A.
~~~

As a result, the server verifies each request against **one specific key record**, knows which credential is in use, and can revoke individual credentials without changing the consumer's logical identity.

## 4. How Does the Key ID Enter an HTTP Request?

An HMAC contract may specify sending the ID in the `X-Key-Id` header. An `Authorization` header with a custom scheme can also be used if fully specified by the API; there is no single universal header placement across all HMAC protocols.

Example order creation request (timestamp, nonce, and signature values are illustrative):

~~~http
POST /v1/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: kid_y7QgB0Xvsd4pK2mn
X-Timestamp: 1790000000
X-Nonce: 4a0b876ee2ba539dbec96ab30f6380a7
X-Signature: <base64url-hmac-sha256>

{"orderId":"order-1042","amount":100000}
~~~

In this example:

- `X-Key-Id` tells the server **which credential to look up**.
- `X-Timestamp` and `X-Nonce` supply data for the anti-replay layer if properly verified by the server.
- `X-Signature` is the HMAC output from the secret and the canonical request defined by both sides.
- `POST`, request-target, `Content-Type`, and body can be protected if the signing contract includes them in the canonical request.

The server **must never accept the secret from the request**. If a client sends the secret in a header and the server uses that secret to verify the HMAC, the mechanism no longer authenticates against a server-managed trusted credential.

### 4.1. Binding Key ID into the Canonical Request

An illustrative contract might require the following byte sequence to be signed:

~~~text
HMAC-REQUEST-V1
POST
/v1/orders?currency=VND
audience:orders-api
x-key-id:kid_y7QgB0Xvsd4pK2mn
x-timestamp:1790000000
x-nonce:4a0b876ee2ba539dbec96ab30f6380a7
content-type:application/json
body-sha256:<sha256-hex-of-exact-body-bytes>
~~~

This is a **descriptive format**, not a directly computable signature: `<sha256-hex-of-exact-body-bytes>` must be replaced with the actual digest. The contract must lock down UTF-8, LF line endings, presence or absence of a trailing newline, line order, path/query rules, header normalization, and raw body bytes.

**Why sign `keyId` too?** Because the key ID is part of credential identity and verification context. Including it in the canonical bytes explicitly binds the signed message to the declared ID, preventing ambiguity when different header interpretations or key namespaces exist. Even though the system already selects the secret by ID and swapping IDs typically causes a signature mismatch, signing the ID remains an explicit protocol rule worth keeping.

You should also bind the **audience** or a stable service ID in the canonical request and key record; otherwise, reusing the same key across multiple targets increases cross-service replay risk.

### 4.2. Duplicate or Altered Key ID Headers

A request might contain:

~~~http
X-Key-Id: kid_y7QgB0Xvsd4pK2mn
X-Key-Id: kid_other
~~~

A gateway might merge both headers, the backend might take the first, and the verifier might take the last. If two components disagree, a mismatch can arise between data that is **authenticated** and data that is **processed**.

Safe approach: the contract permits **only one key ID value**, rejecting duplicate headers and ambiguous input; enforce the same policy at both gateway and backend. HTTP header names are case-insensitive, but **key ID values must not be automatically lowercased**. Never silently trim or transform values outside contract rules.

## 5. Server Processing Sequence for Key Identifiers

Distinguish four stages: **receive ID**, **look up credential**, **verify signature and freshness**, then **create principal/check permissions**.

~~~mermaid
sequenceDiagram
    participant C as HMAC Client
    participant V as Server / Verifier
    participant K as Key Registry
    participant N as Shared Nonce Store
    participant A as Authorization

    C->>V: HTTP request + keyId + timestamp + nonce + signature
    V->>V: Validate format, duplicate headers, resource limits
    V->>K: findByKeyId(keyId)
    K-->>V: key record (secret ref, principal, status, audience)
    V->>V: Check key validity and timestamp
    V->>V: Canonicalize + compute HMAC with keyId's secret
    V->>V: Safely compare signature
    V->>N: Insert nonce if absent (atomic)
    N-->>V: Success or already seen
    V->>A: Authenticated principal + action/resource
    A-->>V: Allow / deny
    V-->>C: HTTP result
~~~

Detailed flow:

1. **Read a single `keyId`.** Check presence, length, syntax, and duplicate headers before lookup. A key ID from the internet is still untrusted data.
2. **Exact-match lookup** in the registry within the server-defined namespace; never find a key by probing every secret or deriving the secret from the ID.
3. **Validate metadata:** key is active, not revoked, matches the target audience and environment, has a valid algorithm, and belongs to the configured consumer/tenant; the secret is fetched from a trusted source.
4. **Validate timestamp and canonical request:** enforce time bounds, construct the exact byte sequence to sign from method, URI, headers/body, and key ID per protocol version.
5. **Compute and compare HMAC:** e.g., HMAC-SHA256; decode the signature strictly and compare bytes with an appropriate API. Reject on mismatch.
6. **Prevent replay via nonce:** after verifying the MAC, perform an **atomic** unique-nonce write in the shared store; reject requests reusing a nonce. The nonce namespace should be scoped to the credential/principal and verification target.
7. **Create the authenticated principal:** take trusted identity and attributes from the key record/server policy, never copying a caller-asserted `X-Client-Id` verbatim.
8. **Check authorization:** evaluate action, resource, tenant, scope, and business policy. Never execute a request solely because the signature is valid.

**Security invariant:** Finding a `keyId` does not mean authentication succeeded. On every failure branch, the server must never create a trusted principal or allow any protected business handler to partially execute.

### 5.1. Errors Returned When a Key Is Not Found

Cases where `keyId` does not exist, the key is disabled/revoked, or the signature is wrong should generally return a **generic authentication error**, such as HTTP 401 per the API contract, avoiding messages like “this key ID exists but the secret is wrong.” This reduces the ability to probe which IDs are active.

HTTP 403 is typically reserved for cases that are **authenticated** but where the principal lacks permission for the specific action. Apply rate limiting and monitor anomalous traffic; uniform error messages alone do not prevent key enumeration via timing or system behavior.

### 5.2. Looking Up a Key by ID Is Different from Authorizing That ID

Suppose a request sends `X-Key-Id: kid_partner_A_v2` with a valid HMAC, but the body contains:

~~~json
{
  "tenantId": "tenant-B",
  "orderId": "order-B-999",
  "amount": 50000
}
~~~

If the key record maps to `tenant-A`, the server **must check** updating order B against permissions belonging to tenant A. The signature only proves the request was generated with credential A's secret; it does not prove principal A is allowed to act on B's resources.

## 6. Key Registry: Metadata to Store

A practical key record may have the logical structure:

~~~yaml
keyId: kid_y7QgB0Xvsd4pK2mn
clientId: partner-orders-A
principalId: service-account-partner-A
tenantId: tenant-A
audience: orders-api
environment: production
algorithm: HMAC-SHA256
secretRef: secrets/orders-api/partner-A/key-2026-01
status: ACTIVE
notBefore: "2026-11-01T00:00:00Z"
acceptUntil: "2027-02-01T00:00:00Z"
allowedActions:
  - orders:create
  - orders:read
~~~

This is a **design template**, not a complete production configuration or real secret. `secretRef` is a path/reference to a secure store, not the secret itself, and is never sent by the client. The server should validate metadata integrity and protect read/write permissions on the registry.

| Field | Purpose |
| --- | --- |
| `keyId` | Exact-match lookup key |
| `clientId` / `principalId` | Links credential to a managed consumer/workload |
| `tenantId` | Binds tenant/data scope on the server side |
| `audience`, `environment` | Prevents using keys against the wrong API/target or environment |
| `algorithm` | Server-controlled algorithm; never let clients choose `alg=none` |
| `secretRef` | Controlled source for fetching the secret; never leak secret in logs or responses |
| `status`, `notBefore`, `acceptUntil` | Manages validity, transition periods, and revocation |
| `allowedActions` | Input for authorization; may be managed in a separate ACL/RBAC system |
| Audit metadata | Issuance timestamp, issuing actor/app, last-used time; supports investigation and rotation |

Common statuses: `ACTIVE`, `RETIRING` (still accepted for verification during a bounded transition period), `REVOKED`, and `EXPIRED`. Status names may vary by system, but semantics must be consistent and a revoked key must never be treated as valid merely because the HMAC matches.

### 6.1. Only One Place Decides the Principal

A client might also send `X-Client-Id: partner-orders-A` for observability or routing, but that value must not be treated as the principal merely because it appears in a header.

A proper sequence is:

~~~text
request.keyId
  -> keyRegistry.lookup(keyId)
  -> keyRecord.secretRef / keyRecord.status / keyRecord.audience
  -> verify HMAC and freshness
  -> principal = keyRecord.principalId
  -> authorize(principal, request.action, request.resource)
~~~

`keyRecord.principalId` comes from a protected key management system. This is the link between **authentication** and **authorization**.

### 6.2. Benefits and Risks of Caching Key Records

Querying the registry/secret manager on every request can add latency. Caching reduces load, but requires:

- Keying the cache by **exact `keyId` and namespace**; avoid mixing production with staging or other audiences.
- Short TTLs or push-invalidation mechanisms for revoked statuses/keys.
- Never caching a “key is valid forever” decision; evaluate validity at request-processing time.
- Never writing secrets into debug dumps; manage cache lifecycle and access permissions.
- Never falling back to the wrong key on a cache miss: failure policies must be explicit, especially when the registry is temporarily unreachable.

**Example:** A key is revoked in the registry at 10:00, yet the verifier keeps an `ACTIVE` record in cache until 10:30; requests signed with the revoked key might still be accepted during that interval. This incident stems from **key-state consistency**, not HMAC strength.

## 7. Java: Using Key ID in Signature Verification

The code below illustrates how a verifier accepts `keyId`, looks up the right secret, checks credential state, and verifies HMAC using JCA. It uses Java 17+ for `record`. In production, `KeyRegistry` must connect to a trusted key store with appropriate cache/secret protections.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.Base64;
import java.util.Optional;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class HmacKeyIdVerifier {
    private static final Pattern KEY_ID_FORMAT =
            Pattern.compile("[A-Za-z0-9_-]{8,80}");

    private HmacKeyIdVerifier() {}

    // secretKey must come from a server-managed secret manager/key store.
    public record KeyRecord(
            String keyId,
            String principalId,
            String audience,
            SecretKey secretKey,
            Instant notBefore,
            Instant acceptUntil,
            boolean revoked) {}

    public interface KeyRegistry {
        Optional<KeyRecord> findExact(String keyId);
    }

    // Confirms only signature and credential; does NOT yet handle nonce or authorization.
    public record SignatureMatch(String principalId, String keyId) {}

    public static Optional<SignatureMatch> verifySignature(
            String presentedKeyId,
            String presentedSignature,
            byte[] canonicalRequest,
            String expectedAudience,
            Instant now,
            KeyRegistry registry) throws GeneralSecurityException {

        if (presentedKeyId == null
                || !KEY_ID_FORMAT.matcher(presentedKeyId).matches()
                || presentedSignature == null
                || canonicalRequest == null) {
            return Optional.empty();
        }

        // Exact lookup; never try every secret in the system sequentially.
        Optional<KeyRecord> lookup = registry.findExact(presentedKeyId);
        if (lookup.isEmpty()) {
            return Optional.empty();
        }

        KeyRecord key = lookup.get();
        if (key.revoked()
                || !key.keyId().equals(presentedKeyId)
                || !key.audience().equals(expectedAudience)
                || now.isBefore(key.notBefore())
                || !now.isBefore(key.acceptUntil())) {
            return Optional.empty();
        }

        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(presentedSignature);
        } catch (IllegalArgumentException invalidEncoding) {
            return Optional.empty();
        }

        // HMAC-SHA256 is always 32 bytes. Enforce unpadded Base64URL.
        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(presentedSignature)) {
            return Optional.empty();
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key.secretKey());
        byte[] expected = mac.doFinal(canonicalRequest);

        if (!MessageDigest.isEqual(expected, supplied)) {
            return Optional.empty();
        }

        return Optional.of(new SignatureMatch(
                key.principalId(), key.keyId()));
    }

    // Client-side example, when canonicalRequest has been built per contract:
    public static String sign(byte[] canonicalRequest, SecretKey clientSecret)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(clientSecret);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(mac.doFinal(canonicalRequest));
    }
}
~~~

**Intentional limitations of the snippet:**

1. `canonicalRequest` must include `keyId`, method, URI, required headers/body, timestamp/nonce, and audience per the **agreed signing contract**. This code does not construct the canonical request itself.
2. `verifySignature` does not yet check whether the timestamp is within the window, write the nonce to an anti-replay store, or check scopes/resources. `SignatureMatch` is a **MAC check result**, not a decision to accept the business request.
3. Callers must reject requests with multiple same-named headers or ambiguous values; they must complete freshness, atomic nonce, and authorization checks before invoking the business handler.
4. Errors like “key ID not found,” “secret mismatch,” and “key revoked” must map to appropriate external authentication errors without leaking details.
5. Use securely generated secrets and properly typed `SecretKey` instances; the sample code does not address secret provisioning, storage, or rotation.

> Note: `String.getBytes(StandardCharsets.UTF_8)` is suitable when the contract signs **UTF-8 canonical text**; for the body, compute the digest over the **exact raw bytes defined by the signing contract**, not re-serialized JSON.

### 7.1. Two-Step Call Flow After MAC Verification

Integration pseudocode highlighting where the principal is created:

~~~text
keyId = parseExactlyOneHeader("X-Key-Id")
timestamp, nonce, signature = parseSignedHeaders()

assertValidTimestamp(timestamp, allowedWindow)
canonicalBytes = canonicalize(request, keyId, timestamp, nonce)

match = verifySignature(keyId, signature, canonicalBytes, audience)
if match == NONE:
    return 401 generic_authentication_failed

# Only MAC-verified requests may consume nonce space.
if !nonceStore.putIfAbsent(audience, match.keyId, nonce, ttl):
    return reject_replay

principal = loadTrustedPrincipal(match.principalId)
if !authorizer.can(principal, action, resource, tenant):
    return 403 forbidden

return businessHandler.executeWithIdempotency(request, principal)
~~~

Timestamps must be verified according to the published units and window. Nonces must be stored **atomically in a store shared across instances**. The TTL must cover the entire interval during which a timestamp could still be valid; with a `±5 minute` window, do not assume a 5-minute TTL from first receipt is always sufficient. For requests with financial impact, idempotency must be handled separately.

## 8. Key Rotation: One Client with Multiple Key IDs

Key rotation is the clearest illustration of why `clientId` and `keyId` must be separate. During a transition window, **two different credentials** may both map to the same principal.

~~~mermaid
flowchart TB
    P[Principal: partner-orders-A]
    P --> OLD[Old Key ID: kid_A_v1]
    P --> NEW[New Key ID: kid_A_v2]
    OLD --> OS[Secret v1, RETIRING]
    NEW --> NS[Secret v2, ACTIVE]
~~~

### 8.1. Zero-Downtime Key Transition Procedure

1. **Provision new credential:** generate a new secret and `keyId = kid_A_v2`; keep `kid_A_v1` in a state still accepted for verification during a bounded overlap period.
2. **Configure registry:** both IDs point to the same matching principal/audience but have different secrets; the server verifies according to the received ID.
3. **Distribute new secret securely:** update the client to use `kid_A_v2` with secret v2. In-flight older requests may still use v1.
4. **Observe transition:** measure traffic by ID (internally), ensuring all instances/regions are consistent and no client still needs v1.
5. **Revoke old ID:** set `kid_A_v1` to `REVOKED` or let `acceptUntil` expire; invalidate caches and block every instance from accepting it.
6. **Clean up state properly:** stop distributing/allowing secret v1, retain audit records per retention policy, and monitor errors post-switchover.

Do not perform rotation by **overwriting a new secret onto the same `keyId`**. Doing so leaves clients unsure which version is active, can desynchronize verifier caches, and makes tracing and rollback hard to control.

**Incident exception:** If a secret is suspected of compromise, do not maintain a routine overlap for compatibility. Prioritize revoking the suspected compromised key, accepting controlled disruption if needed, and auditing requests signed with that credential.

### 8.2. Rotation Edge Cases to Watch

- **Multiple verifier instances:** every instance must synchronize status and secret references; if region A has v2 while region B does not, requests will fail intermittently.
- **Multiple client instances:** some clients may still sign with v1 after others have switched to v2; monitor ID usage to decide when to close the overlap.
- **Nonce namespace:** if namespaced by `keyId`, v1 and v2 have independent nonce sets. This makes sense since signatures use different keys, but **business idempotency** must be bound to operation/principal so retries across key versions do not execute twice.
- **Principal-based authorization:** a partner's permissions do not automatically expand when v2 is issued; granting or reducing permissions is a separate policy decision.
- **Immediate revocation:** plan for cache invalidation lag and fail-closed behavior on sensitive APIs.

## 9. Key IDs Across Reverse Proxies and API Gateways

In multi-tier systems, clients may send `X-Key-Id` to a load balancer, WAF, or API gateway before reaching the HMAC verification service.

~~~mermaid
flowchart LR
    CL[Client] --> GW[API Gateway]
    GW --> SV[HMAC Verifier]
    SV --> APP[Application]
~~~

Risks specific to `keyId`:

| Scenario | Consequence | Mitigation |
| --- | --- | --- |
| Gateway strips the `X-Key-Id` header | Backend cannot find the key | Ensure defined headers are forwarded accurately |
| Gateway merges duplicate headers | Gateway/backend may interpret key ID differently | Reject duplicate or ambiguous headers right at the edge |
| Gateway alters ID name or value | Canonical request breaks; signature fails | Verify identical representation; never auto-alter ID value casing |
| Gateway verifies HMAC then passes `X-Principal` | Backend could suffer principal spoofing if client injects that header | Gateway strips client-supplied principal headers; passes identity over a trusted channel |
| Each service has its own key store with colliding IDs | Lookup may confuse audience/namespace | Bind service ID/audience and key record namespace |
| Retries behind gateway | Duplicate nonce or duplicate business processing | Design retries to create new requests and use separate idempotency |
| Gateway caches stale key metadata | Revoked keys continue to be accepted | Consistent invalidation/TTL and revocation policies |

If the **gateway** verifies HMAC directly, the backend must be protected from direct external connections and must never trust caller-asserted identity headers. If the **backend** is the verifier, the canonicalization contract must account for every method, path, query, header/body rewrite performed by the gateway.

Testing must traverse the **real HTTP path** with the active proxy/gateway configuration. Unit tests looking up an ID in a simple `Map` are not enough to catch header duplication or path decoding differences.

## 10. Common Security Mistakes

### 10.1. Treating Key ID as Proof of Authentication

**Wrong:**

~~~java
String keyId = request.getHeader("X-Key-Id");
String principal = keyRegistry.findExact(keyId).get().principalId();
processRequestAs(principal); // HMAC not verified yet!
~~~

Anyone who knows an ID can send that ID themselves. Instead, the server must verify all authentication conditions before creating a principal.

### 10.2. Letting Clients Specify the Algorithm or Secret Source

Never treat inputs like `X-Alg: none`, `secretUrl`, `secretPath`, or `X-Client-Scope: admin` as direct policy. Server-side key records determine algorithm, secret, audience, and permissions. `keyId` input must never lead to arbitrary file path construction or unparameterized queries.

### 10.3. Sharing One Secret Across All Clients

If A and B share one secret, a valid signature does not prove which client actually sent the request; a compromised client can impersonate the other if principal design does not separate them. It is far better to issue **dedicated credentials** per consumer, environment, and audience.

### 10.4. Scanning Keys Sequentially Until an HMAC Matches

With thousands of keys, “try every secret until one matches” increases load, obscures principal identity, and makes revocation status hard to control. `keyId` enables **single-credential lookup**. For nonexistent keys, return a generic authentication error and apply rate limiting to prevent ID probing from becoming a resource-exhaustion vector.

### 10.5. Letting Clients Choose Key IDs or Tenants to Escalate Privileges

A credential creation API without ownership checks could allow consumer A to issue IDs or principal mappings under B's name. Credential provisioning systems must verify ownership before creating records; the verifier must never infer tenants from self-declared prefixes.

### 10.6. Allowing Post-Gateway Identity Spoofing

If a gateway forwards `X-Authenticated-Client` without stripping values sent by internet clients, the backend can receive forged headers. Internal identity headers are trustworthy only when set by a **trusted** authentication component across a protected connection boundary.

## 11. Key Identifier Test Suite

A solid system tests **key lookup, HMAC, state, replay, authorization, and gateway traversal** together.

| Test Case | Input / Action | Expected Outcome |
| --- | --- | --- |
| Valid key | `keyId` exists, secret matches, canonical request properly signed | Signature verification succeeds; proceed to freshness/nonce/authorization |
| Nonexistent key ID | Use a random ID absent from registry | Generic authentication error; leak no key metadata |
| Valid ID, wrong signature | Client claims real ID without knowing secret | Rejected; no principal created |
| Swap ID after signing | Sign with v1 then change header to v2 | Rejected |
| Missing key ID | Omit header | Rejected per contract |
| Duplicate ID headers | Two different or identical `X-Key-Id` headers | Rejected as ambiguous request |
| ID contains CR/LF or exceeds length | Malformed or oversized input | Rejected early, preventing log injection/lookup load |
| Case mismatch | Change case of key ID **value** | Do not silently normalize onto another credential |
| Revoked key | Valid HMAC using old secret | Rejected based on key status |
| Not-yet-valid / expired key | Request before `notBefore` or after `acceptUntil` | Rejected |
| Wrong audience | Key scoped only to orders API calling billing API | Rejected |
| Overlapping v1 and v2 keys | Two distinct IDs, both active | Each ID verifies with its own exact secret |
| Rotation complete | Use v1 after revocation | Rejected across all nodes |
| Stale credential cache | Revoke key while verifier holds cache | Never accepted beyond revocation policy |
| Stale timestamp / repeated nonce | Valid signature but expired timestamp or reused nonce | Rejected by replay/freshness checks |
| Valid HMAC, wrong tenant | Principal A acts on tenant B resource | Authorization error; no business execution |
| Gateway strips/alters headers | Request traverses real proxy | Rejected or matches defined behavior; never mis-verified |
| Client injects principal header | Insert `X-Authenticated-Client: admin` | Has no effect on actual verifier-created principal |
| Key enumeration | Probe many existing/nonexistent `keyId`s | Responses do not reveal detailed state; rate limiting triggers |

An integration test suite should inspect raw HTTP headers, header name casing, HTTP/2 when used, signed canonical bytes, registry metadata, and which handler actually executes. The goal is to confirm that **only the verified credential** informs authorization decisions.

## 12. Practice Scenario: Payment Partner Rotates Keys

A system receives payment callbacks from `merchant-A`. Initially the merchant uses:

~~~text
clientId: merchant-A
keyId: kid_ma_v1
secret: <secret-v1>
principal: svc-merchant-A
tenant: merchant-A
audience: payment-webhook
~~~

At rotation time, the server issues `kid_ma_v2` and secret v2, both pointing to the same `svc-merchant-A` for a brief period.

**Scenario 1:** The merchant has not updated its client yet and continues sending `kid_ma_v1` with a valid HMAC during the overlap period. The server can accept it if key v1 is still active, timestamp and nonce are valid, and the callback matches tenant/scope.

**Scenario 2:** An attacker learns `kid_ma_v2` without secret v2 and sends a request with this ID. ID lookup succeeds, but the signature fails: the server must reject it.

**Scenario 3:** The merchant signs properly with v2 but asks to update a transaction belonging to `merchant-B`. Authentication succeeds, authorization fails.

**Scenario 4:** After v1 is revoked, the client still caches v1 and sends an HMAC-valid signed request. The server must reject it because **the key is no longer valid**; rotating key IDs is part of authorization and revocation lifecycle, not just cryptography.

**Scenario 5:** The gateway retries the callback with the same timestamp/nonce. If the first attempt passed the nonce gate, the retry must be rejected as a replay. If the merchant generates a new callback with a new nonce, business logic must still use event ID/idempotency to avoid duplicate side effects.

### Practice Questions

1. Why does knowing `keyId` not imply knowing the secret?  
   *Hint:* The ID is for record lookup; computing a valid HMAC requires the secret.
2. Why should key IDs v1 and v2 map to the same principal during normal rotation?  
   *Hint:* Consumer identity does not change merely because credential versions change.
3. If swapping `X-Key-Id` already breaks the signature, is signing key ID in the canonical request still necessary?  
   *Hint:* Yes, to explicitly bind credential identity and eliminate protocol ambiguity.
4. Once the server verifies the HMAC successfully, can it skip tenant checks?  
   *Hint:* No; authentication and authorization are two separate decisions.
5. A gateway is forwarding two `X-Key-Id` values to the backend. What should be done?  
   *Hint:* Reject the ambiguous request and unify parsing at the boundary.
6. What happens if the server revokes a key while the verifier cache has not updated yet?  
   *Hint:* The system may keep accepting requests signed with the old secret; proper invalidation/TTL policies are needed.

## 13. Key Identifier Design Checklist

- [ ] `keyId` uniquely identifies one credential, not a secret or permission.
- [ ] Consumers receive IDs and secrets via a trusted workflow; secrets have high randomness and are stored safely.
- [ ] `clientId`, `keyId`, and `principalId` are separated, with mappings managed by the server.
- [ ] Key records include audience, environment, status, validity period, and an appropriate secret reference.
- [ ] `keyId` input is format/length-restricted, single-valued, and looked up via exact match.
- [ ] The canonical request contract is versioned and signs both key ID and protected HTTP data.
- [ ] Only server-side secrets selected by the key record are used, never client-supplied secrets.
- [ ] No authenticated principal is created before HMAC, timestamp, nonce, and key validity are verified.
- [ ] Authorization by principal/action/resource/tenant is enforced prior to business execution.
- [ ] Rotation creates a new key ID, controls the overlap window, and revokes the old ID across all nodes.
- [ ] Key caches are bounded and have fast invalidation when credentials are revoked.
- [ ] Proxies/gateways do not alter or mistakenly trust ID/principal headers; end-to-end tests exist.
- [ ] Logs, metrics, and authentication errors never expose secrets or key-existence state to callers.

**Conclusion:** In the HMAC client–server model, `keyId` is the bridge between the **client-sent request** and the **server-managed credential**. Good design lets the verifier select the exact secret, supports multiple clients/key versions, and enables accurate auditing. However, a key ID becomes meaningful authentication context only after the signature, freshness, and key state are verified; permission to act must still be decided independently by the server.

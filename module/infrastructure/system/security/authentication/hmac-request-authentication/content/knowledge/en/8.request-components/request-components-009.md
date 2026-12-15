# Key ID in HMAC Request Authentication

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **key identifier** (`key ID`, often written `keyId`) is used for when an HTTP request is authenticated with HMAC.
- Distinguish `keyId`, `clientId`, **shared secret**, HMAC signature, and authenticated identity.
- Design naming conventions, identifier scoping, key record schemas, and the workflow to **look up the right key** by client/environment.
- Bind `keyId` into the **canonical request** covering method, URI, headers/body to prevent key confusion and protocol confusion.
- Explain how `keyId` supports **key rotation**, verify-only states, revocation, and running multiple API gateways/verifiers.
- Write Java to validate key ID format, look up keys by scope, and verify signatures without immediately trusting client-declared identity.
- Test scenarios including **cross-tenant key confusion**, duplicate headers, revoked keys, replay, and post-authentication authorization.

**Context:** This lesson belongs to the **Request components** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module uses a shared secret and HMAC over a canonical HTTP request (method, URI, headers, or body per the signing contract), together with timestamp/nonce replay protection, key rotation, and proxy/gateway testing. This lesson focuses on **key ID**, a small component that determines whether the verifier selects the right secret to recompute the signature.

## 1. What Is a Key ID?

A **Key ID** is a **key version identifier** sent by the client in a request so the verifier can locate the right provisioned HMAC key. For example:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
X-Client-Id: merchant-17
X-Key-Id: k2026-11
X-Timestamp: 1795800000
X-Nonce: TVK5dTNsvt8QgQeIRq7PtA
X-Signature: <base64url-hmac-sha256>
Content-Type: application/json

{"orderId":"O-42","amount":120000}
```

`X-Key-Id: k2026-11` helps the server locate secret version **k2026-11 belonging to merchant-17**. The value in `X-Signature` is a placeholder. Timestamp and nonce are also illustrative; real testing must use metadata within the allowed window.

A key ID is **not a secret**. Knowing `k2026-11` does not allow computing an HMAC. Likewise, a request declaring `X-Client-Id: merchant-17` and `X-Key-Id: k2026-11` is **not yet authenticated**: an attacker can fabricate these headers.

| Concept | Example | Role and Trust Level |
|---|---|---|
| `clientId` | `merchant-17` | *Self-declared* application identity, used with key ID for lookup; untrusted before verification |
| **`keyId`** | `k2026-11` | Selects **one key version** within client/environment scope; usually public |
| Shared secret `K` | 32 random bytes | **Secret** key, provisioned only to authorized client/verifier; never sent over HTTP |
| Signature | Base64URL of HMAC-SHA256 | Tag computed from secret and canonical request; safe to transmit over HTTP |
| Principal | `merchant-17` post-verification | Identity **established by the server** from the verified key record |
| Authorization | Allow creating orders for merchant-17 | Permission decision by action, tenant, resource; performed **after** authentication |

Keep this principle in mind: **key ID selects a candidate key, while a valid signature under that key helps prove possession/ability to use the secret.** Even when the signature is valid, the backend must still check permissions.

## 2. Why Does a Request Need to Carry a Key ID?

If a system has only one client and one secret, the verifier can configure that single key directly. Once there are multiple partners, tenants, or key versions, that approach breaks down.

A server may need to verify concurrently:

```text
merchant-17 / production
    k2026-06   VERIFY_ONLY   (old key, retiring soon)
    k2026-11   ACTIVE        (current key)

merchant-42 / production
    k2026-11   ACTIVE        (same key ID text, DIFFERENT secret)

merchant-17 / staging
    k2026-11   ACTIVE        (DIFFERENT from production secret)
```

The example shows that `keyId` may be **unique only within a given client and environment**, not globally unique. Using `keyId` alone as a lookup key can therefore pick the wrong secret. A safe minimum lookup key consists of:

```text
(environment, clientId, keyId) -> key record
```

Here `environment` must come from trusted server configuration/routing, **never trusting an environment header set by the caller**. In systems with multiple APIs or usage purposes, `audience`, `service`, or `purpose` may also need to be part of the lookup scope.

Key ID addresses three needs:

1. **Efficiency:** look up one permitted key record rather than trying every key in the system sequentially.
2. **Key rotation:** the client states which version it signed with; the verifier can temporarily accept both old and new keys during a transition period.
3. **Operations:** metrics can track the share of traffic using `k2026-06` vs. `k2026-11` without logging or exposing secret bytes.

**Never** share a single "global secret" across all clients: if that shared secret leaks, an attacker can sign requests claiming different identities. Per-client/per-tenant and per-environment keys limit the blast radius.

## 3. Naming Rules and Format of a Key ID

A protocol must specify **key ID on the wire** clearly so client, gateway, and server parse it consistently. Illustrative policy example:

- The header carrying key ID is `X-Key-Id`, **appearing exactly once**. HTTP header names are case-insensitive.
- Value is **1–64 ASCII characters**; first character in `A-Z`, `a-z`, or `0-9`; remaining characters in `A-Z`, `a-z`, `0-9`, `.`, `_`, or `-`.
- Value is **case-sensitive**: `K2` and `k2` are two different IDs; never lowercase before lookup.
- Reject empty values, spaces inside the ID, Unicode characters, `/`, `:`, `,`, newlines, tabs, or merged headers.
- Do not embed secrets inside key IDs or treat key IDs as credentials; use random opaque identifiers or version names that reveal no secrets.
- Never allow clients to invent a new key ID that causes the server to **provision** a key: the server looks up only managed, permitted IDs.

Regex for the example policy:

```regex
^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$
```

This convention is **not a mandatory HMAC standard**. Some APIs use UUIDs, version prefixes, or custom key names. What matters is that both sides agree on **one grammar**, enforce length bounds, and reject ambiguous inputs.

### Duplicate headers are a security risk

The following request must be rejected:

```http
X-Key-Id: k2026-11
x-key-id: k2026-06
```

HTTP header names are case-insensitive, so these are **two values for the same field**. A proxy may pick the first value, a framework may pick the last, or combine them into `k2026-11, k2026-06`. If verifier and business layer interpret them differently, the signature can be tied to the wrong version or context.

Therefore, **before key lookup**, ingress/verifier must detect duplicate headers and reject them per policy. Calling `getHeader("X-Key-Id")` returning only the first string **does not prove** the request had a single header. Inspect all values using whatever capability the HTTP parser/gateway provides.

## 4. What Information Should a Key Record Contain?

A logical key record may be managed as follows:

| Field | Example | Purpose |
|---|---|---|
| `environment` | `production` | Isolates dev/staging/production |
| `clientId` | `merchant-17` | Key owner; identity output after verification |
| `keyId` | `k2026-11` | Key version within client/env scope |
| `algorithm` | `HmacSHA256` | Fixed algorithm per finalized contract |
| `secretRef` | `secret-manager/...` | Reference to key in secret protection system |
| `state` | `ACTIVE`, `VERIFY_ONLY`, `DISABLED` | Governs when signing/verification is permitted |
| `validFrom` / `validUntil` | Server-managed timestamps | Bounds key version lifetime |
| `principal` | `merchant-17` | Identity assigned by **server** after successful authentication |
| `audience` / `purpose` | `orders-api` | Prevents cross-service or cross-protocol key misuse |
| `metadata/audit` | Creator, state transition time | Tracks rotation and revocation without logging secrets |

**Illustrative management data example**, not a direct deployment config:

```yaml
environment: production
clientId: merchant-17
keyId: k2026-11
algorithm: HmacSHA256
secretRef: secret-manager/merchant-17/hmac/k2026-11
state: ACTIVE
principal: merchant-17
audience: orders-api
validFrom: "2026-11-01T00:00:00Z"
validUntil: "2027-02-01T00:00:00Z"
```

**A secret reference is not the secret.** In some designs, the verifier reads key bytes from a secret manager; in some HSM/KMS designs, it obtains a handle to compute MACs without exporting raw bytes. Either way, key ID must resolve to **exact key material** and permitted state. Never log secrets, commit secrets to Git, or pass raw secrets in URLs, queries, or headers.

### States and evaluation timing

The system should distinguish:

- `ACTIVE`: version permitted for new requests and accepted by verifiers.
- `VERIFY_ONLY`: server temporarily still verifies requests signed with the old key during transition, while clients are instructed to sign with the new key.
- `DISABLED`/`REVOKED`: verifier must reject even if the HMAC tag matches.
- `EXPIRED`: no longer valid under time policy; never revived merely because a client sends an old timestamp.

State names are design suggestions; define exact client/server semantics explicitly. **Never trust client-sent timestamps to authorize using a revoked key.** Key revocation relies on server-side state and effective policy at verification time.

## 5. Key Lookup Flow: From Untrusted Key ID to Authenticated Principal

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / Ingress
    participant V as HMAC verifier
    participant K as Key store
    participant N as Nonce store
    participant A as Backend
    C->>C: Select provisioned keyId + secret
    C->>C: Build canonical request, sign HMAC
    C->>G: Request + clientId, keyId, timestamp, nonce, signature
    G->>V: Request via proxy per contract
    V->>V: Check single-valued headers, format, timestamp
    V->>K: find(env, clientId, keyId)
    K-->>V: Key record + state + principal or not found
    V->>V: Check owner, scope, key state, algorithm
    V->>V: Build canonical bytes from actual HTTP request
    V->>V: Compute HMAC-SHA256 and compare tag safely
    alt Invalid key or wrong signature
        V-->>C: Reject authentication
    else Valid signature
        V->>N: Atomic insert-if-absent(clientId, nonce)
        alt Duplicate nonce or store unavailable
            V-->>C: Reject replay / fail closed
        else Fresh nonce
            N-->>V: Recorded
            V->>A: Principal from verified key record
            A->>A: Authorization by tenant/resource
            A-->>C: Business response
        end
    end
```

Phases to keep distinct:

1. **Client self-declares** `clientId` and `keyId`. They are untrusted even if syntactically valid.
2. **Server checks format and header multiplicity**, bounding sizes/values before lookup so the key store is not abused as an unbounded probing oracle.
3. **Server looks up the key within scope** `(environment, clientId, keyId)`; checks version, algorithm, state, validity interval, and audience.
4. **Server reconstructs the canonical request** from the actual HTTP request at the verification point, including `clientId` and `keyId` per contract.
5. **Server recomputes HMAC** with the retrieved secret; compares tags byte-wise and creates an authentication context only on success.
6. **Server enforces anti-replay** via signed timestamp and nonce, after which the backend **authorizes** by principal, tenant, and resource.

A dangerous mistake is:

```text
request.clientId = "merchant-17"
request.keyId    = "k2026-11"
-> immediately set principal = merchant-17  // WRONG
```

The principal must come solely from **the scoped key record after HMAC verification succeeds**, never from an arbitrary client header.

## 6. Why Must Key ID Be in the Canonical Request?

Suppose a contract signs method, URI, body, timestamp, and nonce, yet omits `keyId`. An attacker could then swap the key ID header without changing **the signed message**. If the system has reused key configs, key aliases, inconsistent caches, or unsafe fallbacks, changing key ID can cause confusion over **version, tenant, or purpose**.

A consistent design **signs both client ID and key ID**:

```text
POST
/v1/orders?currency=VND
host:api.example.test
content-type:application/json
x-client-id:merchant-17
x-key-id:k2026-11
x-timestamp:<unix-seconds>
x-nonce:<random-nonce>
body-sha256:<base64url-sha256-of-raw-body>
```

Example contract:

- Fixed line order; separated by LF (`\n`), **no trailing LF**, UTF-8 encoded.
- Uppercase method; request-target is path + query in one consistent representation.
- Host and content type normalized per pre-agreed rules.
- `x-client-id` and `x-key-id` values keep exact **case** and bytes per accepted format.
- Body included via SHA-256 of **raw bytes**; empty body must still be hashed.
- `timestamp` and `nonce` **are signed** so values cannot be modified to bypass replay policy.
- Server verifies via `HMAC-SHA256(K, UTF8(canonicalString))`; tag sent as unpadded Base64URL. `X-Signature` is not recursively signed into itself.

Strings in `<...>` are illustrative placeholders. In real products, also lock down percent-encoding, duplicate queries, duplicate headers, charset, content encoding, and where public URI is captured behind proxies.

### Does Key ID need to be secret?

**No.** Even though `keyId` is signed, attackers can see it; this does not weaken HMAC security. Protect **the shared secret**, rather than trying to "hide the key ID" like a password. However, since key IDs may hint at internal structure or key lifecycle, logs/metrics and error responses should be controlled to minimize unnecessary metadata exposure.

### Can you look up the key before verifying HMAC?

**Yes, and typically you must**: you need to identify the candidate key before recomputing the HMAC. However, **looking up the key** is merely an internal operation over **untrusted input**, not trusting `clientId` or `keyId`.

Apply rate limits and load controls on lookups. Avoid overly granular public error messages distinguishing "key ID exists" vs. "wrong signature" when that enables identifier enumeration.

## 7. Java Example: Validating Key ID, Looking Up the Right Key, Verifying the Tag

The Java 17+ example below traces **the path of key ID** from request to key record. It uses the Java standard library and assumes the HTTP layer already rejected duplicate headers, built request fields from actual HTTP components, and bounded body/URI sizes. The key store can be backed by a secret manager/KMS or protected database.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Locale;
import java.util.Optional;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ScopedHmacVerifier {
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern SIGNATURE =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    private static final Base64.Encoder B64URL =
            Base64.getUrlEncoder().withoutPadding();

    private ScopedHmacVerifier() {}

    public record RequestParts(
            String method, String rawTarget, String publicHost,
            String contentType, String clientId, String keyId,
            String timestamp, String nonce, byte[] rawBody) {}

    public record KeyRecord(
            String environment, String clientId, String keyId,
            String principal, boolean allowedToVerify, byte[] secret) {}

    public interface KeyStore {
        Optional<KeyRecord> find(
                String environment, String clientId, String keyId);
    }

    private static String bodyDigest(byte[] rawBody)
            throws GeneralSecurityException {
        byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(rawBody);
        return B64URL.encodeToString(hash);
    }

    // Requires caller to have validated request-target, Host, and header cardinality.
    private static String canonical(RequestParts r)
            throws GeneralSecurityException {
        return String.join("\n",
                r.method().toUpperCase(Locale.ROOT),
                r.rawTarget(),
                "host:" + r.publicHost().toLowerCase(Locale.ROOT),
                "content-type:" + r.contentType().toLowerCase(Locale.ROOT),
                "x-client-id:" + r.clientId(),
                "x-key-id:" + r.keyId(), // IMPORTANT: key ID is signed
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "body-sha256:" + bodyDigest(r.rawBody()));
    }

    public static Optional<String> authenticate(
            RequestParts r, String encodedSignature,
            String serverEnvironment, KeyStore keyStore)
            throws GeneralSecurityException {

        // Claimed fields are validated before use as lookup keys.
        if (r == null || r.clientId() == null || r.keyId() == null ||
                !ID.matcher(r.clientId()).matches() ||
                !ID.matcher(r.keyId()).matches() ||
                encodedSignature == null ||
                !SIGNATURE.matcher(encodedSignature).matches()) {
            return Optional.empty();
        }

        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(encodedSignature);
        } catch (IllegalArgumentException badBase64) {
            return Optional.empty();
        }
        if (supplied.length != 32 ||
                !B64URL.encodeToString(supplied).equals(encodedSignature)) {
            return Optional.empty();
        }

        // Scope uses SERVER-defined environment, never accepted from client.
        Optional<KeyRecord> candidate = keyStore.find(
                serverEnvironment, r.clientId(), r.keyId());
        if (candidate.isEmpty()) {
            return Optional.empty();
        }

        KeyRecord key = candidate.get();
        if (!key.allowedToVerify() ||
                !serverEnvironment.equals(key.environment()) ||
                !r.clientId().equals(key.clientId()) ||
                !r.keyId().equals(key.keyId())) {
            return Optional.empty();
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key.secret(), "HmacSHA256"));
        byte[] expected = mac.doFinal(
                canonical(r).getBytes(StandardCharsets.UTF_8));

        if (!MessageDigest.isEqual(expected, supplied)) {
            return Optional.empty();
        }
        return Optional.of(key.principal());
    }
}
```

The example returns `Optional<String>` to highlight that **the principal exists only after HMAC matches**. It is **not a complete HTTP authentication filter**: production environments must check timestamp format and window, a shared atomic nonce store, key expiration/revocation state, provider failures, request sizes, duplicate headers, host/URI/body through proxies, and enforce authorization before running business logic. `KeyStore` is an interface requiring a secure secret-management implementation; never generate a new secret during verification.

Here `KeyRecord.secret` uses `byte[]` for illustration. In production, restrict access to raw secrets, prevent leaks in logs/crash dumps, and consider KMS/HSM if appropriate. If a server uses the same key bytes across purposes or audiences, add key isolation/separation or signed context per architecture.

### Why re-verify owner on the retrieved record?

Even when `keyStore.find(env, clientId, keyId)` is designed to return exact matches, confirming the record's scope and owner catches mapping/cache bugs. A system must never "succeed" merely because it found a record with the **same key ID** belonging to another client.

**Never try all secrets until a tag matches.** Doing so defeats the purpose of key ID, increases cross-tenant confusion risk, creates probing surface, and wastes CPU. When key ID is missing, algorithm mismatches, or state is disabled, the server must reject per policy.

## 8. How Does Key Rotation Use Key ID?

Consider a partner previously using `k2026-06` migrating to `k2026-11`.

```mermaid
gantt
    title Illustrative lifecycle of two key versions
    dateFormat YYYY-MM-DD
    axisFormat %m/%d
    section Sign new requests
    Client signs with k2026-06      :a1, 2026-11-01, 5d
    Client signs with k2026-11      :a2, 2026-11-06, 9d
    section Server accepts verify
    Verify k2026-06                 :b1, 2026-11-01, 9d
    Verify k2026-11                 :b2, 2026-11-01, 14d
```

Dates serve solely to illustrate the process; they are not recommended rotation durations.

1. **Provision `k2026-11`:** generate a fresh secret from a CSPRNG, bound to the right client and environment; deliver the new secret over a secure channel.
2. **Prepare verifiers:** allow verifying both `k2026-06` and `k2026-11` during a **bounded transition window**. Each request selects the exact secret via the declared and signed `keyId`.
3. **Cut over client:** client begins signing new requests with secret `k2026-11`, sending `X-Key-Id: k2026-11`. Monitor the share of requests still using the old key via metrics.
4. **Disable old key:** after the window and confirming in-flight traffic no longer needs it, transition `k2026-06` to `DISABLED`; verifiers must reject signatures using that key.
5. **Emergency revocation:** if a secret shows signs of compromise, disable immediately per policy; do not wait out the transition window, and invalidate caches across all replicas.

**Never reuse a key ID for a new secret.** Give every version a stable, unique ID within its scope. Replacing the secret behind the same ID while caches/verifiers are unsynchronized causes verification errors and hinders forensics.

### Key ID and multi-replica systems

All verifiers must agree on which key versions are permitted to verify. If pod A has revoked `k2026-06` while pod B still serves a stale cache, an attacker could route traffic to pod B. Rotation design needs cache invalidation, appropriate cache TTLs, and version-state monitoring.

**The nonce store is a separate component:** multiple replicas must also share nonce state to block replay. Key ID does not replace timestamp/nonce, and rotation does not prevent replaying an already validly signed request.

## 9. Boundaries to Watch When Traversing Proxies/Gateways

Key ID typically arrives in a client-supplied header. Traversing CDNs, reverse proxies, API gateways, and frameworks can introduce processing differences:

- **Duplicate/case-folded headers:** `X-Key-Id` and `x-key-id` may be merged or only one value retained.
- **Whitespace and encoding:** signer preserves `k2026-11`, while a proxy trims or transforms strings; servers need consistent parsers and formatting rules.
- **Altered signed fields:** gateway rewrites method/path, host, query, headers, or body so the canonical request at the verifier differs from the client's.
- **Spoofed internal identity headers:** an attacker sends `X-Authenticated-Client` with an arbitrary value; the backend might mistake it for a gateway-verified header.
- **Proxy out of sync on signing version:** an older gateway and newer backend may apply different canonical rules, causing tag mismatches or differing interpretations.

Mitigation approach:

1. Deliberately place **HMAC verification** before or after rewrites, specifying clearly where signed method/URI/host/body are sourced.
2. Configure ingress to reject duplicate/ambiguous key ID headers, bounding header lengths and counts.
3. If the verifier reads `Forwarded`, `X-Forwarded-Host`, or `X-Original-URI`, trust only values produced or overwritten by an **authorized proxy**; never accept them directly from Internet clients.
4. After verification, the gateway strips client-injected internal identity headers and forwards only the **server-authenticated principal** over a trusted channel.
5. Test end-to-end from **real HTTP client → gateway/proxy → verifier → backend**, covering valid/wrong-scope key IDs and modifications to signed data.

If key ID is parsed at the gateway and parsed again at the backend, ensure both use **the exact same validated value**; preferably the backend consumes the authenticated context from the gateway instead of "re-picking key ID" from an untrusted request.

## 10. Key ID Does Not Replace Replay Protection or Authorization

### Timestamp and nonce

Even when a request carries valid `clientId`, `keyId`, and signature, an attacker can still **replay the exact request** while it remains acceptable if replay protection is missing.

The system should sign `timestamp` and `nonce` in the canonical request, check time acceptance (e.g., ±300 seconds), and record the nonce after valid HMAC via **atomic insert-if-absent** in a store shared across all replicas. TTL must cover until the timestamp can no longer be valid. If the nonce store is unavailable, sensitive endpoints should **fail closed**.

Replay keys typically take the form `(principal/clientId, nonce)` within the environment scope. Including key ID is optional if the replay model explicitly defines and proves that replays are rejected **across key versions**; however, sharing `(clientId, nonce)` across versions avoids accepting the same nonce after rotation. Define nonce scope explicitly rather than treating key ID as anti-replay.

### Authentication and authorization

If `merchant-17` validly signs a request to create an order for `merchant-42`, the verifier authenticates **merchant-17** from the key record. The backend **must still check permissions on tenant/resource merchant-42**. A matching key ID and valid HMAC never automatically grant access to another tenant's resources.

Key ID also does not replace idempotency: a client can retry an order-creation command with a new nonce and new signature, causing duplicate execution. On order/payment creation endpoints, design an **Idempotency-Key** and backend deduplication; if client-supplied, protect it with a signature or equivalent trusted binding.

## 11. Threat Model for Key ID: What Can Go Wrong and What Happens?

| Scenario | Design Mistake | Consequence | Countermeasure |
|---|---|---|---|
| Client A sends B's key ID | Lookup by `keyId` alone | Key/tenant confusion | Scope by `(env, clientId, keyId)`, verify owner |
| Client alters `keyId` after signing | Key ID omitted from canonical request | Key selection not bound to message | Sign `x-key-id` alongside `x-client-id` |
| `X-Key-Id` appears twice | Verifier/gateway picks different values | Key confusion or signature failure | Reject duplicate/ambiguous headers |
| Overly long key ID or strange characters | Missing bounds and parser checks | Enumeration/load amplification, inconsistent parsing | ASCII allowlist, length bound, rate limit |
| Old key still accepted after revocation | Stale verifier cache | Spoofing with leaked key | Invalidation, TTL, revocation workflow |
| Key ID reused for a different secret | Cache points to old or new secret | Hard-to-diagnose verification failures | Every new version gets a new ID |
| Raw secret logged while debugging key ID | Confusing ID with secret | Key leak, attacker signs new requests | Log controlled IDs only, never log secrets |
| Try every key when ID not found | Unscoped fallback | Cross-tenant risk, high resource cost | Strictly scoped lookup, fail closed |
| Server trusts self-declared `clientId` | Sets principal before HMAC | Identity spoofing | Derive principal from key record post-verify |
| Key ID looks valid, signature wrong | Format check only | False authentication | Recompute HMAC, compare tag safely |
| Backend trusts all headers behind gateway | Client-injected identity header | Privilege escalation | Overwrite internal headers and enforce separate authz |
| Compromised key | Assuming nonces suffice to block attacks | Attacker signs brand-new requests | Revoke/rotate, minimize key scope |

## 12. Key ID Test Plan

| Test Case | Input / Action | Expected Outcome |
|---|---|---|
| **Happy path** | `clientId=merchant-17`, `keyId=k2026-11`, right secret | Signature valid; principal `merchant-17` |
| Missing key ID | Omit `X-Key-Id` | Rejected prior to key lookup |
| Invalid key ID | Empty, too long, contains `/` or newline | Rejected on format |
| Duplicate header | Two `X-Key-Id` headers even with different casing | Rejected before key selection |
| Different case key ID | `K2026-11` instead of `k2026-11` | Resolves to different ID or not found; never auto-lowercased |
| Cross-client | Claim client B, B's key ID, sign with secret A | HMAC fails, no principal B |
| Cross-environment | Use staging key to sign for production | Cannot verify against production keys |
| Swap key ID | Change `k2026-11` to `k2026-06` post-signing | Rejected because message/key differs |
| Revoked key | Mathematically valid HMAC under old secret | Rejected due to key state |
| Rotation | `k1`/`k2` during overlap, then disable `k1` | Follows transition policy; disabled key rejected |
| Unsynced key cache | Send to multiple replicas post-revocation | No replica accepts revoked key once policy takes effect |
| Replay | Resend exact request/nonce a second time | Rejected as replay by shared nonce store |
| Valid signature, unauthorized tenant | Client A targets tenant B's resource | Authn passes, authz denies |
| Gateway rewrite | Path, Host, headers modified by proxy | Canonical contract handles consistently or rejects |
| Spoofed identity header | Client sends `X-Authenticated-Client: admin` | Backend never receives forged principal |

Beyond unit tests for regex, key lookup, and HMAC, test **end-to-end through the proxy/gateway** to uncover discrepancies in header parsing, URI, body, and principal propagation.

### Self-check questions

1. When the server receives `X-Key-Id: k2`, does it already know for sure which client sent the request? Why?
2. Why can two different clients share the same string `keyId=k2` without sharing the same secret?
3. What can go wrong if the server looks up keys by key ID alone and ignores environment?
4. When rotating keys, should you change `keyId` or only swap the secret behind the same key ID?
5. Does a valid HMAC signature with tenant A's key grant access to tenant B?

A solid answer should clearly cover **lookup scoping**, **where the principal is established**, **binding key ID in the canonical request**, **key lifecycle**, and **independent authorization**.

## 13. Hands-on Exercise: Designing Key ID for a Multi-Tenant System

Suppose `inventory-client` and `billing-client` both call `orders-api` through an API gateway. Each client has two environments `staging`/`production`; the verifier runs three replicas; the system plans a `k1 → k2` rotation.

Propose a design and present:

1. Contract for `X-Client-Id` and `X-Key-Id` (grammar, length, header count, case-sensitivity).
2. Key-store schema with lookup key `(env, clientId, keyId)`, state, and principal per version.
3. Canonical request signing `clientId`, `keyId`, method, path/query, significant headers, and raw body digest.
4. Verifier pseudocode: format check, scoped key lookup, HMAC verification, timestamp/nonce, principal creation, then authorization.
5. Rotation runbook supporting bounded overlap, emergency revocation, cache invalidation, and per-key-ID metrics.
6. Spoofing tests: staging key used in production, another client's key ID, duplicate `X-Key-Id`, request replay across two verifiers, backend receiving spoofed identity header.

**Completion criteria:** The verifier never creates a principal from unverified `clientId`/`keyId`; a key ID resolves only to a secret **matching owner and environment**; new keys are clearly distinguished from old keys; every request still passes **HMAC, replay policy, and authorization**.

---

## Key Takeaways

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, **key ID** is the identifier that locates **the exact shared-secret version** to verify an HTTP request's HMAC. It is normally public data and must be treated as **untrusted** until the signature verifies. Good design requires **client/environment-scoped lookup**, **signing key ID inside the canonical request**, **key lifecycle and rotation/revocation management**, while keeping **timestamp/nonce replay protection**, **gateway testing**, and **business authorization** as separate steps.
